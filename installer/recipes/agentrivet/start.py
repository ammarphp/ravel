"""agentrivet NUMBER FOLDER: AgentRivet drafts the Rivet routine of a measurement or a search that has none, with the model of this session.

NUMBER is the arXiv number of the paper. FOLDER receives NAME.cc, the compiled RivetNAME.so, the reference data of HEPData (NAME.yoda.gz) where there are
some, NAME_review.txt with what its two reviewers left open, and memory.json: the same command goes on from there after a stop.
The numbers of a search are counts in the detector. Its routine loses what the detector loses, by the paper's own efficiencies or by Rivet's functions, has a
counter for each region and one for each row of the authors' cut table, and NAME_summary.json says where each number is from.
Events of the authors' own signal samples are made meanwhile. The routine counts them and is held against their cut table row by row, and a reviewer reads it against the paper,
condition by condition. Rows that part and conditions that it leaves out go back to the coder, up to three times and as long as the turn of this session allows. NAME_result.txt has the last comparison with a
reason for each row that still parts, samples that the coder has not seen, and what the paper asks and the routine does not: read that before you use it for another signal. If you have events of a sample already: --events NAME=FILE, with the name that the command prints.
"""
import argparse
import difflib
import json
import logging
import os
import re
import subprocess
import sys
import threading
import types
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

for name in ("arxiv", "pypdf"):  # only its own download of a paper needs them. The text comes from ravel.papers
    sys.modules.setdefault(name, types.ModuleType(name))
sys.path.insert(0, str(Path(__file__).resolve().parent/"lib"))
import agentrivet
from agentrivet import analyst_agent, code_reviewer_agent, coder_agent, core, physics_reviewer_agent, utils
from agentrivet import memory as remembered
from ravel import model, papers

import search

log = logging.getLogger("agentrivet")
LAST = 600  # seconds at the end of the turn, for its user to go on with the routine
ROWS = """Find the cause of each row that parts. Look first at what the published numbers count, above and below the line (it stands with each sample): leptons from other decays, branching fractions, a filter in the \
authors' generator. A row that asks what their filter had asked already cannot come out right: leave it, and a comment says why. If the end is off in the same way in every sample, the cause is in what is counted or in a loss that \
they all share. Otherwise look for a loss that is missing or acts twice, a printed efficiency used at momenta far from where it was measured, a resolution, the order of two steps, an object in \
a sum. Begin with the first row that parts, since it can move those below. Where a row isolates one loss, such as the identification of muons or the categories of a tag, you may take the efficiency of one \
object from it: for that object alone, with the dependence on the momentum of Rivet's function or of the published efficiencies at other masses, and with the row as its source in a comment. It is then held \
against samples that you have not seen, and it is taken back if it moves the share of events at the end away from the published one. Never put a factor on a whole event or region, and never one number for two rows. What has no cause stays as it is, and a comment there says so.
"""
GAPS = """Put each condition that is listed as left out into the code, for the particles of the event. If an efficiency that was worked out from a table has its loss in it already, work that efficiency out again without it. Leave everything else as it is.
"""
TRY = """The events are in {files}. Try your correction on them before you answer, as often as you like: rivet-build, then RIVET_ANALYSIS_PATH=YOUR_FOLDER: rivet -a NAME -n 5000 -o OUT.yoda FILE, which takes a minute. The counters as they were \
filled stand under /RAW, and the last line of each is the sum of weights, the sum of their squares and the entries. Where a row does not say enough, read the particles of a few events that are lost or kept.
Answer after {minutes:.0f} minutes at the latest, with what holds by then."""


class Session(core.LLM):
    refused = ""  # an answer that could not be used, and why: whoever is asked next puts that right and does not begin again

    def generate(self, messages, output_model=None):
        said, refused, self.refused = None, self.refused, ""
        try:
            said = model.ask("\n\n".join([*(m["content"] for m in messages), *[refused]*bool(refused)]), output_model and output_model.model_json_schema(), seconds=min(3600, model.left()-LAST))
            return output_model.model_validate(said) if output_model else re.sub(r"\A```\w*\n|\n```\s*\Z", "", said)
        except (model.Unanswered, ValueError) as err:
            log.warning("no usable answer, asked again: %s", err)
            self.refused = refused if said is None else f"This has been answered already, but the answer cannot be used:\n{json.dumps(said)}\n\nWhat is wrong with it:\n{err}\n\nGive the same answer again with that put right. Everything else stays as it is."
            raise core.LLMError(str(err)) from err


class Loop(agentrivet.ReviewLoop):
    """Its own round, except that the reviewer of the physics reads the paper and what it finds is corrected."""

    def paper(self, state):
        return f"\n\nThe paper:\n{state.get('paper_text')}\n\nIts published cut and efficiency tables:\n{state.get('published') or 'none'}"

    def functions(self, state):
        return f"\n\nThe detector functions of this Rivet:\n{search.functions()}" if state.get("kind") == "search" else ""

    def _build_analyst_prompt(self, state):
        said = super()._build_analyst_prompt(state)
        return said + (f"\n\nPublished cut and efficiency tables:\n{state.get('published') or 'none'}{self.functions(state)}" if state.get("kind") == "search" else "")

    def _build_coder_prompt(self, state):
        return super()._build_coder_prompt(state) + self.functions(state)

    def _build_physics_reviewer_prompt(self, state):
        gaps = getattr((state.get("physics_review") or [None])[-1], "gaps", ())  # one list from the first draft to the last, or every reading would begin another
        return super()._build_physics_reviewer_prompt(state) + self.paper(state) + (search.OPEN.format(gaps="\n".join(f"- [{x.kind}] {x.paper}" for x in gaps)) if gaps else "")

    def _format_physics_review(self, review):
        return super()._format_physics_review(review) + "".join(f"\nLeft out: {x}" for x in left_out(review))

    def _should_stop(self, code_review, physics_review):
        return bool(code_review and code_review.approved and physics_review and not physics_review.revision_focus and not left_out(physics_review))


def left_out(review):
    """What the paper has, the code has not, and the particles of an event or a number of the paper can answer."""
    return [f"{x.paper} ({x.matters})" for x in getattr(review, "gaps", ()) if x.kind == "belongs in the code"]


def unasked(review):
    """What the paper asks and the routine does not, for whoever uses it for another signal."""
    if not review:
        return ["No reviewer has read this draft against the paper. Do it yourself, condition by condition, before you use it for another signal."]
    return ["What the paper asks and this routine does not, or what it takes from the authors' own table. For another signal:" if review.gaps else "A reviewer found every condition of the paper in the code.",
            *(f"  {x.paper} [{x.kind}]\n    {x.matters}" for x in review.gaps)]


def read():
    """The reviewer of the physics reads the last draft against the paper."""
    try:
        return loop.physics_reviewer.run(loop._build_physics_reviewer_prompt(memory))
    except SystemExit:  # so its library ends when nobody answers
        return None


def compiled(code):
    """What the compiler refuses, or Rivet when it starts the routine, goes back to the coder with its message. The routine has the name of its files, whatever the coder called it."""
    for n in range(4):
        if called := re.search(r"RIVET_DECLARE_PLUGIN\((\w+)\)", code):
            code = re.sub(rf"\b{called[1]}\b", name, code)
        if "fromTable(" in code and "double fromTable(" not in code:
            code = search.TABLE+code
        Path(f"{name}.cc").write_text(code+"\n")
        built = subprocess.run(["rivet-build", f"Rivet{name}.so", f"{name}.cc"], capture_output=True, text=True)
        if not built.returncode:  # a histogram that does not fit the table it is booked from shows only when the routine starts, and one event is enough for that
            first = subprocess.run(["rivet", "-q", "-a", name, "-o", "first.yoda", str(Path(__file__).resolve().parent/"proof/event.hepmc")], capture_output=True, text=True)
            built = first if "init method error" in first.stdout+first.stderr else built
        if not built.returncode:
            memory.set("accepted_code", code)
            memory.save(saved)
        if not built.returncode or n == 3:
            return code, built
        said = "\n".join(line for line in (built.stdout+built.stderr).splitlines() if "error" in line or line.startswith(" "))
        said = said if len(said) < 4000 else said[:4000]+"\n(More messages follow these.)"
        log.info("the draft does not compile or start, its coder corrects it")
        memory.append("code_review", code_reviewer_agent.CodeReviewModel(approved=False, summary="This draft does not compile or start.", blockers=[said],
                                                                         revision_focus="Make it compile and start, and leave the physics as it is."))
        code = loop.coder.run(loop._build_coder_prompt(memory)).strip()
        memory.append("code_draft", code)
        memory.save(saved)


for part in (analyst_agent, coder_agent, code_reviewer_agent, physics_reviewer_agent):
    part.make_llm = lambda provider, name: Session()

p = argparse.ArgumentParser(prog="agentrivet", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
p.add_argument("number")
p.add_argument("folder", type=Path)
p.add_argument("--text", type=Path, help="the text of the paper, if you have it already")
p.add_argument("--kind", choices=["measurement", "search"], help="a measurement is corrected to true particles, the numbers of a search are counts in the detector. By default the paper's own words decide")
p.add_argument("--events", nargs="+", default=[], metavar="NAME=FILE", help="events of the authors' own samples that you have already")
a = p.parse_args()
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s", datefmt="%H:%M:%S")
if not (number := re.search(r"\d{4}\.\d{4,5}|[a-z-]+/\d{7}", a.number)):
    sys.exit(f"{a.number} is not an arXiv number")
events = {k: str(Path(v).resolve()) for k, _, v in (x.partition("=") for x in a.events)}
if gone := [f"{k}={v}" for k, v in events.items() if not Path(v).is_file()]:
    sys.exit(f"--events needs NAME=FILE, and this is no file: {', '.join(gone)}")
text = a.text and a.text.read_text(errors="replace")
a.folder.mkdir(parents=True, exist_ok=True)
os.chdir(a.folder)
os.environ |= {"RIVET_ANALYSIS_PATH": f"{Path.cwd()}:", "RIVET_DATA_PATH": f"{Path.cwd()}:"}
saved = "memory.json"
if Path(saved).exists() and json.loads(Path(saved).read_text()).get("kind") == "search":
    remembered.AnalysisModel, remembered.PhysicsReviewModel = search.AnalysisModel, search.PhysicsReviewModel
memory = agentrivet.Memory(saved)
memory.set("arxiv_id", number[0])
if not memory.has("rivet_exists"):
    utils.scout(number[0], memory, skip_download=True)
if memory.get("rivet_exists"):
    sys.exit(f"Rivet has a routine for this paper already, with I{memory.get('inspire_id')} in its name: find-analysis or rivet --list-analyses shows it. "
             "If they do not, it is newer than this Rivet: take its .cc from the folder analyses of https://gitlab.com/hepcedar/rivet and build it with rivet-build.")
if not memory.has("paper_text"):
    memory.set("paper_text", text or papers.fetch("arXiv:"+number[0], "paper.txt")[0].decode(errors="replace"))
if a.kind or not memory.has("kind"):
    title = " ".join(x["title"] for r in papers.inspire("arxiv:"+number[0], 1, "titles.title") for x in r["titles"]) if not a.kind else ""
    memory.set("kind", a.kind or ("search" if search.is_search(title, memory.get("paper_text")) else "measurement"))
kind = memory.get("kind")
if not memory.has("published"):
    there, said = search.record(memory.get("inspire_id"), memory.rivetName())
    memory.set("hepdata_map", there)
    memory.set("published", said)
    log.info(said.split("\n")[0])
memory.save(saved)
log.info("taken as a %s. If that is wrong: --kind", kind)
search.prompts(kind == "search")
loop = Loop(*(make("", "") for make in (agentrivet.AnalystAgent, agentrivet.CoderAgent, agentrivet.CodeReviewerAgent, agentrivet.PhysicsReviewerAgent)))
name = memory.rivetName()
if not memory.has("analysis_model"):
    memory.set("analysis_model", loop.analyst.run(loop._build_analyst_prompt(memory)))
    memory.save(saved)
summary = memory.get("analysis_model")
Path(f"{name}_summary.json").write_text(summary.model_dump_json(indent=1))
samples = {s.name: s for s in getattr(summary, "samples", ()) if s.rows or s.passed}
if wrong := [k for k in events if k not in samples]:
    sys.exit(f"The paper has no published numbers for {', '.join(wrong)}. It has them for: {', '.join(samples) or 'no sample'}")

# Events of the authors' own samples are made while the draft is written
seen, blind = ([samples[k] for k in events], []) if events else search.chosen([*samples.values()])
at = lambda s: next((f for f in (Path(f"{s.name}.hepmc"), Path(f"{s.name}.hepmc.gz")) if f.is_file() and f.stat().st_size > 10**6), None)
made = Path("samples/made.txt").resolve()  # stands there once all files are complete


def make():
    if not (missing := [s for s in seen+blind if not (at(s) and made.exists())]):
        return
    log.info("events of the authors' samples are made: %s", ", ".join(s.name for s in missing))
    made.parent.mkdir(exist_ok=True)
    order = search.MAKER.format(number=20000, minutes=max(10, min(25, (model.left()-LAST)/120)), folder=made.parent, samples="\n".join(f"- {Path.cwd()/s.name}.hepmc.gz: {summary.beam_energy}. {s.made}"+"\n  The first rows of its cut table:"*bool(s.rows)+"".join(f"\n    {r.printed}: {r.left:g}" for r in s.rows[:4]) for s in missing))
    for _ in range(2):
        try:
            made.write_text(model.ask(order, seconds=3600))
        except model.Unanswered as err:
            log.warning("%s", str(err)[:500])
        if all(map(at, missing)):
            break


maker = threading.Thread(target=make, daemon=True)
if not events:
    maker.start()
review = None  # what the reviewer of the physics says about the draft that is now held against the numbers
if not memory.has("code_draft") or not Path(f"Rivet{name}.so").exists():
    loop.run(memory, saved)
    review = memory.get("physics_review")[-1]
code, built = compiled(memory.get("accepted_code") or memory.get("code_draft")[-1])
memory.saveReviewSummary()
print(f"{name}: {len(memory.get('code_draft'))} drafts. " + ("The last one does not compile or start. The end of the messages:\n"+(built.stdout+built.stderr)[-1500:] if built.returncode else
      f"Compiled. Run it with RIVET_ANALYSIS_PATH={Path.cwd()}:, and RIVET_DATA_PATH={Path.cwd()}: where it has reference data."))
if kind == "search":
    print("Counters are in fb, so times the luminosity they are events. Histograms are in fb per unit of their axis, so times the width of the bin as well.")
    print("\n".join(f"  region {r.name}: observed {r.observed:g}, background {r.background:g} +- {r.error or 0:g}" for r in summary.regions if r.observed is not None and r.background is not None))
    print("\n".join(f"  not settled by the paper: {x}" for x in summary.open))
if built.returncode:
    sys.exit(1)
if not samples:
    print("It is a draft that nobody has compared with the paper's numbers yet, and the paper has no cut table or efficiency for a sample of its own. Hold a yield, a plotted spectrum or a limit of the paper against it before you use it.")
    if kind == "search":
        print("\n".join(unasked(review or memory.get("physics_review", [None])[-1])))
    sys.exit()

# The authors' own samples through the draft, row by row
if not events:
    maker.join()
if lacking := [s.name for s in seen if not events and not at(s)]:
    sys.exit(f"No events of {', '.join(lacking)} were made, so the draft is not compared with the paper's numbers. Make them yourself and run the same command with --events NAME=FILE. samples/ has what was tried.")
events = events or {s.name: str(at(s)) for s in seen}
others = {s.name: str(at(s)) for s in blind if at(s)}  # the coder never hears of these, but they have their part in which draft is kept
tried, late = [], ""
for n in range(4):
    with ThreadPoolExecutor() as pool:
        reader = None if review else pool.submit(read)
        held, words = search.check(name, summary, events | others)
        review = reader.result() if reader else review
    apart, missing = [x for k in events for x in held[k]["apart"]] if held else [words], left_out(review)
    tried.append(dict(held=held, apart=apart, missing=missing, open=len(apart+missing), code=code, review=review, n=len(memory.get("code_draft"))))
    found, shown = f"{len(apart)} rows part" if held else "it fails at an event", {k: held[k] for k in events if held}
    with Path(f"{name}_check.txt").open("a") as kept:
        kept.write("\n".join([f"# Draft {tried[-1]['n']}: {found}, {len(missing)} conditions are left out", *([x["table"] for x in shown.values()] or apart), *(f"Left out: {x}" for x in missing)])+"\n\n")
    log.info("held against the published numbers: %s. At the end, here over published: %s. Read against the paper: %d conditions are left out", found, search.ends(shown), len(missing))
    top = tried[search.best(tried)]
    if not top["open"] or n == 3:
        break
    if (spare := model.left()-LAST) < 1200:  # a correction has taken 20 to 25 minutes
        late = "The turn ends soon, so the corrections stop here. The same command goes on from here in a later turn."
        log.info(late)
        break
    back = ""
    if top is not tried[-1]:
        back = "Your last correction made the share of events at the end worse over all samples, so it is taken back. Look for another cause. It had changed this:\n"+"\n".join(x for x in difflib.unified_diff(top["code"].splitlines(), code.splitlines(), lineterm="", n=0) if not x.startswith(("---", "+++", "@@")))[:4000]+"\n\n"
        log.info("the last correction made the end worse and is taken back")
        memory.append("code_draft", top["code"])
    held, apart, missing, review = (top[k] for k in ("held", "apart", "missing", "review"))
    # Without a new word of the code reviewer its last one still holds, and after a refusal by the compiler that is: leave the physics as it is.
    memory.append("code_review", code_reviewer_agent.CodeReviewModel(approved=True, summary="The last draft compiles and runs.", blockers=[], revision_focus="Correct what the rows of the physics reviewer show."))
    memory.append("physics_review", search.PhysicsReviewModel(
        summary=back+(f"The routine ran on events of the authors' own samples: {len(apart)} rows part from the published table. The share of events at the end, here over published: {search.ends({k: held[k] for k in events})}. What these samples count:\n"
                      +"".join(f"- {k}: {held[k]['counts']}\n" for k in events)+"The rows stand" if held else "The routine fails at an event of the authors' own samples. Rivet's words stand")+" first below, then what the reviewer found in the code.",
        advisories=apart+(review.advisories if review else []), gaps=review.gaps if review else [],
        revision_focus=ROWS*bool(apart)+GAPS*bool(missing)+TRY.format(minutes=min(spare, 2400)/60, files=", ".join(f"{Path(f).resolve()} ({k})" for k, f in events.items()))))
    review = None
    try:
        code = loop.coder.run(loop._build_coder_prompt(memory)+loop.paper(memory)).strip()
        memory.append("code_draft", code)
        memory.save(saved)
        code, built = compiled(code)
    except SystemExit:  # so its library ends when nobody answers
        late, code = "No further correction came back.", ""
        break
    if built.returncode:
        break
top = tried[search.best(tried)]
held, apart, review = top["held"], top["apart"], top["review"]
if code != top["code"]:
    code, built = compiled(top["code"])
table = [held[k]["table"] for k in events if held]
unseen = [x for k in others for x in held[k]["apart"]] if held else []  # they say more about another signal than the rows that were corrected
said = [f"Held against the authors' own numbers on events of {', '.join(events)}: {search.tally([held[k] for k in events])}."+f" On events that the coder has not seen, of {', '.join(others)}: {search.tally([held[k] for k in others])}."*bool(others) if held
        else "It fails on the events of the authors' own samples, so it was not held against their numbers."]
if held:
    bare, taken = "", search.borrowed(code)
    if taken:  # what a number does that was read off the table shows only without it
        os.environ["WITHOUT_TABLE"] = "1"
        bare = f"{search.ends(search.check(name, summary, events | others)[0])} without the {len(taken)} numbers that were read off the authors' own table, which is what the routine can claim. With them: "
        del os.environ["WITHOUT_TABLE"]
    said[0] += f" The share of events at the end, here over published: {bare}{search.ends(held)}. A limit is calculated from the end, so judge the routine by that." + (
        f" This is draft {top['n']}, chosen by the end of all these samples: a later one was not nearer there." if top is not tried[-1] else "")
    said += [f"Read off the authors' own table, so its agreement with that table says nothing about them: {'; '.join(taken)}."]*bool(taken)
said += [*(table or apart), *[late]*bool(late)]
if others and held:
    said += ["On events that the coder has not seen:", *(held[k]["table"] for k in others)]
if any("\n? " in x for x in said):
    said.append("A row marked ? is not checked: a routine that is wrong by a quarter looks the same there. Before a limit rests on such a region, make more events of that sample with the programs in samples/ (about 225 divided by "
                "the published share) and run the same command with --events NAME=FILE. If there is no time for that, say in your answer that the region is not checked.")
if more := [k for k in samples if k not in {*events, *others}]:
    said.append(f"Published as well, and not held against this routine: {', '.join(more)}.")
if review:
    memory.append("physics_review", review)
    memory.saveReviewSummary()
said += unasked(review)
result = Path(f"{name}_result.txt")
result.write_text("\n".join(said)+"\n")  # the numbers stand, whatever becomes of the last question
if table and (apart or unseen):
    try:
        reasons = core.Agent(Session(), search.REST, search.Rest).run("\n".join(["The rows:", *apart, *unseen, "", *said, "\nHow the events were made:", made.read_text() if made.exists() else "by the user", "\nThe routine:", code])+loop.paper(memory))
        said += ["Why they part, by the reviewer:", *(f"  {r.row}\n    {r.why}\n    For another signal: {r.moves}" for r in reasons.reasons)]
    except SystemExit:
        said += ["Nobody has given a reason for them yet. Find each in the paper."]
result.write_text("\n".join(said)+"\n")
print("\n".join(said))
print(f"{name}_check.txt has every comparison, {name}_summary.json each loss with its source. The coder has seen the first table, so for a signal that is far from these samples compare one more.")
sys.exit(bool(built.returncode or not table))

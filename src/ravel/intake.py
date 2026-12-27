"""One typed request becomes a study. A model reads it, the host fetches its sources, and the contract follows."""

import re
from difflib import SequenceMatcher
from itertools import groupby
from typing import Literal

from pydantic import Field
from pydantic.json_schema import SkipJsonSchema

from . import bridge, lookup, papers
from .archive import digest
from .knowledge import _packaged, wording
from .spec import JOURNALS, REPRODUCES, Assumption, Contract, Guide, Name, Spec, Text

ANSWER = {"report.md": wording("intake: what report.md must hold"),
          "result.json": wording("intake: what result.json must hold")}
READABLE = (".txt", ".md", ".tex")
TEXT = (".json", ".csv", ".yaml", ".yml", ".slha", ".yoda", ".lhe", ".hepmc", ".dat", ".cmnd", ".tcl", ".py", ".ipynb", ".sh", ".cc", ".cpp", ".C", ".h", ".hh", ".xml", ".log", *READABLE)
OBJECTIVE = wording("intake: the request becomes a study")
ADDED = "\n\nAdded by the physicist: "
LIMITS = re.compile(r"\b(?:exclu\w+|rul(?:e|es|ed|ing) out|constrain\w*|limits?|sensitiv\w*|bounds?)\b", re.I)  # a request that may ask how far data exclude a model
REMADE = re.compile(r"\b(?:reproduc\w*|redraw\w*|remak\w*|recreat\w*|replicat\w*)\b[^.?!]{0,160}?\b(?:fig(?:ures?)?|tables?|plots?|contours?|curves?|spectr\w+|histograms?|distributions?|exclusions?|limits?)\b", re.I)  # one that asks for a published figure again


class Part(Spec):
    quote: Text = Field(description="The words that ask for it, copied from the request or from a supplied file it sends the reader to. Together the quotes cover everything asked for, except the words about the form of the paper, which go in form")
    means: Text = Field(description="The physical quantity: process, energy, phase space, level, unit and the precision that would answer the question")
    products: list[Name] = Field(min_length=1, description="The delivered files that answer it")
    ours: SkipJsonSchema[list[Text]] = Field([], exclude_if=lambda x: not x)  # numbers of means that the request does not give. RAVEL looks them up
    statistical_error: float = Field(0.03, gt=0, lt=1, description="The largest relative error that the study's own simulated events may leave in the requested number, and in each bin or region of a requested figure or table. 0.03 unless the request names a precision or a number of events")
    precision: Text | None = Field(None, exclude_if=lambda x: not x, description="The words of the request that name the precision or the number of events behind statistical_error, copied. Without them it is 0.03, also where a bin would need many events")
    explore: Text | None = Field(None, exclude_if=lambda x: not x, description="Only for a part that no known method answers: what has to be found, in one sentence. Colleagues then propose rival ideas for it. Left out otherwise")


class Source(Spec):
    name: Name = Field(description="Filename in the study. A published figure ends in .png, the text of a paper in .txt")
    address: Text = Field(description="arXiv:<number>/<figure file>, arXiv:<number> page <n> or an https address. The text of a paper has the address arXiv:<number>")
    why: Text


class Choice(Spec):
    question: Text
    settle: Text = Field(description="The calculation, comparison or source that will decide it")


class Time(Spec):
    words: Text = Field(description="The words of the question that give it, copied")
    hours: float = Field(gt=0)


class Form(Spec):
    words: Text = Field(description="The words of the question that say it, copied")
    kind: Literal[("article", *JOURNALS)] | None = Field(None, description="note for an internal or analysis note. The journal, if the words name one of these: prd for Physical Review, elsevier for its journals such as Physics Letters B, epjc for EPJC, nature for Nature. article for any other journal article or letter")
    pages: int | None = Field(None, gt=0, description="The greatest number of pages")
    sections: list[Text] = Field([], description="Sections that must be there")
    template: Name | None = Field(None, description="The supplied LaTeX class, or main .tex file, to write it in")


class Related(Spec):
    paper: Text
    words: str = ""  # some that stand in it. RAVEL has looked, see desk
    gives: Text


class Shown(Spec):
    shows: Text = Field(description="One thing that the published figure or table shows: an axis with its variable, scale and range, a curve, a band, an area, a set of points, a column")
    takes: Text = Field(description="Everything that goes into it here: all points, bins or rows behind it, the calculation, and the parameters and settings that the paper fixes, each with its place there")


class Frame(Spec):
    parts: list[Part] = Field(min_length=1)
    deliverables: dict[Name, Text] = Field({}, description="Files beyond report.md and result.json, such as one PNG for each figure, and every program, card, event file, histogram, model or trained network the request asks for, each under its own name")
    reproduces: dict[Name, list[Shown]] = Field({}, exclude_if=lambda x: not x, description="For each deliverable that is to reproduce a published figure, table, contour or spectrum: everything the published one shows, read from the publisher's file and the table of its data. Left out otherwise")
    own_limits: Text = Field("", exclude_if=lambda x: not x, description="If the request asks whether or how far data exclude or constrain a model, or which searches are sensitive to it, also for a plot or a summary of them: the deliverable that shows this study's own limits at 95% confidence (CLs), observed and expected, from its own events. Only if the request says that published results are enough: those words, copied. Left out for any other request")
    sources: list[Source] = []
    assumptions: list[Assumption] = []
    open: list[Choice] = []
    boundaries: list[Text] = Field([], description="What this study will not claim and why")
    methods: list[Guide] = Field([], description="Guides that everybody in this study needs, chosen from methods_available")
    specialists: dict[Guide, Text] = Field({}, description="Method guide name to a question for a specialist. Only where a wrong choice would spoil the result")
    mode: SkipJsonSchema[Literal["execution", "research"]] = "execution"  # of earlier frames. The parts say it now
    time: Time | None = Field(None, description="The time the question itself gives for this whole study, such as six hours. A time in the physics or in a supplied file is none")
    form: Form | None = Field(None, exclude_if=lambda x: not x, description="What the question says about the form of the paper. Left out if it says nothing")
    related: SkipJsonSchema[list[Related] | None] = Field(None, exclude_if=lambda x: x is None)  # what others published close to its sources, asked for when it is handed in
    ours: SkipJsonSchema[dict[Name, list[Text]]] = Field({}, exclude_if=lambda x: not x)  # numbers of deliverables that the request does not give


def _words(text):
    return re.findall(r"[^\W_]+", text.lower())


def unassigned(request, quotes):
    """The runs of words in the question that no part quotes: a hint for the critic, since background needs no part."""
    shown = re.findall(r"[^\W_]+", request)
    words = [w.lower() for w in shown]
    taken = {j for q in map(_words, quotes) for i in range(len(words)-len(q)+1) if words[i:i+len(q)] == q for j in range(i, i+len(q))}
    return [" ".join(w for _, w in run) for quoted, run in groupby(enumerate(shown), lambda x: x[0] in taken) if not quoted]


def asked(archive, s):
    """Does the request say these words? The question may send the reader to files handed in with it, and their words are its words too. What was fetched later is a source."""
    files = [archive.get(h) for n, h in (s["frame"]["given"]["ports"] if s.get("frame") else s["ports"]).items() if n.endswith(TEXT)]
    texts = [f" {' '.join(_words(x))} " for x in (s["contract"]["question"], *(p.read_text(errors="replace") for p in files if p.stat().st_size < 2**22))]
    return lambda words: any(f" {' '.join(_words(words))} " in x for x in texts)


def unquoted(archive, s, parts):
    """The quotes that are not words of the request: a hint for the critic too. A slip in copying changes nothing, an invented wish would. Several passages may stand in one quote."""
    says = asked(archive, s)
    return [x.strip() for p in parts if not says(p["quote"]) for x in re.split(r"\n+|\.{3}|…|\s[—–|/-]\s|;", p["quote"]) if _words(x) and not says(x)]


def numbers(text):
    """The numbers a text gives, without the years, the numbers of papers, those of one digit and whole ones of two."""
    found = re.findall(r"(?<![\w.:/-])\d+(?:\.\d+)?(?:[eE][-+]?\d+)?(?![\w/:]|[.-]\d)", text)
    digits = lambda x: re.sub(r"[eE].*|\D", "", x).lstrip("0")
    return list(dict.fromkeys(x for x in found if (len(digits(x)) > 2 or "." in x and len(digits(x).rstrip("0")) > 1) and not re.fullmatch(r"(19|20)\d\d|\d{4}\.\d{4,5}", x)))


def holds(text, number):
    """Does this text hold the number, in the same or in another unit? Three digits are found in any power of ten. Fewer can stand there for anything else: then in steps of a thousand."""
    digits = lambda x: re.sub(r"[eE].*|\D", "", x).strip("0")
    return any(digits(x) == digits(number) and (len(digits(x)) > 2 or round(float(x)/float(number), 6) in {1, 1000, .001})
               for x in re.findall(r"(?<![\w.])\d+(?:\.\d+)?(?:[eE][-+]?\d+)?", text) if digits(x))


def given_up(old, new):
    """The numbers of an assumption that the better one no longer holds, or names only to say in whose place it stands."""
    past = " ".join(re.findall(r"(?i)\b(?:in place of|instead of|rather than|replac\w+)\b((?:[^.;]|\.(?=\d))*)", new))
    return [n for n in numbers(old) if holds(past, n) or not holds(new, n)]


def alike(a, b):
    """The same assumption, if need be in other words around it."""
    return a.rstrip(" .") in b or (m := SequenceMatcher(None, a, b)).quick_ratio() > .85 and m.ratio() > .85


def same(a, b):
    """The same assumption with the same numbers. One digit can be all that changed."""
    digits = lambda x: {*re.findall(r"\d+(?:\.\d+)?", x)}
    return alike(a, b) and digits(a) <= digits(b)


def successor(said, premises, before):
    """The premise that takes the place of this assumption: it begins its alternative with it. Or the old one is gone, and a new one says the same with another number.
    One that stood there before replaces nothing."""
    new = [p for p in premises if not any(same(x, p["assumption"]) for x in (said, *before))]
    return next((p for p in new if alike(said, p["alternative"])), None) or (
        None if any(same(said, p["assumption"]) for p in premises) else next((p for p in new if alike(said, p["assumption"])), None))


def standing(s, returned=True):
    """Every assumption that held before a new plan: those of the first reading, without the person's own word, those of the plan in force, and those of one that was sent back."""
    return list({p["assumption"]: p for x in ([a for a in (s.get("frame") or {}).get("now", {}).get("assumptions", ()) if a.get("origin") != "request"],
                                              *((x or {}).get("premises") or () for x in (s.get("plan"), returned and s.get("former_plan", {}).get("plan")))) for p in x}.values())


def fallen(s, revision=None):
    """The assumptions of the first reading that a better one has replaced, each with the premise that holds now: in the plan in force, in the one of this revision, or in
    the one sent back while it is revised. A plan that is given up lets nothing fall."""
    return (not revision and s.get("former_plan") or next((r for r in (*s.get("revisions", ()), s.get("draft") or {}) if r.get("id") == (revision or s.get("revision"))), {})).get("fell", {})


def fall(s, premises):
    """What has fallen once a plan with these premises holds. A value that was replaced stays so for good, also when the better one is replaced in its turn."""
    before, fell = [p["assumption"] for p in standing(s)], dict(fallen(s))
    for a in [a["assumption"] for a in (s.get("frame") or {}).get("now", {}).get("assumptions", ()) if a.get("origin") != "request"]:
        if p := successor(fell.get(a, {}).get("assumption", a), premises, before) or successor(a, premises, before):
            fell[a] = {k: p[k] for k in ("assumption", "origin", "words") if p.get(k)}
        elif any(same(a, p["assumption"]) for p in premises):
            fell.pop(a, None)  # the plan has taken it up again
    return fell


def heir(fell, said):
    """The premise that has taken the place of this assumption, or None. The first reader can put the same one in slightly other words."""
    return next((x for a, x in fell.items() if same(a, said)), None)


def parts(s, revision=None):
    """The parts of the request as the first reader put them. Beside a number of ours whose assumption has fallen stands what holds now."""
    fell = fallen(s, revision)
    better = lambda n: next((x["assumption"] for a, x in fell.items() if n in given_up(a, x["assumption"])), None)
    return [dict(p, **bridge.given(replaced={n: x for n in p.get("ours", ()) if (x := better(n))})) for p in s["frame"]["now"]["parts"]]


def decided(archive, s, rows, sources=()):
    """Who decided each of these assumptions, as far as it can be looked up. The request, if it says the copied words and gives every number of the assumption. A source, if words name
    one. One that stood there before with these numbers keeps the origin it had, so no value of ours turns into the request's on its way to the report. All else is our own choice.
    Returns those that were called the request's and are not."""
    says, held, unsaid = asked(archive, s), s.get("frame") or {}, []
    before = [q for x in (held.get("now", {}).get("assumptions"), *((x or {}).get("premises") for x in (s.get("plan"), s.get("former_plan", {}).get("plan")))) for q in x or ()]
    names = {*s["ports"], *sources, *(x["name"] for x in held.get("now", {}).get("sources", ()))}
    for p in rows:
        words, own = p.words or "", numbers(p.assumption)
        true = dict(request=words and says(words) and all(map(says, own)), source=re.search(r"(?i)arxiv|doi|https?:|\d{4}\.\d{4,5}|hep-\w+/\d{7}", words) or any(n in words for n in names))
        was = next((q for q in before if {*own} <= {*numbers(q["assumption"])} and alike(q["assumption"], p.assumption)), {"origin": "ours"})
        if not true.get(p.origin) or was.get("origin") == "request" != p.origin:
            unsaid += [p.assumption]*(p.origin == "request" != was.get("origin"))
            p.origin, p.words = was.get("origin"), was.get("words")
    return unsaid


def requested(s, files, parts):
    """Only the first reader's link from the latest change to a product can bring a refused file back."""
    from .bindings import turned_down
    if no := turned_down(s):
        earlier, added, change = s["contract"]["question"].rpartition(ADDED)
        words = lambda text: " "+" ".join(_words(text))+" "
        again = {n for p in parts if added and (quote := words(p.get("quote", ""))).strip() and quote in words(change) and quote not in words(earlier) for n in p["products"]}
        return {n: text for n, text in files.items() if n not in no["files"] or n in again}
    return files


def check(archive, s, f):
    guides, given, says = _packaged("methods"), s["frame"]["given"]["ports"], asked(archive, s)
    for p in f.parts:  # a file that only a part names is requested as well
        f.deliverables |= {n: p.means for n in p.products if n not in ANSWER | f.deliverables}
        p.ours = [x for x in numbers(p.means) if not says(x)]
        if not (p.precision and says(p.precision)):  # 5% for thin bins was a wish of the reader's own
            p.statistical_error, p.precision = Part.model_fields["statistical_error"].default, None
    f.ours = {n: x for n, text in f.deliverables.items() if (x := [y for y in numbers(text) if not says(y)])}
    files = requested(s, ANSWER | f.deliverables, (p.model_dump() for p in f.parts))
    if odd := f.reproduces.keys() - (ANSWER | f.deliverables).keys():
        raise ValueError(f"reproduces names {', '.join(sorted(odd))}, and deliverables does not")
    if odd := [n for n in files if "." not in n]:
        raise ValueError(f"{odd}: each deliverable is one file with an ending. Name the files of a folder one by one")
    Contract.model_validate(dict(s["contract"], deliverables=files))  # a name the study cannot use is settled now, with its author
    if unknown := (set(f.methods) | f.specialists.keys()) - guides.keys():
        raise ValueError(f"no guide is called {sorted(unknown)}. Choose from {sorted(guides)}")
    # What was supplied with the request is in the study already. Another file under its name gets a name of its own.
    f.sources = [x for x in f.sources if x.name not in given or x.address.strip().lower().startswith(("arxiv:", "https://"))]
    for x in f.sources:
        x.name = "other_"*(x.name in given)+x.name
    names = [x.name for x in f.sources]
    if taken := {n for n in names if names.count(n) > 1} | set(names) & files.keys():
        raise ValueError(f"give every source its own new name: {sorted(taken)} is taken")
    for x in f.sources:
        papers.locate(x.address, s["contract"].get("hosts", ()))
    decided(archive, s, f.assumptions, names)
    return f


def frame(t, archive):
    from .graph import assess, untold
    s = t["state"]
    c, held = s["contract"], s["frame"]
    t["route"] = "rest"
    basis = digest([s["id"], held.get("now"), held.get("returned")])
    objective = OBJECTIVE + (" " + wording("intake: name a published figure") if c.get("early", True) else "") + (" " + wording("intake: a paper follows") if c.get("paper") else "")
    address = "intake/"+basis
    files = bridge.preview(archive, s["ports"], c["sources"])
    result = bridge.solicit(t, archive, address, "intake", "study", basis, Frame, objective,
                     dict(files=files, previous=held.get("now") and dict(held["now"], parts=parts(s), assumptions=assumptions(s)), returned=held.get("returned")))
    if not result:
        return t
    try:
        now = check(archive, s, Frame.model_validate(result[0])).model_dump()
        told, was = [], held.get("now")  # once: whoever corrects a frame has decided, unless the correction lost what the frame before it had
        if (own := now.get("own_limits")) not in ANSWER | now["deliverables"] and not (own and asked(archive, s)(own)) and (not was or was.get("own_limits")) and (said := LIMITS.search(c["question"])):
            told.append(wording("intake: limits of the study's own", word=said.group()))
        if not now.get("reproduces") and (not was or was.get("reproduces")) and (said := REMADE.search(c["question"])):
            told.append(wording("intake: a published figure to reproduce", word=said.group()))
        if told := [x for x in told if untold(archive, s["requests"][address], result[1], x)]:
            raise ValueError("\n".join(told))
    except ValueError as err:
        s["requests"][address]["failure"] = str(err)[:2000]
        return t
    if c["level"] != "inspection" and "review" not in held:
        record = assess(t, archive, "frame", "study", basis,
                        dict(request=c["question"], frame=dict(actor=result[1], **now), files=files,
                             unassigned=unassigned(c["question"], [p["quote"] for p in now["parts"]] + [now.get("form", {}).get("words", "")]),
                             **({"not_the_requests_words": odd} if (odd := unquoted(archive, s, now["parts"])) else {})),
                        "critic", wording("critic: the frame against the request"))
        if not record:
            return t
        held["review"], d = record, record["decision"]
        if d["action"] != "proceed":
            held.update(now=now, returned=dict(reviewer=d["inference"]["claim"], because=d["inference"]["because"],
                                               questions=d["questions"], settled_by=d["discriminator"],
                                               **bridge.given(premises=d["inference"].get("premises"), alternative=d.get("alternative"), wording=d.get("wording"))))
            t["route"] = "intake"
            return t
    held.update(now=now, author=result[1], returned=None)
    pace(s, now["time"], t["now"])
    s["wanted"] = {x["name"]: x["address"] for x in now["sources"] if held["got"].get(x["name"], {}).get("address") != x["address"]}
    # What is public beside each paper: RAVEL looks by itself, so nobody has to think of it.
    new = [n for n in lookup.named(c["question"], [x["address"] for x in now["sources"]]) if n not in held.get("public", {})]
    held["look"] = new[:12]
    held["missing"].update({f"what is public beside {n}": f"RAVEL looks up twelve papers. For this one: find-analysis {n}" for n in new[12:]})
    if s["wanted"] or held["look"]:
        s["phase"] = "collecting"
    else:
        settle(s)
        t["route"] = "watch"
    return t


def pace(s, limit, now):
    """A time in the person's own words goes before the site's. One given with the start stays."""
    held, (first, _, added) = s["frame"], s["contract"]["question"].partition(ADDED)
    said = lambda text: f" {' '.join(_words(limit['words']))} " in f" {' '.join(_words(text))} "
    if limit and limit != held.get("time") and not held["given"].get("timed") and ((late := said(added)) or said(first)):
        held["time"] = limit
        s["contract"]["deadline"] = int((now if late else s["created"]) + 3600*limit["hours"])


def supply(s, found, failed, public=None):
    """The host fetched the named sources and looked up what is public beside the papers. A source that is missing goes back once for a better address."""
    held = s["frame"]
    if s["phase"] != "collecting" or found.keys() | failed.keys() != s["wanted"].keys():
        raise ValueError("these are not the files this study is waiting for")
    held["got"].update({n: dict(row, address=s["wanted"][n]) for n, row in found.items()})
    held["public"] = held.get("public", {}) | {n: dict(rows=[], files={}) for n in held.get("look", ())} | (public or {})  # each paper is looked up once
    held["look"] = []
    if failed and not held.get("searched"):
        held.update(searched=True, returned=dict(not_found=failed, advice="Give another address or leave the source out. A file above the limit for one download is fetched by the calculator who needs it: write its address in the assumption or open point it belongs to.", **remarks(held)))
        s["phase"] = "asked"
        return
    held["missing"].update(failed)
    settle(s)


def settle(s):
    """Write the contract. The request itself stays in the person's words."""
    held, c = s["frame"], s["contract"]
    now, given = held["now"], held["given"]
    got = {x["name"]: dict(held["got"][x["name"]], why=x["why"]) for x in now["sources"]
           if held["got"].get(x["name"], {}).get("address") == x["address"]}
    files = requested(s, ANSWER | now["deliverables"], now.get("parts", ()))
    if (n := now.get("own_limits")) in files:
        files[n] += "\n" + wording("every worker: a file with limits of the study's own")
    for n in files.keys() & now.get("reproduces", {}).keys():  # read wherever the file is named
        files[n] += f"\n{REPRODUCES}"+"".join(f"\n{i}. "+f"{x['shows']}: {x['takes']}".replace("\n", "\n    ") for i, x in enumerate(now["reproduces"][n], 1))
    if s.get("refused") and s.get("selected"):
        from .bindings import turned_down
        for edition in [s["selected"], *s["releases"][-1:]]:
            edition.setdefault("refused", turned_down(s))
    public = {n: row for paper in held.get("public", {}).values() for n, row in paper["files"].items() if n not in files}
    got = public | got
    sources = given["sources"] | {n: row["text"] for n, row in got.items()}
    s["contract"] = Contract.model_validate(c | dict(
        deliverables=files, sources=sources, figures=[n for n in sources if n.endswith(".png")],
        literature=[n for n in sources if n.endswith(READABLE) or n in public], reader=dict(c["reader"], args=list(files)),
        methods=list(dict.fromkeys(given["methods"]+now["methods"])), expertise=now["specialists"], mode="research" if c["confirmation"] else now["mode"])).model_dump()
    ports = given["ports"] | {n: row["file"] for n, row in got.items()}
    if new := {n: h for n, h in ports.items() if s["ports"].get(n, h) != h}:  # other content under a known name: commission measures its steps again
        s["replaced"] = s.get("replaced", {}) | new
    s["ports"] = ports
    s["phase"] = held.pop("after", None) or ("revision" if s.get("repair") else "framed")


def again(s, request):
    """A person's change may touch the question itself, so it is read before the planner acts on it."""
    s["frame"]["returned"] = dict(physicist=request)
    s["contract"]["question"] += ADDED+request
    s["phase"] = "asked"


def remarks(held):
    """What its critic asked while accepting it. After a revise it is corrected."""
    judged = held.get("review", {}).get("decision", {})
    said = {k: judged[k] for k in ("questions", "wording") if judged["action"] == "proceed" and any(judged.get(k, {}).values())} if judged else {}
    return {"review": said} if said else {}


def assumptions(s, revision=None):
    """Those of the first reading, each with the premise that a plan has put in its place."""
    fell = fallen(s, revision)
    return [dict(a, **bridge.given(replaced_by=heir(fell, a["assumption"]))) for a in s["frame"]["now"]["assumptions"]]


def view(s, revision=None):
    """What the planner, the reviewers and the check-in page see of it."""
    held = s["frame"]
    return dict(parts=parts(s, revision), assumptions=assumptions(s, revision), **{k: held["now"][k] for k in ("open", "boundaries")}, missing=held["missing"], **bridge.given(related=held["now"].get("related")), **remarks(held))


def carry(s, plan):
    """An assumption made at intake stays a flag in the plan, even if the planner forgets it. It goes only where a premise names it as the alternative
    to a better choice, and then for good. Without the early figure a plan has none."""
    if isinstance(plan, dict) and not s.get("contract", {}).get("early", True):
        plan = {k: v for k, v in plan.items() if k != "early"}
    said = isinstance(plan, dict) and (plan.get("premises") or [])
    if not s.get("frame") or not isinstance(said, list):
        return plan
    known = [str(p.get(k)) for p in said if isinstance(p, dict) for k in ("assumption", "alternative")]
    fell = fallen(s)
    named = lambda a: heir(fell, a) or any(alike(a, k) for k in known)
    return dict(plan, premises=[dict(p, assumption=wording("plan: an assumption it does not repeat", said=a)) for p in s["frame"]["now"]["assumptions"] if not named(a := p["assumption"])]+said)

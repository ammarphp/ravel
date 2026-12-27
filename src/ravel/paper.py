"""A checked result becomes a short paper. The result is already out, so nothing here can hold it back. What the paper's last reader puts right goes into the report and the tables beside it as well."""

import io
import os
import shutil
import tempfile
import zipfile
from contextlib import suppress
from copy import deepcopy
from pathlib import Path
from typing import Literal

from pydantic import Field

from . import board, bridge, delivery, engine, hearing, intake, papers, press
from .archive import digest
from .bindings import behind
from .knowledge import wording
from .review import DATA, TEXTS
from .spec import Name, Spec, Text


class Claim(Spec):
    claim: Text
    rests_on: list[Text] = Field(min_length=1, description="Names of accepted numbers, figures or references")


class Published(Spec):
    name: Name = Field(description="Short name with letters, digits and underscores, for [[published.name]]")
    label: str = Field("", description="How the table names the quantity and whose value it is, with symbols between dollar signs: $\\Gamma_\\mathrm{inv}$, LEP 2005")
    value: float
    uncertainty: float | None = Field(None, description="As the passage gives it, in the same unit. The total, if it gives several")
    unit: Text
    source: Text = Field(description="A name from sources, or arXiv:<number>")
    passage: Text = Field(description="The words of the source around the number, copied exactly as the source file has them")
    ours: str = Field("", description="The accepted number, or a calculation with accepted numbers, that measures the same quantity")
    note: Text = Field(description="Is it the same quantity? Name any difference in definition, order, phase space or inputs")


class Citation(Spec):
    key: Name
    id: Text = Field(pattern=r"(?i)^(arxiv|doi):\S+$", description="arXiv:<number> or doi:<number>. The record is fetched from the library")
    supports: Text = Field(description="What the paper cites it for, and where in the source this stands")


class Paper(Spec):
    title: Text
    abstract: Text
    claims: list[Claim] = Field(min_length=1)
    body: Text = Field(description="LaTeX from the first \\section to the end of the appendix. No preamble, bibliography or figure environments")
    captions: dict[str, Text] = Field({}, description="The caption of each figure, by its file name. Without one the note of its maker is printed")
    published: list[Published] = []
    references: list[Citation] = []


class Finding(Spec):
    where: Text = Field(description="Page and sentence, table or figure")
    fault: Text
    shown_by: Text = Field(description="The file, passage or calculation that shows it")
    settle: Literal["text", "calculation"]
    matters: bool = Field(description="true if a reader would draw a wrong conclusion or could not follow the work")
    replacements: list[delivery.Place] = Field([], description="Only in a second edition, and only if they settle the whole finding: the right words in the place of the wrong ones")


class Report(Spec):
    summary: Text
    checked: list[Text] = Field(min_length=1, description="What you checked, each with the place where you found it")
    findings: list[Finding] = []


class Order(Spec):
    action: Literal["correct", "redraw", "calculate", "dismiss"]
    reason: Text
    order: str = ""
    figure: str = Field("", description="For redraw only: the file name of the figure, as listed in figures")


class Rulings(Spec):
    rulings: dict[str, Order]


def flat(value, name):
    """Every single number in a report by its path. A long list is data to plot, so it has no names."""
    if isinstance(value, dict) or isinstance(value, list) and len(value) <= 100:
        for k, v in value.items() if isinstance(value, dict) else enumerate(value):
            yield from flat(v, f"{name}.{k}")
    elif isinstance(value, (int, float)) and not isinstance(value, bool) and not any(c.isspace() for c in name):
        yield name, value


def material(archive, s):
    """What the writer may use: accepted results, the programs that made them, the figures, the sources and the record."""
    chosen, ports = s["selected"], s["ports"]
    row, done = behind(s, chosen)
    plan = row["plan"]
    out = dict(stage="paper", question=s["contract"]["question"], answer=chosen["decision"]["decision"]["inference"],
               numbers={}, figures={}, steps={}, results={})
    now = (s.get("frame") or {}).get("now", {})
    out |= bridge.given(first_reading=now and intake.parts(s, row["id"]), form=now.get("form"))
    out["journal"] = press.journal(s["contract"].get("journal", "prd"), out.get("form"))
    out |= bridge.given(version=out["journal"] == "note" and s["paper"]["edition"])
    out["report"] = {n: archive.get(h).read_text(errors="replace") for n, h in chosen["files"].items() if n.endswith(".md")}
    edited = {plan["products"].get(n): h for n, h in chosen.get("edited", {}).items()}  # a number that the judge withdrew is none for the paper
    for k in row["order"]:
        step, work = plan["steps"][k], done[k]
        # A combined value or a propagated error can stand only in the result that a last step puts together.
        shown = lambda n: n.endswith(".json") and (step["kind"] != "present" or f"{k}/{n}" in plan["products"].values())
        if k not in {*chosen["lineage"], *chosen.get("support", [])} or not any(map(shown, work["arms"]["producer"]["outputs"])) and step["kind"] == "present":
            continue
        arm, repeat = work["arms"]["producer"], step["repeat"] or {}
        for role, name in dict(producer=k, independent="second:"+k).items():
            files = {n: edited.get(f"{k}/{n}", h) if role == "producer" else h for n, h in work["arms"].get(role, {}).get("outputs", {}).items() if shown(n)}
            main = repeat.get("report") or (next(iter(files)) if len(files) == 1 else "result.json")
            for n, h in files.items():
                out["numbers"].update(flat(archive.glance(h, 2**25 if n == main else 2**20), name if n == main else f"{name}/{n}"))
        out["steps"][k] = {"question": step["question"], "definitions": repeat.get("protocol"), "alternative_tested": repeat.get("alternative"),
                           "program.py": archive.put((s["effects"][arm["id"]]["body"]["op"].get("program") or "").encode())}
        out["results"][k] = dict(agreement=work.get("comparison"), files=bridge.preview(archive, arm["outputs"]))
    for name, ref in plan["products"].items():
        if name.endswith(".png"):
            step, file = ref.split("/", 1)
            made = done[step]["arms"]["producer"]["outputs"]
            note = archive.glance(made[file[:-4]+".json"]) if file[:-4]+".json" in made else {}
            out["figures"][name] = {"image."+kind: made[file[:-4]+"."+kind] for kind in ("png", "pdf") if file[:-4]+"."+kind in made}
            out["figures"][name]["caption"] = isinstance(note, dict) and note.get("caption") or s["contract"]["deliverables"][name].partition("\n")[0]
    from . import graph
    out |= bridge.given(calculations_in_no_file_of_the_answer={k: x for k in s["work"] if k not in {*chosen["lineage"], *chosen.get("support", [])} and (x := graph.calculations(s, k))})
    out["sources"] = {n: dict(text=text, digest=ports[n]) for n, text in s["contract"]["sources"].items()}
    out["delivered"] = wording("paper: what goes out with it", files=", ".join(sorted(chosen["files"].keys()-{"paper.pdf", "paper.zip"})))
    limited = [d["request"]+" "+(d.get("reason") or (d.get("decisions") or [{}])[-1].get("reason", "")) for d in s["duties"].values() if d["status"] == "limited"]
    out["record"] = dict(assumptions=[{k: p[k] for k in ("assumption", "alternative", "test", "origin", "words") if k in p} for p in plan["premises"]], changes=changes(s["revisions"]),
                         open=limited+[f"{n} did not pass its review. {f['note']}" for n, f in s.get("figures", {}).items() if not f["passed"]],
                         limitation=chosen["decision"]["decision"]["limitation"])
    return out


def changes(revisions):
    """Each change to the accepted plan with its own reason. An argument that did not change is no reason."""
    pairs = [(a["plan"], b["plan"], (b.get("prerequisite") or {}).get("decision", {}).get("inference", {}).get("claim")) for a, b in zip(revisions, revisions[1:])]
    return [dict(found="steps "+", ".join(sorted(k for k in old["steps"].keys() | now["steps"].keys() if old["steps"].get(k) != now["steps"].get(k))),
                 why=now["rationale"] if now["rationale"] != old["rationale"] else asked or "No new reason was given.") for old, now, asked in pairs]


def begin(s):
    """A new result has been read back. Keep the rulings if this is the calculation or redraw a reviewer of the paper asked for."""
    row = s.get("paper") or {}
    kept = [row.pop(x, False) for x in ("reopened", "paused")]  # ordered by its reviewers, or stopped for a calculation that came back (graph.taken_in)
    s["paper"] = dict(row if any(kept) else {}, edition=row.get("edition", 0)+1)
    s["phase"] = "setting" if s["paper"].pop("unchanged", False) else "writing"  # if only figures were redrawn, the same text is set again


def write(t, archive):
    s = t["state"]
    t["route"] = "rest"
    if s["phase"] == "setting" or s["paper"].get("redraw") and redraw(t):
        # A figure ruled for redrawing waited for the ordered calculation. It is redrawn from the final numbers.
        return t
    row, m = s["paper"], material(archive, s)
    address = row["address"] = f"paper/{row['edition']}"
    extra = bridge.given(orders=row.get("orders"), previous="rulings" in row and row["text"])
    if reply := bridge.solicit(t, archive, address, "writer", "paper", digest([address]), Paper, wording("writer: the paper"), m | extra):
        with bridge.refusing(s, address, 1500):
            row["text"], s["phase"] = checked(archive, m | extra, Paper.model_validate(reply[0]).model_dump()), "setting"
    return t


def checked(archive, m, text):
    """A text goes to the typesetter if it holds only numbers and references that it may."""
    press.check(text, m | dict(steps={k: v | {"program.py": archive.get(v["program.py"]).read_text()} for k, v in m["steps"].items()}))
    return text


def confined(profile, tmp):
    """--untrusted still lets TeX read and write any path the person can. A supplied class therefore sees only its own folder and the typesetter."""
    def wrap(command, folder):
        tool = Path(shutil.which(command[0])).resolve()
        tools = tool.parents[1] if (tool.parents[1]/"conda-meta").is_dir() else tool
        cache = Path(os.environ.get("TECTONIC_CACHE_DIR") or Path(os.environ.get("XDG_CACHE_HOME") or Path.home()/".cache")/"Tectonic")
        copy = Path(tmp)/"cache"  # a copy, so that nothing the class writes reaches a later paper
        shutil.copytree(cache, copy, dirs_exist_ok=True) if cache.is_dir() else copy.mkdir(parents=True, exist_ok=True)
        shown = [("--ro-bind", p, p) for p in ("/usr", "/lib", "/lib64", "/etc")]
        shown += [("--ro-bind-try", "/run/systemd/resolve", "/run/systemd/resolve"), ("--share-net",), ("--symlink", "usr/bin", "/bin"),
                  ("--proc", "/proc"), ("--dev", "/dev"), ("--tmpfs", "/tmp"), ("--ro-bind", tools, tools), ("--bind", folder, folder),
                  ("--bind", copy, "/cache"), ("--chdir", folder), ("--clearenv",),  # the environment of the person holds keys
                  ("--setenv", "PATH", "/usr/bin:/bin"), ("--setenv", "HOME", "/tmp"), ("--setenv", "TECTONIC_CACHE_DIR", "/cache")]
        return engine.box(profile, shown, [str(tool), *command[1:]])
    return wrap


def produce(archive, s):
    """The host looks up the references, confirms the published values, sets the text and takes a picture of every page."""
    text, m = s["paper"]["text"], material(archive, s)

    def read(name):
        data = archive.get(s["ports"][name]).read_bytes() if name in s["ports"] else papers.fetch(name, "source.txt", None, s["contract"].get("hosts", ()), s["contract"].get("download_mb", 60))[0]
        return data.decode(errors="replace")
    press.confirm(text["published"], read)
    figures = {Path(n).stem+k.removeprefix("image"): archive.get(h).read_bytes() for n, f in m["figures"].items() for k, h in f.items() if k != "caption"}
    bib = press.references(text["references"])
    given = (s.get("frame") or {}).get("given", {}).get("ports", {})
    supplied = {n: archive.get(h).read_bytes() for n, h in given.items() if n.endswith(press.SUPPLIED)}
    with tempfile.TemporaryDirectory() as tmp:
        wrap = confined(s["profiles"][s["contract"]["reader"]["tool"]], tmp) if supplied else None
        made = press.setting(text, m, bib, figures, supplied, Path(tmp)/"paper", wrap)
        packed = io.BytesIO()
        with zipfile.ZipFile(packed, "w", zipfile.ZIP_DEFLATED) as z:
            for name, data in (made["supplied"] | {"paper.tex": made["tex"], "references.bib": press.dated(bib, made["tex"]), **figures}).items():
                z.writestr(name, data)
        files = {"paper.pdf": Path(tmp)/"paper"/"paper.pdf", "paper.tex": made["tex"].encode(), "paper.zip": packed.getvalue()}
        return dict(files={n: archive.put(x) for n, x in files.items()}, pages={p.name: archive.put(p) for p in made["pages"]}, settled=s["paper"].get("settled", []),
                    **{k: made[k] for k in ("look", "said", "long")})


def arrived(s, made=None, error=None):
    if s["phase"] != "setting":
        raise ValueError("no paper is waiting to be set")
    row = s["paper"]
    if error and "settled" not in row:
        s["requests"][row["address"]]["failure"], s["phase"] = error, "writing"
    else:  # if the words of the last reader cannot be set, the edition before them goes out
        row.update({} if error else dict(made=made, of=s["selected"]["id"]))
        s["phase"] = "refereed"


def judge(t, archive):
    """Two reviewers with different evidence, one set of rulings, one correction and one check of it. That last reader puts in what words can settle."""
    s = t["state"]
    row, chosen = s["paper"], s["selected"]
    made, second = row["made"], "rulings" in row
    t["route"] = "rest"
    shown = {"paper.pdf": made["files"]["paper.pdf"], **made["pages"]}
    m, (own, done) = material(archive, s), behind(s, chosen)  # the plan that made this answer: a later one may lack its steps
    outside = dict(stage="paper", question=s["contract"]["question"], paper=shown, **({"form": m["form"]} if "form" in m else {}))
    work = {k: w for k, w in done.items() if w and w["status"] == "applied"}
    after = {n+".tex": archive.put(x.encode()) for n, x in (row["text"]["captions"] | {k: row["text"][k] for k in ("title", "abstract", "body")}).items()}
    inside = dict(outside, paper=shown | {"paper.tex": made["files"]["paper.tex"]} | ({"earlier.tex": row["earlier"], "after": after} if second else {}),
                  claims=row["text"]["claims"], published=row["text"]["published"], references=row["text"]["references"], layout=made["look"],
                  numbers=m["numbers"], record=m["record"], steps=m["steps"], evidence=hearing.evidence(archive, dict(s, plan=own["plan"], revisions=[own]), chosen["files"], work),
                  **({"recheck": row["recheck"]} if second else {}))
    audit = wording("auditor: the paper")+(" "+wording("auditor: the second edition, added to its request"))*second
    asked, told = dict(auditor=(inside, audit)) | ({} if second else dict(referee=(outside, wording("referee: the paper")))), {}
    for role, (subject, objective) in asked.items():
        address = f"paper/{row['edition']}/{role}"
        if reply := bridge.solicit(t, archive, address, role, "paper", digest([address]), Report, objective, subject):
            with bridge.refusing(s, address):
                told[role] = Report.model_validate(reply[0]).model_dump()
    if told.keys() != asked.keys():
        return t
    found = {f"{role}-{n}": f for role in sorted(told) for n, f in enumerate(told[role]["findings"], 1)}
    if second and "settled" not in row and (places := [delivery.Place(**x) for f in found.values() for x in f["replacements"]]):
        with bridge.refusing(s, address, 1500):
            # The report and the tables go out beside the paper. A person who finds in them what the paper corrects does not know which of the two holds.
            beside = {n: h for n, h in chosen["files"].items() if n.endswith(TEXTS+DATA) and n not in after}
            mended = delivery.mended(archive, s, after | beside, places)
            new = {n.removesuffix(".tex"): archive.get(mended[n]).read_text() for n in after}
            row["text"] = checked(archive, m | {"orders": row["orders"]}, row["text"] | {k: new.pop(k) for k in ("title", "abstract", "body")} | {"captions": new})
            row["beside"] = {n: dict(was=h, now=mended[n], places=[x.model_dump() for x in places if x.file == n]) for n, h in beside.items() if mended[n] != h}
            row["settled"], s["phase"] = [k for k, f in found.items() if f["replacements"]], "setting"
        return t
    long = None if second else made.get("long")  # said to the writer once: the next edition goes out whatever its length
    if second or not (found or long):
        return close(t, archive, told, found)
    address = f"paper/{row['edition']}/rulings"
    reply = bridge.solicit(t, archive, address, "adjudicator", "paper", digest([address]), Rulings, wording("adjudicator: rulings on the paper's findings"),
                    dict(inside, delivered=m["delivered"], findings=found, reports=told, figures=sorted(m["figures"]))) if found else (dict(rulings={}), None)
    if not reply:
        return t
    with bridge.refusing(s, address):
        rulings = Rulings.model_validate(reply[0]).model_dump()["rulings"]
        if rulings.keys() != found.keys():
            raise ValueError(f"rule on each finding by its name, {sorted(found)}. Missing or unknown: {sorted(found.keys() ^ rulings.keys())}")
        if empty := [k for k, r in rulings.items() if r["action"] != "dismiss" and not r["order"].strip()]:
            raise ValueError(f"write the order for {empty}")
        if wrong := {k: r["figure"] for k, r in rulings.items() if r["action"] == "redraw" and r["figure"] not in m["figures"]}:
            raise ValueError(f"for redraw, name the figure by one of {sorted(m['figures'])}, not {wrong}")
        orders = {k: dict(found[k], order=r["order"], **({"figure": r["figure"]} if r["action"] == "redraw" else {}))
                  for k, r in rulings.items() if r["action"] != "dismiss"}
        row.update(rulings=rulings, recheck=orders, first=told, earlier=made["files"]["paper.tex"], ruled_by=reply[1],
                   orders={k: o for k, o in orders.items() if rulings[k]["action"] != "redraw"},  # an ordered calculation is there when the writer reads this
                   redraw={k: o for k, o in orders.items() if rulings[k]["action"] == "redraw"})
    if "rulings" not in row:
        return t
    if long:  # an order to the writer and none of the reviewers', so it is no open finding and no entry of recheck
        row["orders"]["length"] = dict(where="the whole paper", fault=long, order=wording("writer: the paper is too long"))
    if calculate := {k: o for k, o in orders.items() if rulings[k]["action"] == "calculate"}:
        row["asked"] = {k: board.ask(s, "rebuttal", "release", o["order"], basis=chosen["id"], source=reply[1]) for k, o in calculate.items()}
        row["reopened"] = True
        s.update(phase="supplement", challenge=dict(actor=reply[1], address=address, basis=chosen["id"]+"/"+address, decision=dict(action="revise", orders=[o["order"] for o in calculate.values()])))
        t["route"] = "supplement"
        return t
    if redraw(t):
        row["unchanged"] = not row["orders"]
        return t
    if not row["orders"]:
        return close(t, archive, told, {})
    row["edition"] += 1
    s["phase"], t["route"] = "writing", "write"
    return t


def redraw(t):
    """A figure fault goes back to the figure maker, then to the figure reviewer, then into the next edition. A paper has one such round,
    also for a figure that was redrawn for the answer before."""
    from . import graph
    s, row = t["state"], t["state"]["paper"]
    asked = row.pop("redraw", {})
    wanted = graph.joined(*({o["figure"]: o["order"]} for o in asked.values()))
    row["reopened"] = True  # from here on the paper pays
    # Critic, judge, writer and auditor still follow, or the orders to the writer would be lost.
    if not (why := graph.shortfall(s, t["now"], programs=1, turns=2, room=min)) and wanted and s["selected"]["revision"] != s["revision"]:
        # The plan of a follow-up was given up. The one behind the answer that is out takes its place again and draws the figure.
        plan, work = deepcopy(behind(s, s["selected"]))
        s["history"] += [dict(target=k, work=w, revision=s["revision"]) for k, w in s["work"].items()]
        s["revisions"].append(dict(plan, id=digest([plan["id"], s["revision"]])))
        s.update(plan=plan["plan"], order=plan["order"], work=work, revision=s["revisions"][-1]["id"])
    for k in () if why else {graph.display_target(s["plan"], n) for n in wanted} - {None}:
        s["work"][k]["arms"] = deepcopy(behind(s, s["selected"])[1][k]["arms"])  # of the answer that is out: a second drawing may have come too late for it
        s["work"][k].pop("redrawn", None)
    sent = set() if why else graph.redraw(t, wanted)
    for k, o in asked.items():
        if o["figure"] not in sent:
            s.setdefault("figures", {})[o["figure"]] = dict(png=s["selected"]["files"][o["figure"]], passed=False, note=o["order"])
            why = why.removeprefix("Not tested: ") or "it could not go back to its maker."
            row.setdefault("unredrawn", {})[k] = dict(o, fault=f"{o['fault']} The figure was not redrawn: {why}")
    if not sent:
        del row["reopened"]
    return sent


def guarded(step):
    """A fault here ends the paper and never the study, whose answer is out."""
    def run(t, archive):
        try:
            return step(t, archive)
        except Exception as err:
            s = t["state"]
            s["paper"]["fault"] = f"{type(err).__name__}: {err}"[:500]
            t["route"] = "rest"
            t["log"].append(["paper", "fault", s["paper"]["fault"]])
            if s["paper"].get("made"):
                return leave(t, archive)
            s["phase"] = "delivered"
            return t
    return run


def leave(t, archive):
    """Nobody can go on with the paper: its time or its replies are over. The last edition that was set goes out, with what its reviewers found."""
    s, told = t["state"], {}
    row = s["paper"]
    for role in ("auditor", "referee"):
        heard = s["requests"].get(f"paper/{row['edition']}/{role}", {})
        receipt = s["effects"].get(heard.get("waiting"), {}).get("receipt", {})
        reply = heard.get("reply")  # its findings hold also if its replacements could not be used
        if receipt.get("status") == "returned" and receipt.get("finished", t["now"]) < (s["contract"]["deadline"] or float("inf")):
            reply = archive.glance(receipt["outputs"].get("reply.json"))
        with suppress(ValueError):
            told[role] = Report.model_validate(reply).model_dump()
    found = {f"{role}-{n}": f for role in sorted(told) for n, f in enumerate(told[role]["findings"], 1)}
    if not told or told == row.get("first"):  # the judge ruled on these reports: what was ordered then is open
        told, found = {}, {k: f for k, f in row.get("recheck", {}).items() if k not in {*row.get("asked", {}), *row.get("unredrawn", {})}}
    spent = f"an error stopped it ({row['fault']})" if row.get("fault") else "the study had no time left for it" if t["now"] > (s["contract"]["deadline"] or float("inf")) - bridge.CLOSING else "the study had no model reply left for it" if bridge.used_up(s, "paper/") else "its writer or a reviewer gave no usable answer"
    row["unfinished"] = f"Its review was not finished: {spent}." + " It was written for an earlier answer. Where the two differ, the report holds."*(row.get("of", s["selected"]["id"]) != s["selected"]["id"])
    s["candidate"] = None  # what was being made for the paper: the answer that is out stands
    return close(t, archive, told, found)


def close(t, archive, told, left):
    """The draft goes out beside the result. What a reviewer still objects to goes with it, and what its last reader put right goes into the report and the
    tables beside it, if they are still the files that he read."""
    from .page import authored
    s, row = t["state"], t["state"]["paper"]
    files = {n: row["made"]["files"][n] for n in ("paper.pdf", "paper.zip")}
    settled = row["made"].get("settled", [])
    if settled and (new := {n: x for n, x in row.get("beside", {}).items() if s["selected"]["files"].get(n) == x["was"]}):
        out, told_so = s["selected"], ", ".join(f"`{n}` ({len(x['places'])} place{'s'*(len(x['places']) > 1)})" for n, x in new.items())
        files |= {n: x["now"] for n, x in new.items()}
        if name := next((n for n in sorted(out["files"], key=lambda n: (n != "report.md", n)) if n.endswith(".md") and n in s["contract"]["deliverables"]), None):
            files[name] = archive.put(archive.get(files.get(name, out["files"][name])).read_bytes().rstrip()+f"\n\nCorrected together with `paper.pdf`, by its last reader: {told_so}. Nobody has read these places since, and the study's record keeps every file as it was.\n".encode())
        s["selected"] = dict(out, measured=delivery.own(out), edited=out.get("edited", {}) | {n: authored(archive, files[n]) for n in new},
                             decision=delivery.put_right(out["decision"], delivery.read(archive.get(new[name]["was"])), [delivery.Place(**x) for x in new[name]["places"]]) if name in new else out["decision"])
    said = row["made"].get("said", []) + [x for x in [row["made"].get("long")] if x] + [f"Its last reader corrected these places, and nobody has read them since: {'; '.join(left[k]['where'] for k in settled if k in left)}."
        + f" The same went into the files beside it: {', '.join(f'`{n}`' for n in files if n in row.get('beside', {}))}."*any(n in row.get("beside", {}) for n in files)]*bool(settled)
    s["selected"] = s["releases"][-1] = dict(s["selected"], files=s["selected"]["files"] | files,
                         paper=dict(**({"said": said} if said else {}), reports=[row.get("first"), told], rulings=row.get("rulings", {}), layout=row["made"]["look"], unfinished=row.get("unfinished"),
                                    open={k: f for k, f in left.items() if k not in settled} | {f"{k}, not redrawn": f for k, f in row.get("unredrawn", {}).items()}
                                    | {f"{k}, not calculated": dict(row["recheck"][k], fault=row["recheck"][k]["fault"]+" The ordered calculation was not made.")
                                       for k, d in row.get("asked", {}).items() if s["duties"][d]["status"] != "resolved"}))
    s["phase"] = "delivered"
    t["log"].append(["paper", row["edition"], len(left)])
    return t

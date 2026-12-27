"""Scientific dispositions. The release reader is the last consumer of an applied correction."""

import json
import math
import re
from contextlib import suppress
from copy import deepcopy

from . import account, delivery, intake, samples
from .archive import digest
from .board import support, unresolved
from .bindings import asked, before_redraw, lineage, ordinary, products as bindings, replies
from .bridge import consultations, preview
from .comparison import OUTCOMES, apart, chance, leaves, rows, some, summed, values
from .exhibits import moved
from .knowledge import wording
from .review import DATA, HASH, STANDING, Unsaid, look, nothing, passed, proof, shows


def advice(s, work):
    """Only the readers of a completed cohort may see both authors' advice."""
    actors = [code["actor"] for w in work.values() for code in w.get("code",{}).values()]
    actors.extend(r["actor"] for k in ("proposals","evaluations") for r in s.get(k,[]))
    for revision in s["revisions"]:
        actors.append(revision["author"])
        for key in ("review", "prerequisite"):
            if record := revision.get(key):
                actors.append(record["actor"])
    return {k:v for actor in actors for k,v in consultations(s,actor)}


def opened(archive, value):
    """The record keeps a program as text, and what RAVEL read of the events of a run as entries. Their reader gets files, beside those that the author made."""
    if isinstance(value, dict):
        kept = {"program": ("program.py", value["program"])} if isinstance(value.get("program"), str) and value["program"] else {}
        kept |= {"effective": ("events.txt", samples.text(value["effective"]))} if isinstance(value.get("effective"), list) else {}
        return {k: opened(archive, v) for k, v in value.items() if k not in kept} | {name: archive.put(text.encode()) for name, text in kept.values()}
    return [opened(archive, v) for v in value] if isinstance(value, list) else value


def twice(archive, s, work):
    """The calculations that had run to their end, went back to their author, and report other numbers since. Nobody else says that a number changed."""
    for k, w in work.items():
        for role, old in w.get("incomplete", {}).items():
            before, now = old.get("outputs") or {}, w["arms"].get(role, {}).get("outputs") or {}
            if s["effects"].get(old.get("id"), {}).get("status") != "returned":
                continue
            other, said = moved(archive, before, now), []
            for n in sorted(before.keys() & now.keys()):
                if n not in other and (not n.endswith(".json") or before[n] == now[n]):
                    continue
                read = []
                with suppress(ValueError):
                    read = [archive.read(before[n]), archive.read(now[n])] if n.endswith(".json") else []
                a, b = (dict(leaves(x)) for x in read or ({}, {}))
                changed = [p for p in a if p in b and a[p] != b[p]]
                if changed or n in other:
                    said.append(" ".join([n, "; ".join(values(changed, *read, most=6, then=", now "))]).strip())
            if not said:
                continue
            yield wording("critic and judge: a calculation that ran twice", role="first" if role == "producer" else "second", step=k, why=old["problem"][:300], files=" | ".join(said), key=role)


def evidence(archive, s, products, work):
    """Return inspectable scientific records, with original content identities kept separately."""
    def files(blobs):
        shown = preview(archive, blobs)
        for k, meta in shown.items():
            if k.endswith(".json") and not meta.get("truncated"):
                try:
                    read = archive.read(blobs[k])
                    if not (isinstance(read, dict) and {"digest", "bytes"} <= read.keys()):  # else it would read as the entry of another file, and stays a text
                        shown[k] = read
                except ValueError as exc:
                    # Invalid old evidence must remain inspectable on a later review.
                    meta["invalid"] = str(exc)[:200]
        return shown
    def reports(step):
        return {r:files(a.get("outputs",{})) for r,a in step["arms"].items()}
    # A successful earlier comparison can also falsify a revised claim.
    prior = [x for x in s["history"] if x["work"]["status"] in {"disputed","failed","applied"}]
    prior += [dict(target=k,revision=s["revision"],work=w) for k,w in before_redraw(work).items()]
    history = [dict(step=x["target"],revision=x["revision"],status=x["work"]["status"],
                    finding=x["work"].get("comparison"),
                    consultations={k:v for code in x["work"].get("code",{}).values()
                                   for k,v in consultations(s,code["actor"])},
                    reports=reports(x["work"]),programs=opened(archive, {k:s["effects"][a["id"]]["body"]["op"]
                        for k,a in x["work"]["arms"].items()})) for x in prior]
    # What enters the numbers comes first, before the reports and the plan's long text. It stands in no second place.
    tables = {k: account.of(s, k, work) for k, x in s["plan"]["steps"].items() if k in work and x.get("account")}
    work = {k: {n: {m: y for m, y in x.items() if m != "account"} if n in {"comparison", "finding"} and isinstance(x, dict) else x for n, x in w.items() if n != "small"} for k, w in work.items()} if tables else work
    calculations = {k:w.get("comparison",w.get("finding")) for k,w in work.items()}
    # A rate table, fit configuration or cut definition can be a supplied input, too.
    calculations = {ref: files({alias: s["ports"][ref]})[alias] for k in work for alias, ref in s["plan"]["steps"][k]["inputs"].items()
                    if alias.endswith(".json") and ref in s["ports"]} | calculations
    return dict(**({"account": tables} if tables else {}), **({"ran_twice": told} if (told := [*twice(archive, s, work)]) else {}), reports={k:reports(w) for k,w in work.items()}, manifest=opened(archive, work), history=history,
                consultations=advice(s,work),
                **{k:s[k] for k in ("evaluations","proposals","expertise") if k in s},
                request=s["contract"]["question"], plan=opened(archive, account.apart(s["plan"], tables)), products=files(products),
                calculations=calculations, method=s["revisions"][-1].get("review"))


def cites(decision, target):
    """Which controls outside the file lineage did the decision actually invoke?"""
    def sources(reason):
        yield from reason.get("evidence",[])
        for child in reason.get("premises",[]):
            yield from sources(child)
    paths = [*sources(decision.get("inference",{})), *(path for ruling in decision.get("rulings",{}).values() for path in ruling["evidence"])]
    return any(path==group+"."+target or path.startswith(group+"."+target+".")
               for path in paths for group in ("reports","calculations","manifest"))


def later(s, candidate):
    """The orders that a calculation beside this answer works on, or finished after its hearing began. They are heard with what it finds."""
    seen, steps = candidate.get("seen", s["work"]), s["plan"]["steps"]
    known = {d for k in seen if k in steps for d in steps[k]["addresses"]}
    return {d for k, w in s["work"].items() if k not in seen and k in steps and w["status"] not in {"failed", "unsupported"}
            for d in steps[k]["addresses"] if d not in known and s["duties"][d]["status"] in {"open", "answered"}}


def relevant(s, candidate, whole=False):
    # Apply the current stage to controls too, even if their columns
    # are not printed in the public table. Exclude future sealed data.
    targets = {*candidate["lineage"], "release", "study"}
    seen = candidate.get("seen", s["work"])  # a follow-up that ended later is heard later
    controls = {k for k,w in s["work"].items() if w["status"]=="applied" and k in seen}
    def bears_on_claim(key, duty):
        if duty["target"] in targets or duty["kind"] == "omission" or duty["kind"] == "dispute" and (
                duty["target"] in seen or duty["target"] not in s["work"]):
            return True
        # Before judgment the reviewer sees the whole cohort. During
        # delivery, let a new aside wait unless tied to the claim or to
        # actual evidence. No one may erase an earlier hearing item.
        if duty["target"] in controls:
            return (not candidate.get("reader") or key in candidate.get("hearing",{}).get("questions",{})
                    or any(key in hearing["questions"] for hearing in candidate.get("prior_hearings", []))
                    or cites(candidate.get("decision",{}).get("decision",{}),duty["target"])
                    or any(a["evidence"] and not a["refused"] for a in duty["answers"]))
        return False
    wait = set() if whole else later(s, candidate)
    return {k:d for k,d in unresolved(s).items() if k not in wait and bears_on_claim(k,d)}


def merged(s, candidate):
    """The same finding at several steps is one item for its reviewers and one order for a planner: the first, at a step behind the answer if there is one, keeps the
    names of the others and what was answered there. One that was ruled on before, and a difference between two calculations, remain what they are."""
    if not ordinary(s) or "hearing" in candidate:
        return
    first = {}
    for k, d in sorted(relevant(s, candidate).items(), key=lambda x: x[1]["target"] not in candidate["lineage"]):
        if d["kind"] != "evidence" or d["status"] not in {"open", "answered"} or d.get("decisions"):
            continue
        step, _, said = d["request"].partition(": ")  # a finding on a step beside the answer begins with the name of that step
        step, said = (step, said) if said and step in s["work"] else (d["target"], d["request"])
        one = s["duties"][first.setdefault((" ".join(said.lower().split()), bool(d.get("display"))), k)]
        if one is not d:
            one["also"] = sorted({*one.get("also", ()), *d.get("also", ()), step} - {one["target"]})
            for name in ("sources", "answers"):
                one[name] += [x for x in d[name] if x not in one[name]]
            if d["status"] == "answered":
                one.update(status="answered", owner=d["owner"])
            d.update(status="resolved", owner="consumer", reason=f"The same finding as at {one['target']}, and heard with it.")


def attach(archive, s, catalog):
    """Show only operator-supplied attachments in this version of the hearing."""
    files = {}
    for k, d in catalog["questions"].items():
        allowed = s.get("attachments", {}).get(k, [])
        for a in d["answers"]:
            if not a["refused"]:
                for h in a["evidence"]:
                    if h not in allowed or h in files:
                        continue
                    item = preview(archive, {h:h}, {h:"response.json"})[h]
                    if not item.get("truncated"):
                        with suppress(ValueError):
                            item = archive.read(h)
                    files[h] = item
    catalog["attachments"] = files


def heard(s, candidate, duty):
    """The answers to this question, without those of calculations that began after the hearing."""
    seen = candidate.get("seen", s["work"])
    late = {a.get("id") for k, w in s["work"].items() if k not in seen for a in w["arms"].values()}
    return [a for a in duty["answers"] if a["author"] not in late]


def docket(s, candidate, catalog):
    """Freeze what the judge saw. Mail arriving later gets a hearing, never a second writer."""
    merged(s, candidate)
    live = relevant(s,candidate)
    for d in live.values():
        if d["kind"] == "dispute":  # how far the two calculations of this step lie apart now, in percent, in a number of the asked files
            found = (s["work"].get(d["target"], {}).get("comparison") or {}).get("differences", ())
            d["apart"] = 100*max((x.get("max_rel_error", 0) for x in found if x.get("asked")), default=0)
    row = candidate.setdefault("hearing", {})
    if not row:
        row.update(id=digest([candidate["id"], live, *([candidate["unproductive"]] if "unproductive" in candidate else [])]), questions=deepcopy(live), aside={k: heard(s, candidate, s["duties"][k]) for k in sorted(later(s, candidate))})
    catalog["questions"] = row["questions"]
    # Show the judge the same provenance the reader will check. This is
    # routing evidence only. Whether a claim is supported is their decision.
    catalog["feeds_the_answer"] = {k:consumed(s,candidate,d) for k,d in row["questions"].items()}
    return row


def arrivals(s, candidate, row):
    """A changed answer and a new question both need hearing, even after reader issue. A comparison beside the answer that failed meanwhile is heard after it."""
    known = {k: heard(s, candidate, d) for k, d in row["questions"].items()} | row.get("aside", {})
    return {k for k, d in relevant(s,candidate).items() if heard(s, candidate, d) != known.get(k)}


def concerns(s, decision, edition):
    """Does the objection reach what this edition was made from? One that names only steps beside it does not."""
    plan, behind = s["plan"], support(edition)
    named = [k for k, asked in decision["questions"].items() if asked]
    for k, remedy in decision["rulings"].items():
        if remedy["action"] == "redirect" and (d := s["duties"].get(k)):
            # A finding on a step beside the answer is filed under the release, with the name of its step first.
            named.append(d["request"].partition(":")[0] if d["target"] == "release" else d["target"])
    steps = [n if n in plan["steps"] else n.split(".")[0] for n in (dict(asked(plan)).get(n, n).split("/")[0] for n in named)]
    return not steps or any(n not in plan["steps"] or n in behind for n in steps)


def settled(s, candidate):
    """What comes in during a hearing is heard once more. After that it stands beside the answer, or follows the delivery."""
    return ordinary(s) and bool(candidate.get("prior_hearings"))


def consumed(s, candidate, duty):
    """Trace author and declared output edges. Equal contents are not equal experiments."""
    refs = set(bindings(s).values())
    for k in candidate["lineage"]:
        if k in s["work"]:
            refs.update(s["plan"]["steps"][k]["inputs"].values())
    # One finding can commission a correction, an adverse comparison and
    # a control. Their completion order says nothing about which was used.
    for reply in reversed(duty["answers"]):
        key = reply.get("experiment")
        arm = s["work"].get(key, {}).get("arms", {}).get("producer", {})  # none yet, if a correction gave its step new inputs
        if reply.get("refused") or key not in candidate["lineage"] or arm.get("id") != reply["author"]:
            continue
        used = [name for name,h in arm["outputs"].items()
                if key+"/"+name in refs and h in reply["evidence"] and s["work"][key].get("former", {}).get(name) != h]
        if before := s["work"][key].get("redrawn"):
            # A sidecar edit cannot replace a rejected image. This test is
            # specific to rendering. Equal estimates can be independent.
            figures = {ref.split("/",1)[1] for name,ref in bindings(s).items()
                       if ref.startswith(key+"/") and name.lower().endswith(".png")}
            requested = set(s["work"][key].get("requested_outputs", ()))
            used = [n for n in used if n in (requested or figures or used) and arm["outputs"][n] != before["producer"]["outputs"].get(n)]
            if not requested.issubset(used):
                continue
        if used:
            return dict(experiment=key, effect=arm["id"], outputs=sorted(used))


GENERATORS = re.compile(  # how a program starts one. Its name alone stands in captions and descriptions, too
    r"""(?i)["'/ ]mg5_aMC[\w.-]*["' ]|\b(?:generate_events|madevent|pwhg_main)\b|\bin-env\b.{0,60}\b(?:madgraph|pythia|herwig|sherpa)|\bpythia8?\.Pythia\s*\(|\bPythia8::Pythia\b"""
    r"""|\bPythia\s+pythia\w*\s*[;({]|\bpythia\w*(?:\.|->)next\s*\(|(?-i:["'/]Herwig["'])|\bHerwig\s+(?:read|run|build|integrate)\b|["'/](?:sherpa|whizard|hackanalysis[\w.]*)["' ]"""
    r"""|["'/ ]DelphesPythia8["' ]|["'/ ]mapyde["', ]+run["', ]+(?:all|madgraph|pythia)\b|["']mapyde["'], ?["']run["'], ?[A-Za-z_]|["'/ ]agentrivet["' ]""")


def makes_events(s, work):
    """Does a program of this step start an event generator?"""
    return any(GENERATORS.search(x or "") for x in [*(c.get("program") for c in work.get("code", {}).values()), *(s["effects"][a["id"]]["body"]["op"].get("program") for a in work.get("arms", {}).values())])


def entries(s):
    """What the plan took for granted and what the request asks for, each entry under its number. RAVEL knows how the file came about that answers a part.
    It doubts one behind which no events of this study stand while a step beside it made some: there a published value can stand in for the own result."""
    out = {n: {str(i): x for i, x in enumerate(rows, 1)} for n, rows in (("premises", s["plan"].get("premises")), ("parts", (s.get("frame") or {}).get("now") and intake.parts(s))) if rows}
    if "parts" in out:
        work = {x["target"]: x["work"] for x in s["history"]} | s["work"]  # also a step that a later plan left out
        shown = {k for k, x in s["plan"]["steps"].items() if x["kind"] == "present"}
        own, ways = {k for k, w in work.items() if k not in shown and makes_events(s, w)}, {f: (ref.split("/")[0], lineage(s, ref.split("/")[0])) for f, ref in bindings(s).items()}
        made = {f: dict(step=k, made_events=[n for n in way if n in own], supplied=[n for n in way if n in s["ports"]]) for f, (k, way) in ways.items()}
        beside = sorted(own.difference(*(way for _, way in ways.values())))
        for n, x in out["parts"].items():
            behind = {f: made[f] for f in x["products"] if f in made}
            out["parts"][n] = dict(x, made_by=behind, **(dict(doubted=f"no step behind {', '.join(behind)} made events, while {', '.join(beside)} beside it did")
                                                          if beside and behind and not any(m["made_events"] for m in behind.values()) else {}))
    return out


def contents(archive, permitted, where):
    """The numbers of the data file that a judge names: a supplied one, or one of its own."""
    x = where.get("record") or look(permitted, where["file"])
    x = x["digest"] if isinstance(x, dict) and {"digest", "bytes"} <= x.keys() else x
    if not (isinstance(x, str) and HASH.fullmatch(x)):
        return x
    return delivery.record(archive, where["file"], x, where.get("path") or "*")



def told_apart(found):
    """These numbers under the parts of their names that tell one from the other: two files hold the same bins under signal/0 and 0/value."""
    names = [n.split("/") for n in found]
    for end, rest in ((0, slice(1, None)), (-1, slice(-1))):
        while len(names) > 1 and all(len(n) > 1 for n in names) and len({n[end] for n in names}) == 1:
            names = [n[rest] for n in names]
    return dict(zip(map("/".join, names), found.values()))


TOTAL, TOGETHER = "in total", "all together"


def compared(archive, permitted, x):
    """How far the two readings of an open number lie apart, from the places that the judge names: every bin with its sign and with what chance allows, and all bins
    together, because a common shift can hide in the errors of each. Returns these rows, and what the judge is asked for once."""
    places = {n: x[n] for n in ("delivered", "other", "same_sample") if x.get(n)}
    if places.get("other") in [w for n, w in places.items() if n != "other"]:
        raise ValueError(wording("adjudicator: one place for both readings", number=x["number"]))
    files = {n: contents(archive, permitted, w) for n, w in places.items()}
    for k in x["shown"] if "delivered" in files else ():
        with suppress(ValueError):  # the output that was delivered is the answer once more
            if k.endswith(DATA) and contents(archive, permitted, dict(places["delivered"], file=k, record=None)) == files["delivered"]:
                x.setdefault("itself", []).append(k)
    raw = {n: rows(files[n], w["path"]) for n, w in places.items()}
    found = {n: told_apart(got) for n, got in raw.items()}
    if raw and len(set.intersection(*map(set, raw.values()))) > len(set.intersection(*map(set, found.values()))):
        found = raw
    if gone := next((places[n] for n, got in found.items() if not got), None):
        raise ValueError(wording("adjudicator: no number at this place", file=gone["file"], path=gone["path"], number=x["number"]))
    if not {"delivered", "other"} <= found.keys():
        return [], []
    lacks, skipped, one = [], [], all(len(got) == 1 for got in found.values())
    unmatched = one and len({next(iter(got)) for got in found.values()} - {""}) > 1 and any("*" in w["path"] for w in places.values())
    if one and not unmatched and (parts := summed(files["delivered"], places["delivered"]["path"])):  # a total: its bins are compared, too
        there = {n: rows(files[n], w["path"].rpartition("/")[0]) for n, w in places.items()}
        lacks = [n for n in parts if not all(n in got for got in there.values())]
        found = {n: {TOTAL: [*got.values()][0], **{k: there[n][k] for k in parts if k not in lacks}} for n, got in found.items()}
    elif not one:
        lacks = [n for n in found["delivered"] if not all(n in got for got in found.values())]
    same, exact = "same_sample" in found, x["favours"] == "other" or x.get("systematic")  # then no error covers the difference
    own = {m["at"]: m for m in apart(found["delivered"], found["delivered"], skipped=skipped)}
    bins = [m for m in apart(found["same_sample" if same else "delivered"], found["other"], same, skipped) if m["at"] in own or one and own]
    if skipped and not bins:
        raise ValueError(f"{x['number']}: not compared (units or numerical range): {some(skipped, 12)}")
    if not bins or unmatched:
        raise ValueError(wording("adjudicator: two places without a bin in common", number=x["number"], one=some(found["delivered"], 6), two=some(found["other"], 6)))
    z = chance(len(bins))
    empty = [m for m in bins if m["percent"] is None and abs(m["other"]) <= z*m["width"]*(not exact)]  # no event here and a few there, as chance allows
    bins = [m for m in bins if m not in empty] or [dict(empty[0], percent=0)]
    for m in bins[:]:
        m.pop("width")
        here = own.get(m["at"]) or [*own.values()][0]  # an effect measured on a small sample counts for the delivered number, with that number's own error
        if same and not m["delivered"] and here["delivered"]:
            skipped.append(m["at"])
            bins.remove(m)
            continue
        if same and m["percent"] is not None:
            m["other"] = here["delivered"]*(1+math.copysign(1, here["delivered"])*m["percent"]/100)
        m.update(delivered=here["delivered"], error=here["error"])
        m["line"] = 1 if exact else max(1, m["error"], z*m["spread"])
        if not math.isfinite(m["line"]) or not math.isfinite(m["other"]):
            skipped.append(m["at"])
            bins.remove(m)
    if not bins:
        raise ValueError(f"{x['number']}: not compared (no finite ratio): {some(skipped, 12)}")
    apiece = [m for m in bins if m["percent"] is not None and m["delivered"] and m["at"] != TOTAL]
    if len(apiece := [m for m in apiece if m["spread"]] or apiece) > 1:
        def weights(key):
            errors = [max(.1, m[key]) for m in apiece]
            scale = min(errors) if min(errors) > 1e150 else 1.
            w = [(e/scale)**-2 for e in errors]
            return w, scale*sum(w)**-.5
        weight, spread = weights("spread")
        total, norm = sum(w*m["percent"] for w, m in zip(weight, apiece)), sum(weight)
        mean = total/norm if math.isfinite(total) else sum(w/norm*m["percent"] for w, m in zip(weight, apiece))
        m = dict(at=TOGETHER, percent=mean, error=weights("error")[1], spread=spread)
        bins.append(dict(m, line=1 if exact else max(1, m["error"], m["spread"])))
    far = max(bins, key=lambda m: float("inf") if m["percent"] is None else abs(m["percent"])/m["line"])
    over = [m for m in bins if m["percent"] is None or abs(m["percent"]) > m["line"]]
    rough = not over and not exact and all(m["spread"] > 2*max(1, m["error"]) for m in bins if m["at"] != TOGETHER)
    largest = sorted(bins, key=lambda m: -abs(m["percent"] or 0))
    gaps = lacks + skipped
    x.update(percent=None if rough or gaps and not over else far["percent"], line=far["line"], bin=far["at"], bins=len(bins)-(bins[-1]["at"] == TOGETHER), over=sum(m["at"] != TOGETHER for m in over),
             moves=[far, *[m for m in largest if m is not far][:11]], **({"rough": far["percent"]} if rough else {}), **({"lacks": gaps[:12]} if gaps else {}))
    hidden = not x.get("systematic") and not over and abs(largest[0]["percent"]) > 1 and not all(delivery.STATISTICAL.search(str(files[n])) for n in ("delivered", "other"))
    return bins, [*[f"{x['number']}: not compared (units or numerical range): {some(skipped, 12)}"]*bool(skipped),
                  *[wording("adjudicator: bins passed over", number=x["number"], names=some(lacks, 12))]*bool(lacks),
                  *[wording("adjudicator: an uncertainty that may be no chance", number=x["number"], percent=f"{largest[0]['percent'] or 0:+.2g}")]*hidden]


def outside(permitted, key):
    """Does this evidence stand outside what the plan told the calculations of the answer: a source, a program, a test beside them, or the judge's own work?"""
    kind, _, rest = key.partition(".")
    if not shows(key) or kind == "products":
        return False
    if kind not in {"reports", "calculations"} and not (kind == "manifest" and ".arms." in key):
        return True
    plan = permitted.get("plan") or dict(steps={}, products={})
    line, more = set(), [ref for _, ref in asked(plan)]
    while more:
        if (k := more.pop().partition("/")[0]) in plan["steps"] and k not in line:
            line.add(k)
            more += plan["steps"][k]["inputs"].values()
    step = max((k for k in plan["steps"] if (rest+".").startswith(k+".")), key=len, default=None)
    return step is not None and step not in line


def weigh(archive, permitted, decision):
    """RAVEL calculates what the open points of this decision are about. Several small effects on one number to the same side are one large one. Entries that
    a ruling passed over, and a limitation that names no number, are open to an unknown amount."""
    asks, small, bare = [], {}, []
    for k, r in decision["rulings"].items():
        question = permitted.get("questions", {}).get(k, {})
        if question.get("entries") and (over := passed(dict(dict(settled={}, unsettled={}), **r), question)):
            said = r.get("unsettled", {})
            r["open"] = (r.get("open") or [])+[dict(number="; ".join(f"{question['kind']} {n}"+(": "+said[n][:200] if n in said else "") for n in over), delivered=None, other=None, favours="neither", shown=[], settles="", cannot="", percent=None)]
        if question.get("entries"):
            r.update(open=r.get("open") or None)  # what is settled needs no reason
        elif r["action"] in {"limit", "defend"}:
            r.setdefault("open", [])
            if nothing(r) and not r["open"] and not any(outside(permitted, e) for e in r["evidence"]):
                bare.append(k)
        named = []
        for x in r.get("open") or ():
            x["percent"], mine = None, x.get("other") or {}
            try:
                if r.get("effect") == "at most" and mine.get("record") and not any(shows(n) for n in x["shown"] if n not in {mine["file"], mine["record"]}):
                    raise ValueError(wording("adjudicator: a limit that rests on nothing", finding=k, number=x["number"]))
                bins, more = compared(archive, permitted, x)
                asks += more+[wording("adjudicator: nothing shows it", finding=k, numbers=x["number"])]*bool(x.get("itself") and not proof(x))
            except ValueError as gap:
                asks.append(str(gap))
                continue
            named.append(x.get("delivered"))
            if x["favours"] != "delivered" and size(x) <= line(x):
                for m in bins:  # the same value in two files is the same number, and one finding that names both has one effect on it
                    small.setdefault((m["at"].replace(TOTAL, ""), m.get("delivered", x["delivered"]["path"])), {}).setdefault((k, named.count(named[-1])), (m, x))
    for one in small.values():
        total = sum(m["percent"] for m, _ in one.values())
        if len(one) > 1 and abs(total) > max(1, *(m["error"] for m, _ in one.values())):
            for _, x in one.values():
                x["together"] = max(total, x.get("together", 0), key=abs)
    if bare:
        asks.append(wording("adjudicator: what shows that nothing hangs on it", findings=", ".join(sorted(bare))))
    if asks:
        raise Unsaid(*dict.fromkeys(asks))


def size(x):
    """By how much an open point can move its number, in percent, alone or together with others to the same side. Infinity if nobody knows."""
    percent = x.get("together", x.get("percent"))
    return float("inf") if percent is None else abs(percent)


def rank(x):
    """What is worked on first: a number for which the evidence favours the other reading, then the largest effect, at last those whose size nobody knows."""
    return size(x) == float("inf"), x["favours"] != "other", -size(x)


def place(x):
    """What makes two open points the same one: where the two readings of the number stand, or its name, and which of them is favoured."""
    places = [x.get("delivered"), x.get("other")]
    return json.dumps([places if all(places) else x["number"], x["favours"]], sort_keys=True)


def ruled(duty):
    """The last word of a judge on this point."""
    return (duty.get("decisions") or [{}])[-1]


def rulings(s, key):
    """What was limited or defended on this step, and on those that it corrects, one after the other."""
    found, new = set(), {key}
    while new:
        found, new = found | new, {s["duties"][d]["target"] for k in new for d in s["plan"]["steps"].get(k, {}).get("addresses", ()) if d in s["duties"]} - found - new - {"release", "study"}
    return [dict(finding=d["request"], ruling=x["action"], reason=x["reason"]) for d in s["duties"].values() if d["kind"] not in STANDING
            and found & {d["target"], *d.get("also", ()), d["request"].partition(": ")[0]} and (x := ruled(d)).get("action") in {"limit", "defend"}]


def line(x):
    """What an effect on this number has to exceed: one percent, and what chance allows. Where the evidence favours the other reading, no error covers the difference."""
    return 1 if x["favours"] == "other" or "together" in x else x.get("line", 1)


def left(ruling):
    """The requested numbers that this ruling leaves open by more than the line, those first for which the evidence favours the other reading, then the largest,
    and those of unknown size last. An empty list without its reason leaves everything open."""
    points = ruling.get("open")
    if points == [] and not nothing(ruling):
        points = [dict(number="", favours="neither")]
    return sorted((x for x in points or () if size(x) > line(x)), key=rank)


TIME = re.compile(r"(?i)\b(?:time|hours?|minutes|expensive|costs?|costly|budget|replies|too (?:long|slow|large|big))\b")


def work(ruling):
    """Those of them that are an order and no limitation: all but those of which the judge says why nothing here can settle them, and but those where
    something beside the answer shows that the delivered reading is right: judges then name in settles what has settled it. Time is no reason: whether
    it suffices RAVEL reckons itself."""
    return [x for x in left(ruling) if not (x["favours"] == "delivered" and proof(x))
            and (x.get("settles") or x["favours"] == "other" and x.get("percent") is not None or not x.get("cannot") or TIME.search(x["cannot"]))]


def turns(s, key):
    """The steps that worked on this finding, or were to do so."""
    return {k for r in (*s["revisions"], s) for k, step in r["plan"]["steps"].items() if key in step.get("addresses", [])}


def _place(path, name):
    """The path of one number: its names in the places of the stars, and the rest behind."""
    names = name.split("/") if name else []
    return "/".join([re.sub(r"[^/]*\*[^/]*", lambda _: names.pop(0) if names else "*", path), *names]).strip("/")


def unmoved(archive, s, candidate, decision):
    """Where the answer that goes out still stands as it was before a correction that this decision calls applied: the numbers that the order was about, bin by bin, or else
    every number of the data files that the correction feeds. And a text that still gives a number of before. What the decision itself writes counts as changed."""
    before = s.get("earlier") or s.get("accepted") or next(iter(s["releases"][-1:]), None)
    applied = [k for k, r in decision["rulings"].items() if r["action"] == "apply" and k in s["duties"] and not s["duties"][k].get("display")]  # an order for a form keeps the numbers
    if not before or not applied:
        return []
    old, new = (delivery.outgoing(s, x) for x in (before, candidate))
    new |= {n: h for n, h in decision.get("text", {}).items() if n in new and HASH.fullmatch(h) and (archive.objects/h).is_file()}
    out = []
    for k in applied:
        d, found = s["duties"][k], []
        for x in next((x["open"] for x in reversed(d.get("decisions", [])) if x.get("open")), []):
            name, path = (x.get("delivered") or {}).get("file", "").removeprefix("products."), (x.get("delivered") or {}).get("path", "")
            if name in old and name in new and name.endswith(DATA):
                with suppress(ValueError):  # what nobody can read holds nothing up
                    was = delivery.record(archive, name, old[name], path)
                    was, at = (summed(was, path), path.rpartition("/")[0]) if path and summed(was, path) else (rows(was, path), path)
                    names = dict(zip([*told_apart(was), *was], [*was, *was]))  # as the ruling has them
                    due = {names.get(m["at"]) for m in x.get("moves", ()) if m["percent"] is None or abs(m["percent"]) > m["line"]} & was.keys()
                    still = [m["at"] for m in apart(was, rows(delivery.record(archive, name, new[name], path), at)) if m["delivered"] == m["other"]]
                    found.append([f"{name} at {_place(at, n)}" for n in (due & {*still} if due else still if len(still) == len(was) else ())])
        if not found and (made := consumed(s, candidate, d)):
            files = [f for f, ref in bindings(s).items() if f.endswith(DATA) and f in old and made["experiment"] in lineage(s, ref.partition("/")[0])]
            found = [[f"every number of {f}" for f in files]] if files and all(f in new and delivery.stays(archive, f, old[f], new[f]) for f in files) else []
        out += [x for part in found for x in sorted(part)]
    return list(dict.fromkeys(out + delivery.stale(archive, new, delivery.changed(archive, old, new))))


def undecided(s, key):
    """Did every test that was ordered for this finding come back without an answer?"""
    return bool(steps := turns(s, key)) and all((s["work"].get(k, {}).get("comparison") or {}).get("outcome") == OUTCOMES[2] for k in steps)


def worked(s, key):
    """Had this finding its turn? A test that could not tell leaves it one more."""
    return bool(turns(s, key)) and not (undecided(s, key) and len(turns(s, key)) < 2)


def attempted(s, candidate, key, duty):
    """Someone answered, tried or was assigned the test, or no further work can be ordered."""
    return (duty["answers"] or duty["kind"] in {"dispute", *STANDING} or s["grants"] or s.get("confirmation_grant") or "unproductive" in candidate
            or replies(s) <= 0
            or worked(s, key))  # an order given with an acceptance stands only in the plan in force


def decide(s, candidate, row, verdict, again=True, more=False):
    """Attach rulings only to the answer versions the adjudicator actually inspected. What came meanwhile is heard next, if there is time to hear it again.
    While there is time for `more` work, a finding that this study can settle is an order and no limit. It has its turn once, or until the reading that
    the evidence favours has reached the answer."""
    decision = verdict["decision"]
    waiting = relevant(s,candidate)
    late = arrivals(s, candidate, row)
    missing = row["questions"].keys() & waiting.keys() - late - decision["rulings"].keys()
    if missing and decision["action"] == "proceed":
        raise ValueError("Rule on the remaining findings before accepting: " + ", ".join(sorted(missing)))
    rulings = [(k, waiting[k], r) for k, r in decision.get("rulings", {}).items() if k in waiting and k not in late]
    for key, d, remedy in rulings:
        who = verdict["actor"]
        if who in {*d["sources"], *[a["author"] for a in d["answers"]]}:
            raise ValueError("an interested witness cannot dispose of the objection")
        action = remedy["action"]
        if action == "apply" and not consumed(s,candidate,d):
            raise ValueError("No measured replacement reached the product for "+key+
                             ". Use defend if the control supports the unchanged result, "
                             "limit its scope or redirect for an experiment.")
        if action in {"defend","apply"} and not any(
                x.split(".")[0] in {"reports","products","calculations","history","sources","supplied","attachments","tests"}
                or x.startswith("manifest.") and ".outputs." in x or HASH.fullmatch(x) for x in remedy["evidence"]):
            raise ValueError(f"The ruling on {key} cites no measurement. Name a recorded output, report, "
                             "calculation, product, supplied source or attachment in its evidence")
    for key, d, remedy in rulings:
        if remedy["action"] == "limit" and not remedy.get("test") and not attempted(s,candidate,key,d):
            # A doubt nobody tested is work, not a limitation. Refusing the ruling could stall the run.
            remedy = dict(remedy, action="redirect", untested=True)
        elif more and remedy["action"] in {"limit", "defend"} and (points := work(remedy)) and (
                not worked(s, key) or any(x["favours"] == "other" for x in points) and not consumed(s, candidate, d)):
            remedy = dict(remedy, action="redirect")
        d.setdefault("decisions", []).append(dict(actor=verdict["actor"], basis=row["id"], **remedy))
        d.update(status=dict(defend="resolved", limit="limited", redirect="open", apply="pending")[remedy["action"]],
                 owner="consumer" if remedy["action"]=="apply" else "coordinator")
    if not late or not again or settled(s, candidate):
        return set()
    candidate.setdefault("prior_hearings", []).append(row)
    candidate.pop("hearing")
    return late


def accounted(s, candidate):
    """A correction must reach the actual release through an inspected version."""
    return all(d["status"]=="pending" and consumed(s,candidate,d)
               for d in relevant(s,candidate).values())


def finish(s, candidate):
    for duty in relevant(s,candidate).values():
        if duty["status"] == "pending" or duty.get("display") and consumed(s, candidate, duty):  # another order given with the acceptance stays open
            duty.update(status="resolved", consumer=candidate["reader"], edition=candidate["id"],
                        use=consumed(s,candidate,duty))
    leave(s, candidate)


def leave(s, candidate):
    """What goes out beside the answer: each remaining doubt with its ruling, each word on an idea that waits for the delivery, and each correction of the text."""
    for key, duty in s["duties"].items():
        if duty["status"] == "limited" and (ruled := duty.get("decisions", [{}])[-1]).get("action") == "limit":
            duty["reason"] = ruled["reason"]
            candidate.setdefault("unfinished", {})[key] = duty["request"]
    candidate.setdefault("unfinished", {}).update({e["basis"]: f"An idea tested beside it: {e['decision']['inference']['claim']}" for e in s.get("evaluations", ()) if "waits" in e})
    # A remark on the text goes to the reader with that text. One that was written anew has been read again.
    # The judge has read what the others say about it. If it lists remarks of its own, nobody else's are printed.
    texts = candidate.get("measured", candidate["files"]).items()
    judge = candidate.get("decision") or {}
    own = any(judge.get("decision", {}).get("wording", {}).values())
    for key, duty in s["duties"].items():
        if about := duty.get("about"):
            here = not texts.isdisjoint(about.items())
            if here and own and judge["actor"] not in duty["sources"]:
                del duty["about"]
                duty.update(status="resolved", owner="consumer", reason="The judge's own list of remarks replaces it.")
                continue
            duty.update(status="limited" if here else "resolved", owner="consumer", edition=candidate["id"],
                        reason="Text only. Passed on with the delivered answer." if here else "The text it is about was written anew.")
            if here:
                candidate.setdefault("wording", {})[key] = duty["request"]

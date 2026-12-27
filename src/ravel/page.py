"""The page a person reads at a check-in, with its figures beside it. Everything on it comes from the study record."""

import re
import shutil
from hashlib import sha256
from pathlib import Path

from . import account, delivery, early, intake, paper
from .archive import digest, tail
from .bindings import behind, checkin, needed, products, status, taken, turned_down, unaccepted
from .bridge import used_up
from .review import DATA, STANDING, TEXTS
from .comparison import AGREES
from .hearing import left, place, rank


def in_full(s, words):
    """A person names a point by its number on the page. Whoever acts on the words has no page, so the point goes with them."""
    c = status(s).get("checkin") or {}
    if "premises" not in c:
        c = checkin(s, accepted=True) if s.get("plan") else dict(premises=[])
    points = {f"F{n}": p["assumption"] for n, p in enumerate(c["premises"], 1)}
    points |= {f"Q{n}": x["question"] for n, x in enumerate((c.get("first_reading") or {}).get("open", []), 1)}
    return "\n".join([words, *(f"{k} on the page is: {_flat(points[k])}" for k in dict.fromkeys(re.findall(r"\b[FQ]\d+\b", words)) if k in points)])


def _figure(name, caption):
    label, _, details = caption.partition("\n")
    return f"![{label}]({name})\n\n*{label}*\n"+("\n"+_more("Full file description", details) if details else "")


def _flat(text):
    return " ".join(str(text).split())


def _clip(text, limit=170):
    """The first sentence if it is short enough, else whole words."""
    text = _flat(text)
    if len(text) <= limit:
        return text
    first = text[:limit+1].rpartition(". ")[0]
    return first+"." if first else text[:limit].rpartition(" ")[0]+" ..."


def _more(title, *texts):
    body = "\n\n".join(t for t in texts if t)
    return f"<details><summary>{title}</summary>\n\n{body}\n\n</details>\n" if body else ""


def _stop(text):
    """Somebody's words, ended as a sentence."""
    return text + "."*(bool(text) and text[-1] not in ".?!:")


def _fold(text, lead="", limit=300):
    """A reader sees the short form first. The rest is one click away."""
    return text+"\n" if not lead and len(text) <= limit else f"{lead or _clip(text, limit)}\n\n{_more('Full text', text)}"


def _section(title, rows):
    """A title with its rows, or nothing where there are none."""
    if rows := [*rows]:
        yield from (title, *rows, "")


BESIDE = dict(new="A search found nobody who did this before", variation="A variation of a published work", known="Published before, so a test of it is a repetition", open="Nobody could check whether this is new")


def _beside(x):
    """What an evaluator found of an idea beside the published work, before hours were spent on it."""
    nearest = f"Nearest: {x.get('record') or x['paper']}. " if x["paper"] else ""
    return f"{BESIDE[x['word']]}. {nearest}{_clip(x['because'], 300)}"


def _plan(c, how, change=None):
    yield (f"# The plan has changed\n\n**Question.** {c['question']}\n\n**What changed:** {change['found']}. **Why:** {change['why']}\n\n" if change else
           f"# Check-in 1: the plan\n\n**Question.** {c['question']}\n\n") + f"**Plan.** {_fold(c['rationale'], c.get('summary') or '')}"
    if no := c.get("refused"):
        yield f"\nThe review refused {', '.join(sorted(no['files']))}. {_flat(no['claim'])} {_flat(no['because'])} These files remain outside the request. You can ask for them again in words.\n"
    if (first := c.get("early")) and not change:  # the early figure has been seen
        yield "## What you will see first\n"
        yield f"{'No early figure. '*(not first.lower().startswith('no early figure'))}{first}\n" if isinstance(first, str) else (
            f"{_fold(first['element'])}\nIt is compared with `{first['published']}`. Nothing expensive starts before that comparison.\n\n"
            + _more("What should match", first["expect"]))
    if c["figures"]:
        yield "## The published result\n"
        yield from (f"![{_clip(text)}]({n})\n\n*`{n}`.* {_fold(text)}" for n, text in c["figures"].items())
    if c.get("ideas"):
        yield "## The ideas\n\nEach idea below includes the evaluator's finding when one was returned. The plan says which one it puts first. To put another first, ask for a change.\n"
        for part in dict.fromkeys(x.get("part") for x in c["ideas"]):
            if part and part != c["question"]:
                yield f"**To be found: {_flat(part)}**\n"
            yield from (f"**{n}.** {_fold(x['assumption'])}\n- Otherwise: {_flat(x['alternative'])}\n" + (f"- {_beside(x['published'])}\n- Where the known method ends: {_fold(x['published']['ends'])}\n" if x.get("published") else "") + "\n"
                        + _more("How to tell them apart", x["observable"], x["test"], x["evidence"]) for n, x in enumerate(c["ideas"], 1) if x.get("part") == part)
    yield "## Please check these\n"
    for n, p in enumerate(c["premises"], 1):
        yield (f"**F{n}.** {_fold(p['assumption'])}\n- Otherwise: {_flat(p['alternative'])}\n" + (f"- Decided by: {who}\n" if (who := decider(p)) else "") + "\n"
               + _more("Why, and how it could be tested", f"Why we assume it: {p['evidence']}", f"A test proposed for it: {p['test']}"))
    if not c["premises"]:
        yield "The plan names no assumptions.\n"
    request = c.get("first_reading") or {}
    for n, x in enumerate(request.get("open", []), 1):
        yield f"**Q{n}.** {x['question']} It will be settled by this: {x['settle']}\n"
    yield "## Steps\n\n| Step | What it does | Needs |\n|---|---|---|"
    for k, v in c["steps"].items():
        needs = ", ".join(dict.fromkeys(x.split("/")[0] for x in v["depends_on"] if x.split("/")[0] in c["steps"]))
        yield f"| {k} | {_clip(v['question'])} | {needs} |"
    yield ""
    yield _more("The steps in full", *(f"**{k}.** {v['question']}" for k, v in c["steps"].items() if len(_flat(v["question"])) > 170))
    yield "**You will get**\n"
    yield from (f"- `{k}`: {_clip(v)}" for k, v in c["outputs"].items())
    yield ""
    if request:
        yield _more("How each part of your question was read", *(f"**{_flat(p['quote'])}**\n\n{_flat(p['means'])} In: {', '.join(p['products'])}."
                                                                  + f" Numbers here that you did not give: {', '.join(p.get('ours', []))}."*bool(p.get("ours"))
                                                                  + "".join(f" {n} no longer holds: {_clip(x)}" for n, x in p.get("replaced", {}).items())
                                                                  for p in request["parts"]))
        yield _more("What is not covered", *request["boundaries"])
        yield _more("What others have published on it", *(f"{x['paper']}: {_flat(x['gives'])}" + (" No quotation was confirmed." if not x.get("words") else "") for x in request.get("related", ())))
        yield from (f"Could not be fetched: {n}. {why}\n" for n, why in request["missing"].items())
    if c["review"]:
        yield f"**A separate reviewer says:** {_fold(c['review']['inference']['claim'])}\n{_more('Remaining limit', c['review']['limitation'])}"
        yield from (f"**Corrected by this reviewer, for the calculation of `{k}`:** {_flat(x)}\n" for k, x in c["review"].get("orders", {}).items())
    yield _more(f"Checks the reviewers asked the calculators to make ({len(c['open_questions'])})", *c["open_questions"].values())
    yield how


def _early(c, how):
    yield f"# Check-in 2: are we on the right track?\n\n**Question.** {c['question']}\n\n**Compared here.** {_fold(c['element'])}"
    yield "| Published | This study |\n|---|---|\n| ![Published](published.png) | ![This study](ours.png) |\n"
    review = c["review"]
    yield f"**A separate reviewer says:** {_fold(review['inference']['claim'])}\n{_more('What the reviewer measured', review['inference']['because'])}"
    yield f"**Remaining limit.** {_fold(review['limitation'])}"
    yield _more("What should match", c["expect"])
    yield _more("The published caption", c["source"])
    if c["changes"]:
        yield from _section("## Changed since you approved the plan\n", (f"{n}. Found: {_clip(x['found'], 300)} Change: {_clip(x['why'], 300)}" for n, x in enumerate(c["changes"], 1)))
        yield _more("The changes in full", *(f"{x['found']}\n\n{x['why']}" for x in c["changes"] if len(x["found"]+x["why"]) > 600))
    yield from _section("## What comes next\n", (f"- {k}: {_clip(v)}" for k, v in c["next"].items()))
    yield how


def _paper(s):
    if done := s["selected"].get("paper"):
        heard = sorted({role for reports in done.get("reports", []) if reports for role in reports})
        yield (f"**Paper.** `paper.pdf` is a draft. Reviews received from {', '.join(heard) or 'neither reviewer'}. {done.get('unfinished') or ''} No physicist has reviewed it. "
               + "".join(x+" " for x in done.get("said", [])) + "`paper.zip` holds its source.\n").replace("  ", " ")
        yield from _section("What a reviewer objects to and nobody has corrected or checked again:\n" if done.get("unfinished") else "A reviewer still objects:\n",
                            (f"- {f['where']}: {f['fault']} Shown by: {f['shown_by']}" for f in done["open"].values()))
    elif s["contract"].get("paper"):
        why, fault = s["requests"].get(s.get("paper", {}).get("address"), {}).get("failure"), s.get("paper", {}).get("fault")
        if fault:
            yield f"**Paper.** It could not be finished: an error stopped it ({fault}).\n"
            return
        spent = "no model call left" if used_up(s, "paper/") else "no time left" if s.get("expired") else ""  # nobody can be asked to write, review or rule on it
        yield f"**Paper.** {f'It could not be finished: the study had {spent}.' if spent else 'It is not finished.'} {why or ('' if spent else 'Work on it continues.')}\n"


def decider(p):
    """Who decided an assumption, for a reader. Older studies did not record it."""
    return dict(request=f"the request: \"{_flat(p.get('words'))}\"", source=_flat(p.get("words")), ours="our own choice").get(p.get("origin"))


def assumed(s, edition):
    """What enters the numbers of an answer, and every assumption behind it with who decided it, for the end of its report. The record says both, and critic and judge have read them."""
    row, work = behind(s, edition)
    tables, rows = "".join("\n\n"+x for x in account.pages(edition.get("lineage", ()), row["plan"], work)), row["plan"].get("premises", [])
    said = [(title, [f"- {_clip(p['assumption'], 300)}"+(f" Otherwise: {_clip(p['alternative'])}" if who == "ours" else f" ({decider(p)})") for p in rows if p.get("origin") == who])
            for who, title in dict(request="The request says", source="A source says", ours="Our own choice").items()]
    return tables + ("".join(["\n\n## What was assumed, and who decided it\n", *(f"\n{title}:\n\n"+"\n".join(x)+"\n" for title, x in said if x)]) if any(x for _, x in said) else "")


LEFT_OPEN = "\n\n## What the review left open\n"
RUNS = re.compile(r"(?i)\.(py|sh|c|cc|cpp|cxx|f|f90|jl|r|tcl|cmnd)$|card[^/]*\.dat$")  # what a calculation is run with: programs and cards


def authored(archive, h):
    """A file without what RAVEL writes at its end: the closing part of a report, or the numbers of further calculations in its result file."""
    text = archive.get(h).read_bytes()
    kept, further, _ = text.partition(delivery.BESIDE.encode())
    return archive.put(kept+b"\n}\n" if further else text.split(LEFT_OPEN.encode())[0])


def unrun(s, edition):
    """The delivered programs and cards that an order of the review has changed since they ran. The step that made such a file again reads the version that
    ran (graph.again). If its own run was the new program itself, that one has run too (engine.script)."""
    (row, work), out = behind(s, edition), []
    arm = lambda ref: ((work.get(ref.partition("/")[0]) or {}).get("arms", {}).get("producer") or {})
    for name, h in delivery.own(edition).items():
        first = ref = row["plan"]["products"].get(name, "")
        while former := row["plan"]["steps"].get(first.partition("/")[0], {}).get("inputs", {}).get("before-"+first.partition("/")[2]):
            first = former
        ran = [arm(first).get("outputs", {}).get(first.partition("/")[2]), sha256(str(s["effects"].get(arm(ref).get("id"), {}).get("body", {}).get("op", {}).get("program")).encode()).hexdigest()]
        old = (work.get(ref.partition("/")[0]) or {}).get("redrawn")
        direct = isinstance(old, dict) and old.get("producer", {}).get("outputs", {}).get(ref.partition("/")[2])
        if first == ref and direct:
            ran[0] = direct
        if (first != ref or direct) and RUNS.search(name) and h not in ran:
            out.append(name)
    return out


def _open(x, why, effect):
    """One number that stays open, for a reader: both values, how far they lie apart and in which bin, what the evidence favours, and what would settle it."""
    far = next((m for m in x.get("moves", ()) if m["at"] == x.get("bin")), None)
    if not x.get("delivered"):
        said = "this answer does not give it from the study's own calculation"
    elif not far or x.get("percent") is None:
        said = "nobody knows how far another reading moves it" + (", because it was measured too roughly" if x.get("rough") is not None else f" at {', '.join(x['lacks'])}" if x.get("lacks") else "")
    else:
        said = (f"its {x['bins']} values lie {x['percent']:+.2g} percent apart under the other reading, all together" if "delivered" not in far else
                f"{far['delivered']:.4g} here and {'at most '*(effect == 'at most')}{far['other']:.4g} under the other reading, {x['percent']:+.2g} percent" + f" at {far['at']}"*(x["bins"] > 1))
        said += f". {x['over']} of {x['bins']} values move by more than {'one percent' if x['line'] == 1 else 'chance allows'}"*(x["bins"] > 1 and "delivered" in far)
        said += f", and {x['together']:+.2g} percent with other effects to the same side" if "together" in x else ""
    favours = dict(delivered=" The evidence favours the value given here.", other=" The evidence favours the other reading.", neither=" The evidence favours neither.")[x["favours"]] if x.get("other") else ""
    ends = f" What would settle it: {_stop(_clip(x['settles'], 200))}" if x.get("settles") else f" Nothing in this study can settle it: {_stop(_clip(x['cannot'], 200))}" if x.get("cannot") else ""
    why = " ".join(_stop(_clip(w, 300)) for w in dict.fromkeys(why) if w)
    return f"- {x['number'] or 'What the request asks for'}: {_stop(said)}{' Raised in the review: '*bool(why)}{why}{favours}{ends}"


def _unheard(rows):
    """What was measured and no judge has heard, for a reader: what was asked, what came out, what the rule that was written before it ran says of it, the file, and which words hang on it."""
    def rule(number="", low=None, high=None, stands="", **_):
        kept = f"with {number} from {low:.4g} to {high:.4g}" if number and None not in (low, high) else f"if this holds: {_clip(stands, 200).rstrip('.')}" if stands else ""
        return f" By the rule written before it ran, the answer stays as it is {kept}."*bool(kept)
    return "\n".join(f"- {_stop(_clip(' '.join(x['orders']) or x['question'], 300))}" + f" Found: {'; '.join(x['found'])}."*bool(x["found"]) + " One calculation only."*x.get("single", False)
                     + rule(**x.get("rule", {})) + f" The rule says: {x.get('outcome')}"*("outcome" in x) + f" The whole result: `{x['file']}`."
                     + "".join(f" On it hangs in `{h['file']}`: \"{_clip(h['words'], 200)}\"" for h in x.get("hangs", ())) for x in rows.values())


def _aside(rows):
    """Calculations of the request that came back and stand in none of the answer's files, each with its numbers."""
    return "\n".join(f"- {_stop(_clip(x['question'], 300))} {'Calculated once' if x.get('single') else 'Calculated twice'}, not compared."
                     + f" Found: {'; '.join(x['found'])}."*bool(x["found"]) + f" The whole result: `{x['file']}`." for x in rows.values())


def rest(left):
    """What was finished of a request beside its answer and is in no answer, and where it lies."""
    if not left:
        return ""
    partial = [n for n in left["rest"] if left["standing"][n].startswith("written by a run that did not finish")]
    finished = [n for n in left["rest"] if n not in partial]
    return "".join(f"Asked for, {how}, and in no answer, because no judge had accepted it before the study ended: {', '.join(f'`{n}`' for n in names)}. It lies in `{folder(left)}/`.\n"
                   for names, how in ((finished, "finished"), (partial, "written by a run that did not finish")) if names)


def folder(left):
    return f"not-accepted-{left['revision'][:8]}"


def late(edition, rows, left=None):
    """What the end of a study adds to the answer that is out: a judge's finding against it that brought no better one, what came back that no judge has heard, and the rest of the request."""
    against, waited = edition.get("challenged"), edition.get("awaiting", {}).keys()
    since = {k: x for k, x in rows.items() if k not in waited}
    return "".join([f"\nA judge has since found against this answer: {_stop(against['claim'])} {_stop(against['because'])} The study ended before a corrected answer was accepted.\n" if against else "",
                    f"\nMeasured since this answer went to its judges, and no judge has heard it. The answer, and what stands below, were written without it:\n\n{_unheard(since)}\n" if since else "",
                    "\nNo judge has heard what stands below as awaiting judgment.\n" if rows.keys() & waited else "",
                    "\n"*bool(left) + rest(left)])


def closing(s, edition):
    """The end of the delivered report, from the decision that accepted it.

    Its own words carry what matters. A point it has ruled on is only counted here, and the study's page has it in full.
    """
    if decision := edition.get("decision", {}).get("decision"):
        from .hall import changed
        edited, rest = edition.get("edited", {}), edition.get("unfinished", {})
        ruled = {k: (s["duties"].get(k, {}).get("decisions") or [{}])[-1] for k in sorted(rest)}  # the order the saved state has: the same text at once, so one reading back
        back = edition.get("awaiting", {})
        loose = [_clip(x.get("reason") or rest[k], 400) if s["duties"].get(k, {}).get("kind") in STANDING else rest[k] for k, x in ruled.items()
                 if x.get("action") != "limit" and not (x.get("open") and left(x)) and rest[k] not in {o for x in back.values() for o in x["orders"]}]
        about = {k: "" if s["duties"].get(k, {}).get("kind") in STANDING else rest[k].partition(" calculations.")[0] for k in ruled}  # an item with entries is a question to the judge, and what follows in a dispute is too
        points = {}
        for k, x, r in ((k, x, r) for k, r in ruled.items() if r.get("action") == "limit" or r.get("open") and rest[k] not in {o for x in back.values() for o in x["orders"]} for x in left(r)):
            points.setdefault(place(x), (x, [], r.get("effect")))[1].append(about[k])  # each number once, with all that was found about it
        points = sorted(points.values(), key=lambda p: rank(p[0]))
        plans = [x["question"] for k, x in sorted(s["plan"]["steps"].items()) if not x["addresses"] and s["work"][k]["status"] not in {"applied", "observed"}
                 and (s["work"][k]["status"] == "failed" or k not in needed(dict(s, candidate=None, corrected=(), releases=[edition]))) and not taken(s, k)] if edition.get("revision", 0) == s.get("revision") else []
        used, new = edition.get("further") or dict(files=[]), unrun(s, edition) if "files" in edition else []
        tables = [n for n in edited if n.endswith(DATA)]
        once = [x for k in edition.get("lineage", ()) if (x := s.get("plan", {}).get("steps", {}).get(k, {})).get("kind") in {"measure", "derive", "ablate"} and (not x["repeat"] or (k in edition["singles"] if "singles" in edition else s.get("work", {}).get(k, {}).get("missing")))]
        return "\n".join([LEFT_OPEN, "Added by the review when it accepted this answer."
                          + (" It also corrected the text above."*any(n.endswith(TEXTS) for n in edited) + f" It also edited {', '.join(f'`{n}`' for n in tables)}, where it may strike or rename a number and never puts in one of its own."*bool(tables)
                             + " The study's record keeps every file as it was calculated." if edited else "") + "\n", decision["limitation"], "",
                          *([_refused(s)] if turned_down(s) else []),
                          *([f"Asked for and not in this answer: {', '.join(f'`{n}`' for n in more)}. What is finished in time follows in another answer.\n"] if (more := [n for n in sorted(s.get("plan", {}).get("later", {})) if n not in edition["files"]]) else []),
                          *([f"If the study's page, `{free(Path('result.md'), edition['files'])}`, confirms a completed review of `paper.pdf`, the paper holds where the two differ.\n"] if s["contract"].get("paper") else []),
                          *([f"The review also used {'further calculations' if len(used['files'])>1 else 'a further calculation'}: {', '.join(f'`{n}`' for n in used['files'])}."
                              + (f" The numbers stand in `result.json` as well, under `further_calculations`." if used["table"] else "")+"\n"] if used["files"] else []),
                          *([f"The review had {', '.join(f'`{n}`' for n in new)} changed after the run. The numbers here come from the version{'s'*(len(new)>1)} before, and {'these versions have' if len(new)>1 else 'this version has'} not been run for them.\n"] if new else []),
                          *(["Calculated once, so no second calculation checks the numbers of:\n"] + [f"- {_clip(x['question'], 200)}" for x in once] + [""] if once and s["contract"].get("level") == "science" else []),
                          *(["Open, the largest first:\n"] + [_open(*p) for p in points] + [""] if points else []),
                          *([f"Measured when this answer went out, and awaiting judgment:\n\n{_unheard(back)}\n"] if back else []),
                          *([f"Back when this answer went out, and in none of its files:\n\n{_aside(aside)}\n"] if (aside := edition.get("unused")) else []),
                          *([f"The judge weighed {weighed} more point{'s'*(weighed>1)} and kept {'them as limits' if weighed>1 else 'it as a limit'}. The study's page has each in full, with the reason.\n"] if (weighed := sum(r.get("action") == "limit" and not left(r) for r in ruled.values())) else []),
                          *(["Not settled when this answer went out:\n"] + [f"- {_clip(x, 400)}" for x in loose] + [f"- Planned, and without a result: {_clip(x, 200)}" for x in plans] if loose or plans else []),
                          *([f"Ideas of this study that others published before:\n"] + [f"- {_clip(r['proposal'].get('title') or r['proposal']['assumption'], 200)}: {r['published'].get('record') or r['published']['paper']}." for r in told] + [""]
                            if (told := [r for r in s.get("proposals", ()) if r.get("published", {}).get("word") == "known"]) else []),
                          *(["\nOf RAVEL itself:\n"] + [f"- {x}" for x in ours] + [""] if (ours := [*changed(s)]) else []),
                          *(["\nThe review corrects these points of the text above:\n"] + [f"- {_flat(x)}" for _, x in sorted(edition["wording"].items())] if edition.get("wording") else []), ""])


def _refused(s, no=None):
    no = no or turned_down(s)
    return f"The review refused the first part of what was asked for, {', '.join(f'`{n}`' for n in sorted(no['files']))}, and it is not in this answer. {no['claim']} {no['because']}\n"


def _result(s, store):
    chosen = s["selected"]
    row, work = behind(s, chosen)  # the delivered edition until a new one is accepted, never the work that is replacing it
    decision = chosen.get("decision", {}).get("decision", {})
    yield f"# Result\n\n**Question.** {s['contract']['question']}{_asked(s)}{_watched(s)}\n"
    if decision:
        yield f"**Answer.** {decision['inference']['claim']} {decision['inference']['because']}\n\n**Limit.** {decision['limitation']}\n"
    if no := chosen.get("refused", turned_down(s)):
        yield _refused(s, no)
    if against := chosen.get("challenged"):
        yield f"**Challenged by a later finding.** {against['claim']} {against['because']} A corrected answer replaces this one once it is accepted.\n"
    yield from filter(None, [rest(unaccepted(s))])
    from .graph import late as waiting
    if back := waiting(store, s):
        yield f"**Measured, and no judge has heard it.** This answer was made without it:\n\n{_unheard(back)}\n"
    for k, x in ((k, x) for k in row["order"] for x in work[k].get("comparison", {}).get("reservations", [])):
        a, b = (x[n] if x["reason"] == AGREES[2] else f"{x[n]:.4g}" for n in ("left", "right"))
        yield (f"**{x['reason'].capitalize()}.** {k}, {x['count']} value(s), {'farthest' if 'errors_apart' in x else 'first'} {x['path']}: {a} and {b}"
               + (f", combined uncertainty {x['combined_uncertainty']:.2g}" if "combined_uncertainty" in x else "")
               + (f", {x['errors_apart']} of them apart" if "errors_apart" in x else "")
               + (f", combined uncertainty at least {x['combined_uncertainty_at_least']:.2g}, as one calculation gave none" if "combined_uncertainty_at_least" in x else "")
               + (f", while the plan asked for {x['tolerance']:.2g}" if "tolerance" in x else "") + ".\n")
    yield from account.pages(row["order"], row["plan"], work)
    yield from _section("## What stays open\n", (f"- {_flat(x)} *{_flat(s['duties'].get(k, dict(reason='It came while this answer was heard.'))['reason'])}*" for k, x in chosen.get("unfinished", {}).items()))
    yield from _section("## Corrections the reviewers asked for in the text\n\n" + ("The report lists them at its end.\n" if "measured" in chosen else "The files below do not contain them yet.\n"),
                        (f"- {_flat(x)}" for x in chosen.get("wording", {}).values()))
    yield from _paper(s)
    for name, text in s["contract"]["deliverables"].items():
        if not name.endswith(".png") or name not in chosen["files"]:  # the second answer brings it
            continue
        step, file = products(dict(s, plan=row["plan"], access=chosen["access"]))[name].split("/", 1)
        made = work[step]["arms"].get("producer", {}).get("outputs", {})
        side = made.get(file[:-4]+".json") if made.get(file) == chosen["files"][name] else None
        note = store.glance(side) if side else {}
        yield _figure(name, text) + (f"\n{note['caption']}\n" if isinstance(note, dict) and note.get("caption") else "")
        look = next((f for f in (s.get("figures", {}).get(name, {}), chosen.get("figures", {}).get(name, {})) if f.get("png") == chosen["files"][name]), {})
        if not look.get("passed"):
            yield f"**This figure did not pass its review.** {look['note']}\n" if look.get("note") else "**No reviewer has judged this figure yet.**\n"
    yield from delivery.lines(s, chosen)
    yield _notes(work)
    yield "**Files:** " + ", ".join(f"`{n}`" for n in chosen["files"]) + "\n"


def _notes(work):
    """The calculators' own words on where they left the plan, what limits their work and what they ran and dropped. No reviewer accepted these."""
    said = lambda code: " ".join(filter(None, [code.get("plan_is_wrong") and f"Against the plan: {_stop(code['plan_is_wrong'])}", code.get("limits")]))
    return _more("The calculators' notes: where the plan was left, limits, and what each tried and dropped. Their own words, never a result",
                 *(f"**{k} ({role}).** {said(code)}" for k, w in work.items() for role, code in w["code"].items() if said(code)))


def diagnostic(store, receipt):
    """The end of what a failed program printed, for its author, the step's reviewers and a person. A compiled tool may print its error on standard output."""
    ends = [(label, tail(store.get(h), most)) for name, label, most in
            (("err", "error", 2300), ("out", "standard", 1200)) if (h := receipt.get("logs", {}).get(name))]
    return "".join(f"\nThe end of its {label} output:\n{end}" for label, end in ends if end)


def _why(s, store):
    """What a person can check: the two numbers that disagree, or the end of the error of a program that failed."""
    for k, w in s["work"].items():
        for x in (w.get("comparison") or {}).get("differences", []):
            a, b = x.get("written") or (x.get("left"), x.get("right"))
            yield (f"The two calculations of {k} disagree at `{x['path']}` ({x['reason']}): producer {a}, independent {b}." if x.get("path") and x["left"] != "its result is used" else
                   f"The two calculations of {k} could not be compared: {x['reason'].removeprefix('could not be compared: ')}.")
        if w["status"] != "applied" and (runs := [e["receipt"] for e in s["effects"].values() if e["body"]["kind"] == "run" and e["body"]["target"] == k and e["status"] == "failed"]):
            yield f"The program of {k} failed.\n\n```\n{diagnostic(store, runs[-1]).strip() or runs[-1].get('error', '')}\n```"


def _asked(s):
    """The coordinator's questions, when an unattended study would have stopped (graph.steer), and what it chose. Empty if none."""
    return "".join(f"\n\n**The coordinator was asked** before the study would have ended. " + (f"It chose {' '.join(filter(None, (a['action'], a['step'])))}: {a['reason']} {a['note']}".rstrip()
                   if (a := r.get("answer")) else "It gave no answer the study could use.") + (f" It could not be done: {r['refused']}" if "refused" in r else "") for r in s.get("steer", []))


def _watched(s):
    from .hall import changed, told
    ours = [*changed(s)]
    return (f"\n\n**Watched while it ran.** {text}" if (text := told(s)) else "") + (
        f"\n\n**RAVEL itself.** {' '.join(ours)}"+" The changed files lie in `workflow/repairs`."*any("own program was changed" in x for x in ours) if ours else "")


def _unaccepted(s, m, store):
    """Everything measured, under a label nobody can mistake for a release."""
    why = "\n\n".join(_why(s, store)) or f"Why: {m['ended'].rstrip('.')}."  # never the words a worker was refused with, where the numbers say it
    found = f"**What the finished measurements say. This is a finding that nobody accepted.** {f['claim']}\n\n**How far to trust it.** {f['trust']}\n\n**What is missing.** {f['missing']}\n\n**Next step.** {f['next']}\n\n" if (f := m.get("finding")) else ""
    out = "The answer was released without these files" if s.get("selected") else "No answer was released"
    yield (f"# Unaccepted result\n\n{found}**{m['label']}** {out}, and the study can go no further as it stands. "
           f"Use these numbers only with the objections below.\n\n{why}{_asked(s)}{_watched(s)}\n\n**Question.** {s['contract']['question']}\n")
    if turned_down(s):
        yield _refused(s)
    if r := m["review"]:
        yield f"**What the {r['by']} wrote about {'the files before these' if r['earlier'] else 'it'}.** {r['claim']} {r['because']}\n\n**Limit.** {r['limitation']}\n"
    yield from _section("## Objections still open\n", (f"- {_flat(x)}" for x in m["objections"]))
    yield from _section("## Not finished\n", [
        *(f"- Still running at the end: {x}" for x in m["running"]),
        *(f"- {k}: {_clip(v)}" for k, v in m["unfinished"].items()),
        *(f"- {k}: measured after that review, so nobody has judged it. It is not used here." for k in m["unreviewed"]),
        *(f"- `{k}` is still pending under its requested name." for k in m["pending"])])
    yield "## What was measured\n"
    mark = m["label"].split(".")[0].capitalize()
    for name, h in m["files"].items():
        if m.get("rest") and name in m["standing"]:
            yield f"- `{name}`: {m['standing'][name]}\n"
        if name.endswith(".png"):
            yield _figure(name, f"{mark}. "+s["contract"]["deliverables"].get(name, name).partition("\n")[0])
            look = s.get("figures", {}).get(name, {})
            if look.get("png") == h and not look["passed"]:
                yield f"**This figure did not pass its review.** {look['note']}\n"
        elif name.endswith(intake.TEXT) and store.get(h).stat().st_size < 30000:  # never a ROOT file or a network as text
            text = store.get(h).read_text(errors="replace")
            yield _more(f"{name} ({mark.lower()})", text if name.endswith(".md") else f"```\n{text}\n```")
    yield _notes(s["work"])
    yield "**Files:** " + ", ".join(f"`{n}`" for n in m["files"]) + "\n"
    yield _more(f"Questions nobody has closed ({len(m['concerns'])})", *m["concerns"].values())


def _answered(s, point, basis):
    """What was decided at a check-in that is over, and who decided it."""
    row = next((r for r in reversed(s["checkins"]) if r["point"] == point and r["basis"] == basis), None)
    if not row or row["actor"] == "mandate":
        return "*This study did not stop for a person here. The page is a record.*\n"
    return f"## Your answer\n\n{row['reason']}\n"


def _pages(app, s):
    """Every page there is to read now. The last one is the newest."""
    c = status(s).get("checkin")
    if s.get("plan"):
        plan = checkin(s, accepted=True)
        yield "check-in-1.md", _plan(plan, _answered(s, "plan", s["revision"])), {n: s["ports"][n] for n in plan["figures"]}
    row = s.get("early", {})
    if row.get("accepted") and isinstance(first := s["plan"].get("early"), dict) and row["accepted"] == row["basis"] == s["work"].get(first["figure"].split("/")[0], {}).get("basis"):
        seen = early.card(s)
        yield ("check-in-2.md", _early(seen, _answered(s, "early figure", row["basis"])),
               {"ours.png": seen["ours"], "published.png": seen["published"]})
    if c:
        job = shutil.which("ravel-job")  # the installer writes it on a cluster, where an answer that sets the study to work belongs into the queue
        key, run = c["basis"][:8], f"{f'sbatch {job}' if job else 'ravel'} -w {app.store.root}"
        how = ("## Your answer\n\nGo ahead. If you decided something about the points above, say it between the quotation marks:\n\n"
               f"```bash\n{run} approve {key} \"Go\"\n```\n\nAsk for a change or an explanation:\n\n"
               f"```bash\n{run} change {key} \"What to change, or what you want explained\"\n```\n")
        if answers := [f"**{x['question']}** {x['finding']}" for x in s.get("expertise", {}).values() if x.get("question")]:
            how = "## Answers of the specialists\n\n" + "\n\n".join(answers) + "\n\n" + how
        if c["point"] == "plan":  # a change of the plan in use has a page of its own beside the first
            change = s.get("plan") and paper.changes([dict(plan=s["plan"]), dict(plan=s["draft"]["plan"])])[0]
            yield "changed-plan.md" if change else "check-in-1.md", _plan(c, how, change), {n: s["ports"][n] for n in c["figures"]}
        else:
            yield "check-in-2.md", _early(c, how), {"ours.png": c["ours"], "published.png": c["published"]}
    yield from beside(s, app.store)
    if not c and s.get("selected"):
        yield "result.md", _result(s, app.store), s["selected"]["files"]


def beside(s, store):
    """What nobody accepted, in a folder of its own, so that these files never lie beside a released result."""
    if left := unaccepted(s):
        yield f"{folder(left)}/unaccepted.md", _unaccepted(s, left, store), left["files"]


def combined(study, basis):
    return digest([study, basis])


def together(apps, dest):
    """One page for all the studies of a folder that wait for a person: a row for each, its own page beside it, and one line that says go to all of them or to some."""
    rows, numbers, dest = [], [], Path(dest)
    waiting = [(name, app, now, c, combined(now["study"], c["basis"])) for name, app in apps.items() if (c := (now := status(app.view())).get("checkin"))]
    short = [number[:8] for _, _, _, _, number in waiting]
    for name, app, now, c, number in waiting:
        own, plan = write(app, dest/name), c["point"] == "plan"
        if short.count(number[:8]) == 1:
            number = number[:8]
        cost = f"about ${now['usd']:.0f}" if "usd" in now else f"{sum(now['tokens'].values())/1e6:.1f} million tokens"
        cells = (f"[{name}]({own.relative_to(dest)})", _clip(c["question"]), _clip(c.get("summary") or c["rationale"]) if plan else f"The early figure stands beside the published one: {_clip(c['element'])}",
                 f"{len(c['premises'])} assumptions" if plan else "the figure", (f"{now['hours_used']:.1f} h, " if "hours_used" in now else "")+f"{now['calls']} replies, {cost}",
                 (f"{max(0, now['hours_left']):.1f} h, " if "hours_left" in now else "")+f"{now['remaining_calls']} replies", f"`{number}`")
        rows.append(" | ".join(x.replace("|", "\\|") for x in cells))
        numbers.append(number)
    if not rows:
        raise ValueError(f"none of the {len(apps)} studies there waits for you. status says where each of them is")
    run = f"ravel -w {app.store.root.parent}"
    (dest/"waiting.md").write_text("\n".join([
        f"# {len(rows)} of {len(apps)} studies wait for you\n", "| Study | Question | Plan | To check | Used so far | At most to come | Number |", "|---|---|---|---|---|---|---|", *(f"| {r} |" for r in rows),
        "\nThe name in the first column leads to the study's own page with its assumptions.\n", "## Your answer\n\nGo ahead with all of them. To leave a study out, take its number out of the line:\n",
        f"```bash\n{run} approve {','.join(numbers)} \"Go\"\n```\n", "Ask one of them for a change or an explanation:\n", f"```bash\n{run} change {numbers[0]} \"What to change, or what you want explained\"\n```\n",
        "Each study keeps your words in its own record and goes on by itself.\n"]))
    return dest/"waiting.md"


def free(name, files):  # a page never takes the name of a file that the person asked for
    return free(name.with_stem(name.stem+"-page"), files) if name.name in files else name


def lay(store, dest, name, parts, files):
    """Write one page with its files."""
    place = free(dest/name, files)
    place.parent.mkdir(parents=True, exist_ok=True)
    for n, h in files.items():
        (place.parent/n).write_bytes(store.get(h).read_bytes())
    place.write_text("\n".join(parts))
    return place


def write(app, dest):
    """Write the check-ins so far and the result, or the unaccepted one a study ended with, with their pictures, to a folder.

    Return the newest page.
    """
    s, dest, newest = app.state(), Path(dest), None
    dest /= f"study-{s['id'][:8]}" if any(dest.glob("*")) and s["contract"]["question"] not in "".join(p.read_text() for p in dest.glob("check-in-1.md")) else ""  # beside what lies there already, never over it
    for page in _pages(app, s):
        newest = lay(app.store, dest, *page)
    if not newest:
        raise ValueError(f"there is no plan yet. The study is at: {s.get('phase', 'new')}" + (f". {s['negative']['reason']}" if "negative" in s else ""))
    return newest

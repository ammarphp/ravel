"""Bind current evidence to a revision without resetting unfinished obligations."""

import json
import re
import time
from collections import Counter
from contextlib import suppress
from copy import deepcopy
from textwrap import shorten

from . import account, board, delivery, intake
from .archive import digest
from .comparison import some
from .knowledge import wording
from .spec import DESCRIBE, Contract, Plan, Revision, fingerprint

PAPER = 12  # replies for a paper: two editions with their reviews take six, a third after an ordered calculation two more, and some come back once
SPARED = 3  # turns beyond the number of replies for the critic and the judge of a first answer (bridge.used_up)


def replies(s, address=""):
    """How many model replies are left for this work. A paper has its own: it takes none from the study, and the study none from it.
    What the judge of a paper orders from the study is paid from them too, except two for the corrected text and its check."""
    left, ordered = s["contract"]["model_calls"]-s["calls"], (s.get("paper") or {}).get("reopened")
    if not ordered and not address.startswith("paper/"):
        return left
    own = PAPER-sum(len(r["turns"]) for a, r in s["requests"].items() if a.startswith("paper/"))+min(0, left)
    return own if address.startswith("paper/") else max(0, left)+max(0, own-2)


def repeated(s, fx, *, use=False):
    """Has this lost attempt had its second one? Each has one without a person. It is written down here, so that a restart of the host adds none.
    What a silent service of the model or the end of the host's machine has cost was no attempt: it is made again up to three times beside, which outlasts a night."""
    spot, seen = [fx["body"][k] for k in ("role", "target", "kind", "basis")], s.setdefault("repeated", [])
    if fx["receipt"].get("away") and seen.count(["away", *spot]) < 3:
        spot = ["away", *spot]
    elif spot in seen:
        return True
    if use:
        seen.append(spot)
    return False


STAGES = ("expected", "partial", "full")


def authority(s, now):
    if s.get("confirmation_grant"):
        from .research import verify_held
        verify_held(s, s["confirmation_grant"], now)
    if not s["grants"]:
        return "expected"
    from .access import verify_grants
    return verify_grants(bytes.fromhex(s["custodian"]), study=s["id"],
                         **s["contract"]["disclosure"], grants=s["grants"], now=int(now))


class Replay(ValueError):
    """A new turn with no new executable comparison."""


def forget(s, *names):
    for name in names:
        s.pop(name, None)


def end(s, reason, phase="unsupported", **about):
    """Close a study without a release. The reason is a sentence for a person. The rest says what it rests on."""
    s.update(phase=phase, negative=dict(about, reason=reason))


def reissue(s, address, error):
    """Correct a misunderstanding once. The same refusal a second time returns to scientific judgment."""
    row, why = s["requests"][address], str(error)[:600]
    if isinstance(error, Replay):
        row["problem"] = "no new observation"
    if any(n.get("invalid")==why for n in row["notes"]):
        row["closed"] = why  # until a person or the coordinator asks its author again
        return dict(reason=str(error), writer=row.get("actor"), request=address)
    row["failure"] = why


def experiments(s, plan, order, *, primary=False):
    """Recognize the same executable comparison under another name, including its parents.

    Trace only the producer output through a file edge. A new independent
    check of a parent cannot itself change the child's measured sample.
    """
    produced, keys = {}, {}
    for k in order:
        step = plan.steps[k]
        inputs = {}
        for alias, ref in step.inputs.items():
            src, sep, name = ref.partition("/")
            inputs[alias] = [produced[src], name] if sep else s["ports"].get(ref, ref)

        def identity(op, repeat=False):
            mounts = {n:h for n,h in inputs.items() if not repeat or n not in step.implementation_inputs}
            assignment = None
            if op.author:
                # An author can write a different program under a changed neutral brief.
                r = step.repeat
                assignment = [None if repeat else step.question, step.methods, op.outputs,
                              (r.protocol, r.fields, r.report) if r else None]
            return digest([fingerprint(op), mounts, assignment])

        produced[k] = identity(step.run)
        keys[k] = digest([produced[k], identity(step.repeat.run, True) if step.repeat else None])
    return produced if primary else keys


def measurements(s, row):
    """Persistent identity across label changes, distinct from a revision or reader attempt."""
    plan = Plan.model_validate(row["plan"])
    ids = experiments(s, plan, row["order"], primary=True)
    for step in plan.steps.values():
        for ref in step.inputs.values():
            if "/" not in ref:
                ids[ref] = digest(["input", s["ports"].get(ref, ref)])
    # A rejection of the assembled claim need not invalidate each shared input.
    files = plan.products if s["access"] == "expected" else plan.staged_products[s["access"]]
    ids["study"] = ids["release"] = digest(sorted((k, ids[v.split("/")[0]], v.split("/")[1])
                                                 for k,v in files.items()))
    return ids


def suspend(s, target, reason, owner):
    board.block(s, target, reason, owner)
    # Retain the source identity even if an amended plan retires the old name.
    revisions = {s.get("revision")}
    if s.get("releases") and target in board.support(s["releases"][-1]):
        revisions.add(s["releases"][-1]["revision"])
    ids = [measurements(s,r).get(target) for r in s["revisions"] if r["id"] in revisions]
    s["holds"][target]["sources"] = sorted(set(filter(None,ids)))


def rejected(s, row):
    invalid = s.get("invalid_sources", {})
    if invalid:
        return next((invalid[h] for h in measurements(s,row).values() if h in invalid), None)


def base(s, address):
    """The plan that a writer's changes apply to: their own version if it went back to them, else the one in force. They name only what changes."""
    own = [n["proposed"] for n in s["requests"][address]["notes"] if "proposed" in n and n.get("revision", s["revision"]) == s["revision"]]
    return own[-1] if own else s["plan"]


def extend(s, address, reply, measured, duties):
    """A single revised measurement can be tested beside its original.

    Only split an unambiguous diagnostic. Preserve the proposed calculation,
    its inputs and repeat exactly. No consumer is switched to the alternative.
    """
    edit = Revision.model_validate(reply)
    old = base(s, address)
    if len(edit.steps) == 1 and not (edit.model_fields_set & {"products", "staged_products"}):
        name, step = next(iter(edit.steps.items()))
        if (name in measured and measured[name]["status"] == "applied"
                and step.repeat and step.kind in {"screen","measure","ablate","rebut"}
                and step.stage == "expected" and old["steps"][name]["stage"] == step.stage
                and set(step.addresses) & duties.keys()
                and not any(v.startswith(name+"/") for v in step.inputs.values())):
            alias = "comparison-" + digest([name,step.model_dump()])[:16]
            if alias not in old["steps"] and alias not in s["ports"]:
                edit.steps = {alias:step}
                edit.rationale += "\n" + wording("plan note: a comparison is tested separately", step=name, alias=alias)
    return edit.apply_to(old)


def instead(s, plan):
    """The files that a changed plan takes from a new step in the place of one that an order found wrong: {old step/file: new step/file}. The plan says so itself: an asked
    file, or whoever read the old one, reads the new one of the same name now and the old one no more. A further check, read beside the old one, replaces nothing."""
    if not (was := s.get("plan")):
        return {}
    steps, now, found = plan["steps"], dict(asked(plan)), {}
    reads = lambda p, ref: {ref, *p["steps"][ref.partition("/")[0]]["inputs"].values()}
    readers = [(set(x["inputs"].values()), set(steps[k]["inputs"].values())) for k, x in was["steps"].items() if k in steps]
    readers += [(reads(was, ref), reads(plan, now[f])) for f, ref in dict(asked(was)).items() if f in now]
    for k in steps.keys() - was["steps"].keys():
        for old in {s["duties"][d]["target"] for d in steps[k]["addresses"] if d in s["duties"]} & was["steps"].keys() & steps.keys():
            both = {f"{old}/{x}": f"{k}/{x}" for x in {*steps[old]["run"]["outputs"]} & {*steps[k]["run"]["outputs"]}}
            if any(o in a and n in b and o not in b for o, n in both.items() for a, b in readers):
                for o, n in both.items():
                    found.setdefault(o, []).append(n)
    return {o: names[0] for o, names in found.items() if len(names) == 1}


def carried(s, plan, order, to):
    """This plan with the new files (instead) for those on the way to the asked files whom its writer left as they were, and for the other asked files. Who reads both compares
    them, and what the new step rests on itself stays."""
    view, was, new = dict(s, plan=plan, order=order), s["plan"]["steps"], {n.partition("/")[0] for n in to.values()}
    way = {k for ref in dict(asked(plan)).values() for k in lineage(view, ref.partition("/")[0])}
    rest = {n: lineage(view, n) for n in new}
    steps = {k: dict(x, inputs={a: to[ref] if ref in to and k not in rest[to[ref].partition("/")[0]] else ref for a, ref in x["inputs"].items()})
             if k in way and was.get(k) == x and new.isdisjoint(ref.partition("/")[0] for ref in x["inputs"].values()) else x for k, x in plan["steps"].items()}
    return dict(plan, steps=steps, **{n: {f: to.get(ref, ref) for f, ref in plan[n].items()} for n in ("products", "later") if n in plan})


def seal(s, proposed, author, *, new_test=None, origin=None, carry=True):
    c = Contract.model_validate(s["contract"])
    p = Plan.model_validate(proposed)
    old = s.get("plan", {}).get("products", {})  # a file that is made again is the one of the second answer too
    p.later.update({n: p.products[n] for n, ref in p.later.items() if n in p.products and ref == old.get(n)})
    faults, ports = [], set(s["ports"]) | ({"partial", "full"} if c.disclosure else set())
    p._held = {k for k, x in s.get("plan", {}).get("steps", {}).items() if k in p.steps and p.steps[k].model_dump() == x}
    try:
        order = p.validate_for(c, ports)
    except ValueError as err:
        faults.append(str(err))
    for name, job in p.steps.items():
        for side, op in (("run", job.run), *([("repeat.run", job.repeat.run)] if job.repeat else [])):
            if op.program and not op.author and "python" in s["profiles"].get(op.tool, dict(command=[""]))["command"][-1]:
                try:
                    compile(op.program, name, "exec")
                except (SyntaxError, ValueError) as exc:
                    faults.append(f"{name}: {side}: {DESCRIBE} Python says: {exc}")
    if faults:
        raise ValueError("\n- ".join(faults))
    if to := carry and instead(s, p.model_dump()):
        with suppress(ValueError):
            new = Plan.model_validate(carried(s, p.model_dump(), order, to))
            p, order = new, new.validate_for(c, ports)
    for name in order:
        job = p.steps[name]
        for ref in job.inputs.values():
            source, slash, _ = ref.partition("/")
            required = p.steps[source].stage if slash else source if source in STAGES else "expected"
            if STAGES.index(job.stage) < STAGES.index(required):
                raise ValueError("protected evidence cannot flow to an earlier stage")
        if not s["duties"]:
            job.addresses = []  # no order is open, so none is answered
        if stray := set(job.addresses) - s["duties"].keys():
            raise ValueError(f"{name}: addresses holds {', '.join(map(repr, sorted(stray)))}, which is no open order. Leave addresses empty unless the step answers one.")
    if new_test is not None:
        prior = set()
        for row in s["revisions"]:
            measured = {k for k,w in s["work"].items() if w["status"] in {"disputed","applied"}}
            if row["id"] != s["revision"]:
                measured = {x["target"] for x in s["history"] if x["revision"] == row["id"]
                            and x["work"]["status"] in {"disputed","applied"}}
            prior.update(v for k,v in experiments(s,Plan.model_validate(row["plan"]),row["order"]).items()
                         if k in measured)
        keys = experiments(s, p, order)
        if not any(keys[k] not in prior or p.steps[k].model_dump() in [words for words, _ in stood(s, k)] for k in new_test):  # going back to what was accepted measures nothing again
            raise Replay("This comparison is already in the record. Change the input, calculation "
                         "or independent test. Renaming a step does not change the measurement.")
    plan = p.model_dump()
    revision = digest([plan, s["id"], s.get("revision")])
    if s.get("plan") == plan or revision in s.get("returned_plans", {}):
        raise ValueError("A returned proposal needs a changed experiment or new supporting evidence.")
    # A changed plan remembers why the one in force was found wrong, also when its own critic sends it back.
    draft = dict(id=revision, plan=plan, order=order, author=author, **({"origin": origin} if origin else {"found": s.get("draft", {}).get("found") or s.get("repair")}))
    if fell := intake.fall(s, plan["premises"]):
        draft["fell"] = fell
    if to:
        draft["instead"] = to
    if reason := rejected(s, draft):
        raise Replay("This proposal reuses refuted evidence: " + reason)
    s["draft"] = draft
    s["phase"] = "sealed"


def refer(s, draft, reason, decision):
    """A reviewer or physicist returns a draft to its own writer, never to a parallel planner."""
    s.setdefault("returned_plans", {})[draft["id"]] = decision.get("address", "physicist")
    s["former_plan"] = dict(plan=draft["plan"], returned_for=reason, fell=draft.get("fell", {}))
    if draft.get("prerequisite") is decision:
        decision = dict(decision, critique=draft["review"])  # a ruling can say no more than that the critic is right
    if not (origin := draft.get("origin")):
        s.update(phase="revision", repair=decision)
        return "design"
    row = s["requests"][origin]
    row["notes"].append(dict(proposed=draft["plan"], method_review=decision, revision=s["revision"]))
    row["failure"] = reason
    s.pop("draft")
    s["phase"], route = {"supplement":("supplement","supplement"),
                         "experiment":("research_revision","experiment"),
                         "remedy":("active","resolve")}[origin.split("/")[0]]
    return route


def untimed(entry):
    """A step of a plan without its time limits, which say nothing about a result that is there. Of its account it keeps what a calculator acts on."""
    return {k: account.acts(v) if k == "account" else untimed(v) for k, v in entry.items() if k != "seconds"} if isinstance(entry, dict) else entry


def assigned(x, role):
    """What this calculator was told. The other's question or program is not part of it, nor the comparison."""
    r = x["repeat"] or {}
    return [*(x.get(n) for n in ("inputs","implementation_inputs","methods","stage")), r.get("protocol"), r.get("report"), account.told(x.get("account"), role),
            [x["question"], x["kind"], x["run"]] if role=="producer" else r.get("run")]


def same_files(s, work, old, new):
    """Whether a step of a new plan reads what it read before: from the same steps, or from steps that kept their first calculation."""
    same = lambda n: n in new and (new[n]["arms"].get("producer") or {}).get("outputs") and new[n]["arms"]["producer"]==s["work"][n]["arms"].get("producer")
    return work["parents"].keys()==old["parents"].keys() and all(basis==old["parents"][n] or same(n) for n, basis in work["parents"].items())


def missing_author(w):
    """Who has no result of their own, whether still working or lost."""
    return (w.get("once") or {}).get("role") or next(iter(w.get("missing", {})), None)


def by_author(w):
    """For reuse under another plan, restore the actual authors of both programs and runs."""
    if not (o := w.get("once")) and missing_author(w) != "producer":
        return w
    def slots(field):
        kept = {(o or {}).get("kept", "independent"): w[field]["producer"]} if "producer" in w[field] else {}
        return kept | (o[field] if o else {})
    return dict(w, arms=slots("arms"), code=slots("code"))


def keep_finished(s, k, step, new):
    """One calculation is sent back, or only their comparison. Whoever was given nothing new keeps the result, and so do the steps that use it."""
    old, work = by_author(s["work"][k]), new[k]
    previous, step = untimed(s.get("plan", {}).get("steps", {}).get(k)), untimed(step)
    if (not previous or old.get("retries") or not same_files(s, work, old, new)
            or not (previous.get("repeat") and step.get("repeat")) and previous!=step):
        return
    if old["status"]=="applied" and previous["repeat"]==step["repeat"] and previous.get("addresses")!=step.get("addresses"):
        return  # a finding asks for a new measurement of what was accepted, not for new terms of its comparison
    # A program that failed by itself says nothing about the other calculation. After a machine failure both are asked again.
    if any(fx["status"]=="failed" and fx["receipt"].get("failure") not in {"program","calculation","timeout"} for arm in old["arms"].values() for fx in [s["effects"][arm["id"]]]):
        return
    for slot,arm in old["arms"].items():
        body = s["effects"][arm["id"]]["body"]
        role = body["role"]  # the one that finished alone may stand in the other's place
        if (s["effects"][arm["id"]]["status"]=="returned" and (old["status"] in {"applied","observed"} or role not in old.get("incomplete",{})) and assigned(previous,role)==assigned(step,role)
                and digest(s["profiles"][body["op"]["tool"]])==body["profile"]
                and all(body["inputs"].get(n, s["ports"][ref])==s["ports"][ref] for n, ref in step["inputs"].items() if ref in s["ports"])):
            work["arms"][role] = arm.copy()
            work["inputs"] = {n: h for n, h in old.get("inputs", {}).items() if "/" in step["inputs"][n]}  # a corrected file still starts it again (graph.measure)
            if slot in old["code"]:
                work["code"][role] = old["code"][slot]


def keep_begun(s, k, step, new):
    """Whoever is still at it and is told nothing new goes on: his turn, the program that he has written, or its run. Seen in three studies: 0.7 to 2.8 hours of one
    calculator were thrown away for a smaller time limit or an order to the other. Of 1,210 runs 93% had ended within half of their limit."""
    old, work, was = by_author(s["work"][k]), new[k], s.get("plan", {}).get("steps", {}).get(k)
    if not was or not (old["status"] in {"new", "owned"} or old.get("once")) or old.get("retries") or bool(was["repeat"]) != bool(step["repeat"]) or not same_files(s, work, old, new):
        return
    ops = lambda x: dict(producer=x["run"], **(dict(independent=x["repeat"]["run"]) if x["repeat"] else {}))
    asked = lambda x: {*(x["repeat"] or {}).get("fields", ())}
    limit = lambda op: op.get("seconds") or s["profiles"][op["tool"]].get("seconds", s["contract"]["role_seconds"])
    kept = []
    for role, op in ops(step).items():
        more = limit(op) - limit(ops(was)[role])
        retained = role in work["arms"] and work["arms"][role]["id"] == old["arms"].get(role, {}).get("id")
        if not retained and (role in work["arms"] or assigned(untimed(was), role) != assigned(untimed(step), role) or asked(step) - asked(was) or role == "producer" and was["addresses"] != step["addresses"]):
            continue  # the second calculator hears no order
        at, arm = f"code/{role}/{old['basis']}/{k}", old["arms"].get(role)
        row, run = s["requests"].get(at), s["effects"].get((arm or {}).get("id"), {})
        runs = run.get("status") == "issued" and more <= 0 and digest(s["profiles"][op["tool"]]) == run["body"]["profile"]  # with more time the same program starts again
        if not retained and (arm and run.get("status") != "issued" or not (runs or row and (role in old["code"] or "help" in row or s["effects"].get(row.get("waiting"), {}).get("status") in {"issued", "returned"}))):
            continue
        if runs:
            work["arms"][role], work["inputs"] = arm.copy(), {n: h for n, h in old.get("inputs", {}).items() if "/" in step["inputs"].get(n, "")}
        work["code"] |= {role: old["code"][role]} if role in old["code"] else {}
        for n in ("attempts", "incomplete", "reruns", "second"):
            if role in old.get(n, {}):
                work.setdefault(n, {})[role] = old[n][role]
        if row:  # the conversation goes on under the new name of the step, in the folder where it was begun
            s["requests"][f"code/{role}/{work['basis']}/{k}"] = dict(s["requests"].pop(at), basis=work["basis"], began=row.get("began", [row["basis"], at]))
        kept.append(role)
    if "small" in old and len(kept) == 2 and work["code"].keys() == old["code"].keys():
        work["small"] = old["small"]


def begun(s, k):
    """Which calculators have begun this step: a program has run or is written, or its author is at work on one."""
    w = s["work"][k]
    return [r for r in ("producer", "independent") if r in w["arms"] or r in w["code"] or f"code/{r}/{w['basis']}/{k}" in s["requests"]]


def remade(s):
    """The steps, finished or at work, that the drafted plan has made again, and what in it has the effect. A planner may not know what a changed word costs."""
    if not s.get("work"):
        return []
    commission(t := deepcopy(s))
    old, new = s["plan"]["steps"], t["plan"]["steps"]
    need = sum(op["author"] and role not in t["work"][k]["code"] for k, x in new.items() for role, op in (("producer", x["run"]), ("independent", (x["repeat"] or {}).get("run"))) if op)
    found = [f"{k}: {', '.join(n for n, x in new[k].items() if untimed(x) != untimed(old[k].get(n))) or ('its time limit' if new[k] != old[k] else 'what it reads')} changed" for k, w in s["work"].items()
             if k in new and any(t["work"][k]["arms"].get(r) != w["arms"].get(r) or r not in w["arms"] and w["status"] != "failed" and r not in begun(t, k) for r in begun(s, k))]
    return ([wording("planner: steps that are made again", steps="; ".join(found))] if found else []) + (
        [wording("planner: more programs than replies", need=need, left=replies(s))] if need+2 > replies(s) else [])


def at_odds(archive, s):
    """Where the premises of the drafted plan and its steps no longer say the same. A value that a better one replaces still stands in what the answer is made from. Or what was found
    wrong is a value that no step uses any more, and the premise still names it. Whoever wrote the plan hears that once, and its reviewer reads it."""
    short = lambda x: shorten(x, 130, placeholder=" …")
    force, then, found = s.get("plan") or {"steps": {}}, dict(s, **s["draft"]), []
    way = lambda x: {k for ref in dict(asked(x["plan"])).values() for k in lineage(x, ref.partition("/")[0])} & x["plan"]["steps"].keys()
    text = lambda step: json.dumps({n: x for n, x in step.items() if n != "addresses"}, ensure_ascii=False)
    steps, ends = then["plan"]["steps"], way(then)
    fresh = {k for k in ends if any(steps.get(n) != force["steps"].get(n) for n in lineage(then, k) if n in steps)}  # they are calculated anew
    lines = {}
    for k in ends - fresh:
        for role, code in s.get("work", {}).get(k, {}).get("code", {}).items():
            for name, x in {"program.py": code.get("program") or "", **{n: archive.get(h) for n, h in code.get("files", {}).items()}}.items():
                x = x if isinstance(x, str) else x.read_text(errors="ignore") if x.stat().st_size < 2**18 else ""
                lines |= {f"{k}, {dict(producer='first', independent='second')[role]} calculation, {name} line {i}: {row.strip()[:60]}": row for i, row in enumerate(x.splitlines(), 1)}
    orders = [s["duties"][d] for k, x in steps.items() if x != force["steps"].get(k) for d in x["addresses"] if d in s.get("duties", {})]
    ruled = [(d.get("decisions") or [{}])[-1] for d in orders]
    wrong = {p["assumption"] for d, x in zip(orders, ruled) if d["kind"] == "premises" for n in x.get("unsettled", {}) for p in force["premises"][int(n)-1:int(n)]}
    about = " ".join([str(s["draft"].get("found") or ""), *(d["request"] for d in orders), *(x.get("reason", "") for x in ruled)])
    said = then["plan"]["premises"]
    before = [p["assumption"] for p in intake.standing(s, returned=False)]
    for old in [p["assumption"] for p in (s["plan"]["premises"] if s.get("plan") else intake.standing(s))]:
        if new := intake.successor(old, said, before):
            gone, better = intake.given_up(old, new["assumption"]), [n for n in intake.numbers(new["assumption"]) if not intake.holds(old, n)]
            blind = [k for k in sorted(ends) if not any(intake.holds(text(steps[k]), n) for n in better)]  # who gives the better value too names the old one on purpose, as a control
            there = [f"{n} in the assignment of {k}" for n in gone for k in blind if intake.holds(text(steps[k]), n)]
            there += [f"{n} in {at}" for n in gone if len(n.replace(".", "").strip("0")) > 2 for at, row in lines.items() if intake.holds(row, n)][:6]
            if there:
                found.append(wording("planner: a value that was replaced still stands", old=short(old), new=short(new["assumption"]), places="; ".join(there[:4])))
            elif not fresh and any(begun(s, k) for k in ends):
                found.append(wording("planner: nothing is made again with the new value", old=short(old), new=short(new["assumption"])))
        elif s.get("plan") and any(intake.same(old, p["assumption"]) for p in said) and (gone := [n for n in intake.numbers(old) if (old in wrong or intake.holds(about, n))
                and any(intake.holds(text(force["steps"][k]), n) for k in way(s)) and not any(intake.holds(text(steps[k]), n) for k in ends)]):
            found.append(wording("planner: a premise that no step uses any more", old=short(old), numbers=", ".join(gone)))
    return found


def fed(s, row, key, links, role):
    """This plan, the one in force or a draft, with files as inputs of one more step: links maps the name beside the program to step/file. What the first calculation
    took stays hidden from the second. ValueError if the plan cannot hold them: the other step is gone or waits for this one, or the name belongs to another input."""
    old, c = row["plan"]["steps"][key], Contract.model_validate(s["contract"])
    if any(old["inputs"].get(n, ref) != ref for n, ref in links.items()):
        raise ValueError("another input has this name")
    hidden = [n for n in old.get("implementation_inputs", []) if n not in links] + [*links]*bool(old["repeat"] and role == "producer")
    step = {**{k: x for k, x in old.items() if k != "implementation_inputs"}, "inputs": old["inputs"] | links, **({"implementation_inputs": hidden} if hidden else {})}
    plan = dict(row["plan"], steps=row["plan"]["steps"] | {key: step})
    order = Plan.model_validate(plan).validate_for(c, set(s["ports"]) | ({"partial", "full"} if c.disclosure else set()))
    if orders := s.get("redraws", {}).get(digest(old)):  # orders for a figure are kept by the exact step
        s["redraws"][digest(step)] = orders
    return dict(row, plan=plan, order=order)


def adopt(s, key, role, took):
    """The files of other steps that a program uses (bridge.used) become inputs of its step in the plan in force. So the step is made again when one of them is
    corrected, as for every input, and whoever changes or judges the plan sees what rests on what. A copy stayed as it was. True if the plan has changed."""
    w, step = s["work"][key], s["plan"]["steps"][key]
    w["took"] = dict(w.get("took", {}), **{role: took})
    links = {x["name"]: ref for ref, x in took.items() if step["inputs"].get(x["name"]) != ref or role != "producer" and x["name"] in step.get("implementation_inputs", [])}
    try:
        row = fed(s, s["revisions"][-1], key, links, role) if links else None
    except ValueError:
        return False  # the copy stays, and the record says so
    if row:
        w.setdefault("planned", digest(untimed(step)))
        w["parents"] = w["parents"] | {n: s["work"][n]["basis"] for n, slash, _ in (ref.partition("/") for ref in links.values()) if slash}
        if files := w["code"][role].get("files"):
            w["code"][role]["files"] = {n: h for n, h in files.items() if n not in links}
        s["revisions"][-1] = row
        s.update(plan=row["plan"], order=row["order"])
    return bool(row)


def stood(s, key):
    """What was accepted of a step before the plan changed it, the last first: its words and its record. Nothing, while something is ordered of it."""
    due, plans = {key, *(("release", "study") if key in writers(s) else ())}, {r["id"]: r["plan"]["steps"] for r in s["revisions"]}
    if any(d["target"] in due and d["status"] not in {"resolved", "limited"} for d in s["duties"].values()):
        return []
    return [(plans[h["revision"]][key], h["work"]) for h in reversed(s["history"]) if h["target"] == key and h["work"]["status"] == "applied" and key in plans.get(h["revision"], {})]


def as_before(s, key):
    """The accepted result of exactly this step from exactly these files. Another step was corrected and what this one reads of it came out the same, or the plan went back to it."""
    step, now = s["plan"]["steps"][key], s["work"][key]["inputs"]
    return None if s.get("redraws", {}).get(digest(step)) else next((by_author(w) for words, w in stood(s, key) if words == step and w.get("inputs") == now), None)


def commission(s):
    draft = s.pop("draft")
    for k, w in s.get("work", {}).items():  # a plan written before an author took a file has its step as it was: it is the same step, with that file
        if w.get("took") and k in draft["plan"]["steps"] and digest(untimed(draft["plan"]["steps"][k])) == w.get("planned"):
            held = s["plan"]["steps"][k]["inputs"]
            with suppress(ValueError):
                for role, took in w["took"].items():
                    draft = fed(s, draft, k, {x["name"]: ref for ref, x in took.items() if held.get(x["name"]) == ref}, role)
    s["plan_review"] = draft.get("prerequisite") or draft.get("review") or {}
    forget(s, "method_return", "former_plan", "frozen")
    if draft.get("origin","").startswith("experiment/"):
        s["evaluations"][-1]["commissioned"] = draft["id"]
    old = s["work"]
    new = {}
    ids = {}
    for k in draft["order"]:
        step = draft["plan"]["steps"][k]
        parents = {n: ids[n] for v in step["inputs"].values()
                   for n, slash, _ in [v.partition("/")] if slash}
        # A step also hangs on a source that was exchanged since. Without an exchange its identity is what it always was.
        parents |= {v: s["replaced"][v] for v in step["inputs"].values() if v in s.get("replaced", {})}
        # Preserve committed identities across revalidation of a prior edition
        # (notably old default tolerance 0 versus explicit 0.0). Propagate a
        # changed parent even when the consumer's own instructions are unchanged.
        was = s.get("plan", {}).get("steps", {}).get(k)
        if k in old and old[k]["parents"] == parents and (was == step or old[k]["status"] == "applied" and untimed(was) == untimed(step)):
            ids[k] = old[k]["basis"]
            new[k] = old[k]
        else:
            basis = ids[k] = digest([step, parents])
            new[k] = dict(basis=basis, status="new", arms={}, code={}, attempts={}, parents=parents)
            # A replacement inherits the unresolved claims of this exact experiment.
            if k in old:
                keep_finished(s, k, step, new)
                keep_begun(s, k, step, new)
                if took := {r: {ref: x for ref, x in rows.items() if step["inputs"].get(x["name"]) == ref} for r, rows in old[k].get("took", {}).items()}:
                    new[k]["took"] = took
                new[k]["owed"] = list(dict.fromkeys(old[k].get("owed", []) +
                                      ([old[k]["duty"]] if old[k].get("duty") else [])))
    for k, w in old.items():
        if new.get(k) is w:
            continue
        # A revised plan never erases an outstanding request, even on removal.
        # An amendment retires only the displaced scientific basis. A reply to an
        # abandoned question remains inspectable, never an owner of the new work.
        for request in s["requests"].values():
            if request["target"] == k and request["basis"] == w["basis"] and "help" in request:
                key = request["help"]
                board.retire_help(s,key)
                if not s["duties"][key]["material"]:
                    s["duties"][key].update(status="limited", retired_by=draft["id"])
        for duty in s["duties"].values():
            if {a["author"] for a in duty["answers"]} & {arm["id"] for arm in w["arms"].values()}:
                duty.update(status="open", owner="coordinator")
        if k not in new and w["status"] != "applied":
            board.ask(s, "planner", k, wording("planner: restore an omitted experiment"),
                      basis=w["basis"], kind="omission")
        s["history"].append(dict(target=k, work=w, revision=s["revision"]))
    # A filename can recur across releases. Retire only displaced inspection
    # requests, never the underlying scientific objections.
    if s.get("candidate") and s["revision"] != draft["id"]:
        for d in s["duties"].values():
            if "exhibit" in d and not d["material"] and d["status"] in {"open","answered"}:
                d.update(status="limited", retired_by=draft["id"])
    # Whoever accepted this plan read the returned one with its critique, and asks again for what is missing. An objection to a step that is gone ends here.
    # What RAVEL has measured in it goes to the judge of the answer.
    for d in s["duties"].values():
        if d["kind"] in {"evidence", "wording"} and d["target"] not in {*new, *s["ports"], "release", "study"} and d["status"] in {"open", "answered"}:
            if account.MEASURED in d["sources"]:
                d.update(target="release", request=f"Measured in {d['target']}, which the plan no longer has: {d['request']}")
            else:
                d.update(status="resolved", owner="consumer", reason="The plan accepted after it does not have this step.")
    s.update(plan=draft["plan"], revision=draft["id"], order=draft["order"], work=new,
             phase="active", candidate=None)
    if draft.get("corrected"):
        s["corrected"] = draft["corrected"]
    s["revisions"].append(draft)


def came_back(s):
    """The files of each first calculation that has ended well and that nobody has compared yet. One that comes back while the plan is changed waits for the plan in force next (graph.measure)."""
    first = {k: s["effects"].get(w["arms"]["producer"].get("id"), {}) for k, w in s.get("work", {}).items() if w["status"] != "applied" and "producer" in w["arms"]}
    return {k: fx["receipt"]["outputs"] for k, fx in first.items() if fx.get("status") == "returned"}


def handing(s):
    """An accepted answer is with its last readers or being read back for its release. Nothing may hold it back."""
    return (s.get("candidate") or {}).get("status") in {"staged", "failed"}


def holds(s):
    affected = set(s["holds"])
    if "study" in affected:
        return set(s["work"]) | {"study", "release"}
    if "plan" in s and affected:
        held = {h for row in s["holds"].values() for h in row.get("sources", [])}
        if held:
            affected.update(k for k,h in measurements(s,s).items() if h in held and k != "study")
        for k in s["order"]:  # and who works with what they make
            if any(ref.partition("/")[0] in affected for ref in s["plan"]["steps"][k]["inputs"].values()):
                affected.add(k)
    if s.get("candidate") and affected.intersection(board.support(s["candidate"])):
        affected.add("release")
    return affected


def lost(s, name, role):
    """The files a run finished without and that a later step, the comparison, the early figure or the answer uses.
    On the way to the asked files a side check does not count. It asks for its file itself, see bind."""
    plan, missing = s["plan"], s["work"][name]["arms"].get(role, {}).get("missing", ())
    way = plan["steps"].keys() if strict(s) or name not in needed(s) else needed(s)
    rows = [*(plan["steps"][k]["inputs"] for k in way if k in plan["steps"]), plan["products"], plan.get("later", {}), *plan.get("staged_products", {}).values()]
    used = {ref for row in rows for ref in row.values()} | ({plan["early"]["figure"]} if isinstance(plan.get("early"), dict) else set())
    repeat = plan["steps"][name]["repeat"]
    return [n for n in missing if role == "producer" and f"{name}/{n}" in used or repeat and n == repeat["report"]]


def bind(s, refs, reader=None):
    """The files behind these names, or None as long as one is missing. An ordinary step begins with the first calculation of what it reads. Its own
    result counts when all of that is compared (graph.challenge). A report says how well two calculations agree, and the test of an idea is judged
    before anything is built on it: these two are waited for."""
    soon = reader and ordinary(s) and s["plan"]["steps"][reader]["kind"] != "present"
    found = {}
    for alias, ref in refs.items():
        source, slash, field = ref.partition("/")
        if slash:
            parent = s["work"][source]
            made = parent["arms"].get("producer", {}).get("outputs")
            if parent["status"] != "applied" and (not soon or not made or parent["status"] == "failed" or s.get("proposals") and s["plan"]["steps"][source]["kind"] in {"screen", "ablate"}):
                return None
            if field not in made:
                raise LookupError(f"{source} finished without {field}, which this step uses. {source} must write it, or this step must do without it")
            found[alias] = made[field]
        elif source == "confirmation":
            if not s.get("confirmation_grant"):
                return None
            found[alias] = s["contract"]["confirmation"]
        elif source in {"partial", "full"}:
            if STAGES.index(s["access"]) < STAGES.index(source):
                return None
            found[alias] = s["contract"]["disclosure"][source]
        else:
            found[alias] = s["ports"][source]
    return found


def asked(plan):
    """Each requested file with the step output that supplies it, those of a second answer first (Plan.later). As a dict it names who makes a file of this one."""
    return [*plan.get("later", {}).items(), *plan["products"].items()]


def products(s):
    plan = s["plan"]
    return plan["products"] if s["access"]=="expected" else plan["staged_products"][s["access"]]


def companions(archive, s, files):
    """What a requested program needs to run again: the files its author gave the run, the program that started it if the author gave the requested one,
    and the inputs up to 16 MB that they name in quotes, such as a table of an earlier step or a fetched page."""
    found, path = {}, lambda h: archive.objects/h
    for step, _, name in (ref.partition("/") for ref in products(s).values() if ref.endswith(".py")):
        w = s["work"].get(step, {})
        code = w.get("code", {}).get("producer", {})
        made = code.get("files", {})
        made = made | ({"program.py": archive.put(code["program"].encode())} if name in made else {})
        text = code.get("program", "")+"".join(path(h).read_text(errors="ignore") for h in made.values() if path(h).stat().st_size < 2**20)
        read = {n: h for n, h in (s["effects"][w["arms"]["producer"]["id"]]["body"]["inputs"] if w else {}).items() if n not in files and re.search(f"""["'/]{re.escape(n)}["']""", text) and path(h).stat().st_size < 2**24}
        for n, h in (read | made).items():
            if n != name:
                found[n if n not in {*files, "receipt.json"} and found.get(n, h) == h else f"{step}-{n}"] = h
    return found


def writers(s):
    """The steps that write what the person reads: the report, or the asked files where there is none."""
    made = products(s)
    return {ref.partition("/")[0] for n, ref in made.items() if n.endswith(".md") or not any(x.endswith(".md") for x in made)}


def compared(s, name):
    """The fields of a requested file that both calculators measured."""
    key, _, output = products(s).get(name, "").partition("/")
    repeat = s["plan"]["steps"].get(key, {}).get("repeat") or {}
    return repeat["fields"] if repeat and repeat["report"] == output else []


def lineage(s, target=None):
    # Walk the commissioned order backwards. A port alone never names a step, not even one that is called like it.
    required = {(target,"/")} if target else {r.partition("/")[:2] for r in products(s).values()}
    for k in reversed(s["order"]):
        if (k,"/") in required:
            required.update(r.partition("/")[:2] for r in s["plan"]["steps"][k]["inputs"].values())
    return sorted({name for name, sep in required if sep or name not in s["plan"]["steps"]})


def strict(s, compared=False):
    """Held data has one look, and an inspection has no judge. There a difference between two calculations stops the step.
    On data that were released in stages it stops nothing: nothing is calculated again, and critic and judge hear of it with the answer."""
    c = s["contract"]
    return c["level"] == "inspection" or bool(c.get("disclosure") or c.get("confirmation")) and not (compared and s["grants"])


def ordinary(s):
    """An answer goes to review and out as soon as it is there. Research keeps its stages, and held data its strict path."""
    return s["contract"]["mode"] != "research" and not strict(s)


def needed(s):
    """The steps behind the asked files. Every other step is a follow-up and holds nothing.
    A correction is waited for as a whole only if it measures nothing for these files: then what it finds is all the judge can hear."""
    way, new = set(lineage(s)), s.get("corrected", ())
    if s["releases"] and not new and not s.get("candidate"):  # the rest of a large request is waited for once its first answer is out
        way.update(k for _, ref in asked(s["plan"]) for k in lineage(s, ref.split("/")[0]))
    return way if any(k in way and s["plan"]["steps"][k]["repeat"] for k in new) else way.union(*(lineage(s, k) for k in new))


def tests(s, steps):
    """The ordered tests among these steps of which was written down before they ran what of the answer hangs on them, and by which rule. The judge alone hears
    them, unless their two calculations differ."""
    return [k for k in steps if s["plan"]["steps"][k]["addresses"] and s["plan"]["steps"][k].get("decides") and not (s["work"][k].get("comparison") or {}).get("differences")]


def turned_down(s):
    """The first part of a large request that the judge refused for good, as long as nobody has asked for it again (graph.go_on)."""
    x = s.get("refused") or {}
    left = {n: text for n, text in x.get("files", {}).items() if n not in s["contract"]["deliverables"]}
    return dict(x, files=left) if left else {}


def taken(s, key, *status):
    """Has a corrected step taken the place of this one? It is of the same kind and writes the same files out of inputs with the same names, on an order
    about this step or replacing its files in a revision."""
    steps, form = s["plan"]["steps"], lambda x: (x["kind"], sorted(x["inputs"]), sorted(x["run"]["outputs"]))
    replacements = {new.partition("/")[0] for row in s.get("revisions", ()) for old, new in row.get("instead", {}).items() if old.partition("/")[0] == key}
    return any(k != key and form(x) == form(steps[key]) and (not status or s["work"][k]["status"] in status)
               and (k in replacements or any(s["duties"].get(d, {}).get("target") == key for d in x["addresses"])) for k, x in steps.items())


def unordered(s):
    """Once an answer is out, the judge decides what still begins: a check that no asked file waits for, that nobody has begun and that answers no order.
    The tests of an idea go on, step by step, on their evaluator's word."""
    way = needed(s).union(*(lineage(s, k) for k, x in s["plan"]["steps"].items() if x["addresses"])) if ordinary(s) and s["releases"] and not s.get("proposals") else s["work"]
    return {k for k in s["work"] if k not in way and not begun(s, k)}


def apply(s, archive, key, receipt):
    """Local scientific acceptance still needs a reader. Record exactly what can be used."""
    w = s["work"][key]
    step = s["plan"]["steps"][key]
    w.update(status="applied", finding=receipt)
    w.pop("why", None)  # an earlier failure of this step no longer describes it
    for duty, d in s["duties"].items():
        if d["kind"] == "omission" and d["target"] == key and d["basis"] == w["basis"]:
            d.update(status="resolved", restored_by=w["arms"]["producer"]["id"])
        # An order about the text ends with its author's own answer. Without one, or without a place that shows it, it stays open: the judge hears it.
        said = w["code"].get("producer", {}).get("orders", {}).get(duty)
        reply = f" The author of {key} says: {said['did']}"+f" ({said['file']}: {said['words']})"*bool(said["file"]) if said else ""
        if d["kind"] == "wording" and said:
            d["said"] = reply
            if said["file"] and (d["target"] not in {"study", "release"} or key in writers(s)):
                d.update(status="resolved", reason=reply.strip())
        if w.get("redrawn") and d["status"]=="limited":
            continue
        if (duty in step["addresses"] or duty in w.get("owed", []) or
                (d["kind"] == "evidence" and d["target"] == key and d["status"] not in {"resolved","limited"})):
            # A measurement is offered for judgment, never credited for echoing a question.
            author, files = (w["arms"]["producer"][x] for x in ("id", "outputs"))
            for a in d["answers"]:  # The step was made again: what it gave before must not pass for current.
                if a["author"] != author and (fx := s["effects"].get(a["author"], {}).get("body", {})).get("target") == key and fx["kind"] != "actor":
                    a.update(evidence=[], replaced="by a new calculation")
            # An operation can provide evidence without implementing a new request. Preserve this distinction through the reader.
            assigned = duty in {*step["addresses"], *w.get("owed", []), *w["code"].get("producer", {}).get("received", [])}
            board.answer(s, duty, author, f"Inspect reports.{key}.producer in {list(files)} and its comparison before ruling."+reply,
                         list(files.values()), experiment=key if assigned else None)


def checkin(s, accepted=False):
    """A short proposal for the owner, or the plan now in use. Exact code stays inspectable in the draft."""
    if s["phase"] == "early" and not accepted:
        from .early import card
        return card(s)
    d, c = s.get("draft"), s["contract"]
    if accepted:
        d = dict(id=s["revision"], plan=s["plan"], review=s.get("plan_review"))
    p = d["plan"]
    steps = {k:dict(question=v["question"], depends_on=list(v["inputs"].values()),
                    tool=v["run"]["tool"], alternative=(v.get("repeat") or {}).get("alternative"),
                    stage=v["stage"]) for k,v in p["steps"].items()}
    review = d.get("prerequisite") or d.get("review") or {}
    return dict(point="plan", basis=d["id"], question=c["question"], **({"refused": no} if (no := turned_down(s)) else {}), rationale=p["rationale"], summary=p.get("summary"), steps=steps,
                **{k:p[k] for k in ("early",) if k in p}, figures={n:c["sources"][n] for n in c.get("figures",[])},
                **({"ideas":[dict(r["proposal"], part=r.get("part"), published=r.get("published")) for r in s["proposals"]]} if s.get("proposals") else {}),
                **({"first_reading":intake.view(s, d["id"])} if s.get("frame") else {}), premises=p["premises"], outputs=c["deliverables"], audience=c["audience"],
                review=review.get("decision"), expertise=s.get("expertise",{}),
                open_questions={k:d["request"] for k,d in board.unresolved(s,set(steps)|{"study","release"}).items()},
                choices=["approve","request_changes"])


def before_redraw(work):
    """Each step whose figure went back, as a reviewer saw it."""
    return {k: dict(w, status="applied", arms=w["redrawn"]) for k, w in work.items() if w and isinstance(w.get("redrawn"), dict)}  # an older study kept only a digest


def attempts(s):
    """Every commissioned plan with the work done under it, newest first."""
    for i, row in reversed(list(enumerate(s["revisions"]))):
        later = {r["id"] for r in s["revisions"][i:]}
        work = {k: next((h["work"] for h in s["history"] if h["target"]==k and h["revision"] in later), s["work"].get(k))
                for k in row["order"]}
        yield row, work
        if before := before_redraw(work):
            yield row, work | before


def behind(s, edition):
    """The plan and the work that made this edition, also while a step of it is done again."""
    files = edition.get("measured", edition["files"])
    def fits(found):
        row, work = found
        made = lambda ref: ((work.get(ref.partition("/")[0]) or {}).get("arms", {}).get("producer") or {}).get("outputs", {}).get(ref.partition("/")[2])
        return sum(made(ref) == files.get(n) for n, ref in products(dict(s, plan=row["plan"], access=edition["access"])).items())
    row, work = max(((r, w) for r, w in attempts(s) if r["id"] == edition["revision"]), key=fits)
    for k in {*edition.get("lineage", ()), *edition.get("support", ())} & work.keys():
        if (w := work[k]) and "outputs" not in w["arms"].get("producer", {}):  # its program is written or run again: here it stands with the results it had
            had = {fx["body"]["role"]: dict(id=i, outputs=fx["receipt"]["outputs"]) for i, fx in s["effects"].items()
                   if fx["body"]["target"] == k and fx["body"]["kind"] == "run" and fx["status"] == "returned"}
            work = work | {k: dict(w, status="applied", arms=w["arms"] | had)}
    return row, work


def unclear(x):
    """The asked files that may hold a value the two calculations differ on, and in which nobody can look for it by its name."""
    return [n for n in x.get("may_use", ()) if not n.endswith(".json")]


def verdict(w, name):
    """What the comparison of a step says about one asked file, once both of its calculations are back."""
    if not (found := w.get("comparison")):
        return ", which could not be compared" if w["status"]=="failed" else ", not compared yet"
    on = found["differences"]
    if on and on[0]["left"]=="its result is used":
        return f", not compared: {on[0]['reason']}"
    here = [x["path"] for x in on if name in x.get("asked",[name])]
    near = [x["path"] for x in on if name in unclear(x)]
    return (f", which disagree on {some(here or near, 5)}" + (not here)*", from which it may be calculated" if here or near else
            ", which agree" + bool(on)*f" on it and disagree on {some((x['path'] for x in on), 5)}")


def drawn(s, row, work):
    """What one commissioned plan has made: the asked files under their names, and the numbers behind those still missing."""
    plan, refs = row["plan"], row["plan"]["products"]
    # Newer files replace older ones of the same calculator. What only an earlier run wrote is kept, and a run that failed lends what nobody else has.
    made, ends, source = {}, {}, {}
    for k, w in work.items():
        tried = [(r, s["effects"][a["id"]]) for x in ("reruns", "incomplete", "missing", "arms") for r, a in (w or {}).get(x, {}).items() if "id" in a]
        for status in ("failed", "returned"):
            for role, fx in tried:
                if fx["status"]==status and (wrote := fx["receipt"].get("outputs")):
                    made.setdefault(k,{}).setdefault(role,{}).update(wrote)
                    source.update({(k,role,n): fx for n in wrote})
                    ends.setdefault(k,{})[role] = fx
    pairs = {k for k, x in ends.items() if len(x)==2 and all(fx["status"]=="returned" for fx in x.values())}
    files, standing, split, notes, whole = {}, {}, [], [], 0
    for name, ref in refs.items():
        k, _, field = ref.partition("/")
        if h := made.get(k,{}).get("producer",{}).get(field):
            files[name], fx = h, source[k,"producer",field]
            whole += fx["status"]=="returned"
            standing[name] = ("written by a run that did not finish" if fx["status"]=="failed" else
                              ("measured by both calculations"+verdict(work[k], name) if k in pairs else "measured by one calculation") +
                              ", from an earlier run than the newest"*(fx is not ends[k]["producer"]))
    pending, behind = refs.keys()-files.keys(), lineage(dict(s,**row))
    sound = whole and sum(work[refs[n].partition("/")[0]]["status"] not in {"disputed","failed"} for n in files)
    # Older plans have no nominal map. Follow their product inputs to the repeated reports.
    nominal = {n:path[-1] for n,path in plan.get("nominal",{}).items() if n in pending}
    targets = set(nominal.values()) | {refs[n].partition("/")[0] for n in pending} if nominal else behind
    for k,out in made.items():
        # Both reports go along when they differ on what was asked, or on what the asked files are made from.
        own = any(r.startswith(k+"/") for r in refs.values())
        disputed = work[k]["status"]=="disputed" and (pending or k in behind) or k in pairs and k in behind and any(
            x["left"]!="its result is used" and (x.get("asked", True) or not own or unclear(x)) for x in (work[k].get("comparison") or {}).get("differences", ()))
        repeat = plan["steps"][k]["repeat"]
        if not out or not disputed and not (pending and k in targets and repeat):
            continue
        if disputed:
            split.append(k)
        else:
            why = "the other calculation did not finish" if k not in pairs else "compared" if work[k]["status"]=="applied" else "not compared"
            notes.append(f" {k} ({', '.join(out)}), {why}.")
        files.update({f"{k}-{r}-{n}":h for r,x in out.items() for n,h in x.items()
                      if disputed or n==repeat["report"] or nominal.get(n)==k or f"{k}/{n}" in refs.values()})
    if not files and (k := next((k for k in reversed(row["order"]) if made.get(k)), None)):
        # Nothing the person asked for is ready. The last finished step still holds numbers.
        files = {f"{k}-{n}":h for n,h in next(iter(made[k].values())).items()}
    return dict(revision=row["id"], files=files, rank=(whole,sound,len(standing),bool(files)), standing=standing, split=split, notes="".join(notes))


def best(s):
    """The newest of the most complete sets of the asked files, with the review that saw these files. Plans are never mixed."""
    rows = [(r, w, drawn(s,r,w)) for r,w in attempts(s)]
    row, work, kept = max(rows, key=lambda x: (not rejected(s,x[0]), x[2]["rank"]),
                          default=({}, {}, dict(revision=s.get("revision"), files={}, standing={}, split=[], notes="")))
    refs = row["plan"]["products"] if row else {}
    mine = {n:kept["files"][n] for n in kept["standing"]}
    candidate = s.get("candidate") or {}
    for x in (s.get("selected"), s.get("accepted"), candidate if candidate.get("reviewed") else None):
        if x and x["id"] not in s.get("refuted",{}) and mine and len(mine)==len(refs) and mine.items() <= x.get("measured", x["files"]).items():
            return dict(kept, files=x["files"] | ({} if "measured" in x else x.get("edited", {})), standing=dict.fromkeys(x["files"], "accepted"), review=x.get("decision"), accepted=True)
    review = next((r for r in reversed(s["reviews"]) if r["address"].startswith(("decision/","result/"))), None)
    issued = s["effects"].get(review["actor"],{}).get("issued", float("inf")) if review else 0
    # A review can only describe files already complete when it was requested.
    seen = review and len(mine)==len(refs) and all(s["effects"].get(a["id"],{}).get("closed",0)<=issued
                                                   for r in refs.values() for a in work[r.split("/")[0]]["arms"].values())
    if seen:
        kept["standing"] = {n:x+", judged and not accepted" for n,x in kept["standing"].items()}
    return dict(kept, files=delivery.form(s, kept["files"]), review=review, seen=seen, accepted=False, wrong=rejected(s,row) if row else None)


def handover(s, kept, end):
    """What a person must know about a result that no reviewer released."""
    no = s.get("negative", {}) if s["phase"]=="unsupported" else {}
    review = no if "decision" in no else no.get("objection", kept["review"])  # the "no" itself, where a reviewer said it
    d, split = (review or {}).get("decision", {}), kept.get("split")
    by = s["effects"].get((review or {}).get("actor"),{}).get("actor","reviewer")
    asked = s["effects"].get((review or {}).get("actor"),{}).get("issued") if kept.get("seen") else None
    if kept.get("wrong"):
        label = f"NOT RELEASED. The evidence was shown wrong: {kept['wrong']}"
    elif d.get("action")=="unsupported":
        label = f"NOT RELEASED. The {by} judged that the claim is not supported."
    elif split and not kept["accepted"]:
        label = f"NOT RELEASED. The two calculations of {', '.join(split)} disagree."
    elif not kept["files"]:
        label = "NO FILES YET. No calculation has finished."
    elif kept["accepted"] and s.get("selected") and kept["files"]==s["selected"]["files"]:
        label = "RELEASED. These are the files of the accepted edition."
        if against := s["selected"].get("challenged"):
            label += f" A later finding speaks against them: {against['claim']}"
    elif kept["accepted"] and end:
        label = "NOT RELEASED. A reviewer accepted this result, but the study ended before its delivery was confirmed."
    elif kept["accepted"]:
        label = "NOT RELEASED YET. A reviewer accepted this result and its delivery is being checked."
    elif review and kept["seen"]:
        label = f'NOT ACCEPTED BY REVIEW. The last review ({by}) decided "{d["action"]}".'
    else:
        label = "NOT ACCEPTED BY REVIEW. No reviewer has judged this result." + (
            f' The last review ({by}) decided "{d["action"]}" about earlier files.' if review else "")
    objections = [*(q for qs in d.get("questions",{}).values() for q in qs), *(f"{n}: {x}" for n,x in d.get("redraw",{}).items()),
                  *(x for xs in d.get("wording",{}).values() for x in xs),
                  *(r["reason"] for r in d.get("rulings",{}).values() if r["action"]=="redirect")]
    if review and not objections and not kept["accepted"]:
        objections = [d["discriminator"]]
    plan, now = (s.get("draft") or s)["plan"]["steps"], s["work"]
    held = [f"{k}: {h['reason']}" for k,h in s["holds"].items()]
    said = s["overrides"].get("closing/"+s.get("closing", {}).get("basis", ""), {}).get("decision")
    return dict(finding=said and dict(claim=said["inference"]["claim"], trust=said["inference"]["because"], missing=said["limitation"], next=said["discriminator"]), label=label+kept["notes"]+"".join(f" Held, {x}." for x in held), ended=end and end["problem"], objections=objections,
                review=dict(by=by, decision=d["action"], claim=d["inference"]["claim"], because=d["inference"]["because"],
                            limitation=d["limitation"], earlier=kept.get("seen") is False) if review else None,
                running=[f"{f['actor']} on {f['body']['target']}" for f in s["effects"].values() if f["status"] in {"issued","unknown"}],
                unfinished={k:v["question"] for k,v in plan.items()
                            if now.get(k,{}).get("status")!="applied" or v!=s["plan"]["steps"].get(k)},
                unreviewed=[k for k in s["order"] if asked and now[k]["status"]=="applied" and
                            max(s["effects"].get(a["id"],{}).get("closed",0) for a in now[k]["arms"].values()) > asked])


def provisional(s):
    """The best files there are at this moment, with what they are and what is missing. Never an additional release path.

    Once a study has ended without a release, this is what the person receives, with the last review's objections.
    """
    if s["access"] != "expected" or s["grants"] or s.get("confirmation_grant"):
        raise ValueError("protected data were opened in this study, so its files need the ordinary release decision")
    from .progress import ended
    if not s.get("plan"):  # nothing has run yet
        plan = (s.get("draft") or {}).get("plan") or dict(steps={}, products={})
        s = dict(s, plan=plan, order=[], revision=(s.get("draft") or {}).get("id"))
    kept, end = best(s), ended(s, time.time())
    return dict(status="provisional", study=s["id"], revision=kept["revision"], phase=s["phase"],
                seq=s["seq"], files=kept["files"], standing=kept["standing"], pending=sorted(s["contract"]["deliverables"].keys()-kept["files"].keys()),
                **handover(s, kept, end),
                stopped=s["stopped"], concerns={k:d["request"] for k,d in board.unresolved(s).items()},
                limitation="A draft. "+("" if kept["accepted"] else "Its review is not complete. ")+"Only read gives a released edition.")


def unaccepted(s):
    """The measured result of a study that ended without a release, or what was finished of the rest of a request whose first answer is out. Otherwise None."""
    from .progress import ended, over
    try:
        if s.get("selected") and over(s, time.time()):
            asked = {n: ref for n, ref in {**s["plan"].get("later", {}), **s["plan"]["products"]}.items() if n not in s["selected"]["files"]}
            draw = asked and drawn(s, dict(s["revisions"][-1], plan=dict(s["plan"], products=asked)), s["work"])
            if not draw or not (rest := sorted(draw["standing"])):
                return None
            m = provisional(s)
            return dict(m, files=draw["files"], standing=draw["standing"], revision=draw["revision"], rest=rest, unreviewed=[], pending=sorted(asked.keys()-draw["files"].keys()), ended="The study ended before a judge had accepted them",
                        **(dict(label="NOT ACCEPTED BY REVIEW. No reviewer has judged these files.", review=m["review"] and dict(m["review"], earlier=True)) if m["label"].startswith("RELEASED") else {}))
        return provisional(s) if (s.get("plan") or s.get("draft")) and ended(s, time.time()) else None
    except ValueError:
        return None  # protected data were opened


def status(s):
    if not s:
        return {"phase": "new"}
    product = s.get("selected")
    from .hall import told
    from .progress import incidents, flow, outcomes, sentence
    from .page import folder
    now = time.time()
    alerts = incidents(s,now)
    current = flow(s,now,alerts)
    if current["owner"] == "custodian" and current["state"] == "blocked":
        product = None
    left = unaccepted(s)
    # The person acts where the record names the operator, or a coordinator the site does not have.
    person = lambda x: dict(x, owner="physicist") if x["owner"] == "operator" or x["owner"] == "coordinator" and "coordinator" not in s["models"] else x
    tokens = sum((Counter(fx.get("receipt", {}).get("tokens", {})) for fx in s["effects"].values()), Counter(s.get("aside", {})))
    price = tokens.pop("usd", None)  # stated by Claude's program alone
    return dict(now=sentence(s, person(current)), study=s["id"], seq=s["seq"], tokens=dict(tokens), **({"usd": round(price, 2)} if price else {}), phase="copying" if current["state"]=="copying" else s["phase"], revision=s.get("revision"),
                **({"unaccepted":dict({k:left[k] for k in ("finding","label","ended","review","objections","running","unfinished","unreviewed")},
                    files=sorted(left["files"]), fetch=f"Use checkin for the page and files in {folder(left)}/." if left.get("rest") else "Use checkin for a page or provisional for a copy.")} if left else {}),
                outputs=outcomes(s,current),flow=person(current),incidents=alerts,checkin=checkin(s) if s["phase"] in {"checkin","early"} else None,
                access=s["access"], latest=product["id"] if product else None, figures=s.get("figures",{}),
                work={k: w["status"] for k, w in s["work"].items()}, stopped=s["stopped"],
                **({"hours_used": round((now-s["created"])/3600, 2), "hours_left": round((stop-now)/3600, 2)} if (stop := s["contract"].get("deadline")) else {}),
                calls=s["calls"], remaining_calls=max(0, replies(s)), **({"coordinator": s["steer"]} if s.get("steer") else {}), **({"watched": seen} if (seen := told(s)) else {}),
                notices=[person(n) for n in board.investigate(s, time.time())])

"""One LangGraph, one transition owner. A wake never waits for a process or another agent."""

import json, re, time
from contextlib import suppress
from copy import deepcopy
from typing import TypedDict

from langgraph.graph import StateGraph, START, END

from . import account, board, bindings as b, delivery, early, exhibits, hearing, intake, lookup, page, paper, repair, research
from .archive import digest, encode
from .bridge import CALCULATORS, silent, given, CLOSING, allowance, issue, refusing, solicit, standing, preview, consultations, reviewed, issued_context, turn_seconds, unseen, used, writing_seconds
from .comparison import AGREES, compare, absent, named, outcome, repeat_view, spread, unplanned, values
from .events import Refused, receive, approve
from .knowledge import wording
from .review import DATA, TEXTS, Code, Critique, MethodReview, Review, Service, Steer, Unsaid, verify, weighed
from .spec import Change, Contract, Plan, Revision, Operation, alike, fingerprint, shown


METHOD_STAGES = {"method","prerequisite"}
TERMS = ("fields", "rtol", "atol", "tolerances", "same_events")  # how two results are compared, not what either calculates

# Every state stands here once. What runs first in it. Whom it waits for, and the word the status shows. The endings.
FIRST = {"intake":["asked"], "design":["framed","planning","revision"], "experiment":["research_revision"],
         "prospective":["sealed"], "commission":["approved"], "measure":["active"], "supplement":["supplement"],
         "release":["releasing"], "write":["writing"], "judge":["refereed"]}
WAITS = {"collecting": ("host", "fetching the named sources"),
         "setting": ("host", "setting the paper"),
         "checkin": ("physicist", "read its plan and answer"),
         "early": ("physicist", "look at its first figure and answer"),
         "awaiting_confirmation": ("custodian", "authorize frozen comparison")}
ENDS = {"delivered", "unsupported", "unfinished"}
TRIED = ("accepted", "corrected", "earlier", "unproductive")  # what was tried to correct an answer: over as soon as one is out
KEPT = 8  # model calls for two reviews, one correction and the decisions
MOST = 30  # rows of was and is in a message, the farthest first
_capped = lambda rows: rows[:MOST]+[f"and {len(rows)-MOST} more"]*(len(rows) > MOST)
_middle = lambda text, most=4000: text if len(text) <= most else f"{text[:most//2]}\n[{len(text)-most} characters left out]\n{text[-most//2:]}"
SHARE = 40  # new sentences of a judge for one reader: of ten who had 46 to 110, those with fewer than 50 caught three of four known mistakes, those with more than 90 one of four
NO_MORE, SETTLED = "Not tested: the added work ended without a result.", "Not tested: this answer had its one round of further work already."
OPENED = "Not tested: nothing is calculated or drawn again on data that were opened."
STEP = {state: step for step, states in FIRST.items() for state in states} | dict.fromkeys([*WAITS, *ENDS])


Turn = TypedDict("Turn", dict(state=dict, event=dict, now=float, issued=list, log=list, route=str), total=False)


def occupied(s, program, aside=("delivery", "closing")):
    """How many programs, or how many model turns, are under way. They are counted apart: neither waits for the other to end."""
    return sum((x["body"]["kind"] == "run") == program for x in s["effects"].values() if x["status"] in {"issued", "unknown"} and x["body"]["target"] not in aside)


def watch(t, archive=None):
    s = t["state"]
    if t.get("event", {}).get("type") == "hall":  # a note in the record decides nothing and issues nothing
        return dict(t, route="rest")
    c = s["contract"]
    first = STEP[s["phase"]]  # a name that stands nowhere stops here
    s["expired"] = c["deadline"] is not None and t["now"] >= c["deadline"]
    # Wake the driver even if a slow pilot returns no receipts. Never bypass a human check-in.
    if c["deadline"] and c.get("figures") and c.get("early", True) and c["autonomy"]=="autonomous":
        alone = s["created"] + min((c["deadline"]-s["created"])/4, 4*3600)  # a longer study must not hold its main steps back longer
        s["early_until"] = alone if t["now"] < alone and not unsolved(s) & (early.steps(s) or set()) else 0
    due = last_word(s, t["now"])
    turns, programs = occupied(s, False), occupied(s, True)  # reading an answer back counts as a turn
    active = turns + programs
    # A person's redirect, the plan it makes and a person's question are read at once, even while other turns fill every place.
    heard = (s.get("repair") or {}).get("actor") == "physicist" or s.get("draft") and s.get("plan") or any(
        k.startswith("physicist-") for k in c.get("expertise", {}).keys() - s.get("expertise", {}).keys())
    # A colleague mostly waits for its model, so twice as many of them work as programs run.
    s["room"] = [max(int(bool(heard)), 2*c["parallel"] - turns), c["parallel"] - programs]
    try:
        b.authority(s, t["now"])
    except ValueError as exc:
        if "study" not in s["holds"]:
            board.block(s, "study", str(exc), "custodian")
    t["route"] = "rest"
    if s["requests"] and archive:
        delivery.look(t, archive)  # what it found is used at once, also for an answer that is out
    # A judge's reply that was finished in time counts, even if it is read a moment later.
    result = t.get("event", {}).get("result", {})
    judged = result.get("finished", t["now"]) < (c["deadline"] or float("inf")) and s["effects"].get(result.get("id"), {}).get("actor") in {"adjudicator", "meta"}
    ordered = any((s.get("paper") or {}).get(x) for x in ("reopened", "paused")) and not b.handing(s) and not judged and (s["expired"] or not s.get("accepted"))  # work for the paper is under way
    if ((s["phase"] in {"writing", "setting", "refereed"} or ordered) and s["paper"].get("made") and not s["stopped"]
            and (s["expired"] or t.get("event", {}).get("last") and not active)):
        return paper.leave(t, archive)
    if s["stopped"] or s["expired"] and not b.handing(s) and not judged or "study" in s["holds"]:  # an answer read back by then still goes out
        return t
    # Nobody is watching, and the machine lost a run or the reading back of an answer while others go on, or a colleague's turn ended without a
    # reply. Study.finish would try it again only once nothing runs. It gets that one attempt now, by the same event and the same count.
    # A program's own error first goes back to its author. Without an end time waiting costs nothing, and a person can mend the machine first.
    out = (s.get("accepted") or {}).get("status") == "delivered"
    for k, fx in s["effects"].items() if (active or out) and c["deadline"] and c["autonomy"] == "autonomous" else ():
        if fx["status"] == "failed" and (fx["receipt"].get("failure") == "environment" or fx["body"]["kind"] == "actor") and not b.repeated(s, fx):
            with suppress(Refused):  # it was replaced since, or its repair is under way
                receive(dict(t, event=dict(type="retry", id=k, reason="second attempt", unattended=True)), archive)
    last, status = t.get("event", {}).get("last") and not active, (s.get("candidate") or {}).get("status")
    if (s.get("accepted") and not judged and s["phase"] not in {*ENDS, "releasing"}
            and status != "staged" and (last or status != "failed")  # an edition that cannot be read back, twice, gives way to the one before it
            and not any(f["status"] in {"issued", "unknown"} and f["body"]["target"] == "release" for f in s["effects"].values())):
        # Nothing new can be accepted if not even one more decision fits. Release the accepted answer. If it is out already, nothing is waited for that could not
        # be reviewed any more: a job that never began kept the rest of a request waiting until the end, and no paper was written. And whoever reviews it
        # then may finish: only a typical turn counts, because the slowest one broke off reviews that were nearly done.
        back = s["phase"] == "active" and (s.get("candidate") or all(s["work"][k]["status"] == "applied" or "redrawn" in s["work"][k] or returned(s, k) for k in b.needed(s) if k in s["work"]))
        # The host sends a last wake when it would rest. The added work has then ended without a result, unless a person is still to answer.
        ended = last and s["phase"] not in WAITS and NO_MORE
        if (short := shortfall(s, t["now"], programs=0, turns=readers(s, s["accepted"]) if out and not back else 1, room=min if out else max) or ended) and no_more(t, short):
            return t
    if due and not s["last_word"] and no_more(t, "Not tested: the correction was not finished in time."):
        return t
    if s["phase"] in {"writing", "refereed"} and not s["expired"] and taken_in(t):
        return t
    # One planner writes at a time. No result critic is eligible on a draft.
    if s["phase"] in {"asked", "collecting", "setting", "writing", "refereed"}:  # these do not wait for the opinions
        if first and (s["phase"] == "asked" or s["selected"]):
            t["route"] = first
    elif c.get("expertise", {}).keys() - s.get("expertise", {}).keys() and not (b.handing(s) and s["candidate"].get("reader")):
        t["route"] = "consult"
    elif s["phase"] in {"framed", "revision"} and research.unexplored(s):
        t["route"] = "propose"
    elif first and (s["phase"] != "active" or s.get("work")):
        t["route"] = first
    return t


def consult(t, archive):
    """One requested opinion per domain on the initial question. No voting or replanning."""
    s = t["state"]
    c = s["contract"]
    done = s.setdefault("expertise", {})
    for field, question in c["expertise"].items():
        if field in done:
            continue
        # Give colleagues the same ordinary sources, never each other's advice.
        address = "consult/"+field
        if not s.get("plan") and (why := silent(s, s["requests"].get(address, {}))):  # the first plan waits for an opinion, not for one that does not come
            done[field] = dict(question=question, finding=f"No opinion came: {why}")
            continue
        subject = dict(specialty=field, inputs=preview(archive, s["ports"], c["sources"]),
                       **given(proposal=(s.get("draft") or s).get("plan")))  # a person can ask while the plan runs
        result = solicit(t,archive,address,"specialist","study",s["id"],Service,question,subject,[field] if field in s["methods"] else [],
                         0 if s.get("plan") else 900)  # the first plan waits for it
        if result:
            with refusing(s, address):
                done[field] = dict(question=question,actor=result[1],**Service.model_validate(result[0]).model_dump())
    # The opinion joins the work when it comes. Only the first plan waits for it.
    t["route"] = "watch" if len(done)==len(c["expertise"]) else s.get("plan") and STEP[s["phase"]] or "rest"
    return t


def design(t, archive):
    s = t["state"]
    c = s["contract"]
    latest = s.get("draft", {}).get("plan") or s.get("plan")
    basis = digest([s["id"], latest, s.get("repair")])
    packet = dict(inputs=preview(archive, s["ports"], c["sources"]), previous=latest,
                  failed=s.get("repair"), obligations=s["duties"])
    packet = given(account={k: account.of(s, k) for k, x in s.get("plan", {}).get("steps", {}).items() if x.get("account") and k in s.get("work", {})}) | packet
    packet |= given(first_reading=s.get("frame") and dict(intake.view(s), note=wording("planner: the frame's assumptions")),
                    expertise=s.get("expertise"), proposals=s.get("proposals"),
                    in_force={k: x for k in s["work"] if b.begun(s, k) and (x := s["plan"]["steps"][k]) != latest["steps"].get(k)},
                    research=s.get("proposals") and wording("planner: two proposals to design for")
                             + (" "+wording("planner: what later tests could add") if not b.strict(s) and c["level"] == "science" else ""))
    if not b.strict(s) and (back := given(results={k: preview(archive, files) for k, files in b.came_back(s).items()}, words=[said for *_, said in research.unheard(archive, s)])):
        packet["came_back"] = dict(note=wording("planner: what came back while the plan is changed"), **back)
    if c.get("figures") and c.get("early", True):
        packet["early"] = wording("planner: published figures are supplied")+(" "+wording("planner: a physicist waits for the early figure") if c["autonomy"] == "assisted" else "")
    result = solicit(t, archive, "plan/"+basis, "planner",
                     "study", basis, Change if latest else Plan,
                     wording("planner: the plan")+(" "+wording("planner: a plan is changed") if latest else "")+(" "+wording("planner: new ideas after failed ones") if research.refuted(s) else ""), packet)
    t["route"] = "rest"
    if result:
        # Kept with its reason. The planner is asked once more, and never twice for the same reason.
        with refusing(s, "plan/"+basis, 30000):
            proposed = Plan.model_validate(intake.carry(s, Change.model_validate(result[0]).apply_to(latest).model_dump() if latest else result[0]))
            unsaid = intake.decided(archive, s, proposed.premises)
            b.seal(s, proposed, result[1])
            # The planner's desk tries the plan first: it was sent out and its receipt is still missing. The planner hears the advice
            # there, once. The note in the archive says so when it submits again. A plan that has arrived goes on.
            spool, told = archive.root/"spool"/result[1], ["advice", result[1]]
            if (notes := proposed.advice(Contract.model_validate(c), ideas=bool(s.get("proposals")))+account.advice(proposed.model_dump(), s)+b.remade(s)+b.at_odds(archive, s)+[wording("planner: not the request's words", said=x) for x in unsaid]+[wording("planner: the first answer may come late", when=x) for x in [not s.get("plan") and paced(s, t["now"], s["draft"], .75)] if x]) and (spool/"sent").exists() and not (
                    (spool/"receipt.json").exists() or (archive.objects/digest(told)).exists()):
                archive.put(encode(told))
                raise ValueError(wording("planner: advice, given once", notes="\n- ".join(notes)))
            s.pop("repair", None)
            t["log"].append(["Q3–4", s["draft"]["id"]])
            t["route"] = "prospective"
    if t["route"] == "rest" and s.get("plan") and silent(s, s["requests"].get("plan/"+basis, {})):
        stay(t, basis)
    return t


def stay(t, basis):
    """No other plan comes. The one in force goes on, and what was found wrong with it waits for the critic of the answer."""
    s = t["state"]
    for found in filter(None, (s.get("draft", {}).get("found"), s.pop("repair", None))):
        early.corrected(t, dict(actor=s["id"], decision=dict(action="revise", questions={}, discriminator=found.get("request", "The plan was to be changed and stayed as it was"))) | found, basis, room=False)
    b.forget(s, "draft", "former_plan", "method_return")
    s["phase"], t["route"] = "active", "measure"


def assess(t, archive, stage, subject, basis, evidence, role, objective, methods=(), seconds=0):
    """Review only the actual frontier. The proposed action and its critique have separate authors."""
    s = t["state"]
    policy = s["contract"]["review"]
    address = stage+"/"+basis
    if address in s["overrides"]:
        return s["overrides"][address]
    # Use one evidence map for the reviewer, its citations and the stored digest.
    if "questions" not in evidence:
        evidence = dict(evidence, questions=board.unresolved(s, set(s["draft"]["order"]) | {"study", "release"})
                        if stage in METHOD_STAGES else board.unresolved(s, {subject, "study"}, aside=True))
    packet = dict(evidence=evidence, allowed_references=list(evidence),
                  recursive=policy=="full", stage=stage)
    schema = MethodReview if stage in METHOD_STAGES or role == "figure_reviewer" else Critique if role in {"critic", "proofreader", "evaluator"} else Review
    calculations = evidence.get("calculations")
    packet["instruction"] = " ".join(filter(None, [wording("every reviewer: how to review"), role == "critic" and wording("critic: questions and findings"),
        calculations and wording("every reviewer: calculations to cite", keys=", ".join("calculations."+k for k in calculations)),
        stage in METHOD_STAGES and wording("plan reviewers: only the plan's steps", steps=", ".join(evidence["plan"]["steps"])),
        evidence.get("second_answer") and wording("critic and judge: the first of two answers")]))
    response = solicit(t, archive, address, role, subject, basis, schema, objective, packet, list(methods), seconds)
    if not response:
        return None
    try:
        evidence, seen = reviewed(archive,s,response[1],evidence)
        review = verify(response[0], seen, recursive=policy=="full", bare=schema is not Review and "rejected" in s["requests"][address])
        if role != "adjudicator":  # only the judge's orders bind: what another reviewer orders is his request to that step
            for k, text in review.orders.items():
                review.questions.setdefault(k, []).append(text)
            review.orders = {}
        if strange := review.orders.keys() - (evidence["plan"]["steps"] if stage == "prerequisite" else {}).keys():
            raise ValueError(f"orders: only the judge of a plan writes them, for its steps by their exact names, and not for {sorted(strange)}. Everybody else asks in questions.")
        if response[1] in {e.get("actor") for e in evidence.values() if isinstance(e, dict)}:
            raise ValueError("the author cannot verify the same claim")
        decision = review.model_dump()
        gaps = []
        for read in (lambda: weighed(review, seen["questions"]), lambda: hearing.weigh(archive, seen, decision)) if schema is Review else ():
            try:
                read()
            except Unsaid as gap:
                gaps += [x for x in gap.args if untold(archive, s["requests"][address], response[1], x, (x+":").index(":"))]
        if gaps:
            raise ValueError("\n".join(gaps))
    except ValueError as err:
        k = board.ask(s, role, subject, str(err)[:4000], source=address, basis=basis, kind="review",material=False)
        s["requests"][address]["correction"] = k
        s["requests"][address]["failure"] = str(err)[:4000]
        return None
    record = dict(actor=response[1], address=address, decision=decision, evidence=digest(evidence),
                  **given(consultations=dict(consultations(s, response[1]))))
    row = s["requests"][address]
    if k := row.get("correction"):
        s["duties"][k].update(status="resolved", replacement=response[1])
        row.pop("failure",None)
    s["overrides"][address] = record
    s["reviews"].append(record)
    # A judge's request for a new experiment is part of the decision. It
    # must not count as a message arriving while that very decision was out.
    if stage in METHOD_STAGES or role in {"critic", "proofreader", "figure_reviewer"} and stage != "frame":
        questions(s, stage, basis, record)
    t["log"].append([stage, basis, review.action])
    return record


def questions(s, stage, basis, record):
    advice = record["decision"]
    requests = advice["questions"]
    # An invalid display target is still a finding. A result critic can
    # request evidence but cannot order a replacement.
    if (stage in METHOD_STAGES or stage == "result") and advice.get("redraw"):
        plan = s["draft"]["plan"] if stage in METHOD_STAGES else s["plan"]
        for name, instruction in advice["redraw"].items():
            step = display_target(plan, name)
            key = board.ask(s,"producer",step or "study", instruction if step else f"{name}: {instruction}",
                            source=record["actor"],basis=basis)
            s["duties"][key]["display"] = bool(step)
    wording = advice.get("wording", {})
    second = advice.get("second_look", {}).values()
    if (not any(requests.values()) and not any(wording.values()) and not advice.get("redraw") and not any(x["outcome"] == "withdrawn" for x in second)
            and (stage=="result" and advice["action"]!="proceed" or stage=="prerequisite"
                 and s.get("method_return") and advice["action"] in {"question","revise"})):
        requests = {"release":[advice["discriminator"]]}
    # A wording request needs no calculation and never reopens the plan. One on a plan goes to the author of the step, one on an answer with the text it is about.
    held = advice.get("earlier") and s.get("earlier") or s.get("candidate") or {}
    files = {} if stage in METHOD_STAGES else held.get("measured", held.get("files", {}))
    asked = [(target, entry, material) for rows, material in ((requests, True), (wording, False)) for target, entries in rows.items() for entry in entries]
    products = dict(b.asked(((s.get("draft") or {}) if stage in METHOD_STAGES else s).get("plan") or dict(products={})))
    looks = {(x["target"], x["remark"]): x["shown"] for x in second}
    for target, question, material in asked:
        look = looks.get((target, question))
        about = {n: h for n, h in files.items() if n == target} or {n: h for n, h in files.items() if n.endswith(".md")} or files
        steps = set(s.get("draft",{}).get("order",[])) if stage in METHOD_STAGES else set(s["work"])
        target = products[target].split("/")[0] if target in products else target  # a delivered file belongs to the step that writes it
        if target not in steps | {"release", "study"}:
            names = steps.intersection(target.split("."))
            target = next(iter(names)) if len(names)==1 else next(iter(steps)) if len(steps)==1 else "study"
        # Proceed authorizes the measurement. It does not dispose of the
        # critic's evidence requests. The later hearing must address them.
        # A result critic can raise a cross-cutting issue on a control
        # outside the numerical lineage. Tie it to this interpretation.
        if stage not in METHOD_STAGES and s.get("candidate") and target not in {"release", "study", *s["candidate"]["lineage"]}:
            question = f"{target}: {question}"
            target = "release"
        key = board.ask(s, "producer", target, question, source=record["actor"], basis=basis,
                        material=material, kind="evidence" if material else "wording")
        if look:  # for the judge, never for the author who gets the request
            s["duties"][key]["looked"] = look
        if not material:
            s["duties"][key]["about"] = about


def prospective(t, archive):
    s = t["state"]
    draft, c, held = s["draft"], s["contract"], s.get("frame")
    t["route"] = "rest"
    if held and (new := lookup.missing(draft["plan"], held.get("public", {}))) and (not c["deadline"] or c["deadline"]-t["now"] > 1800):
        # The paper that decides often comes with the plan, not with the request. What is public beside it lies there before the critic reads the plan.
        held.update(look=new, after=s["phase"])
        s.update(phase="collecting", wanted={})
        return t
    notes = Plan.model_validate(draft["plan"]).advice(Contract.model_validate(c), {k for k, w in s.get("work", {}).items() if w["status"] == "applied"}, bool(s.get("proposals"))) + account.advice(draft["plan"], s, shown=True) + b.at_odds(archive, s)
    old = s.get("plan", {}).get("steps", {})
    former = s.get("former_plan")
    changed = {k: {n: dict(before=old[k]["repeat"].get(n), now=x["repeat"].get(n)) for n in TERMS} for k, x in draft["plan"]["steps"].items()
               if x["repeat"] and (old.get(k) or {}).get("repeat") and any(old[k]["repeat"].get(n) != x["repeat"].get(n) for n in TERMS)}
    gone, tables = account.dropped(draft["plan"], s), account.left_open(draft["plan"], s)
    evidence = dict(**given(account={k: dict(account=draft["plan"]["steps"][k]["account"], marks=x+[f"An earlier plan had this open, and settled does not say what settled it: {y}" for y in gone.get(k, ())])
                                     for k, x in tables.items()}),
                    plan=dict(actor=draft["author"], **account.apart(draft["plan"], tables)),
                    sources=preview(archive, s["ports"], c["sources"]), request=c["question"],
                    **given(advice=notes + ([] if draft.get("origin") else b.remade(s)), former_plan=former,
                            frame=s.get("frame") and dict(actor=s["frame"]["author"], **intake.view(s)), expertise=s.get("expertise"),
                            consultations=dict(consultations(s, draft["author"])), proposals=s.get("proposals"), comparison_changed=changed))
    if c["level"] != "inspection":
        timed = "".join(" "+x for x in (wording("critic and adjudicator: a plan that is too long"), not s.get("plan") and paced(s, t["now"], draft)) if x) if c["deadline"] else ""
        record = assess(t, archive, "method", "study", draft["id"], evidence, "critic",
            wording("critic: the plan") + (" " + wording("critic: a changed comparison") if changed else "")
            + (" " + wording("critic: a step added to the plan") if draft.get("origin") else "")
            + (" " + wording("critic: a returned plan") if former else "")
            + (" " + wording("critic: a plan that reproduces a published figure") if any(map(shown, c["deliverables"].values())) else "")
            + (" " + wording("critic: a plan for two answers") if draft["plan"].get("later") else "")
            + timed)
        if not record:
            return t
        draft["review"] = record
        action = record["decision"]["action"]
        prior = s.get("method_return") or action == "unsupported" and shortfall(s, t["now"])  # a plan goes back once, if there is time
        # Planning has an end: after a sixth of the time, and never before an hour, the judge corrects a first plan. Settled when the critic's reply comes.
        late = action == "revise" and not s.get("plan") and draft.setdefault("late", bool(c["deadline"] and t["now"]-s["created"] > max(3600, (c["deadline"]-s["created"])/6)))
        second = prior or late
        # Do not let a request for data veto the experiment that would
        # supply it. Escalate a mixed or repeated veto, not every plan.
        if action in {"revise","unsupported"} and (
                record["decision"]["questions"] or second):
            evidence.update(critique=record, prior=prior)
            ruling = assess(t,archive,"prerequisite","study",draft["id"],evidence,"adjudicator",
                wording("adjudicator: after the critic objected to the plan") + " "
                + (wording("adjudicator: the plan has gone back once, rule for good") if prior else wording("adjudicator: planning is over") if late else wording("adjudicator: the plan can still go back"))
                + timed)
            if not ruling:
                return t
            draft["prerequisite"] = record = ruling
            action = ruling["decision"]["action"]
            if action != "unsupported" and (instruct(s, draft, ruling, second or action != "revise") or second):
                action = "question"  # the work starts with the judge's orders in hand. What he could not order stays open for the review of the answer
        if action in {"unsupported","revise"}:
            s["method_return"] = record
            if not (action == "unsupported" and prior):  # the first time, the plan goes back with the reason
                t["route"] = b.refer(s, draft, "Correct this prerequisite only: "+record["decision"]["inference"]["claim"], record)
            elif not no_more(t, "Not tested: the added test cannot be run. " + record["decision"]["inference"]["claim"]):
                s.setdefault("returned_plans", {})[draft["id"]] = record["address"]
                s["repair"] = record
                stay(t, draft["id"]) if s.get("plan") else b.end(s, record["decision"]["inference"]["claim"], **record)
            return t
        order_figures(s, draft["plan"], record["decision"].get("redraw", {}))
    admit(t)
    return t


def instruct(s, draft, ruling, last):
    """What the judge orders becomes part of the steps he names: in the protocol both calculators share, or in the question of a step measured once.
    If his last word finds a mistake and names no step, it goes to every one that is still to be calculated."""
    decision, steps, old = ruling["decision"], draft["plan"]["steps"], s.get("plan", {}).get("steps", {})
    orders = decision.get("orders") or dict.fromkeys((k for k in steps if last and decision["action"] == "revise" and steps[k] != old.get(k)), decision["inference"]["claim"])
    ops = {k: [op for op in (steps[k]["run"], (steps[k]["repeat"] or {}).get("run")) if op] for k in orders}
    # Nobody reads an order to a fixed command, programs for held data are frozen, and an added test never has a finished step measured again.
    barred = [k for k in orders if any(not op["author"] and (s["contract"].get("confirmation") or not op["program"]) for op in ops[k]) or draft.get("origin") and steps[k] == old.get(k)]
    begins = bool(orders) and (last or not barred)  # otherwise the plan goes back to its writer
    for k in orders.keys() - barred if begins else ():
        place, field = (steps[k]["repeat"], "protocol") if steps[k]["repeat"] else (steps[k], "question")
        # No line break in front: sealing strips it, and a finished step would count as another one.
        place[field] = "\n".join(filter(None, [place[field], wording("calculator: an order of the judge", order=orders[k])]))
        for op in ops[k]:
            op.update(program="", author=True)  # what was written came before the order
    if begins and barred:
        questions(s, "prerequisite", draft["id"], dict(ruling, decision=dict(decision, redraw={}, wording={}, questions={"release": [f"{', '.join(k for k in barred if orders[k] == x)}: {x}" for x in dict.fromkeys(orders[k] for k in barred)]})))
    return begins


def admit(t):
    """Commission a plan that has passed, or show it to the person who asked for check-ins."""
    s, draft = t["state"], t["state"]["draft"]
    # Asked in every mode, because it also records what changed for the early figure.
    if not early.agreed(s, draft["plan"]) and s["contract"]["autonomy"] == "assisted":
        s["phase"] = "checkin"
    else:
        approve(s, "plan", draft["id"], "mandate", draft["plan"]["rationale"])
        t["route"] = "commission"


def commission(t, archive):
    s = t["state"]
    b.commission(s)
    account.order(s)
    t["log"].append(["Q6–7", s["revision"]])
    if later := s["revisions"][-1].get("redraw"):
        s["challenge"].pop("redraw", None)
        forward(t, **later)
    return t


def former(s, archive, key, role):
    """The last program that the same side wrote for this step under an earlier plan, with its files. Its reply may have come while the plan was being changed."""
    rows = [r for a, r in s["requests"].items() if a.split("/", 3)[:2] == ["code", role] and r["target"] == key and r["basis"] != s["work"][key]["basis"] and r["turns"]]
    for r in sorted(rows, key=lambda r: -s["effects"][r["turns"][-1]]["issued"]):
        fx = s["effects"].get(r.get("waiting"), {})
        with suppress(ValueError):  # a question, or a reply that no run could use
            code = r.get("reply") or (archive.read(fx["receipt"]["outputs"]["reply.json"]) if fx.get("status") == "returned" else (r.get("rejected") or [{}])[-1].get("reply"))
            code = Code.model_validate(code)
            took, files = used(archive, s, r, code)  # a file it took from another step may have been corrected since. The present one lies where that one lay
            return dict({"program.py": archive.put(code.program.encode())}, files={n: h for n, h in files.items() if n not in {x["name"] for x in took.values()}},
                        approach=code.approach, limits=code.limits, **given(plan_is_wrong=code.plan_is_wrong, numbers_from=sorted(ref for ref, x in took.items() if x.get("typed"))))


def generate(t, archive, key, role, spec, inputs, again=False):
    s = t["state"]
    w = s["work"][key]
    step = s["plan"]["steps"][key]
    orders = s.get("redraws", {}).get(digest(step))
    if not spec["author"] and not orders:
        return spec
    if role not in w["code"] or again or goes_on(s, key, role, w, t["now"]):
        # Whoever draws a figure did not make the measurement. A table, histogram file, program or report without a figure needs a calculator.
        kinds = {n.rpartition(".")[2].lower() for n in spec["outputs"]}
        draws = (step["kind"] == "present" and not step["repeat"] and not kinds & {"py", "ipynb", "sh"}
                 and bool(kinds & {"png", "svg", "jpg", "jpeg", "eps"} or "pdf" in kinds and "plots" in step["methods"]))
        # A figure maker cannot calculate: an order for the whole study waits for a calculator, the critic or the judge.
        scope = {key} if draws else {key, "study"}
        tells = key in b.writers(s) and (not draws or "md" in kinds)
        # Remarks on the text go to who can still write it: those on the plan that went to work, and for a redrawn figure those on its caption.
        plans = {r["id"] for r in s["revisions"]}
        obligations = {k:d["request"] for k,d in s["duties"].items() if orders and d["kind"]=="wording" and d["target"]==key
                       or d["status"] not in {"resolved","limited"} and (d["target"] in scope or k in step["addresses"] or tells and d["kind"]=="wording" and d["target"] in {"release", "study"})
                       and (d["kind"]=="evidence" or d["kind"]=="wording" and d["basis"] in plans)}
        packet = dict(obligations=obligations, inputs=preview(archive, inputs), outputs=spec["outputs"], args=spec["args"],
                      purpose=step["kind"], tool=spec["tool"], basis=step["question"],
                      seconds=allowance(s, spec, t["now"], role))
        ran = [(fx["issued"], fx["body"]["attempt"], k) for k, fx in s["effects"].items() if fx["body"]["kind"] == "run"
               and (fx["body"]["target"], fx["body"]["role"]) == (key, role)]
        if role == "producer":  # what was ruled already, and whose each value is that the plan takes for granted, for who calculates with it and who writes of it
            packet |= given(ruled=hearing.rulings(s, key), assumptions=[{k: p[k] for k in ("assumption", "alternative", "origin", "words") if k in p} for p in s["plan"].get("premises", []) if p.get("origin")])
        if ran and not s.get("confirmation_grant") and (not (orders or draws) or w["attempts"].get(role) or (last := s["effects"][max(ran)[2]])["status"] == "failed" or last.get("receipt", {}).get("missing")):
            packet["last_run"] = max(ran)[2]  # a session shows its author the files this run left. One without its end is being stopped: the plan changed under it
        if not orders and (before := former(s, archive, key, role)):
            packet["former"] = before  # a session shows its author the files; the other side never hears of them
            last = next((h["work"]["inputs"] for h in reversed(s["history"]) if h["target"] == key and h["work"].get("inputs")), {})
            packet |= given(changed_inputs=_capped(delivery.changed(archive, last, inputs)))
        if orders:
            packet["basis"] += "\nCorrect the rendering: "+"\n".join(orders)
            if before := w.get("redrawn", {}).get(role, spec)["program"]:
                packet["prior_renderer"] = before
        if role == "producer" and (key in b.writers(s) or any(n.endswith(".md") for n in spec["outputs"])):
            packet |= given(other_calculations_of_the_study={k: x for k in s["work"] if k not in b.lineage(s, key) and (x := calculations(s, k))})
        if table := step.get("account"):  # first of all it reads what enters its number
            packet = dict(account={key: dict(account=table if role == "producer" else account.blind(table))}) | packet
        # Do not pass the other arm's program, result, directional answer or dispute.
        if step["repeat"]:
            packet["compare"] = step["repeat"]["fields"]
            packet["report"] = step["repeat"]["report"]
            packet["protocol"] = step["repeat"].get("protocol")
            if role == "independent":
                # A prospective critique may already predict a sign or magnitude.
                # Share the measured quantity and sources, never that prediction.
                packet.pop("obligations")
                # An authored Python repeat reads its files by declared name.
                # It needs no flags chosen by someone who has seen the result.
                packet["args"] = []
                # What the plan marks as the published answer stays with the first calculator and the readers.
                if table and packet["protocol"]:
                    packet["protocol"] = account.withheld(packet["protocol"], table)
                # What sets this calculation apart from the first one. The planner writes it in this field of the plan.
                packet["alternative"] = account.withheld(step["repeat"]["alternative"], table) if table else step["repeat"]["alternative"]
                # Revised questions are written by an actor who saw the
                # disagreement. Reconstruct from the original scientific brief.
                packet["basis"] = s["contract"]["question"]
        # Whoever writes the report says how well the two calculations behind it agree.
        elif step["kind"] == "present" and (checks := {k: c for k in b.lineage(s, key) if (c := s["work"].get(k, {}).get("comparison", {}))
                                                       and (c.get("differences") or c.get("reservations") or c.get("unplanned", {}).get("differ"))}):
            packet["checks"] = checks
        addr = "code/"+role+"/"+w["basis"]+"/"+key
        if step["repeat"]:
            # A later plan can quote the comparison. Keep the same wording on subsequent turns.
            row, words = s["requests"].get(addr, {}), {}
            if any(h["target"] == key for h in s["history"]):
                words = {n: packet[n] for n in ("basis",)*(role == "producer")+("protocol", "alternative") if n not in w.get("brief", {}).get(role, {}) and packet.get(n)}
            if "correction" in row:
                words["correction"] = row.pop("correction")
            if words:
                clean, _ = repair.withheld(archive, s, words, role, key)
                if "correction" in clean:
                    row["failure"] = clean.pop("correction")
                if clean:
                    w.setdefault("brief", {}).setdefault(role, {}).update(clean)
            packet.update(w.get("brief", {}).get(role, {}))
        assignment = "\n\n".join([packet["basis"], *(wording("calculator: a file as it went out", file=n) for n, h in inputs.items() if h != w["inputs"][n])])
        if step["repeat"]:
            # The contract explains the study. This assignment can ask for a different
            # diagnostic from the public product, on a different population.
            # Who makes it reads the step first: a repeat of ten points was taken for the whole of 52.
            report = wording("calculator: a repeat step must write its report", report=packet["report"], fields=str(packet["compare"]), protocol=packet["protocol"] or "")
            if role == "independent":
                report += " " + wording("second calculator: how it differs from the first", alternative=packet["alternative"])
            assignment = f"{report} Study context: {assignment}" if role == "independent" else f"{assignment}\n\n" + wording("calculator: a second calculation repeats this step", report=report)
        writer = "illustrator" if role == "producer" and draws else role
        draft = solicit(t, archive, addr, writer, key, w["basis"], Code,
                         (wording("calculator: the plan changed this step")+"\n\n" if "former" in packet else "")+(wording("calculator: what was ruled on it")+"\n\n" if "ruled" in packet else "")+assignment+" "+wording("calculator: write the program"), packet,
                         step["methods"])
        if not draft:
            return None
        took = None
        with refusing(s, addr):
            code = Code.model_validate(draft[0])
            took, code.files = used(archive, s, s["requests"][addr], code, {n: h for n, h in w["inputs"].items() if n in inputs}, w.get("took", {}).get(role))
            # A requested program may be a file its author made: the one that program.py starts.
            if taken := code.files.keys() & {*inputs, *(n for n in spec["outputs"] if not n.endswith(".py")), "program.py", "stdout.log", "stderr.log"}:
                raise ValueError(f"files: an input or output already has the name {sorted(taken)}")
            # A session stores each named file and passes its digest. archive.get refuses anything else.
            if any(h in {s["contract"].get("confirmation"), *(s["contract"].get("disclosure") or {}).values()} or not archive.get(h) for h in code.files.values()):
                raise ValueError("files: held data cannot come from a worker")
            asked = {k: d["request"] for k, d in s["duties"].items()} | (account.to_read(table) if table and role == "independent" else {})
            done = {k: dict(order=asked[k], **x.model_dump()) for k, x in code.orders.items() if k in asked}
            w["code"][role] = dict(actor=draft[1], **code.model_dump(exclude={"orders"}), **given(orders=done))
        if took is None or role not in w["code"]:  # the reply cannot be used. An earlier program stays while its author corrects it
            return None
        if role == "producer" and draft[1] in s["effects"]:
            w["code"][role]["received"] = list(issued_context(archive,s,draft[1])["subject"]["obligations"])
        if took and b.adopt(s, key, role, took):
            t["route"] = "measure"  # the next pass lays the file beside the program
            return None
        if goes_on(s, key, role, w, t["now"]):
            t["route"] = "measure"  # the next pass asks him
            return None
    return {**spec, "program": w["code"][role]["program"], "author": False,
            "args": [] if role=="independent" else spec["args"]}


# How a program ends that a signal, the disk or an input/output error stopped. A shell adds 128 to the signal's number.
# Status 127 with a script the shell itself could not open: the site's start script is gone, and the program never began.
MACHINE = re.compile(r"^OSError|exit status (-|1(29|[34]\d|5\d)\b)|exit status 127 · \S*sh: /\S+: No such file|No space left on device|Input/output error|Disk quota exceeded|Stale file handle")
KEEP_CHECKS = "\n" + wording("calculator: a failed program, keep the checks")  # the caller ends the sentence


def goes_on(s, name, role, w, now):
    """The time of its author ended before the program did all that was asked. Then he goes on with it from his own files before it runs, once, if the study has the
    replies and the time for that beside the rest of its plan. If nothing usable comes of it, the program runs as it was."""
    row, asked = s["requests"].get(f"code/{role}/{w['basis']}/{name}", {}), w.get("second", {})
    if role not in asked:
        if not (gone := w["code"].get(role, {}).get("still_to_write")) or "actor" not in row or s.get("confirmation_grant") or s.get("frozen"):
            return False
        turn = s["contract"]["role_seconds"]
        work, programs = lasting(s, s, writing=turn_seconds(s, roles=CALCULATORS))
        if shortfall(s, now + turn + work, programs=programs+1):
            return False
        w.setdefault("second", {})[role] = len(row.setdefault("rejected", []))
        row["rejected"].append(dict(actor=row.pop("actor"), reply=row.pop("reply")))
        row["notes"].append(dict(asked_again=wording("calculator: a second turn for what is still to be written", gone=gone)))
        return True
    if asked[role] is not None and row.get("reply") is not None and not row.get("failure"):
        asked[role] = None  # he has answered: it runs, whole or not
    if asked[role] is None:
        return False
    if not unwritten(s, name, role, w):
        return True
    row.update(row["rejected"].pop(asked[role]))
    b.forget(row, "failure", "waiting")
    asked[role] = None
    return False


def failure_note(receipt, why):
    if receipt.get("ravel"):
        return "RAVEL failed while reading your result. Check the requested format and resubmit the complete program. "+why
    return "Your own program failed: "+why


def return_to_author(s, name, role, w, problem, kept="incomplete"):
    """One private correction for a broken program or an incomplete report, and one for a faulty figure."""
    row = s["requests"].get("code/"+role+"/"+w["basis"]+"/"+name)
    if (not row or role not in w["code"] or role in w.get(kept, {}) or
            s.get("confirmation_grant") or s.get("frozen") or s["grants"] and w["arms"][role].get("outputs") and not b.lost(s, name, role)
            or not s["models"].get(row["role"], s["models"].get("default"))
            or b.replies(s) <= 0):
        return False
    row["failure"] = problem if problem.startswith("RAVEL failed while reading") else problem + ". " + wording("calculator: return the corrected program")
    old = w["code"].pop(role)
    row["notes"].append({"own_program": old["program"]})
    # Reviewers of this step see what failed and why, beside the corrected program.
    w.setdefault(kept, {})[role] = dict(w["arms"].pop(role), problem=_middle(problem), program=old["program"])
    w["attempts"][role] = w["attempts"].get(role,0) + 1
    return True


def read_pair(archive, s, key, w, repeat):
    """Resolve format failures with the writer before interpreting a discrepancy."""
    pair, scope = [], ""
    for role in ("producer", "independent"):
        try:
            report = archive.read(w["arms"][role]["outputs"][repeat["report"]])
            if not isinstance(report, dict):
                raise ValueError("expected a JSON object")
            if role == "independent":
                report, scope = repeat_view(report, repeat["fields"])
        except ValueError as exc:
            if return_to_author(s,key,role,w,"Your own report could not be read: "+str(exc)[:400]):
                return None, ""
            error = ValueError(f"Invalid {role} report: {exc}")
            error.role = role
            raise error from exc
        fields = absent(report, repeat["fields"])
        asked = {f for where in ([asked_files(archive, s, key)] if fields and not b.strict(s) else []) for f in repeat["fields"] if where(f)["asked"]}
        # A side value that is missing beside the asked ones is one more difference for the reviewers.
        if fields and (asked.intersection(fields) or not asked) and return_to_author(
                s, key, role, w, f"Your own report lacked these paths: {fields}. Your top-level keys were {list(report)[:50]}"):
            return None, ""
        pair.append(report)
    return pair, scope


def remedy_address(name, work):
    """A new attempt changes the observation even when the plan is identical."""
    pin = work["basis"]
    if work["attempts"]:
        pin = digest([pin, work["attempts"]])
    return "remedy/"+name+"/"+pin


def unsolved(s):
    """Steps without a result whose planner twice named no way that fits."""
    return {k for k, w in s["work"].items() if w["status"] in {"failed", "disputed"} and "closed" in s["requests"].get(remedy_address(k, w), {})}


def resume_attempt(s, name, work):
    # Finish the old turn before commissioning more work. Its reply is kept
    # with the old observation. Only the new attempt can inform a new remedy.
    if not work.get("retries"):
        return
    address = remedy_address(name, work)
    row = s["requests"].get(address)
    if row:
        if any(board.active(s, {name})):
            return
        row["overtaken"] = row.pop("waiting", address)
        if duty := row.pop("help", None):
            s["duties"][duty].update(status="limited", owner="coordinator",
                                     reason="Operator requested a new observation")
    for role, attempt in work.pop("retries").items():
        old = s["effects"][work["arms"].pop(role)["id"]]["receipt"]
        work["attempts"][role] = attempt
        work.setdefault("reruns", {})[role] = dict(id=old["id"], error=old.get("error", "")[:800])  # what it wrote stays in the draft, and no third try follows
    work["status"] = "new"


def unwritten(s, name, role, w):
    """Why nobody will write this program any more."""
    row = s["requests"].get(f"code/{role}/{w['basis']}/{name}", {"notes": []})
    if why := silent(s, row):
        return "its author gave no usable program: " + why
    if b.replies(s) <= 0 and not row.keys() & {"waiting", "help"}:
        return "no model reply was left to write it"


def alone(s, name, w, lost, why):
    """One calculation has ended without a result and the other has finished. The finished one is used. Its reviewers hear that the repeat is missing."""
    kept = "independent" if lost == "producer" else "producer"
    done = w["arms"].get(kept, {}).get("outputs")
    refs = [*b.products(s).values(), *(ref for _, ref in b.asked(s["plan"])), *(ref for x in s["plan"]["steps"].values() for ref in x["inputs"].values())]
    if b.strict(s, True) or w.get("retries") or not done or {r.partition("/")[2] for r in refs if r.startswith(name+"/")} - done.keys():
        return False
    w["missing"] = {lost: dict(w["arms"].pop(lost, {}), problem=why[:600])}
    if kept == "independent":  # its files take the place of the ones that never came
        w["code"].pop("producer", None)
        for held in (w["arms"], w["code"]):
            if kept in held:
                held["producer"] = held.pop(kept)
    return True


def once(t, archive, step, role, why):
    """The finished calculation of `role` stands for this step, as after `alone`, and the other calculation goes on. The step counts as calculated once.
    When the other is back it goes in as the other side and the two are compared as always (the_other). Files that only the first calculation writes are
    asked from the second in a short further turn, and it stands when they are there. ValueError with the reason if it cannot stand. The only place that
    does this: the rule for a first calculation that is late (overdue) and the hall monitor both call it."""
    s = t["state"]
    w, x = s.get("work", {}).get(step), s.get("plan", {}).get("steps", {}).get(step)
    if not w or not x:
        raise ValueError(f"there is no step {step}")
    deadline = s["contract"]["deadline"]
    if s["stopped"] or s.get("expired") or deadline and t["now"] >= deadline or s["phase"] in ENDS or s["phase"] in WAITS or "study" in s["holds"]:
        raise ValueError("the study rests")
    if b.strict(s, True) or s["grants"] or s.get("confirmation_grant") or s["access"] != "expected" or step in b.holds(s):
        raise ValueError(f"{step} belongs to a part that is sealed or held back")
    if not x["repeat"] or role not in {"producer", "independent"}:
        raise ValueError(f"{step} has one calculation only")
    if w.get("once") or "standing" in w or w.get("missing") or w["status"] in {"applied", "observed", "disputed"}:
        raise ValueError(f"{step} is compared or stands on one calculation already")
    for r in ("producer", "independent"):  # a run that is back may not have been taken in yet
        if (arm := w["arms"].get(r)) and (fx := s["effects"][arm["id"]])["status"] == "returned":
            arm.update({k: fx["receipt"][k] for k in ("outputs", "missing", "effective") if k in fx["receipt"]})
    done = w["arms"].get(role, {}).get("outputs")
    if not done or x["repeat"]["report"] not in done:
        raise ValueError(f"the {role} calculation of {step} has not finished")
    if w["arms"].get("independent" if role == "producer" else "producer", {}).get("outputs"):
        raise ValueError(f"both calculations of {step} are back and are compared")
    refs = [*b.products(s).values(), *(ref for _, ref in b.asked(s["plan"])), *(ref for y in s["plan"]["steps"].values() for ref in y["inputs"].values())]
    if need := sorted({r.partition("/")[2] for r in refs if r.startswith(step+"/")} - done.keys()):
        if role != "independent":
            raise ValueError(f"the {role} calculation of {step} has not written {', '.join(need)}")
        code = w["code"].get(role)
        if not return_to_author(s, step, role, w, wording("calculator: files that the following steps read", names=", ".join(need))):
            raise ValueError(f"{', '.join(need)} of {step} are written by the first calculation only, and the second calculator cannot be asked for them any more")
        w.update(standing=why, extra=need, original=code, status="owned")
    else:
        stand(s, w, role, why)
    t["route"] = "measure"


def stand(s, w, role, why):
    """One calculation takes the place of the step's result. What is under way for the other is kept beside it."""
    other = "independent" if role == "producer" else "producer"
    w["once"] = dict(role=other, kept=role, arms={}, code={})
    turned(w, False)
    w["missing"] = {other: dict(w["once"]["arms"].get(other, {}), problem=why[:600])}
    w["status"] = "observed"


def turned(w, plan):
    """From the layout in which one calculation stands for the step to the plan's layout, to go on with the other, and back."""
    o = w["once"]
    for name in ("arms", "code"):
        held = w[name]
        if plan:
            if o["kept"] != "producer" and "producer" in held:
                held[o["kept"]] = held.pop("producer")
            held.update(o[name])
        else:
            o[name] = {o["role"]: held.pop(o["role"])} if o["role"] in held else {}
            if o["kept"] in held:
                held["producer"] = held.pop(o["kept"])


def author_inputs(s, name, role, sent):
    """The same mounts for an assignment, a correction after rehearsal and a late run."""
    step, hidden = s["plan"]["steps"][name], unseen(s, role, name)
    return {k: role == "producer" and not (step["repeat"] and k.endswith(DATA)) and sent.get(v) or v
            for k, v in s["work"][name]["inputs"].items()
            if v not in hidden and not (role == "independent" and k in step.get("implementation_inputs", ()))}


def the_other(t, archive, name, w, step, sent):
    """The calculation for which a finished one stands goes on: its program, its run, and then the comparison as always."""
    s, role = t["state"], w["once"]["role"]
    op = step["run"] if role == "producer" else step["repeat"]["run"]
    turned(w, True)
    try:
        if not (arm := w["arms"].get(role)):
            if op["author"] and role not in w["code"] and (why := unwritten(s, name, role, w)):
                raise ValueError(why)
            inputs = author_inputs(s, name, role, sent)
            if concrete := generate(t, archive, name, role, op, inputs):
                if key := issue(t, name, w["basis"], role, concrete, inputs | w["code"].get(role, {}).get("files", {}), w["attempts"].get(role, 0)):
                    w["arms"][role] = dict(id=key)
            return
        if (fx := s["effects"][arm["id"]])["status"] == "returned":
            # The answer that stands on the other calculation is before the reviewers, or accepted and being read back. Where a new review and its correction cannot
            # fit, that answer goes out first and the comparison follows it: taken in now, it would replace what they read, and the study could end with no answer.
            held = s.get("candidate") or {}
            if name in held.get("singles", {}) and (held.get("status") == "staged" or held.get("status") == "candidate"
                                                    and shortfall(s, t["now"], programs=0, turns=2*readers(s, held), room=min)):
                return
            arm.update({k: fx["receipt"][k] for k in ("outputs", "missing", "effective") if k in fx["receipt"]})
            account.measured(s, name, account.contradictions(s, name))
            del w["once"]
            w.pop("missing", None)
            if duty := s["duties"].get(w.pop("duty", None)):
                duty.update(status="resolved", owner="consumer", reason="Both calculations are back and are compared")
            w["status"] = "observed"
        elif fx["status"] == "failed":
            receipt = fx["receipt"]
            failure, error = receipt.get("failure"), receipt.get("error", "")
            if (failure == "environment" or failure == "calculation" and MACHINE.search(error)) and role not in w.get("reruns", {}):
                w.setdefault("reruns", {})[role] = dict(id=arm["id"], error=error[:800])
                del w["arms"][role]
                w["attempts"][role] = w["attempts"].get(role, 0) + 1
            elif failure not in {"program", "calculation"} or not return_to_author(s, name, role, w, failure_note(receipt, error)):
                raise ValueError(error or "the calculation failed")
        else:
            return
        t["route"] = "measure"
    except ValueError as error:  # the step stays calculated once
        turned(w, False)
        w["missing"][role] = dict(w["once"]["arms"].get(role, {}), problem=str(error)[:600])
        del w["once"]
        w["status"] = "observed"  # record why the comparison is missing
    finally:
        if w.get("once"):
            turned(w, False)


def overdue(s, name, w, now):
    """The second calculation of a step on the way to an asked file is back, and the first one has been out longer than one full turn since, or has lost a turn."""
    arm = w["arms"].get("independent", {})
    if not b.ordinary(s) or "outputs" not in arm or "outputs" in w["arms"].get("producer", {}) or w.get("once") or "standing" in w:
        return False
    if name not in {k for _, ref in b.asked(s["plan"]) for k in b.lineage(s, ref.partition("/")[0])}:
        return False
    turns = s["requests"].get(f"code/producer/{w['basis']}/{name}", {}).get("turns", ())  # a turn carries the name of its request, not the step's basis
    gone = any(s["effects"][k]["status"] == "failed" for k in turns)
    return gone or now-s["effects"][arm["id"]].get("closed", now) > s["contract"]["role_seconds"]


def asked_files(archive, s, key):
    """For a quantity two calculations differ on: the asked files that hold it, and the others made from this step's results, which can depend on it."""
    made = {n: ref.partition("/") for n, ref in sorted(b.products(s).items()) if key in b.lineage(s, ref.partition("/")[0])}
    out = s["work"][key]["arms"].get("producer", {}).get("outputs") or {}
    read = {n: archive.glance(out[leaf], 2**25) if leaf in out else {} for n, (step, _, leaf) in made.items() if step == key and leaf.endswith(".json")}
    holds = lambda n, path: n in read and (path is None or isinstance(read[n], dict) and not absent(read[n], [path]))  # of a file that cannot be read nobody knows
    return lambda path: dict(asked=[n for n in made if holds(n, path)], may_use=[n for n in made if not holds(n, path)])


def beside(t, archive):
    """While the plan is changed or reviewed, programs that are written run. What the new plan replaces has cost only machine time, and its run is ended (service.idle)."""
    s = t["state"]
    if s["phase"] in {"revision", "sealed"} and s.get("work") and b.ordinary(s) and not b.rejected(s, s):
        room = s["room"][0]
        measure(t, archive, writing=False)
        if t["route"] == "measure":  # an author took a file from another step: now it lies beside the program
            measure(t, archive, writing=False)
        s["room"][0] = room  # for the coordinator, if nobody else goes on (observe)
    t["route"] = "rest"
    return t


def small_runs(t, archive, name, w, step):
    """Each author ran the whole program once on a small sample before handing it in. As soon as both have, these two runs are compared row by row, with each other
    and with their own last numbers, and what does not fit costs minutes and not hours. The critic reads both programs at these rows and says what holds, and
    each author hears that without the other's number. The large runs go on meanwhile, and only a program that was changed runs anew."""
    s, ops = t["state"], dict(producer=step["run"], independent=(step["repeat"] or {}).get("run"))
    made = [w["code"].get(r, {}).get("rehearsed") for r in ops]
    if not step.get("account") or not all(made) or b.strict(s) or any(x is not None for x in w.get("second", {}).values()):
        return
    if "small" not in w:
        w["small"] = dict(found={}, rows=["Their reports could not be compared"], said=[])
        with suppress(Exception):  # an odd report costs this comparison, and not the program
            ran = [*map(archive.read, made)]
            found = account.compare(step["account"], *ran, same_events=step["repeat"].get("same_events", False), drawn=account.drawn(s, name, *ran))
            w["small"] = dict(found=found, rows=account.noticed(s, name, found, small=True))
    small = w["small"]
    if small["rows"] and "said" not in small:
        seen = dict(account={name: dict(account.of(s, name), found=small["found"])}, programs=hearing.opened(archive, {r: w["code"][r] for r in ops}),
                    reports={r: archive.read(h) for r, h in zip(ops, made)}, supplied=preview(archive, s["ports"], s["contract"]["sources"]))
        if not (verdict := assess(t, archive, "rows", name, w["basis"], seen, "critic", wording("critic: the two small runs", what="\n".join(f"- {x}" for x in small["rows"]), step=name))):
            return
        small["said"] = [x for asked in verdict["decision"]["questions"].values() for x in asked]
        for r in ops if small["said"] and w["status"] == "owned" else ():
            if (row := s["requests"].get(f"code/{r}/{w['basis']}/{name}")) is not None:  # the calculation of the first plan may stand already
                row["correction"] = wording("calculator: what holds after the two small runs", said="\n".join(small["said"]))
    for r, op in ops.items() if small.get("said") else ():
        if r not in small.setdefault("looked", {}) and not w["arms"].get(r, {}).get("outputs"):
            was = w["code"][r]
            generate(t, archive, name, r, op, author_inputs(s, name, r, {}), again=True)
            if w["code"][r] is not was:
                small["looked"][r] = any(w["code"][r].get(n) != was.get(n) for n in ("program", "files"))
                if small["looked"][r]:
                    w["arms"].pop(r, None)
                    w["attempts"][r] = w["attempts"].get(r, 0) + 1
                    t["route"] = "measure"


def measure(t, archive, writing=True):
    s = t["state"]
    # A person's question or redirect is read beyond the places (watch). A calculation that follows from it waits for a free one.
    s["room"][0] = 2*s["contract"]["parallel"] - occupied(s, False)
    t["route"] = "rest"
    if reason := b.rejected(s, s):
        # The operator may have refuted an input while its consumer was queued.
        b.end(s, reason)
        return t
    if research.wait_for_held(s):
        return t
    t["route"] = "resolve"
    held = b.holds(s)
    eligible, _, _ = research.frontier(s)
    needed = b.needed(s)
    # What the answer does not need is written while replies are left to review it, correct it once and decide. Once the answer is measured,
    # one place stays free for its next reader.
    place = all(s["work"][k]["status"] == "applied" for k in needed & s["work"].keys()) and not any(board.active(s, {"release"}))
    ordered = {k for k, x in s["plan"]["steps"].items() if x["addresses"]}  # what a judge ordered goes before other checks, and its replies were reckoned with the order
    aside = lambda: not b.ordinary(s) or s["releases"] or b.replies(s) > KEPT and s["room"][0] > place
    # The way to the asked files gets the free places first. Neither its authors nor its programs wait for those of a follow-up.
    apart = [occupied(s, program, {*needed, "study", "release"}) for program in (False, True)]
    s["room"] = [n + m for n, m in zip(s["room"], apart)]
    if not writing:
        s["room"][0] = 0
    unheard = b.unordered(s).union(*(users for _, users in research.unjudged(t).values()))
    # The first calculator of a later step reads an earlier text or table as it went out, with the corrections of its review. Its draft brought corrected sentences back.
    # Where a second one calculates as well, both read a table as it was calculated: two tables would give two results.
    sent = {x.get("measured", x["files"])[n]: h for x in s["releases"] for n, h in x.get("edited", {}).items()}
    # What a step reads comes with it, wherever the planner has put it: then the step sees at once that its files are there, or were made again.
    for name in sorted(s["order"], key=lambda k: (k not in needed, k not in ordered, min([*s["plan"].get("order", []), d].index(d) for d in s["order"] if k in b.lineage(s, d)))):
        if name not in needed:
            s["room"], apart = [n - m for n, m in zip(s["room"], apart)], [0, 0]
        w = s["work"][name]
        step = s["plan"]["steps"][name]
        # A finished step runs again only if the plan now uses a file that its run did not write, or if a file it read was measured again.
        done = w["status"] in {"applied", "observed"} and not any(b.lost(s, name, r) for r in w["arms"])
        if done and "said" not in w.get("small", {}) and s["effects"].get(s["requests"].get(f"rows/{w['basis']}", {}).get("waiting"), {}).get("status") == "returned":  # its critic read until both large runs were back
            small_runs(t, archive, name, w, step)
        if w.get("once"):
            if not writing or name in held:
                continue
        elif name not in eligible or name in held or name in unheard or w["status"] == "disputed" or done and b.strict(s) or not writing and w["status"] == "failed":
            continue
        done or resume_attempt(s,name,w)
        try:
            if (mounted := b.bind(s, step["inputs"], name)) is None:
                continue
            if w.get("once"):
                if w["inputs"].items() <= mounted.items():
                    w["inputs"] = mounted
                    the_other(t, archive, name, w, step, sent)
                    continue
                # Its input changed. Restore both programs to their authors for the ordinary rerun below.
                turned(w, True)
                b.forget(w, "once", "missing")
            elif done and w.get("inputs", mounted) == mounted:
                continue
        except LookupError as error:  # an earlier step finished without a file that only this one uses
            w.update({} if w["status"] == "applied" else dict(status="failed", why=str(error)))
            continue
        if {**mounted, **w.get("inputs", {})} != mounted:  # a file that it read, or is reading, was exchanged: the same programs once more, on the new one
            for role, took in w.get("took", {}).items():  # numbers typed into a program do not change with their file
                if (old := [ref for ref, x in took.items() if x.get("typed") and mounted.get(x["name"], x["hash"]) != x["hash"]]) and role in w["arms"]:
                    return_to_author(s, name, role, w, wording("calculator: numbers it typed in were corrected", files=", ".join(old)))
                    for ref in old:
                        took[ref]["hash"] = mounted[took[ref]["name"]]
            w.update(status="owned", arms={}, code=b.by_author(w)["code"])
            w.pop("missing", None)
        w["inputs"] = mounted
        if w["status"] == "new" and not (w["arms"] or w["code"] or w["attempts"] or "redrawn" in w) and (old := b.as_before(s, name)):
            w.update({n: deepcopy(old[n]) for n in ("arms", "code", "took", "planned") if n in old})
        arms, lost = {"producer":step["run"]}, {}
        if w["status"] == "failed":
            w["status"] = "owned"  # what still stands in the way is found again below
        if step["repeat"]:
            arms["independent"] = step["repeat"]["run"]
        for role, op in arms.items():
            if role == "independent" and "standing" in w:  # asked for the files that only the first one writes
                op = dict(op, outputs=list(dict.fromkeys([*op["outputs"], *w["extra"]])))
            inputs = author_inputs(s, name, role, sent)
            spare = not b.strict(s) and any(a.get("outputs") for r, a in w["arms"].items() if r != role)
            if role not in w["arms"]:
                if name not in needed | ordered and op["author"] and role not in w["code"] and f"code/{role}/{w['basis']}/{name}" not in s["requests"] and not aside():
                    continue
                if (spare or role == "independent" and "standing" in w) and role not in w["code"] and (why := unwritten(s, name, role, w)):
                    lost[role] = why
                    continue
                try:
                    concrete = generate(t, archive, name, role, op, inputs)
                except ValueError as error:
                    w.update(status="failed", why=str(error)[:700])
                    continue
                if not concrete:
                    continue
                # Files its author made in the session reach this arm's recorded run, never the other calculator.
                made = w["code"].get(role, {}).get("files", {})
                key = issue(t, name, w["basis"], role, concrete, inputs | made, w["attempts"].get(role, 0))
                if not key:
                    continue
                w["arms"][role] = dict(id=key)
            if not writing:  # what has come back waits for the plan that will be in force
                continue
            arm = w["arms"][role]
            fx = s["effects"][arm["id"]]
            if fx["status"] == "failed":
                # Still collect the partner's result. A failed measurement
                # cannot erase or interrupt an independently assigned calculation.
                # A crashed program goes back once to its own author, never to the partner.
                # Measured inputs stay fixed and the new files still go to review.
                failure = fx["receipt"].get("failure")
                error = fx["receipt"].get("error", "")
                if (failure == "calculation" and MACHINE.search(error) or failure == "environment" and spare) and not w.get("retries") and role not in w.get("reruns", {}):
                    # The machine can stop a sound program too. The identical operation runs once more
                    # before anyone rewrites it. Success marks a site fault. A fault of the program goes to its author at once.
                    w.setdefault("reruns", {})[role] = dict(id=arm["id"], error=error[:800])
                    del w["arms"][role]
                    w["attempts"][role] = w["attempts"].get(role, 0) + 1
                    t["route"] = "measure"
                    continue
                why = error + (f". The limit was {fx['body']['seconds']} s" if failure=="timeout" else "")
                why += page.diagnostic(archive, fx["receipt"]) + KEEP_CHECKS*(failure == "calculation")
                if (failure in {"program","timeout","calculation"} and not (failure == "timeout" and spare) and not w.get("retries")
                        and return_to_author(s,name,role,w,failure_note(fx["receipt"], why))):
                    t["route"] = "measure"
                    continue
                w.update(status="failed", why=fx["receipt"]["error"])
                lost[role] = why.partition(KEEP_CHECKS)[0]
                continue
            if fx["status"] == "returned":
                arm.update({k: fx["receipt"][k] for k in ("outputs", "missing", "effective") if k in fx["receipt"]})
                account.measured(s, name, account.contradictions(s, name))
                before = w.get("redrawn", {}).get(role, {})
                was = s["effects"][before["id"]]["body"] if before.get("outputs") else {}  # an order changes no number, unless its step has other inputs by now
                same = was and (was["target"] != name or all(was["inputs"].get(n) in (h, sent.get(h, h)) for n, h in mounted.items()))
                other = exhibits.moved(archive, before["outputs"], arm["outputs"]) if same else []
                if (gone := b.lost(s, name, role)) or other:
                    why = (wording("calculator: files the study still needs", names=", ".join(gone)) if gone else
                           wording("author: a file made again has other numbers", names=", ".join(other)))
                    if not w.get("retries") and return_to_author(s, name, role, w, why):
                        t["route"] = "measure"
                        continue
                    if other and not gone:  # the files that were reviewed stay
                        w["arms"][role] = {k: v for k, v in before.items() if k not in {"problem", "program"}}
                        w["kept"] = True  # nothing new for a reviewer
                        for d in board.unresolved(s, {name}, aside=True).values():
                            d.update(status="limited", owner="coordinator", reason=why)
                        for n, h in b.products(s).items():
                            if h.partition("/")[0] == name and n.lower().endswith(".png"):
                                s.setdefault("figures", {})[n] = dict(png=before["outputs"][h.partition("/")[2]], passed=False, note=before["problem"]+". "+why)
                        continue
                    w.update(status="failed", why=why)
                    lost[role] = why
        if not writing:
            continue
        if w["status"] == "owned" and not lost:
            small_runs(t, archive, name, w, step)
        if "standing" in w:
            back = w["arms"].get("independent", {}).get("outputs", {})
            # A request for auxiliary files must never replace a completed measurement with a failed or unfinished attempt.
            if w["arms"].get("producer", {}).get("outputs") or "independent" in lost or back and not set(w["extra"]) <= back.keys():
                former = w["incomplete"]["independent"]
                w["arms"]["independent"] = {k: v for k, v in former.items() if k not in {"problem", "program"}}
                w["code"]["independent"] = w.pop("original")
                b.forget(w, "standing", "extra")
                lost.pop("independent", None)
                w["status"] = "failed" if lost else "owned"
            elif set(w["extra"]) <= back.keys():
                b.forget(w, "original", "extra")
                stand(s, w, "independent", w.pop("standing"))
                t["route"] = "measure"
                continue
        if len(lost) == 1 and alone(s, name, w, *lost.popitem()):
            w["status"] = "observed"
        elif w["status"] != "failed":
            ready = all(w["arms"].get(r,{}).get("outputs") for r in arms)
            w["status"] = "observed" if ready else "owned"
        if w["status"] == "owned" and step["repeat"] and overdue(s, name, w, t["now"]):
            with suppress(ValueError):
                once(t, archive, name, "independent", wording("calculator: the first calculation is still under way"))
    return t


def challenge(t, archive):
    """Only independently committed observations can enter a result comparison."""
    s = t["state"]
    # Retain the routing choice made by measure, including a local return
    # or an authority hold. Only a settled observation can advance it.
    if t["route"] == "rest":
        return t
    for key in s["order"]:
        w = s["work"][key]
        if w["status"] != "observed" or key in b.holds(s) or any(s["work"][n]["status"] != "applied" for n in w["parents"] if n in s["work"]):
            continue
        repeat = s["plan"]["steps"][key]["repeat"]
        if repeat:
            scope, said, more, names, rows, where = "", "", {}, {}, None, asked_files(archive, s, key)
            try:
                if w.get("missing"):
                    [(role, gone)] = w["missing"].items()
                    raise ValueError(f"only one calculation finished. The {role} one is missing: {gone['problem']}")
                left, right = (s["effects"][w["arms"][r]["id"]]["body"]["op"] for r in ("producer", "independent"))
                # The same program is the same with other arguments, unless it only starts files that differ.
                bare = [Operation(**dict(op, args=[] if op["program"] else op["args"])) for op in (left, right)]
                if fingerprint(bare[0]) == fingerprint(bare[1]) and len({digest(w["code"].get(r, {}).get("files") or {}) for r in ("producer", "independent")}) == 1:
                    raise ValueError("same algorithm submitted twice")
                pair, scope = read_pair(archive,s,key,w,repeat)
                if pair is None:
                    w.update(status="owned")
                    t["route"] = "measure"
                    continue
                terms = dict(rtol=repeat["rtol"], atol=repeat["atol"], tolerances=repeat.get("tolerances", {}), same_events=repeat.get("same_events", False))
                diff = compare(*pair, fields=repeat["fields"], where=where, **terms)
                more = unplanned(*({k: v for k, v in x.items() if k != "account"} for x in pair), repeat["fields"], **terms)
                said = outcome(s["plan"]["steps"][key].get("decides"), *pair)
                names = {f: dict(count=len(q), first=["/".join(x) for x in q[:12]]) for f in repeat["fields"] if "*" in f for q in [[] if absent(pair[0], [f]) and absent(pair[1], [f]) else spread(f, *pair)]}
            except Exception as error:  # whatever stood in the way of a comparison is told to the reviewers and stops nothing
                if role := getattr(error, "role", None):
                    alone(s, key, w, role, str(error))
                diff = [dict(path=None, left="its result is used", right="nothing to compare it with", reason=f"could not be compared: {error or type(error).__name__}"[:500])]
            if table := s["plan"]["steps"][key].get("account"):
                try:
                    made = [archive.read(h) for r in ("producer", "independent") if (h := (w["arms"].get(r) or {}).get("outputs", {}).get(repeat["report"]))]
                    rows = account.compare(table, *made, same_events=repeat.get("same_events", False), drawn=account.drawn(s, key, *made))
                except Exception as error:
                    account.measured(s, key, [f"The rows of the two calculations of {key} could not be compared: {error or type(error).__name__}"[:500]])
            for x in diff:
                x.update(where(x["path"]), path=x["path"] or repeat["report"])
            reservations = [x for x in diff if x["reason"] in AGREES]
            diff = [x for x in diff if x not in reservations]
            w["comparison"] = dict(tests=repeat["tests"], alternative=repeat["alternative"], limitation=repeat["limitation"],
                                   differences=diff, **given(names_compared=names, reservations=reservations, unplanned=more, independent_scope=scope, outcome=said, account=rows))
            if diff:
                # A ruling on an absent calculation cannot settle a later disagreement between two measurements.
                basis = digest([w["basis"], "once"]) if w.get("once") else w["basis"]
                if not w.get("missing") or not w.get("duty"):
                    w["duty"] = board.ask(s, "producer", key, wording("calculator: the two measurements disagree", step=key),
                                          basis=basis, source=next(iter(w.get("missing", w["arms"]).values()), {}).get("id") or key, kind="dispute")
                if b.strict(s, True):
                    w.update(status="disputed", why="independent measurements disagree")
            if rows:
                account.measured(s, key, account.noticed(s, key, rows))
        if w["status"] == "observed":
            b.apply(s, archive, key, w.get("comparison", {"scope":"intermediate"}))
            t["log"].append(["W7", key, w["basis"]])
            t["route"] = "measure"
    return t


def repair_scope(s, key, proposal):
    """A bad calibration can be upstream. Correct the cause and replay its descendants."""
    current = s["plan"]["steps"]
    affected = set(b.lineage(s,key)) & current.keys()
    # A supplementary variation cannot silently recommission the agreed baseline.
    if current[key]["kind"]=="ablate":
        affected -= {k for m,w in s["work"].items() if current[m]["kind"]=="measure" and w["status"]=="applied" for k in b.lineage(s,m)}
    # A step that failed has made nothing. It can be taken out, and what waits for its files takes another way or goes with it.
    loose = {k for k in current if key in b.lineage(s,k)} if s["work"][key]["status"]=="failed" else set()
    for name,step in current.items():
        if name not in loose and (name not in proposal.steps or name not in affected and proposal.steps[name].model_dump()!=step):
            raise ValueError(f"repair changes another experiment or removes a commissioned step: keep {name} unchanged and correct {key} or its own inputs")
    if loose and all(k in proposal.steps and proposal.steps[k].model_dump()==current[k] for k in affected):
        raise ValueError(f"This leaves {key} as it failed. Give it another way, or take it out")
    for name in affected & proposal.steps.keys():
        step, code = proposal.steps[name], s["work"].get(name, {}).get("code", {})
        for op, partner in ((step.run, "independent"), (step.repeat and step.repeat.run, "producer")):
            if op and op.program and alike(op.program, code.get(partner, {}).get("program", "")):
                raise ValueError("This gives one analyst the other's program, so their agreement would prove nothing. Set author to true "
                                 "and leave program empty. The analyst then corrects their own program. Describe the defect in the question "
                                 "and any new definition in repeat.protocol.")
    # Both calculations can be right and only their comparison wrong. Then nothing runs again, so there is no new
    # experiment to demand. The plan's reviewer sees the old and the new terms.
    if key not in proposal.steps:
        return None
    old, new = current[key]["repeat"], proposal.steps[key].model_dump()["repeat"]
    return None if old and new and any(old.get(n) != new.get(n) for n in TERMS) else {key}


def replan(t, archive):
    """A worker is blocked by a mistake of the plan, and the coordinator says which (bridge.resolve_help). With nobody watching, its words go to the planner
    as a person's redirect would: twice a study at most, and only if a new plan can still be carried out. A person is asked instead, as before."""
    s = t["state"]
    routes = [(d, d["route"]) for d in s["duties"].values() if d.get("route", {}).get("action") == "plan"]
    due = [r for d, r in routes if "sent" not in r and d["status"] == "open"]
    if (not due or s["contract"]["autonomy"] != "autonomous" or sum("sent" in r for _, r in routes) >= 2 or any(s.get(k) for k in ("accepted", "selected", "releases"))
            or sent_back(s, t["now"])):
        return False
    try:
        receive(dict(t, event=dict(type="redirect", text=due[0]["reason"], by="coordinator")), archive)
    except ValueError:  # a reviewer is at work on the plan: tried again at the next event
        return False
    due[0]["sent"] = t["now"]
    return True


def resolve(t, archive):
    """Handle objections where they arose, after dispatching unrelated work."""
    s = t["state"]
    t["route"] = "rest"
    if "unproductive" in (s["candidate"] or {}):
        t["route"] = "release"  # no further calculation: only the judge is still to speak
        return t
    if replan(t, archive):
        t["route"] = "design"
        return t
    eligible, _, more = research.frontier(s)
    first, soon = early.steps(s), s.get("early_until", True)
    held = b.needed(dict(s, releases=())) | (first or set() if soon is True else set()) if b.ordinary(s) else s["work"].keys()
    if b.ordinary(s):
        # Only the way to the asked files is waited for and repaired. A follow-up runs beside the review and holds nothing.
        # What has begun on the files of a step that failed since waits for its repair and does not hold it up.
        # Nor does a step for which nobody found another way, unless this answer needs it or a person waits for the early figure.
        eligible = {k:w for k,w in eligible.items() if (k in b.needed(s) or soon and k in (first or ()))
                    and not any(n in unsolved(s) - held or n != k and s["work"].get(n, {}).get("status") == "failed" for n in b.lineage(s,k))}
    ready = eligible and all(w["status"] == "applied" for w in eligible.values()) and not b.holds(s).intersection(eligible)
    if early.doubted(t, archive) or research.judge(t, archive, s["candidate"] or ready and not s["releases"]):
        return t
    # Judge the pilot on its own evidence, even if other measurements are now running.
    if first and (soon or not ready) and not first & b.holds(s) and all(s["work"][k]["status"]=="applied" for k in first):
        t["route"] = "look"
        return t
    if hear_now(s, t["now"]) and widen(t):
        return t
    # An author awaiting an answer or retry still owns the operation. Its partner cannot cancel it.
    # A step that stands on one calculation is not at work: the other one, still under way, holds neither its readers nor the judge.
    at_work = lambda k, w: not (w.get("once") and w["status"] == "applied") and (w["status"] in {"owned","observed"} or w.get("retries") or any(f["actor"]!="rebuttal" for f in board.active(s,{k}))
                            or w["status"] != "applied" and any(role not in w["arms"] and f"code/{role}/{w['basis']}/{k}" in s["requests"] for role in ("producer","independent")))
    if beside := any(at_work(k, w) for k, w in eligible.items()):
        # A step on the way to an asked file that failed for good is taken up meanwhile: what waits for it would lose hours. It holds nothing up.
        way = b.needed(dict(s, releases=True, corrected=())) if b.ordinary(s) and not s["candidate"] and not shortfall(s, t["now"]) else ()
        eligible = {k: w for k, w in s["work"].items() if k in way and w["status"] == "failed" and not at_work(k, w) and k not in unsolved(s)
                    and all(s["work"][n]["status"] == "applied" for n in {*b.lineage(s, k)} & s["work"].keys() - {k})}
    for key, w in eligible.items():
        if w["status"] not in {"disputed", "failed"} or key in b.holds(s):
            continue
        if any(board.incident(s, a["id"]) and not (r in w.get("incomplete", {}) and s["effects"][a["id"]]["receipt"]["failure"] == "timeout") for r, a in w["arms"].items()):
            # Site failures need an operator. Keep the same experiment available for a retry. A job that was too long twice needs another way.
            continue
        if s["grants"] or s.get("confirmation_grant"):
            # Preserve the sealed adverse comparison. No tuning on the held population.
            b.end(s, "Protected comparison failed. Keep the evidence and the prior edition.",
                  dispute=key, comparison=w.get("comparison"), detail=w["why"])
            return t
        address = remedy_address(key,w)
        if address not in s["requests"] and (short := shortfall(s, t["now"])) and no_more(t, short):
            return t
        records = {role:dict(actor=a["id"], calculation=s["effects"][a["id"]]["body"]["op"],
                             reports=preview(archive,a.get("outputs",{})),
                             diagnostics=(r := s["effects"][a["id"]].get("receipt",{})).get("error") and r["error"] + page.diagnostic(archive, r))
                   for role,a in w["arms"].items()}
        parents = {n:s["work"][n] for n in b.lineage(s,key) if n in s["work"]}
        evidence = {**given(account={key: account.of(s, key)} if s["plan"]["steps"][key].get("account") else {}), **hearing.opened(archive, {"subject":s["plan"]["steps"][key],"observation":records,"manifest":parents}),
                    "upstream":{k:preview(archive,v["arms"].get("producer",{}).get("outputs",{}))
                                for k,v in parents.items() if k!=key}, "questions":board.unresolved(s, {key, "study"}, aside=True),
                    "objection":w.get("comparison", w["why"]), **given(consultations=hearing.advice(s,parents), accepted_before=next((words for words, _ in b.stood(s, key)), None))}
        change, task = ((Change, wording("rebuttal: a program that failed twice", step=key)) if w["status"]=="failed" else
                        (Revision, wording("rebuttal: repair the cause of a disagreement", step=key)))
        repair = solicit(t, archive, address, "rebuttal", key, w["basis"], change, task, dict(standing(archive, s), **evidence))
        if repair:
            try:
                revised = change.model_validate(repair[0]).apply_to(b.base(s, address))
                intake.decided(archive, s, revised.premises)
                b.seal(s, revised, repair[1], new_test=repair_scope(s,key,revised), origin=address)
                t["route"] = "prospective"
            except ValueError as err:
                w["why"] = str(err)[:500]
                if (refused := b.reissue(s,address,err)) and key not in held:
                    t["route"] = "measure"  # on without it
                elif refused and not beside and w["status"] == "failed" and (was := next(iter(b.stood(s, key)), None)):
                    renew(s, dict(steps=s["plan"]["steps"] | {key: was[0]}), "", f"Nobody got the change of {key} to run. What was accepted of it before stands")
                    t["route"] = "measure"
                elif refused and not beside:
                    # A real disagreement remains. It cannot be decided by a
                    # second reading of the same measurement or a majority vote.
                    if not no_more(t, NO_MORE):
                        steer(t, archive, dict(dispute=key, **refused))  # no judge ruled on it: with nobody watching, the coordinator first
        return t
    if beside:
        return t
    if ready and not (first and soon) and not widen(t):
        t["route"] = "evaluate" if more else "release"
    return t


def release(t, archive):
    s = t["state"]
    c = s["contract"]
    t["route"] = "rest"
    if s["phase"] == "releasing":
        # An answer accepted earlier, released because further work could not finish.
        if b.holds(s) & board.support(s["candidate"]):
            return t
        return deliver(t, archive, s["candidate"])
    held = s["candidate"] or {}
    # A correction that did not come leaves the answer before it. The judge hears that one again, whatever is being made meanwhile.
    again = "unproductive" in held
    lineage = held["lineage"] if again else b.lineage(s)
    if b.holds(s) & (set(lineage) | {"study","release"}):
        return t
    products = held["files"] if again else b.bind(s, b.products(s))
    if not products:
        # The plan has moved past an answer already accepted, as after fall_back: nothing new can be heard. That answer
        # goes out again as it stands, unless it is held or refuted by now.
        if held.get("reviewed"):
            s["accepted"] = s["candidate"]
            fall_back(t, NO_MORE)
        return t
    work = {k:w for k,w in s["work"].items() if w["status"]=="applied" and "kept" not in w}
    # Only new experimental evidence can open a new result review. New messages
    # are collected for adjudication. They cannot supersede an in-flight review.
    def basis(seen):
        # A retry, a program being written or a final failure of the absent side is not another measurement.
        evidence = {k: dict(basis=w["basis"], arms=w["arms"], code=w["code"]) if w.get("missing") else w for k, w in seen.items()}
        return digest([s["revision"], s["access"], products, evidence, s["grants"]])
    # A follow-up that ends during the review waits for the next one.
    same = {k:w for k,w in work.items() if k in held.get("seen", work)}
    if again or basis(same) == held.get("id"):
        work = same
    elif (kept := s.get("accepted") or {}).get("status") == "delivered" and not s.get("corrected") and s["phase"] == "active":
        # The answer is out. What its follow-ups found is heard once, when the last of them has ended or the time is just enough to hear those that have.
        back, beside = unheard(s, kept)
        tests = not any(s["plan"]["steps"][k]["addresses"] for k in beside if k not in back) and b.tests(s, back)  # they are heard at once, and other checks after them
        work = {k: w for k, w in work.items() if not tests or k in tests or k not in back}
        short = shortfall(s, t["now"], programs=0, turns=readers(s, kept), room=min)
        new = basis(work) not in kept.get("seen", ()) and (
            bool(compared(s, kept)) or not (work.keys() <= set(kept.get("seen", work)) and products.items() <= kept.get("measured", kept["files"]).items()))
        if not short and not (new and hear_now(s, t["now"])) and (not tests and (any(board.active(s, set(s["work"]))) or board.asking(s) or research.unjudged(t)) or exhibits.looking(t, archive, kept)):
            return t
        for edition in (kept, s["selected"], s["releases"][-1]):
            edition["figures"] = exhibits.marks(s, kept)
        if not short and redraw(t, exhibits.orders(s, kept)):
            return t
        if short or not new:  # and no figure was drawn again
            fall_back(t, short or NO_MORE)
            return t
    basis = held["id"] if again else basis(work)
    if basis in s.get("refuted", {}):
        return t
    if not s["candidate"] or s["candidate"]["id"] != basis:
        # What a judge corrected in a file stays while its author's version does.
        edited = {n: h for x in (*s["releases"], s.get("accepted") or {}, s["candidate"] or {}) for n, h in x.get("edited", {}).items()
                  if delivery.form(s, delivery.own(x)).get(n) == delivery.form(s, products).get(n)}
        s["candidate"] = dict(id=basis, access=s["access"], files=b.companions(archive, s, products) | products, lineage=lineage, attempt=0, edited=edited,
                              revision=s["revision"], status="candidate", seen=[*work, basis],
                              singles={k: w["arms"]["producer"]["id"] for k, w in work.items() if w.get("missing")}, **({"unproductive": s.pop("unproductive")} if "unproductive" in s else {}))
    candidate = s["candidate"]
    products = candidate["files"]
    s["room"][0] = max(1, s["room"][0])  # who judges the answer does not wait for the writer of a follow-up
    # What is new if nothing was measured since the answer that is out: files made again on an order from the same numbers. None was lost on the way, and
    # a table with a number that it did not hold before is a new result.
    remade = (b.ordinary(s) and not s.get("corrected") and s["releases"] and (then := b.behind(s, out := s["releases"][-1])[1])
              and all("redrawn" in w or k in out["lineage" if k in lineage else "seen"] and w["arms"] == then.get(k, w)["arms"] for k, w in work.items())
              and b.products(s).keys() <= out["files"].keys() and not exhibits.moved(archive, delivery.own(candidate), delivery.own(out))
              and [n for n, h in delivery.own(candidate).items() if delivery.own(out).get(n) != h])
    if remade and exhibits.looking(t, archive, candidate):
        return t  # the reviewer of a new picture comes first. If it doubts the numbers, critic and judge hear them
    remade = remade and all(d.get("display") or k in out.get("unfinished", {}) for k, d in hearing.relevant(s, candidate).items()) and remade
    # Or an ordered test is back that makes none of the asked files. What of the answer hangs on it was written down before it ran: the judge alone hears that.
    new = [] if remade or not b.ordinary(s) or not s["releases"] else [k for k in work if k not in s["releases"][-1]["seen"]]
    found = new if new and delivery.own(candidate) == delivery.own(s["releases"][-1]) else []
    owed = {d for k in found for d in s["plan"]["steps"][k]["addresses"]} | s["releases"][-1].get("unfinished", {}).keys() if found else set()
    tested = found if found and b.tests(s, found) == found and all(k in owed or d.get("display") for k, d in hearing.relevant(s, candidate).items()) else []
    out = s["releases"][-1] if remade or tested else {}
    beside = [k for k in new if s["plan"]["steps"][k].get("decides")]*(not tested)  # they came back while a new answer was made, and are heard with it
    if c["level"] != "inspection":
        if not b.ordinary(s) and not exhibits.inspect(t, archive):
            return t
        evidence = hearing.evidence(archive, s, delivery.form(s, products) | candidate.get("edited", {}), {k: work[k] for k in tested or work})
        evidence["supplied"] = preview(archive, s["ports"], c["sources"])  # a template is read beside the finished files
        evidence |= given(follow_up={k: dict(question=s["plan"]["steps"][k]["question"], status=w["status"], **given(calculations=calculations(s, k))) for k,w in s["work"].items() if k not in work},
                          second_answer=[n for n in sorted(s["plan"].get("later", {})) if n not in products],
                          tests=findings(archive, s, tested or beside, (out or candidate)["files"]),
                          still_open=tested and [x for x in ranked({k: s["duties"][k] for k in out.get("unfinished", {}) if s["duties"].get(k, {}).get("status") == "limited"}) if x["number"]],
                          earlier=(before := (rival := s.get("corrected") and (s.get("earlier") or replaced(archive, s, candidate))) or out) and dict(
                              files=preview(archive, before["files"]), decision=before["decision"]["decision"],
                              **given(changed=rival and _capped(delivery.changed(archive, delivery.outgoing(s, before), delivery.outgoing(s, candidate))))))
        # What the plan took for granted, and what the request asks for, are points like any other: entry by entry, once for each set of files.
        evidence |= (entries := hearing.entries(s) if b.ordinary(s) else {})
        for name, asked in dict(premises=wording("adjudicator: the premises of the plan"), parts=wording("adjudicator: the parts of the request")).items():
            if name in entries:
                words, before = digest([sorted(b.products(s)), [[x.get(n) for n in ("assumption", "means", "doubted")] for x in entries[name].values()]]), {i: d for i, d in s["duties"].items() if d["kind"] == name}
                # One question of this kind is open at a time. What was settled with other files or other words behind it is asked again.
                k = next((i for i in board.unresolved(s, {"release"}) if i in before), None) or next((i for i, d in before.items() if d.get("words") == words), None) or board.ask(
                    s, "adjudicator", "release", asked, basis=words, source=s["revisions"][-1]["id"], kind=name)
                s["duties"][k].update(words=words, entries=len(entries[name]), doubted={n: x["doubted"] for n, x in entries[name].items() if "doubted" in x})
        hearing.merged(s, candidate)
        # Missing commissions also need judgment. They can concern a step
        # outside the current plan. The reader still requires adjudication.
        evidence["questions"] = hearing.relevant(s,candidate)
        hearing.attach(archive,s,evidence)
        # Not every reviewer opens every comparison. Their task itself names the farthest pair of each step that only the width of the tolerance let pass.
        far = {k: max(x, key=lambda r: r["errors_apart"]) for k, w in work.items() if (x := [r for r in w.get("comparison", {}).get("reservations", []) if "errors_apart" in r])}
        far = far and [wording("critic and judge: agreements too far apart for chance", pairs="; ".join(
            f"{k}, {x['path']}: {' against '.join(x['written'])}, {x['errors_apart']} of their combined errors apart" for k, x in far.items()))] or []
        # The judge alone looks at what was made again.
        assessment = remade or tested or c["review"] == "flat" or assess(t, archive, "result", "release", basis, evidence, "critic", " ".join([wording("critic: the result"), *far]))
        if b.ordinary(s):
            # The figures are looked at beside the review of the numbers, which never waits for that. What is found joins it when it comes.
            exhibits.inspect(t, archive)
            delivery.look(t, archive, first=True)
            s["room"][0] = max(1, s["room"][0])
        if "proofreader" in s["models"] and not remade and not tested and c["review"] != "flat":  # beside the critic, without the plan and what others said. The judge waits for it, not for one that does not come
            seen = {k: evidence[k] for k in ("products", "reports", "supplied")} | dict(questions={}, manifest={k: dict(arms=w["arms"], code={r: {n: x[n] for n in ("program.py", "files") if n in x} for r, x in w.get("code", {}).items()}) for k, w in evidence["manifest"].items()})
            second = assess(t, archive, "numbers", "release", basis, seen, "proofreader", wording("proofreader: the task")) or silent(s, s["requests"]["numbers/"+basis])
            assessment = second and assessment
            evidence |= given(unchecked=isinstance(second, dict) and second["decision"]["limitation"])
        if not assessment:
            return t
        # What a reviewer took back at its second look is no finding any more. The judge still reads it, with the reason.
        evidence |= given(challenge=isinstance(assessment, dict) and dict(assessment, decision={k: x for k, x in assessment["decision"].items() if k != "second_look"}),
                          withdrawn=[f"{x['remark']} Withdrawn, because: {x['because']}" for stage in ("result", "numbers") if isinstance(r := s["overrides"].get(f"{stage}/{basis}"), dict)
                                     for x in r["decision"].get("second_look", {}).values() if x["outcome"] == "withdrawn"])
        if candidate.get("reader") and s["effects"][candidate["reader"]]["status"] in {"issued","unknown"}:
            return t
        docket = hearing.docket(s,candidate,evidence)
        # What was said on a plan about the text of a step that nobody writes any more is heard here as well.
        evidence |= given(unproductive=candidate.get("unproductive"), delivery=delivery.heard(archive, s, delivery.own(candidate)), remarks={
            k: d["request"]+d.get("said", "")+d.get("looked", "") for k, d in s["duties"].items() if d.get("about", {}).items() & candidate.get("measured", products).items() or d["kind"] == "wording"
            and d["status"] == "open" and d["target"] in {*work, "release", "study"} and any(r["id"] == d["basis"] for r in s["revisions"])})
        hearing.attach(archive,s,evidence)
        # As it will be after this turn. A number found wrong comes before the paper (shortfall).
        guarded = bool(s["grants"] or s.get("confirmation_grant"))
        over = OPENED*guarded or shortfall(dict(s, calls=s["calls"]+1, selected=None), t["now"]) or NO_MORE*("unproductive" in candidate) or SETTLED*(spent(s) and partial(s))
        more = [wording("adjudicator: no order is carried out any more", why=over.removeprefix("Not tested: "))] if over else [
            wording("adjudicator: one correction is left") if partial(s) else wording("adjudicator: the work goes on")]*bool(s.get("corrected"))
        verdict = assess(t, archive, "decision", "release", docket["id"], evidence, "meta" if c["mode"]=="research" or s.get("proposals") else "adjudicator",
                         wording("adjudicator: files made again", files=", ".join(remade)) if remade else " ".join([
                             wording("adjudicator: an ordered test is back", tests=", ".join(tested)) if tested else wording("adjudicator: the final decision"), *more,
                             *[wording("adjudicator: ordered tests came with it", tests=", ".join(beside))]*bool(beside),
                             *[wording("adjudicator: entry by entry")]*any(d["kind"] in hearing.STANDING for d in evidence["questions"].values()), *[wording("adjudicator: the data of this stage were opened")]*guarded, *far]))
        if not verdict:
            return t
        decision = verdict["decision"]
        sent_back = [s["duties"].get(k) or {} for k, r in decision["rulings"].items() if r["action"] == "redirect"]
        agreed = [{d["target"]: d["request"]} for d in sent_back if d.get("display")]  # an order for a text or a picture, confirmed
        if decision["action"] == "question" and not any(decision["questions"].values()) and (any(decision.get("wording", {}).values())
                or b.ordinary(s) and (decision.get("redraw") or agreed) and len(agreed) == len(sent_back)):
            decision["action"] = "proceed"  # text or a picture alone does not hold the delivery, once each finding has its ruling
        # The first answer of a large request is corrected once, because its rest comes first. Any other is worked on until nothing that matters is open,
        # the time ends or a round has settled nothing. Before one is out, a number is corrected once: then an answer goes out, and further work follows it.
        wrong = any(hearing.concerns(s, decision, x) for x in (candidate, s.get("accepted"), s.get("earlier")) if x)
        idle = s.get("corrected") and (SETTLED if partial(s) else NO_MORE*all(decision["rulings"].get(d, {}).get("action") in {None, "redirect"}
                for k in s["corrected"] if k in s["plan"]["steps"] for d in s["plan"]["steps"][k]["addresses"]))
        last = NO_MORE if "unproductive" in candidate else idle if decision["action"] == "proceed" else s.get("corrected") and (spent(s) or not wrong) and SETTLED
        if "outcome" not in docket:
            told = wording("adjudicator: no further correction follows")
            try:
                if (spent(s) and b.ordinary(s) and "unproductive" not in candidate and decision["action"] in {"revise", "question"}
                        and untold(archive, s["requests"][verdict["address"]], verdict["actor"], told)):
                    raise ValueError(told)
                if rival and decision["action"] == "proceed" and not decision.get("earlier") and not decision.get("better") and untold(
                        archive, s["requests"][verdict["address"]], verdict["actor"], told := wording("adjudicator: why the new answer is better")):
                    raise ValueError(told)
                if (mute := [k for k, r in decision["rulings"].items() if r["action"] == "defend" and hearing.undecided(s, k)]) and untold(
                        archive, s["requests"][verdict["address"]], verdict["actor"], told := wording("adjudicator: a test that cannot tell", findings=", ".join(mute))):
                    raise ValueError(told)
                if decision["action"] == "proceed" and not decision.get("earlier") and (same := hearing.unmoved(archive, s, candidate, decision)) and untold(
                        archive, s["requests"][verdict["address"]], verdict["actor"], told := wording("adjudicator: applied, and the file stands as before", places="; ".join(same[:12]))):
                    raise ValueError(told)
                late = hearing.decide(s, candidate, docket, verdict, not shortfall(s,t["now"],programs=0,turns=1),
                                      not (guarded or last or partial(s) or shortfall(s, t["now"], out=decision["action"] == "proceed")))
            except ValueError as exc:
                row = s["requests"][verdict["address"]]
                row["failure"] = str(exc)
                del s["overrides"][verdict["address"]]
                return t
            docket["outcome"] = verdict["address"]
            if decision["questions"] or decision.get("wording"):
                questions(s,"decision",basis,verdict)
            texts = {n: h for n, h in decision.get("text", {}).items() if n in products and re.fullmatch("[0-9a-f]{64}", h) and (archive.objects/h).is_file()}
            if texts := {n: h for n, h in texts.items() if n.endswith(TEXTS) or n.endswith(DATA)  # as it stands now, or as the judge saw it before the delivery worker's reply
                         and not all(delivery.altered(archive, n, x, h, b.compared(s, n), products[n], s["work"]) for x in (delivery.form(s, products)[n], products[n]))}:
                candidate["edited"] = {**candidate.get("edited", {}), **texts}
                for d in s["duties"].values():
                    if d.get("about", {}).keys() & texts.keys() and verdict["actor"] not in d["sources"]:
                        del d["about"]
                        d.update(status="resolved", owner="consumer", reason="The judge corrected the text.")
            if late:
                t["route"] = "release"
                return t
        elif (not hearing.settled(s, candidate) and hearing.arrivals(s,candidate,docket) - {*candidate.get("unfinished", ())}
              and not shortfall(s, t["now"], programs=0, turns=1)):
            candidate.setdefault("prior_hearings", []).append(candidate.pop("hearing"))
            s["candidate"] = reopened(candidate)
            t["route"] = "release"
            return t
        if decision["action"] in {"revise", "unsupported"}:
            if guarded:
                s.pop("accepted", None)
            for edition in filter(None, [s.get("selected"), *s["releases"][-1:], s.get("accepted")]):
                # Only a person withdraws what is delivered. The finding stands beside it until a better answer replaces it.
                if hearing.concerns(s, decision, edition):
                    edition["challenged"] = dict(claim=decision["inference"]["claim"], because=decision["inference"]["because"], by=verdict["actor"], seen=candidate.get("seen", []))
        short = OPENED if guarded else shortfall(s, t["now"], out=decision["action"] == "proceed")
        if decision["action"] == "unsupported" and (guarded or last or short or c["mode"] == "research"):
            s.get("accepted", {})["kept"] = True  # as if the judge had kept it: nothing goes on from the plan that he refused
            if guarded or not (s.get("accepted") and fall_back(t, decision["inference"]["claim"]) or go_on(t, decision["inference"])):
                b.end(s, decision["inference"]["claim"], **verdict)
            return t
        support = sorted({parent for k in work if k not in lineage and hearing.cites(decision,k)
                          for parent in b.lineage(s,k)})
        judged = dict(id=basis, access=candidate["access"], files=products, lineage=lineage, attempt=0, seen=candidate.get("seen", list(work)),
                      revision=candidate["revision"], status="candidate", decision=verdict, support=support)
        # What was ordered for texts and figures together with a correction stands if that did not come, and what waited for it follows it.
        first = decision["action"] == "proceed" and ((candidate.get("unproductive") or {}).get("challenge") or s.get("corrected") and s["challenge"]) or {}
        orders = joined((first.get("redraw") or {}).get("orders", {}), *agreed, decision.get("redraw", {}))
        orders = {n: x for n, x in orders.items() if candidate.get("edited", {}).get(n) != decision.get("text", {}).get(n, "")}  # it corrected that one itself
        decision = dict(decision, redraw=orders)
        mine = candidate["revision"] == s["revision"]  # the plan in force made this answer. Another one can draw nothing for it
        if decision["action"] == "proceed" and decision.get("earlier") and before:
            kept = reopened(s.pop("earlier", before))
            if kept["id"] not in s.get("refuted", {}):  # it goes out with this ruling, as an edition of its own
                s["accepted"] = dict(kept, id=digest([kept["id"], verdict["address"]]), decision=verdict, seen=judged["seen"])
                unsent(s, orders, (), verdict["actor"], basis)
                if fall_back(t, decision["limitation"]):
                    return t
        if orders and mine:
            left = exhibits.spend(s, orders)
            # With its one redraw spent, a display alone cannot hold back checked numbers.
            settled = decision["action"] != "unsupported" and not left and not any(decision["questions"].values()) and hearing.accounted(s, candidate)
            decision = dict(decision, redraw=left, **({"action": "proceed"} if settled else {}))
        if decision["action"] == "proceed":
            # The judge accepts the answer, and it goes out. A figure that is to be redrawn and a calculation ordered beside it follow the
            # delivery. Without time for that the order goes out as a limitation.
            if b.ordinary(s):
                later = {n: x for n, x in decision["redraw"].items() if mine and not shortfall(s, t["now"], programs=1, turns=2, out=True) and maker(s, n)}
                unsent(s, decision["redraw"], later, verdict["actor"], basis)
                candidate["redraw"] = later
            elif decision["redraw"]:
                s["accepted"] = judged
                sent = redraw(t, decision["redraw"], verdict["actor"]) if mine and not short else ()
                unsent(s, decision["redraw"], sent, verdict["actor"], basis)
                if sent:
                    return t
                s.pop("accepted")
            made = {d for x in measured(s, candidate) for d in s["plan"]["steps"][x]["addresses"]}
            waits = {k: "Measured, and not judged when this answer went out." if k in made else
                     "Its measurement was still under way when this answer went out." for k in sorted(hearing.later(s, candidate))}
            if short or last:
                limit(s, candidate, short or last, whole=False)
            else:
                waits |= (new := {k: "Ordered with the acceptance and not tested when this answer went out." for k, d in hearing.relevant(s, candidate).items() if d["status"] != "pending"})
                for n in b.unordered(dict(s, releases=[basis])) if mine else ():  # an order for a check that nobody has begun is carried out by that check, and no planner makes a second one
                    # Only its first calculator reads the order. The judge has seen the results and may name a number: the second calculation checks what was planned.
                    s["plan"]["steps"][n]["addresses"] += [k for k in new if s["duties"][k]["request"].startswith(n+": ")]
            for k, why in waits.items():
                s["duties"][k]["reason"] = why
                candidate.setdefault("unfinished", {})[k] = s["duties"][k]["request"]
        elif decision["action"] != "proceed" or decision.get("redraw") or not hearing.accounted(s,candidate):
            if guarded or "unproductive" in candidate:
                if not (s.get("accepted") and fall_back(t, NO_MORE) or not guarded and go_on(t, decision["inference"])):
                    b.end(s, decision["inference"]["claim"], **verdict)
                return t
            # A number found wrong is measured again first. Its report and figures are then made from the corrected one, with the judge's orders for them.
            # A judge who revises means the number, wherever the order is filed or if it names none, unless it is one for the text or picture itself.
            left = {k: d for k, d in hearing.relevant(s, candidate).items() if d["status"] != "pending"}
            ordered = {k for k, d in left.items() if verdict["actor"] in d["sources"] or decision["rulings"].get(k, {}).get("action") == "redirect"}
            revised = decision["action"] in {"revise", "unsupported"}
            number = revised and not ordered or any(
                not display_target(s["plan"], d["target"]) or k in ordered and revised and not d.get("display") if d["target"] in s["work"] else
                k in ordered and not d.get("display") for k, d in left.items())
            if not number and mine and not shortfall(s, t["now"], programs=1, turns=2) and (sent := redraw(t, decision["redraw"], verdict["actor"])):
                unsent(s, decision["redraw"], sent, verdict["actor"], basis)
                s["earlier"] = not fuller(s, judged) and s.get("accepted") or judged  # should the new text or picture not come in time
                return t
            figures = dict(orders=orders, source=verdict["actor"])
            if short or last:
                s["challenge"] = dict(verdict, redraw=figures)
                no_more(t, short or last)
                return t
            if not ordered:
                board.ask(s,"rebuttal","release",decision["discriminator"],basis=basis,source=verdict["actor"])
            s.update(phase="supplement", earlier=not fuller(s, judged) and s.get("accepted") or judged, challenge=dict(verdict, beside=not wrong, redraw=figures))
            t["route"] = "supplement"
            return t
        candidate["decision"] = verdict
        # A side measurement can justify a finding without supplying a result file.
        candidate["support"] = support
    elif not hearing.accounted(s,candidate):
        return t
    return deliver(t, archive, candidate)


def fuller(s, judged):
    """This judged answer holds files of the request that the accepted one lacks: the rest of a large request."""
    return bool(s["contract"]["deliverables"].keys() & (judged or {}).get("files", {}).keys() - (s.get("accepted") or {}).get("files", {}).keys())


def partial(s):
    """Is more of a large request still to come than the judged answer holds?"""
    return bool(s["plan"].get("later", {}).keys() - (s["candidate"] or {}).get("files", {}).keys())


def replaced(archive, s, candidate):
    """The answer that is out, if this one changes a number of it. The judge decides between the two."""
    out = s.get("accepted") or {}
    return out if out.get("decision") and exhibits.moved(archive, delivery.own(out), delivery.own(candidate)) else None


def spent(s):
    """Was a number of this answer corrected already? Orders that came with an acceptance, or about a step beside the answer, corrected none."""
    return bool(s.get("corrected")) and (not s["challenge"].get("beside") if s.get("earlier") else not s.get("accepted"))


def joined(*orders):
    """The orders of several readers by file or step. None takes the place of another."""
    return {n: "\n".join(dict.fromkeys(x[n] for x in orders if n in x)) for n in dict.fromkeys(n for x in orders for n in x)}


def unsent(s, orders, sent, source, basis):
    """A figure that cannot be drawn again leaves an open finding. The others are heard again as they come."""
    for name, text in orders.items():
        if name not in sent:
            board.ask(s,"producer","release",f"{name}: {text.rstrip('.')}. {exhibits.UNSENT}",source=source,basis=basis)


def read_again(t, archive, candidate, before, files):
    """What the judge wrote itself, others read before it goes out: its version of a text and the end of the report, each reader a share of the new
    sentences. Returns the files and ruling with what they put right, or None for the files while one still reads. Without time, or if its one turn fails, a share goes out as it is."""
    from .hall import session, story
    s, verdict = t["state"], candidate.get("decision") or {}
    name, places_read = report(s, delivery.own(candidate)), []
    old, new = verdict.setdefault("texts", [{n: x[n] for n in files if files[n] != before[n]} for x in (before, files)])  # the end of the report can grow meanwhile
    said, out = [*delivery.sentences(archive, old, new).items()]*(bool(verdict) and "delivery" in s["models"]), files
    for k in range(n := -(-len(said)//SHARE)):
        share = dict(said[k*len(said)//n:(k+1)*len(said)//n])
        at = "reading/"+digest([candidate["id"], old, new, *share])  # the same text after another word of the judge keeps its reader
        row = s["requests"].get(at, {})
        if row.get("failure") or s["effects"].get(row.get("waiting"), {}).get("status") == "failed" or not row and t["now"]+turn_seconds(s, max)+CLOSING >= (s["contract"]["deadline"] or float("inf")):
            continue
        (own, work), log = b.behind(s, candidate), session(archive.root, verdict["actor"])
        s["room"][0] = max(1, s["room"][0])
        if not (got := solicit(t, archive, at, "auditor", "release", at, delivery.Reading, wording("auditor: what the judge wrote"), dict(
                sentences=share, before=preview(archive, old), after=preview(archive, new), supplied=preview(archive, s["ports"], s["contract"]["sources"]),
                **given(ordered=given(files={**exhibits.orders(s, candidate), **candidate.get("redraw", {})}, calculations={k: q for k, q in verdict["decision"].get("questions", {}).items() if q})),
                judge=preview(archive, {"session.txt": archive.put(story(log).encode())} if log else {}),
                evidence=hearing.evidence(archive, dict(s, plan=own["plan"], revisions=[own]), files, {k: w for k, w in work.items() if w and w["status"] == "applied"})), seconds=1500)):
            out = out if s["expired"] else None  # at the end of the study what they have put right by then goes out
            continue
        with refusing(s, at):
            places = delivery.Reading.model_validate(got[0]).replacements
            "read" in row or delivery.mended(archive, s, new, places)
            row["read"], out = True, out and out | delivery.mended(archive, s, {n: out[n] for n in new}, places, True)
            places_read.extend(x for x in places if x.file == name)
    if out and places_read and verdict.get("decision"):
        verdict = delivery.put_right(verdict, delivery.read(archive.get(new[name])), places_read)
    return out, verdict


def report(s, files):
    """The name of the text that a person reads first among these files."""
    return next((n for n in sorted(files.keys() & b.products(s), key=lambda n: (n!="report.md", n)) if n.endswith(".md")), None)


def deliver(t, archive, candidate):
    """Read back the accepted files and hand them over."""
    s, c = t["state"], t["state"]["contract"]
    basis, products = candidate["id"], candidate["files"]
    if candidate["status"]=="delivered":  # fallback after an optional comparison, never publish twice
        b.forget(s, *TRIED)
        s["phase"] = "delivered"
        return follow(t, candidate)
    # Many people open the report alone. What the review left open is written at its end before the readback, so what is checked is what they get.
    # An objection that came during the readback, with no time left to hear it, is written there as well.
    hearing.leave(s, candidate)
    if not candidate.get("reviewed"):
        approve(s, "review", basis, "scientific review" if c["level"]!="inspection" else "inspection",
                candidate.get("decision",{}).get("decision",{}).get("limitation","reversible inspection only")
                + "".join(f" Open: {q}" for q in candidate.get("unfinished", {}).values()))
        candidate.update(reviewed=True,status="staged")
    own = candidate.get("measured", products)
    before = delivery.form(s, own)
    files = before | candidate.get("edited", {})
    if b.ordinary(s):  # an ordered test makes none of the asked files. Its result lies beside them, and the end of the report gives the numbers of one that nobody has judged
        waiting, used, aside = measured(s, candidate), relied(archive, s, candidate), unused(s, candidate)
        back = findings(archive, s, [k for k, w in s["work"].items() if k in waiting or k in used or k in aside or w["status"] == "applied" and s["plan"]["steps"][k].get("decides")], files)
        there = {x["file"]: x["digest"] for x in back.values() if files.get(x["file"], x["digest"]) == x["digest"]}
        before, files = before | there, files | there
        candidate["awaiting"] = {k: back[k] for k in waiting if k in back}
        candidate["unused"] = {k: back[k] for k in aside if k in back and k not in waiting}
        # The numbers of a calculation beside the answer stand in no file that the answer's own steps wrote. The report quotes them, so RAVEL's own result file gets them as well.
        rows = {k: dict(question=back[k]["question"], file=back[k]["file"], numbers=named(archive.glance(back[k]["digest"], 2**25),
                        (s["plan"]["steps"][k]["repeat"] or {}).get("fields", ()))) for k in sorted(used & back.keys()) if back[k]["file"] in there}
        told = c["deliverables"].get("result.json", "").partition("\n"+intake.REPRODUCES)[0].removesuffix("\n"+wording("every worker: a file with limits of the study's own"))
        if ours := "result.json" in files and told == intake.ANSWER["result.json"]:
            before, files = (x | {"result.json": delivery.further(archive, x["result.json"], rows)} for x in (before, files))
        candidate["further"] = dict(files=[x["file"] for x in rows.values()], table=ours and files["result.json"] != (delivery.form(s, own) | candidate.get("edited", {}))["result.json"])
    note = page.closing(s, candidate)
    if name := report(s, own):
        if note:
            files[name] = archive.put(archive.get(files[name]).read_bytes().rstrip()+note.encode())
    # Sentences that went out before are read again only if another file than a picture has changed beside them.
    before |= {n: h for x in s["releases"][-1:] if delivery.address(s, delivery.own(x)) == delivery.address(s, own) for n, h in x["files"].items() if delivery.own(x).get(n) == own.get(n)}
    before, files = ({n: delivery.plain(archive, n, h) if n in c["deliverables"] else h for n, h in x.items()} for x in (before, files))
    files, verdict = read_again(t, archive, candidate, before, files)
    if files is None:
        return t
    if name and note and (told := page.assumed(s, candidate)):  # the account of the numbers and the plan's own words, which their critics have read
        files = files | {name: archive.put(archive.get(files[name]).read_bytes().rstrip()+told.encode())}
    if files != own:
        candidate.update(measured=own, files=files)
    if candidate.pop("read", products) != candidate["files"] and candidate.pop("reader", None):  # the end of its report says something else now
        candidate.update(attempt=candidate["attempt"]+1, status="staged")
    products = candidate["files"]
    if not candidate.get("reader"):
        # A file asked for later, for which no plan came, is an open request and no reason to keep the others back.
        opened = dict(c["reader"], args=[n for n in c["reader"]["args"] if n in products or n not in c["deliverables"]])
        candidate |= given(reader=issue(t, "release", basis, "delivery", opened, products, candidate["attempt"], kind="delivery"))
        return t
    fx = s["effects"][candidate["reader"]]
    if fx["status"] not in {"failed", "returned"}:
        return t
    try:
        if fx["status"] == "failed":
            raise ValueError(fx["receipt"]["error"])
        receipt = archive.read(fx["receipt"]["outputs"]["receipt.json"])
        seen = receipt["observation"]
        # Zero events and a negative answer are meaningful observations.
        if (receipt["used"] not in (products, {n: h for n, h in products.items() if n in c["deliverables"]}) or seen is None or
                isinstance(seen, (str, list, dict)) and not (seen.strip() if isinstance(seen, str) else seen)):
            raise ValueError("the reader did not confirm the exact released objects")
        for h in products.values():
            archive.get(h)
    except (KeyError, TypeError, ValueError) as exc:
        candidate.update(status="failed", error=str(exc))
        return t
    if verdict.get("decision"):
        candidate["decision"] = verdict
    hearing.finish(s, candidate)
    b.forget(s, *TRIED)
    # The figure reviews go with the edition: a later candidate's review must not stand beside these pictures.
    # The next edition starts from what the judge wrote with the corrections of its last readers.
    candidate.update(status="delivered", receipt=receipt, delivered=t["now"], figures=exhibits.marks(s, candidate), edited={
        n: page.authored(archive, products[n]) for n in candidate.get("edited", {})})
    approve(s, "release", basis, "mandate", "Deliver the verified files to "+c["audience"])
    if s.get("refused"):
        candidate["refused"] = b.turned_down(s)
    s["releases"].append(candidate.copy())
    s.update(selected=candidate.copy(), phase="delivered")
    t["log"].append(["P4–5",basis])
    # Orders given with the acceptance, optional questions and follow-ups come after the first readback. The delivered
    # edition stands meanwhile. They use the ordinary hearing and its fallback.
    # No order follows an answer that the judge chose over its correction: what still runs belongs to the plan of that correction. The rest of the request does (follow).
    ours = c["level"] != "inspection" and not s["grants"] and not s.get("confirmation_grant") and candidate["revision"] == s["revision"]
    spare, redo = ours and not shortfall(s,t["now"]), ours and not shortfall(s,t["now"],programs=1,turns=2)
    looking = redo and b.ordinary(s) and exhibits.looking(t, archive, candidate)
    ordered = candidate.get("redraw", {})
    s.get("challenge", {}).pop("redraw", None)
    figures = dict(orders=joined(exhibits.orders(s, candidate), ordered), source=candidate["decision"]["actor"] if ordered else "")
    if spare and candidate.get("unfinished") and any(not d.get("display") for d in hearing.relevant(s, candidate).values()):
        s.update(accepted=candidate.copy(), candidate=candidate, phase="supplement", challenge=dict(candidate["decision"], redraw=figures))
        t["route"] = "supplement"
    elif redo and redraw(t, **figures):
        s["accepted"] = candidate.copy()
    else:
        follow(t, candidate, looking)
    return t


def follow(t, edition, looking=False):
    """An answer is out. The work beside it goes on until it is heard, also if no plan came for what the judge ordered. Then comes the paper.
    If the judge kept an answer over its correction, the plan in force leads to the refused number, and so do the files made since. If nobody got the
    correction to run, what still has to come would wait for it for ever. What is still open of the request is then made from the plan of the answer that
    is out, with the results that stood under it."""
    s, kept = t["state"], edition.pop("kept", None) or (edition.get("decision") or {}).get("decision", {}).get("earlier")
    gone = edition["revision"] != s["revision"] and unsolved(s).intersection(*[{k for n, ref in s["plan"].get("later", {}).items() if n not in edition["files"] for k in b.lineage(s, ref.partition("/")[0])}])
    if (kept or gone) and (row := b.behind(s, edition))[0]["plan"].get("later", {}).keys() - edition["files"].keys():
        asked = set(s["duties"])
        with suppress(ValueError):  # as in widen
            if row[0]["id"] != s["revision"]:
                renew(s, row[0]["plan"], "", why := ("The judge kept this answer over its correction." if kept else "Nobody got the correction of this answer to run.") + " The rest of the request is made from its plan")
                for k in s["duties"].keys() - asked:  # nobody restores a step of that correction
                    s["duties"][k].update(status="resolved", owner="consumer", reason=why)
                s.update(candidate=edition, phase="delivered")
            s["work"] |= {k: w for k, w in row[1].items() if w and w["status"] == "applied" and w["basis"] == s["work"][k]["basis"]}
            kept = None
    # What has come back since only has to be heard, and so has what is still under way once its programs are written.
    back, beside = unheard(s, edition)
    # With a paper to come, what is still under way for the request may take as long as its limit. If that and one round of reviewers do not fit,
    # the paper begins meanwhile, and what comes back during it is taken in (taken_in).
    ahead = max([fx["due"]-t["now"] for fx in of_them(s, awaited(s, t["now"]))[1] if fx.get("due")] * bool(s["contract"].get("paper")) + [0])
    if looking or (not kept and b.ordinary(s) and (edition["revision"] == s["revision"] or s["plan"].get("later")) and beside
                   and not shortfall(s, t["now"], ahead=ahead, programs=0 if back else sum(unwritten_programs(s["plan"]["steps"][k], s["work"][k]["code"]) for k in beside), turns=readers(s, edition), room=min)):
        s.update(accepted=edition.copy(), candidate=None, phase="active")
        t["route"] = "measure"
    elif (kept or not widen(t)) and s["contract"].get("paper") and s.get("selected"):
        paper.begin(s)
        s["paper"]["had"] = sorted(of_them(s, set(s["work"]))[0])
        t["route"] = "write"
    return t


def display_target(plan, name):
    """Resolve one exact leaf. A filename cannot conceal a different step."""
    steps = plan["steps"]
    key = plan["products"][name].split("/",1)[0] if name in plan["products"] else name
    if key not in steps or (name in steps and name != key):
        return
    step = steps[key]
    if step["kind"]!="present" or step["repeat"] or not (step["run"]["program"] or step["run"]["author"]):
        return
    if any(ref.startswith(key+"/") for x in steps.values() for ref in x["inputs"].values()):
        return
    if any(ref.startswith(key+"/") for ref in plan["products"].values()):
        return key


def maker(s, name):
    """The step whose file can be made again: the one that only presents it, or a finished one, beside which a small step then makes it.
    The name of a step that measures is no file. An order for it asks for another number."""
    plan = s["plan"]
    if key := display_target(plan, name):
        return key
    key = plan["products"].get(name, name).split("/")[0]
    if b.ordinary(s) and s["work"].get(key, {}).get("status") == "applied" and (name in plan["products"] or plan["steps"][key]["kind"] == "present"):
        return key


def again(s, orders, source):
    """A table, card, program or picture out of a finished calculation is made again by a step of its own. It reads what that calculation read
    and wrote, and measures nothing. Return the orders by file and each new step with the calculation behind it."""
    plan, steps, products, behind, asked = s["plan"], {}, {}, {}, dict(orders)
    for name in orders:
        if (old := maker(s, name)) and not display_target(plan, name):
            key = f"{old}-again-{len(s['revisions'])}"
            files = {n: ref.partition("/")[2] for n, ref in plan["products"].items() if ref.startswith(old+"/") and name in (n, old)}
            asked = joined(asked, {n: orders[name] for n in files if n != name})
            products |= {n: f"{key}/{f}" for n, f in files.items()}
            behind[key], made = old, {*files.values(), *steps.get(key, {}).get("run", {}).get("outputs", ())}
            read = plan["steps"][old]["inputs"] | {f: f"{old}/{f}" for f in s["work"][old]["arms"]["producer"]["outputs"] if f in plan["steps"][old]["run"]["outputs"]}
            steps[key] = dict(kind="present", question=wording("present: a file is made again", step=old), methods=plan["steps"][old]["methods"],
                              inputs={"before-"*(f in made)+f: ref for f, ref in read.items()},
                              run=dict(tool=plan["steps"][old]["run"]["tool"], author=True, outputs=sorted(made)))
    try:
        renew(s, dict(steps=plan["steps"] | steps, products=plan["products"] | products), source, "A requested file is made again from the finished numbers")
    except ValueError:  # there is no such step, or the plan has no room for it
        return orders, {}
    return asked, behind


def order_figures(s, plan, orders):
    """Group orders by the step that draws the figure and keep them for its maker. Never let a figure order edit the experiment."""
    steps = {}
    if s["contract"]["confirmation"] or s["access"]!="expected" or s["grants"]:
        return steps
    for name, text in orders.items():
        if key := display_target(plan, name):
            steps.setdefault(key, {})[name] = text
            # Kept by the exact step, so a repair upstream does not lose an order.
            kept = s.setdefault("redraws", {}).setdefault(digest(plan["steps"][key]), [])
            kept += [text]*(text not in kept)
    return steps


def renew(s, change, author, why):
    """The program itself changes what the plan in force hands over. No step that stands in it changes."""
    b.seal(s, s["plan"] | change, author or s["revisions"][-1]["author"])
    approve(s, "plan", s["draft"]["id"], "mandate", why)
    b.commission(s)


def compared(s, edition):
    """The same number can now have a check that the earlier hearing did not see."""
    return {k for k, run in edition.get("singles", {}).items() if (w := s["work"].get(k)) and w["status"] == "applied"
            and len(w["arms"]) == 2 and any(a["id"] == run for a in w["arms"].values())}


def unheard(s, edition):
    """The work that the judges of this answer have not seen: what is back, and all of it with what is still under way."""
    # A step that stands on one calculation while the other is under way, or just back, has not been heard for good.
    still = {k for k, w in s["work"].items() if w.get("once") and any(of_them(s, {k}, pending=True))}
    heard = {*edition.get("seen", s["work"])} - still - compared(s, edition)
    steps = [k for k, w in s["work"].items() if w["status"] != "failed" and k not in heard | b.unordered(dict(s, candidate=None))]
    return [k for k in steps if s["work"][k]["status"] == "applied"], steps


def awaited(s, now=None):
    """The calculations that a file of the request still waits for. The judges of the answer that is out have not seen them, and they are back, or they are
    under way and within their limit."""
    if not (out := s.get("selected")) or not b.ordinary(s):
        return []
    way = {k for _, ref in b.asked(s["plan"]) for k in b.lineage(s, ref.partition("/")[0])}
    made = {ref.partition("/")[0] for _, ref in b.asked(s["plan"])}
    feeds = lambda k: {r.partition("/")[0] for r in s["plan"]["steps"][k]["inputs"].values() if "/" in r}

    def of_use(k):  # its result is a requested one, or a step for one can begin with it now
        return k in made or any(s["work"][n]["status"] == "new" and k in feeds(n) and all(s["work"][p]["status"] == "applied" for p in feeds(n))
                                for n in way & s["work"].keys())

    def there(k):
        w = s["work"][k]
        arms = [*w["arms"].values(), *w.get("once", {}).get("arms", {}).values()]  # one that stands on one calculation is only waited for until the other
        return (w["status"] in {"applied", "observed"} and not w.get("once") and of_use(k)
                or (w["status"] == "owned" or w.get("once")) and len(arms) == 1+bool(s["plan"]["steps"][k]["repeat"]) and all(s["effects"][a["id"]]["status"] == "returned" for a in arms)
                or any(s["effects"][i]["body"]["kind"] == "actor" for i in of_them(s, {k})[0])
                or now is not None and any(fx.get("due", 0) > now for fx in of_them(s, {k})[1]))
    return [k for k in unheard(s, out)[1] if k in way and s["work"][k]["status"] != "disputed" and there(k)
            and not any(s["work"].get(x, {}).get("status") == "failed" for x in b.lineage(s, k))]


def of_them(s, steps, pending=False):
    """The turns and runs for these steps that are back, by name, and those that are under way."""
    # Only the live assignments count. A displaced run or a critic of the same step cannot interrupt a paper.
    ids = set()
    for k in steps:
        w = s["work"][k]
        arms = w["once"]["arms"] if pending else b.by_author(w)["arms"]
        ids.update(a["id"] for a in arms.values())
        for role in ([w["once"]["role"]] if pending else ("producer", "independent")):
            if key := s["requests"].get(f"code/{role}/{w['basis']}/{k}", {}).get("waiting"):
                ids.add(key)
    rows = [(n, s["effects"][n]) for n in sorted(ids & s["effects"].keys())]
    return {n for n, fx in rows if fx["status"] == "returned"}, [fx for _, fx in rows if fx["status"] in {"issued", "unknown"}]


def taken_in(t):
    """A calculation that the request waits for has come back while the paper is made. If it can still be heard, the paper stops where it is
    and is written anew after it."""
    s = t["state"]
    # One receipt of a pair does not shorten the other run. A finished author can start its run now.
    steps = awaited(s)
    if not of_them(s, steps)[0] - set(s["paper"].get("had", ())) or shortfall(
            s, t["now"], programs=sum(unwritten_programs(s["plan"]["steps"][k], b.by_author(s["work"][k])["code"]) for k in steps), turns=readers(s, s["selected"]), room=min):
        return False
    s["paper"]["paused"] = True
    s.update(accepted=s["selected"].copy(), candidate=None, phase="active")
    t["route"] = "measure"
    return True


def calculations(s, k):
    """What each calculation of this step is doing, for whoever writes of the study or judges it: the state and the time, and no number."""
    w, said = s["work"][k], {}
    for fx in sorted(s["effects"].values(), key=lambda x: x["issued"]):
        x = fx["body"]
        if (x["target"], x["basis"]) != (k, w["basis"]) or x["role"] not in CALCULATORS or x["kind"] not in {"run", "actor"}:
            continue
        run = x["kind"] == "run"
        state = (("back since" if run else "program written and not yet run, since") if fx["status"] == "returned" else
                 ("running since" if run else "program being written since") if fx["status"] in {"issued", "unknown"} else "lost at")
        said["first calculation" if x["role"] == "producer" else "second calculation"] = state + time.strftime(" %H:%M UTC", time.gmtime(fx.get("closed", fx["issued"])))
    return said


def unused(s, edition):
    """The calculations of the request that are back, stand in no file of this answer and have not been compared."""
    way = {k for _, ref in b.asked(s["plan"]) for k in b.lineage(s, ref.partition("/")[0])} - set(edition.get("lineage", ()))
    return [k for k, w in s["work"].items() if k in way and s["plan"]["steps"][k]["repeat"] and (w.get("once") or w["status"] not in {"applied", "disputed"}) and ("standing" in w or returned(s, k, False))]


def readers(s, edition):
    """How many replies the next hearing takes: the judge's, and the critic's unless it is about ordered tests with a rule."""
    back, steps = unheard(s, edition)
    return 2 - bool(b.tests(s, back or steps))


def hear_now(s, now):
    """An answer is out, and the time is just enough to hear what has come back since."""
    return s["contract"]["deadline"] and now >= s["contract"]["deadline"]-shortfall(s, None, programs=0, turns=3)


def widen(t):
    """The first answer of a large request is out. The next holds the whole of it (Plan.later), or what is there when no more can come. It waits for
    a correction of the first, but not longer than it can still be heard: then the files that are being corrected stay as they went out."""
    s, plan = t["state"], t["state"]["plan"]
    there = lambda k, _, name: s["work"].get(k, {}).get("status") == "applied" and name in s["work"][k]["arms"]["producer"]["outputs"]
    out, own = s["candidate"] or s.get("accepted") or {}, plan["products"]
    if hear_now(s, t["now"]):
        was = next((r["plan"]["products"] for r in s["revisions"] if r["id"] == out.get("revision")), {})
        own = {n: ref if there(*ref.partition("/")) else was.get(n, "") for n, ref in own.items()}
    more = {n: ref for n, ref in plan.get("later", {}).items() if ref != own.get(n) and there(*ref.partition("/"))}
    if more and out.get("status") == "delivered" and all(there(*ref.partition("/")) for ref in own.values()) and not shortfall(s, t["now"], programs=0, turns=2, room=min):
        with suppress(ValueError):  # a person has asked for another file since, for which no plan has come
            renew(s, dict(products=own | more), "", "The first answer is out, and more of the request is there")
            b.forget(s, "corrected", "earlier")
            for d in s["duties"].values():  # what this study can settle and the first answer left open is heard again with the whole
                if d["status"] == "limited" and hearing.work((d.get("decisions") or [{}])[-1]):
                    d.update(status="open", owner="coordinator")
            s["accepted"] = out.copy()
            t["route"] = "release"
            return True
    return False


def go_on(t, said):
    """The judge refused the first part of a large request for good, and nothing is out. What the plan holds beyond it (Plan.later) becomes an answer of its
    own: its work goes on, and a critic and a judge hear it. The refused files leave the request. Whoever works on the rest, and whoever reads it, is told
    which they are and why. Files that hang on a step that failed follow as the second part, if they come."""
    s, plan, c = t["state"], t["state"]["plan"], t["state"]["contract"]
    way = lambda ref: b.lineage(s, ref.partition("/")[0])
    more = {n: ref for n, ref in plan.get("later", {}).items() if ref != plan["products"].get(n)}
    failed = {k for k, w in s["work"].items() if w["status"] in {"failed", "disputed"}}
    first = next(filter(None, ({n: ref for n, ref in more.items() if not bad.intersection(way(ref))} for bad in (failed, unsolved(s)))), None)
    if not first or not b.ordinary(s) or s["releases"] or shortfall(s, t["now"], turns=2, room=min, programs=sum(unwritten_programs(
            plan["steps"][k], s["work"][k]["code"]) for k in {k for ref in first.values() for k in way(ref)} & s["work"].keys() if s["work"][k]["status"] != "applied")):
        return False
    gone = {n: text for n, text in c["deliverables"].items() if n not in more}
    s["refused"] = dict(files=gone, claim=said["claim"], because=said["because"])
    s["contract"] = c | dict(deliverables={n: c["deliverables"][n] for n in more}, reader=dict(c["reader"], args=[n for n in c["reader"]["args"] if n not in gone]))
    behind = {k for ref in more.values() for k in way(ref)}
    for d in s["duties"].values():
        if d["status"] in {"open", "answered", "pending"} and d["target"] not in behind:
            d.update(status="resolved", owner="consumer", reason="The judge refused the part of the request that it belongs to.")
    renew(s, dict(products=first, later=more if first != more else {}), "", "The judge refused the first part for good. The rest of the request becomes an answer of its own")
    b.forget(s, *TRIED, "challenge", "method_return", "former_plan", "draft")
    s.update(candidate=None, phase="active")
    t["route"] = "measure"
    return True


def redraw(t, orders, source=""):
    """A figure goes back to its maker the way a broken program does, once. One that a correction has made new is ordered with its first program.
    Return the names that went."""
    s, sent = t["state"], set()
    basis = s["candidate"]["id"] if s.get("candidate") else s["revision"]
    orders, behind = again(s, orders, source)
    for k, asked in order_figures(s, s["plan"], orders).items():
        w, run = s["work"][k], s["plan"]["steps"][k]["run"]
        if k in behind:  # its author sees the program that wrote the file, and the reviewers both versions
            old, first = s["work"][behind[k]], s["plan"]["steps"][behind[k]]["run"]
            w["redrawn"] = dict(producer=dict(old["arms"]["producer"], problem=_middle("\n".join(asked.values())), program=old["code"].get("producer", first)["program"]))
        if made := bool(w["arms"]):
            if run["program"]:  # it stood in the plan. Now the figure maker takes it over.
                w["code"].setdefault("producer", run)
                s["requests"].setdefault(f"code/producer/{w['basis']}/{k}", dict(role="illustrator", target=k, basis=w["basis"],
                                         turns=[], notes=[], reply=dict(program=run["program"]), actor=s["revision"]))
            if not return_to_author(s, k, "producer", w, "Correct the rendering: "+"\n".join(dict.fromkeys(asked.values())), "redrawn"):
                continue
        for message in asked.values() if source else ():
            s["duties"][board.ask(s,"producer",k,message,source=source,basis=basis)]["display"] = True
        if made:  # The new program may fail once, like any other.
            w.update(status="new", incomplete={}, reruns={}, requested_outputs=[s["plan"]["products"][n].split("/",1)[1] for n in asked if n!=k])
        sent |= {*asked, behind.get(k, k)}
    if sent:
        s.update(phase="active", candidate=None)
        t["route"] = "measure"
    return sent


def remake(t, files, text, source, insist=False):
    """Finished files of the answer that is out are wrong or lack something, and nobody has them in hand. They are made again beside it out of the finished
    numbers, as on a judge's order. The answer stands meanwhile, and a judge hears the new version. A number that has to be measured again is no such order."""
    s = t["state"]
    if s["phase"] != "active" or s.get("candidate") or not s["releases"]:
        raise ValueError("no answer is out with work going on beside it, or a judge hears it now")
    if lack := [n for n in files if not maker(s, n)]:
        raise ValueError(f"{', '.join(lack)}: the calculation behind it is being made again, and writes this file anew")
    if not insist and (short := shortfall(s, t["now"], programs=1, turns=2)):
        raise ValueError(short.removeprefix("Not tested: "))
    s["accepted"] = s.get("accepted") or s["releases"][-1].copy()
    if not redraw(t, dict.fromkeys(files, text), source):
        raise ValueError(f"{', '.join(files)}: it could not go back to its maker")


def forward(t, orders, source):
    """What the judge ordered for figures and texts together with the correction of a number goes to whoever makes them in the corrected plan.
    A file of a calculation that stays as it was is made again once the corrected answer is out. That answer never waits for it."""
    s = t["state"]
    plan, before = s["plan"], s["revisions"][-2]["plan"]["products"]
    # An order for a step goes to every asked file that the step had made, whoever makes it now.
    files = {n: [f for f, ref in before.items() if ref.startswith(n+"/") and f in plan["products"]] or [n] for n in orders}
    asked = joined(*({f: text} for n, text in orders.items() for f in files[n]))
    asked = {n: text for n, text in asked.items() if not s["work"].get(display_target(plan, n), {}).get("redrawn")}  # that one had its order
    if wait := {n: text for n, text in asked.items() if not display_target(plan, n) and maker(s, n)}:
        s["challenge"]["redraw"] = dict(orders=wait, source=source)
        asked = {n: text for n, text in asked.items() if n not in wait}
    sent = redraw(t, asked, source)
    judged = s.get("earlier") or s.get("accepted") or {}
    for n, h in judged.get("measured", judged.get("files", {})).items():
        if n in sent:  # word for word the same file again would be no correction (hearing.consumed)
            k, file = plan["products"][n].split("/", 1)
            s["work"][k].setdefault("former", {})[file] = h
    for n in asked.keys() - sent:
        k = plan["products"].get(n, n).split("/")[0]
        if k in s["work"] and not s["work"][k]["arms"] and plan["steps"][k]["run"]["author"]:  # the new measurement writes this file itself
            board.ask(s, "producer", k, f"{n}: {asked[n]}", source=source, basis=s["revision"], material=False, kind="wording")
            sent.add(n)
    if source:
        unsent(s, asked, sent, source, s["revision"])


def untold(archive, row, actor, told, size=60):
    """This is said once: at the author's desk, or with the reply that comes back. The author then decides. Its beginning says what it is about."""
    mark = ["advice", actor, told[:size]]
    first = not any(told[:size] in str(n.get("invalid")) for n in row["notes"]) and not (archive.objects/digest(mark)).exists()
    archive.put(encode(mark))
    return first


def supplement(t, archive):
    """A final objection can commission a discriminating test, never restart a planner."""
    s = t["state"]
    t["route"] = "rest"
    candidate = s["candidate"] or s["selected"]  # an order for a paper that was asked for again
    if s.get("selected") and not s.get("accepted"):
        s["accepted"] = s["selected"].copy()  # what is out stands, whatever comes of this
    duties = hearing.relevant(s,candidate)
    address = "supplement/"+(key := s["challenge"].get("basis", candidate["id"]))  # a paper's order is a new objection to an answer that may have had one
    if s.get("accepted") and address not in s["requests"] and (short := shortfall(s, t["now"])) and no_more(t, short):
        return t
    packet = standing(archive, s)
    if not b.strict(s) and (back := given(results={k: preview(archive, files) for k, files in b.came_back(s).items()}, words=[said for *_, said in research.unheard(archive, s)])):
        packet["came_back"] = dict(note=wording("planner: what came back while the plan is changed"), **back)
    proposal = solicit(t,archive,address,"rebuttal","release",key,Revision,
        wording("rebuttal: a new test after the final objection"),
        dict(packet, objection=s["challenge"]["decision"], duties=duties, largest_first=ranked(duties),
             evidence=preview(archive,candidate["files"])))
    if proposal:
        try:
            extra = b.extend(s,address,proposal[0],s["work"],duties)
            old = s["plan"]["steps"]
            for k, step in old.items():
                if step["kind"] != "present" and (k not in extra.steps or extra.steps[k].model_dump()!=step):
                    raise ValueError(f"Keep {k} unchanged. Put the alternative under a new step name with its own repeat and addresses.")
            for k, node in extra.steps.items():
                if k not in old and (stray := set(node.addresses) - duties.keys()):
                    raise ValueError(f"{k} addresses {sorted(stray)}, which are not open orders for calculation here. "
                                     "List in addresses only the orders that this step's calculation tests.")
            new = {k for k, node in extra.steps.items() if k not in old and node.repeat and set(node.addresses) & duties.keys()}
            if not new:
                raise b.Replay("Supply a new independent test of a material order. Use addresses from "
                               "duties, never the hearing ID. Optional alternatives are not orders.")
            intake.decided(archive, s, extra.premises)
            b.seal(s,extra,proposal[1],new_test=new,origin=address)
            if "instead" in s["draft"] and shortfall(s, t["now"], 2*len(new), 3 - b.ordinary(s), s["draft"]):  # the time goes to the correction before what builds on it
                b.seal(s,extra,proposal[1],new_test=new,origin=address,carry=False)
            then = dict(s, **s["draft"])
            wrong = {x for k in new for d in extra.steps[k].addresses if d in duties for x in (duties[d]["target"], *duties[d].get("also", ()))} & old.keys()
            ways = {n: set(b.lineage(then, ref.split("/")[0])) for n, ref in dict(b.asked(then["plan"])).items()}
            unread = [n for n, way in ways.items() if not way & new]
            stale = sorted(n for n in unread if ways[n] & wrong) if wrong else sorted(unread)*(len(unread) == len(ways))
            if (figures := s["challenge"].get("redraw")) and figures["orders"]:
                s["draft"]["redraw"] = figures
            if b.ordinary(s):
                s["draft"]["corrected"] = sorted(new | {k for k, step in extra.steps.items() if step.addresses and k not in s["work"]})
            short = shortfall(s, t["now"], 2*len(new), 3 - b.ordinary(s), s["draft"])  # a shorter plan is worth a reply only if a whole round still fits
            # A test beside a corrected number is heard after it. Whether it is back in time its planner hears now, not the reader at the end.
            tests = {k for k in new if k not in b.lineage(then)} if b.ordinary(s) else set()
            tight = short or tests < new and tests and shortfall(s, t["now"], 1, 3, s["draft"], beside=tests)
            told = (not shortfall(s, t["now"]) and wording("rebuttal: a plan that does not fit", short=tight[12:]) if tight else
                    stale and b.ordinary(s) and s["challenge"]["decision"]["action"] == "revise" and not s["challenge"].get("beside")
                    and wording("rebuttal: the asked files still read the old measurement", files=", ".join(stale))
                    or (loose := sorted(k for k in tests if not extra.steps[k].decides or gone(archive, candidate["files"], extra.steps[k].model_dump()["decides"]["hangs"])))
                    and wording("rebuttal: what hangs on a test", steps=", ".join(loose))
                    or (weak := [f"{k}, {why}" for k in sorted(tests) if (why := too_weak(extra.steps[k], duties))])
                    and wording("rebuttal: a test that cannot tell", tests="; ".join(weak))
                    or "\n- ".join(b.at_odds(archive, s)))
            if told and untold(archive, s["requests"][address], proposal[1], told):
                s.pop("draft")
                s["phase"] = "supplement"
                raise ValueError(told)
            if short and no_more(t, short):
                return t
            if b.ordinary(s):  # the judge ordered it, and judges what it finds
                admit(t)
            else:
                t["route"] = "prospective"
        except ValueError as exc:
            if refused := b.reissue(s,address,exc):
                # Two proposals would just rerun an already observed experiment.
                # Preserve the objection. Only an independent decision can close it.
                no_more(t, refused.pop("reason"), **refused)
    return t


def ranked(duties):
    """What the orders are about: which number, how far its two readings lie apart, what settles it, and every order that hangs on it, once for each number.
    Orders whose judge names no number come last."""
    rows = {}
    for k, d in duties.items():
        for x in hearing.ruled(d).get("open") or [dict(number=None, favours="neither")]:
            place = hearing.place(x)+str("" if x.get("delivered") and x.get("other") else x.get("settles"))  # without the places, two objections to one number are two tests
            rows.setdefault(place, dict(x, orders=[]))["orders"].append(k)
    return sorted(rows.values(), key=lambda x: (x["number"] is None, hearing.rank(x), x["orders"]))


def gone(archive, files, hangs):
    """Those of the words that hang on a test that do not stand in these files."""
    flat = lambda text: re.sub(r"\s+", "", text or "")
    return [x["words"] for x in hangs if x["file"] not in files or flat(x["words"]) not in flat(delivery.read(archive.get(files[x["file"]])))]


def too_weak(step, duties):
    """Why this ordered test cannot settle its point, or nothing. A result inside its range has to leave the number as it is within one percent or its own error,
    and the error of the test has to fit into that range."""
    rule, points = step.decides, [x for d in step.addresses if d in duties for x in hearing.ruled(duties[d]).get("open") or ()]
    if None in (rule.low, rule.high) or not rule.number:
        return next((f"no number of it decides, although its order is about {hearing.size(x):.2g} percent" for x in points if hearing.size(x) < float("inf")), "")
    allowed = min((1 if x["favours"] == "other" else max([1, *(m["error"] for m in x.get("moves", ()) if m["at"] == x["bin"])]) for x in points), default=1)
    half, middle = abs(rule.high-rule.low)/2, abs(rule.high+rule.low)/2
    off = 100*half/middle if middle > half else rule.edge
    if off is None:
        return "its range lies around zero, and edge does not say how far the requested number would be off there"
    if off > 1.05*allowed:
        return f"a result inside its range can lie {off:.2g} percent off and would leave the answer as it is, although {allowed:.2g} percent is the most that may stay open"
    if rule.error is None:
        return "error does not say how precise it will be"
    if rule.error >= half:
        return f"its error of {rule.error:.2g} is as wide as its range, which reaches {half:.2g} to either side"
    return ""


def last_word(s, now):
    """When a correction that is under way must be back, so that the judge's last word on the answer before it and the delivery still fit. Else 0.
    The state keeps until when a result of any kind is heard: then the finished follow-ups of an answer are judged, or the study is closed."""
    c = s["contract"]
    waits = s.get("earlier") and not s.get("accepted") and s["phase"] not in ENDS and (s["phase"] != "active" or not s.get("candidate"))
    due = c["deadline"] - turn_seconds(s, max) - CLOSING if c["deadline"] and waits else 0
    accepted, last = s.get("accepted") or {}, 2*CLOSING  # when sum_up asks
    if accepted:
        times = [shortfall(s, None, programs=0, turns=n, room=x) for n, x in (((3, max), (2, min), (1, min)) if accepted["status"] == "delivered" else ((1, max),))]
        last = next((x for x in times if now < c["deadline"]-x), times[-1]) if c["deadline"] else 0
    at = due or (c["deadline"] - last if c["deadline"] and s["phase"] not in ENDS else 0)
    s["last_word"] = at if now < at else 0
    return due


def lasting(s, draft, anew=(), beside=(), writing=0, now=None, runs=True):
    """How long the new steps of a correction take, one after the other where one waits for another, and how many programs are still to be written for them.
    A finished step costs nothing, nor does one that nothing waits for, unless it is named `beside`. With `anew`: these finished steps once more, and all that builds on them.
    writing: the seconds that a program takes to write, else they are not counted.
    now: for a forecast. A step at work counts only what is left of it, and without `runs` a run counts nothing."""
    way = b.needed(then := dict(s, **draft)).union(*(b.lineage(then, k) for k in beside)) if b.ordinary(s) else draft["order"]
    if anew:
        way = [k for k in draft["order"] if not {k, *b.lineage(dict(s, **draft), k)}.isdisjoint(anew)]
    fx, took, ends, programs = s["effects"], {}, {}, 0
    for k, w in s["work"].items():
        written = [i for r in ("producer", "independent") for i in s["requests"].get(f"code/{r}/{w['basis']}/{k}", {}).get("turns", [])]
        done = [fx[i] for i in [*written, *(a["id"] for a in w["arms"].values())] if "closed" in fx.get(i, {})]
        if w["status"] == "applied" and done:
            took[k] = max(f["closed"] for f in done) - min(f["issued"] for f in done)
    for k in (k for k in draft["order"] if k in way):
        step = draft["plan"]["steps"][k]
        parents = {ref.split("/")[0] for ref in step["inputs"].values()} & ends.keys()
        before = max((ends[n] for n in parents), default=0)
        same = [took[n] for n in took if s["plan"]["steps"][n]["inputs"] == step["inputs"]]  # measured before from the same inputs
        known = [x for x in (step["run"]["seconds"], max(same, default=None)) if x is not None]
        kept = not parents and s.get("plan", {}).get("steps", {}).get(k) == step and k not in anew
        if kept and k in took:
            continue
        written = unwritten_programs(step, s["work"][k]["code"] if kept else {})
        own = min(known, default=0) + writing*bool(written)
        if now:  # the slower of the two calculators, with all the time that its run may take
            own = runs*max(allowance(s, op, now, r) for r, op in (("producer", step["run"]), ("independent", (step["repeat"] or {}).get("run"))) if op) + writing*bool(written)
        if now and kept and (at_work := [f for f in of_them(s, {k})[1] if runs or f["body"]["kind"] == "actor"]):  # since its latest turn or run began
            own = max(0, own-now+max(fx["issued"] for fx in at_work))
        ends[k] = before + own
        programs += written
    return max(ends.values(), default=0), programs


def forecast(s, now, draft=None):
    """When the first answer may be there: the work on the way, two typical turns of the reviewers and the closing. Nobody knows how long a run
    will take, so there are two: one with runs that take no time, one where each takes all that the plan gives it. (): nothing to foretell."""
    c, draft = s["contract"], draft or (s if s.get("plan") else s.get("draft"))
    if not ((c["deadline"] or 0) > now and draft and b.ordinary(s)) or s["phase"] in ENDS or any(s.get(k) for k in ("accepted", "selected", "releases")):
        return ()
    there = s.get("candidate") or s.get("earlier")  # it is with its reviewers
    return tuple(now+(0 if there else lasting(s, draft, writing=writing_seconds(s), now=now, runs=runs)[0])+2*turn_seconds(s)+CLOSING for runs in (False, True))


def paced(s, now, draft=None, share=0):
    """The forecast in words, if with full runs it lies after this share of the time that is left. Else ""."""
    due, deadline = forecast(s, now, draft), s["contract"]["deadline"]
    if not due or due[1]-now <= share*(deadline-now):
        return ""
    least, most, left = (f"{max(0, x-now)/3600:.1f}" for x in (*due, deadline))
    return wording("when the first answer comes", pace=f"{writing_seconds(s)/60:.0f}", least=least, most=most, left=left)


def unwritten_programs(step, written):
    """How many programs of this step are still to be written."""
    return sum(op["author"] and role not in written for role, op in dict(producer=step["run"], independent=(step["repeat"] or {}).get("run")).items() if op)


def sent_back(s, now):
    """Why the rest of the plan can no longer go back to its planner. To come: the new plan and its review, one more program beside those still to be written, the last
    review and the decision. A plan that needs more replies than are left may go back to be shortened."""
    programs = lasting(s, s)[1]
    return shortfall(s, now, programs=programs+1 if programs+2 <= b.replies(s) else 2, turns=4)


def shortfall(s, now, programs=2, turns=0, draft=None, out=False, room=max, anew=(), beside=(), ahead=0):
    """Why one more round of work cannot finish, judged by this study's own review turns so far.

    Beforehand nobody knows what the new steps take, so only a round that is too long even with typical turns and no run time is
    refused: rebuttal, two programs, result review and decision, and a review of the plan where one follows. With the correction's
    `draft`, its own steps say what they take, and a round that measures finished steps `anew` takes as long as they took, with what builds on
    them. The slowest turn so far keeps room for the last words, because the judge is woken that long
    before the end (last_word). A look at one figure needs no such `room`. What follows an answer that is `out` leaves the paper its turns,
    which take none of the study's replies: ten (17 finished papers took eight in the middle, four of them more than ten), or two after the
    ruling of its judge. Finished work that only has to be heard leaves it five, enough for a first edition and one round of its readers.
    A number found wrong comes before the paper, and so does the last word on work that is back. While a file of the request still waits for a
    calculation (awaited), nothing is kept for the paper: it comes after the answer.
    """
    c, kept = s["contract"], s.get("selected") or {}
    paper = (2 if (s.get("paper") or {}).get("rulings") else 10 if programs else 5)*bool(c.get("paper") and turns != 1 and (out or kept and "challenged" not in kept) and not awaited(s, now))
    turns = turns or 4 - b.ordinary(s)
    turns -= turns > 1 and c["review"] == "flat"  # a flat review has no result critic (release)
    work, authors = lasting(s, draft or s, anew, beside) if draft or anew else (0, 0)
    seconds = work + max((turns+paper)*turn_seconds(s), turn_seconds(s, room)) + CLOSING
    if now is None:  # last_word asks when it begins to be too late
        return seconds
    needed = max(programs, authors) + turns
    left = c["deadline"] - now - ahead if c["deadline"] else float("inf")
    spare = b.replies(s)
    if seconds >= left or needed > spare:
        return (f"Not tested: the study had about {max(0, int(left))//60} minutes and {max(0, spare)} model calls left, "
                f"and the work{' with the paper'*bool(paper)} needs about {int(seconds)//60} minutes and {needed} calls." if c["deadline"] else
                f"Not tested: the study had {max(0, spare)} model calls left, and the work needs about {needed}.")
    return ""


def returned(s, k, whole=True):
    """The programs of this step are back, and nothing stands against their results. When nothing more will come, one of its two calculations is enough."""
    w = s["work"][k]
    back = [s["effects"][a["id"]]["status"] == "returned" for a in w["arms"].values()]
    return w["status"] in {"applied", "observed", "owned"} and len(back) == 1+bool(s["plan"]["steps"][k]["repeat"]) and all(back) if whole else w["status"] != "failed" and any(back)


def measured(s, candidate, whole=True):
    """The calculations that came back after this answer had gone to its judges and that no asked file waits for, or an order does."""
    steps, way = s["plan"]["steps"], {k for _, ref in b.asked(s["plan"]) for k in b.lineage(s, ref.split("/")[0])}
    return sorted(k for k in s["work"].keys() - candidate.get("seen", s["work"]) if k in steps and steps[k]["kind"] != "present" and (steps[k]["addresses"] or k not in way) and returned(s, k, whole))


def relied(archive, s, candidate):
    """The finished calculations beside this answer that its judge names as evidence, or named for an earlier answer with the same numbers. One whose place a
    corrected step has taken is none of them, and neither is one that made the asked files in an earlier plan."""
    own, steps = delivery.own(candidate), s["plan"]["steps"]
    before = {ref.partition("/")[0] for r in s["revisions"] for ref in r["plan"]["products"].values()}
    said = [x["decision"]["decision"] for x in (*s["releases"], candidate) if x.get("decision") and (x is candidate or not exhibits.moved(archive, delivery.own(x), own))]
    return {k for k, w in s["work"].items() if w["status"] == "applied" and k in steps and steps[k]["kind"] != "present" and k not in {*candidate["lineage"], *before}
            and any(hearing.cites(x, k) for x in said) and not b.taken(s, k, "applied")}


def findings(archive, s, steps, files):
    """What these tests found, for a judge or a reader: the orders they answer with the two readings bin by bin, the numbers of both calculations, the file,
    what of the answer hangs on it, and what the result says by the rule that was written down before. A test can come back after another answer has taken the
    place of the one for which it was ordered: then its result is held against these files."""
    rows = {}
    for k in steps:
        step = s["plan"]["steps"][k]
        w = b.by_author(s["work"][k])
        records = w["arms"] if "standing" not in w else dict(w["arms"], independent=w["incomplete"]["independent"])
        arms = [made for _, a in sorted(records.items(), key=lambda x: x[0] != "producer")
                if (fx := s["effects"][a["id"]])["status"] == "returned" and (made := a.get("outputs") or fx["receipt"]["outputs"])]
        if arms and (name := next((n for n in [(step["repeat"] or {}).get("report"), *sorted(arms[0])] if n in arms[0] and n.endswith(".json")), None)):
            read = [archive.glance(made[name], 2**25) for made in arms if name in made]
            rule, said = step.get("decides") or {}, (s["work"][k].get("comparison") or {}).get("outcome") or outcome(step.get("decides"), *read)
            if said and (past := gone(archive, files, rule["hangs"])):
                said += " " + wording("a reader: the rule of a test is older than the answer", words="; ".join(past))
            file = f"{k}-{name}"
            while files.get(file, arms[0][name]) != arms[0][name]:
                file = "late-" + file
            rows[k] = dict(question=step["question"], orders=[s["duties"][d]["request"] for d in step["addresses"] if d in s["duties"]], file=file, digest=arms[0][name],
                           found=values([*filter(None, [rule.get("number")]), *(step["repeat"] or {}).get("fields", ["*"])], *read), **given(
                               outcome=said, hangs=rule.get("hangs"), single=len(read) < 2,
                               rule={n: x for n, x in rule.items() if n != "hangs"}, open=[x for d in step["addresses"] for x in hearing.ruled(s["duties"].get(d, {})).get("open") or ()]))
    return rows


def late(archive, s):
    """What came back for the answer that is out and no judge has heard, also if only one of its two calculations did."""
    out = s["selected"]
    heard = out.get("challenged", {}).get("seen", ())
    if not b.ordinary(s):
        return {}
    # A stop or the deadline can leave the second receipt outside the ordinary comparison.
    back = measured(s, out, False)
    for k, run in out.get("singles", {}).items():
        if k in s["work"]:
            ids = {a["id"] for a in b.by_author(s["work"][k])["arms"].values() if s["effects"][a["id"]]["status"] == "returned"}
            if len(ids) == 2 and run in ids:
                back.append(k)
    rows = findings(archive, s, [*(k for k in back if k not in heard), *unused(s, out)], out["files"])
    return {k: x for k, x in rows.items() if (was := out.get("unused", {}).get(k)) is None or was.get("single") != x.get("single")}


def last_lines(t, archive, continuing=False):
    """Nobody will hear any more what came back after the answer had gone to its judges, or bring the correction or the rest of the request. The end of the report says so,
    with the numbers. No other word or number of the answer changes. It costs no reply, and a second look finds the same."""
    s, out = t["state"], t["state"]["selected"]
    back = {} if continuing else late(archive, s)
    if (said := "" if continuing else page.late(out, back, b.unaccepted(s))) == out.get("late", ""):
        return
    files = out["files"] | {x["file"]: x["digest"] for x in back.values() if out["files"].get(x["file"], x["digest"]) == x["digest"]}
    if name := report(s, own := delivery.own(out)):
        text, title, end = archive.get(files[name]).read_bytes().partition(page.LEFT_OPEN.encode())
        end = end.removeprefix(out.get("late", "").encode())
        files[name] = archive.put(text if continuing and not end else text + (title or page.LEFT_OPEN.encode()) + said.encode() + end)
    s["selected"] = s["releases"][-1] = dict(out, files=files, measured=own, late=said)
    t["log"].append(["late", out["id"], sorted(back)])


def limit(s, candidate, reason, whole=True):
    """Record each open order on an accepted answer as a limitation it is released with. While it is read back, what its report says of one stays.
    An order whose calculations are back and undisputed is not called untested, although no judge has seen them."""
    said, why = candidate.setdefault("unfinished", {}), reason.removeprefix("Not tested")
    made = {d for x in measured(s, candidate) for d in s["plan"]["steps"][x]["addresses"]}
    for k, d in hearing.relevant(s, candidate, whole).items():
        if not (d["status"] == "pending" and hearing.consumed(s, candidate, d)):
            late = f"Measured, and not judged{'.' if reason == NO_MORE else why}" if k in made and why != reason else reason
            d.update(status="limited", owner="coordinator", reason=d["reason"] if k in said and candidate["status"] in {"staged", "failed"} else late)
            said[k] = d["request"]


def reopened(edition):
    """The same files as they were measured, to be judged and read back once more. What the last decision said about them is gone."""
    said = {"measured", "reviewed", "unfinished", "wording", "redraw", "challenged", "receipt", "delivered", "figures", "error", "awaiting", "late", "further", "kept", "unused"}
    return dict({k: v for k, v in edition.items() if k not in said}, files=edition.get("measured", edition["files"]), status="candidate", read=edition["files"])


def fall_back(t, reason):
    """Release the answer the judge accepted, instead of starting work that cannot finish."""
    s = t["state"]
    if widen(t):
        return True
    kept = s.pop("accepted")
    if b.holds(s) & board.support(kept) or kept["id"] in s.get("refuted", {}):
        return False  # a held or refuted answer is no fallback
    b.forget(s, "method_return", "former_plan", "draft")  # the abandoned plan was the one sent back
    if waited := b.ordinary(s) and s.get("challenge", {}).pop("redraw", None):  # nobody makes these files any more
        unsent(s, waited["orders"], (), waited["source"], kept["id"])
    limit(s, kept, reason)
    # No plan came for what the judge ordered: the work beside the answer that no judge has heard goes on (follow). Otherwise it is over.
    # The rest of a large request goes on in any case.
    beside = s["phase"] == "supplement" or s.get("corrected") and s["plan"].get("later")
    heard = [*kept.get("seen", s["work"]), *(s.get("candidate") or {}).get("seen", ())] if beside else list(s["work"])
    s.update(candidate=dict(kept, seen=heard), phase="releasing")
    t["route"] = "release"
    return True


def no_more(t, why, **about):
    """No further calculation follows. An accepted answer goes out, and what was ordered for its texts and figures is still made.
    Without one the judge chooses between the last answer heard, with its limits, and none. So he does, while his word still fits, on the rest of a
    large request that he sent back: the first answer stays only if he turns that down."""
    s = t["state"]
    whole = fuller(s, s.get("candidate") or s.get("earlier")) and not b.handing(s) and not shortfall(s, t["now"], programs=0, turns=1, room=min)
    if (kept := s.get("accepted")) and not whole:
        figures = s.get("challenge", {}).pop("redraw", None)
        if (figures and kept["status"] == "delivered" and kept["revision"] == s["revision"]
                and not shortfall(s, t["now"], programs=1, turns=2) and redraw(t, **figures)):
            b.forget(s, "method_return", "former_plan", "draft")
            s["unproductive"] = dict(about, challenge=s["challenge"], reason=why)  # for the judge of the new edition
            return True
        return fall_back(t, why)
    candidate = s.get("candidate") or s.pop("earlier", None)
    if not candidate or "unproductive" in candidate:
        return False
    candidate.setdefault("prior_hearings", []).extend(filter(None, [candidate.pop("hearing", None)]))
    candidate["unproductive"] = dict(about, challenge=s.get("challenge"), reason=why)
    s.pop("draft", None)
    s.update(candidate=candidate, phase="active")
    t["route"] = "release"
    return True


def close(t, end):
    """Nobody will start anything more. An answer that was measured goes to the judge a last time. The study ends without one only if there is none."""
    s = t["state"]
    if s["grants"] or s.get("confirmation_grant") or b.handing(s) or not no_more(t, "Not tested: " + end["reason"]):
        b.end(s, **end)


def stopped(s):
    """For the coordinator's question: what a retry can reopen, with the step and whose it is, and what the hall monitor found last."""
    from .hall import hidden, retryable
    steps, rows = (s.get("plan") or {}).get("steps", {}), []
    for k in dict.fromkeys(e["body"]["target"] for e in s["effects"].values()):
        for e in (s["effects"][x] for x in retryable(s, k)):
            who, step, kind = e["body"].get("role"), steps.get(k, {}), e["body"]["kind"]
            fixed = ((step.get("run") if who == "producer" else (step.get("repeat") or {}).get("run")) or {}).get("author") is False
            why = (e.get("receipt") or {}).get("error") or k == "release" and s["candidate"].get("error") or "RAVEL refused it"
            rows.append(dict(step=k, who=who, failed="the reading of the delivered files" if kind == "delivery" else "its reply" if kind == "actor" else "the plan's own program" if fixed else "its program",
                             **given(why=not hidden(s) and str(why)[:300])))
    seen = [{k: r[k] for k in ("who", "step", "problem", "proposal") if r.get(k)} for x in s.get("hall", []) if x["by"] == "monitor" for r in x["rows"]]
    return given(failed=rows, watched=[] if hidden(s) else seen[-3:])


def steer(t, archive, end=None, about=None):
    """An unattended study would end (`end`, the arguments of bindings.end) with time and replies left, and no judge ruled on it.

    Its coordinator is asked first, by a normal turn, and can do what a person can: retry a step, redirect the plan or end the study.
    Its retry or redirect is that person's event, which events.receive takes in at the host's next wake. Two questions at most for one trouble (`about`:
    what, whose and where) and six in a study, none without a reply or minutes left. An `end` with room for one more round comes back once if there is no measured
    answer for the judge, and the second one stands. Called again while the question is open, to read its answer. Whenever nobody is asked,
    or no usable answer comes, `close` writes the ending as it would have been, after a last word of the judge on a measured answer.
    So is a dispute the coordinator ends: only a resting study ends with the coordinator's own reason.
    """
    s, c, now = t["state"], t["state"]["contract"], t["now"]
    asked = s.get("steer", [])
    if end and (not asked or "answer" in asked[-1] and "at" not in asked[-1]):
        if asked and "unproductive" in (s.get("candidate") or {}):  # the judge had the last word, and it brought no answer
            return b.end(s, **asked[-1]["end"])
        enabled = c.get("repairs", True)
        if ((sum(x.get("about", about) == about for x in asked) > 1 or len(asked) > 5 if enabled else len(asked) > 1) or c["deadline"] and c["deadline"] - now < CLOSING or b.replies(s) <= 0 or c["autonomy"] != "autonomous" or s["holds"] or s.get("confirmation_grant")
                or not s["models"].get("coordinator", s["models"].get("default"))):
            return close(t, end)
        s["steer"] = asked = [*asked, dict(address=f"steer/{len(asked)}", reason=end["reason"], asked=now, end=end, **(dict(about=about) if enabled else {}))]
    if "answer" in (row := asked[-1]):
        return  # decided, or a retry that waits for its minutes
    view = dict(**stopped(s), reason=row["reason"], errors=list(page._why(s, archive)), earlier=asked[:-1], minutes_left=c["deadline"] and int(c["deadline"]-now)//60, replies_left=b.replies(s),
                work={k: dict(status=w["status"], attempts=w["attempts"]) for k, w in s["work"].items()}, refused={a: why for a, r in s["requests"].items() if (why := r.get("failure") or r.get("closed"))},
                **given(opened=s["grants"] and wording("coordinator: the plan stays on opened data")), release=(s.get("candidate") or {}).get("error"), refused_test=s["requests"].get(row["end"].get("request"), {}).get("reply"))
    ask = lambda: solicit(t, archive, row["address"], "coordinator", "study", s["id"], Steer, wording("coordinator: an unattended study would stop"), view)
    got = ask()
    if not got and not (end and s["requests"][row["address"]].get("failure")):
        return  # asked, or its answer is still to come
    try:
        answer = Steer.model_validate(got and got[0])
    except ValueError as err:  # its author hears why in its session, and once more in a new turn if the study only rests
        b.reissue(s, row["address"], err)
        if end:  # closed: a later reply cannot reopen the ending
            row["answer"] = None
            close(t, row["end"])
        return
    if (answer.action == "end" and c.get("repairs", True) and "pressed" not in row and not s["releases"] and not any(s.get(k) for k in ("accepted", "selected", "candidate", "earlier"))
            and not (sent_back(s, now) if s.get("plan") else shortfall(s, now, turns=4))):
        row["pressed"] = answer.reason
        b.reissue(s, row["address"], wording("coordinator: an end with room for more", left=" and ".join([*([f"{(c['deadline']-now)/3600:.1f} hours"] if c["deadline"] else []), f"{b.replies(s)} replies"])))
        s["room"][0] = max(1, s["room"][0])
        ask()
        return
    row.update(answer=answer.model_dump(), by=got[1], **({} if answer.action == "end" else {"at": min(now + 60*answer.minutes, c["deadline"] or float("inf"))}))
    if answer.action == "end":
        if "dispute" not in row["end"]:
            row["end"] = dict(row["end"], reason=answer.reason, by="coordinator")
        close(t, row["end"])


def sum_up(t, archive):
    """The study ended without an answer, or has ten minutes left. Its judge says what the finished measurements show.
    One turn that is not counted, takes nobody's place and decides nothing. It is repeated only after new measurements."""
    s, c, asked = t["state"], t["state"]["contract"], t["state"].get("closing", {})
    work, late = {k: w for k, w in s["work"].items() if w["status"] == "applied"}, (c["deadline"] or float("inf")) - 2*CLOSING
    basis = digest([s.get("revision"), {k: w["basis"] for k, w in work.items()}])
    if (any("comparison" in w and all(x["left"] != "its result is used" for x in w["comparison"]["differences"]) for w in work.values())
            and c["autonomy"] == "autonomous" and not (b.strict(s) or b.handing(s) or s["stopped"] or s["expired"] or s.get("accepted") or s.get("selected"))
            and (s["phase"] == "unfinished" or late <= t["now"] and s["phase"] not in ENDS) and basis != asked.get("basis") and asked.get("at", 0) < late
            and not any(f["status"] == "issued" and f["actor"] in {"adjudicator", "meta"} for f in s["effects"].values())):  # it may accept yet
        s["closing"], s["room"][0] = dict(basis=basis, at=t["now"]), s["room"][0]+1
    elif s["effects"].get(s["requests"].get("closing/"+asked.get("basis", ""), {}).get("waiting"), {}).get("status") == "returned":
        basis, s["room"][0] = asked["basis"], 0  # a request for help gets no second turn
    else:
        return
    evidence = hearing.evidence(archive, s, (kept := b.best(s))["files"], work) | dict(review=kept["review"], errors=list(page._why(s, archive)), missing=[k for k in s["plan"]["steps"] if k not in work])
    assess(t, archive, "closing", "closing", basis, evidence, "meta" if c["mode"] == "research" or s.get("proposals") else "adjudicator", wording("adjudicator: the study ends without an answer"), seconds=2*CLOSING)


def compile_graph(archive):
    from .progress import observe
    graph = StateGraph(Turn)
    # Nodes have exclusive write access for a single event. Long calculations run outside
    # the writer in parallel and return through the input edge as independently timed events.
    for name, node in {"receive": receive, "watch":watch, "observe":observe, "intake":intake.frame, "consult":consult, "propose":research.propose, "design":design, "commission":commission,
                       "evaluate":research.evaluate, "experiment":research.experiment, "prospective":prospective,
                       "measure":measure,"beside":beside,"challenge":challenge,"resolve":resolve,"look":early.look,"release":release,"supplement":supplement,"write":paper.guarded(paper.write),"judge":paper.guarded(paper.judge)}.items():
        graph.add_node(name, lambda state, f=node: f(state, archive))
    # Only an answer that goes to the judge before the study ends (close) leads on from here.
    graph.add_conditional_edges("observe",lambda t:t["route"], {"rest":END, "release":"release"})
    graph.add_edge(START, "receive")
    graph.add_edge("receive", "watch")
    graph.add_edge("commission","measure")
    graph.add_edge("measure","challenge")
    graph.add_edge("beside","observe")
    def path(node, *routes, rest="observe"):
        graph.add_conditional_edges(node,lambda t:t["route"], {k:rest if k=="rest" else k for k in routes})
    path("intake","rest","intake","watch")
    path("consult","rest","watch",*FIRST)
    path("propose","rest","design",rest="beside")
    path("evaluate","rest","experiment","measure")
    path("experiment","rest","prospective")
    path("watch","rest","consult","propose",*FIRST)
    path("write","rest","measure")
    path("judge","rest","write","supplement","measure")
    path("design","rest","prospective","measure",rest="beside")
    path("prospective","rest","design","commission","resolve","supplement","experiment","release","measure",rest="beside")
    path("challenge","measure","resolve","rest")
    path("resolve","release","evaluate","look","design","prospective","rest","measure","watch")
    path("look","rest","watch","measure")
    path("release","rest","release","supplement","measure","write")
    path("supplement","rest","prospective","commission","release","measure")
    return graph.compile()

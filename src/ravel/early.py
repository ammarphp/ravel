"""What is looked at before the large calculations: check-in 2, where part of a published figure is reproduced, and two calculations that disagree."""

from . import bindings as b, board, exhibits, graph, hearing
from .events import approve
from .knowledge import wording

CORRECTIONS = 2  # in a small study; a larger one may have one for every 20 of its replies
UNREADY = wording("reviewer: the author does not stand behind the program")


def steps(s):
    """The work behind the early figure, until somebody has accepted that figure."""
    target = (s.get("plan") or {}).get("early")
    if not isinstance(target, dict):
        return None
    key = target["figure"].split("/")[0]
    if s.get("early", {}).get("accepted") == s["work"][key]["basis"]:
        return None
    return made(s, key)


def made(s, key):
    return set(b.lineage(s, key)) & s["work"].keys()


def agreed(s, plan):
    """A correction on the way to the agreed figure needs no second approval. The check-in shows it."""
    if not steps(s) or any(plan.get(k) != s["plan"].get(k) for k in ("early", "products")):
        return False
    row = s.setdefault("early", dict(tries=0, changes=[]))
    old = s["plan"]["steps"]
    row["changes"].append(dict(found=row.pop("found", "A calculation had to be repaired."), why=plan["rationale"],
                               steps=sorted(k for k in old.keys() | plan["steps"].keys() if old.get(k) != plan["steps"].get(k))))
    return True


def look(t, archive):
    """A separate reviewer compares the two figures. A mistake is corrected before anyone is asked."""
    s = t["state"]
    t["route"] = "rest"
    target = s["plan"]["early"]
    basis = s["work"][key := target["figure"].split("/")[0]]["basis"]
    row = s.setdefault("early", dict(tries=0, changes=[]))
    evidence = dict(evident(s, archive, key), early=dict(target, changes=row["changes"], **exhibits.early(s)))
    record = graph.assess(t, archive, "early", "study", basis, evidence, "evaluator",
        wording("evaluator: our early figure beside the published one"))
    if not record:
        return t
    room = False if row.get("look") == record else None  # the plan has answered this verdict elsewhere and left the figure as it was
    row.update(basis=basis, look=record)
    if corrected(t, record, basis, room):
        return t
    if s["contract"]["autonomy"] == "assisted":
        s["phase"] = "early"
    else:
        accept(s, "mandate", record["decision"]["inference"]["claim"])
        t["route"] = "measure"
    return t


def evident(s, archive, *keys):
    """What a reviewer of these steps sees: them and those before them."""
    seen = set().union(*(made(s, k) for k in keys))
    evidence = hearing.evidence(archive, s, {}, {k: s["work"][k] for k in s["order"] if k in seen})
    evidence["questions"] = board.unresolved(s, seen | {"study"})
    hearing.attach(archive, s, evidence)
    return evidence


def spare(s, now):
    """A correction leaves the answer its programs and its review. The second one costs what the first did, in replies and in time."""
    row = s.setdefault("early", dict(tries=0, changes=[]))
    calls, at = row["tries"] and row.get("asked") or (s["calls"], now)
    return row["tries"] < max(CORRECTIONS, s["contract"]["model_calls"]//20) and not graph.shortfall(s, 2*now-at, programs=graph.lasting(s, s)[1]+max(1, s["calls"]-calls), turns=2 if row["tries"] else 5)


def corrected(t, record, basis, room=None, heard=None):
    """The planner corrects a wrong setup before more is built on it. What no correction answers stays open for the review of the answer.
    The early figure and doubted numbers share their count of corrections. For the test of an idea `room` says whether there can be one. While an answer
    is `heard` it only says that the plan has to change: a plan that comes into force begins the hearing anew."""
    s, decision = t["state"], record["decision"]
    wrong, made = decision["action"] in {"revise", "unsupported"}, {k for k, w in s["work"].items() if w["status"] in {"applied", "observed"}}
    # A finished step makes nothing more. An experiment that is asked of it needs a new one, which only the planner can give.
    more = decision["action"] == "question" and any(qs and k in made for k, qs in decision["questions"].items())
    if (wrong or more) and (spare(s, t["now"]) if room is None else room):
        if room is None:
            s["early"].update(tries=s["early"]["tries"]+1, asked=[s["calls"], t["now"]], **({"found": decision["discriminator"]} if steps(s) else {}))
        if not heard:
            s.update(phase="revision", repair=record)
            t["route"] = "watch"  # which knows who comes next: the planner, or colleagues with new ideas
        return True
    # Without one, whoever calculates next takes over what was asked of it.
    asks = [(k if k in s["work"].keys()-made else "study", q) for k, qs in decision["questions"].items() for q in qs]
    for target, request in asks + [("study", decision["discriminator"])]*wrong:
        board.ask(s, "producer", target, request, source=record["actor"], basis=basis)


def doubted(t, archive):
    """The two calculations of a finished step give different numbers, or its author does not stand behind the result, and a measurement that the
    answer needs still builds on it. A reviewer looks for the cause now: the critic of the answer would be the first to ask, once the work on top of
    it is done. Nothing waits for this look. What comes too late for the plan is heard with the answer, unless its judge is at work already. A late
    word that cannot be used is not asked for again."""
    s, plan = t["state"], t["state"]["plan"]["steps"]
    way = b.needed(s) if b.ordinary(s) else ()
    users = [n for n in s["order"] if n in way and s["work"][n]["status"] != "applied" and plan[n]["kind"] not in {"derive", "present"}]
    for key in s["order"]:
        w, on_it = s["work"][key], [n for n in users if key in b.lineage(s, n)]
        address = "doubt/"+w["basis"]
        doubt = any("max_abs_error" in x for x in w.get("comparison", {}).get("differences", ())) or w["code"].get("producer", {}).get("limits", "").startswith(UNREADY)
        if (w["status"] != "applied" or not doubt or address in s["overrides"] or address not in s["requests"] and not (on_it and spare(s, t["now"]))
                or not on_it and ("hearing" in (s.get("candidate") or {}) or s["requests"][address].get("failure"))):
            continue
        record = graph.assess(t, archive, "doubt", "study", w["basis"], evident(s, archive, key), "evaluator",
                              wording("evaluator: two calculations disagree", step=key, users=", ".join(on_it)))
        s["requests"].get(address, {}).setdefault("tests", [key])
        if record:
            if corrected(t, record, w["basis"], None if on_it else False):
                return True
            s.setdefault("evaluations", []).append(dict(actor=record["actor"], stage="doubt", access=s["access"], advanced=False,
                                                        basis=w["basis"], tests=[key], decision=record["decision"]))  # the reviewers of the answer read it
            if s["duties"].get(w.get("duty"), {}).get("status") == "open":
                board.answer(s, w["duty"], record["actor"], record["decision"]["inference"]["claim"], list(w["arms"]["producer"]["outputs"].values()))


def accept(s, actor, reason):
    row = s["early"]
    approve(s, "early figure", row["basis"], actor, reason)
    row["accepted"] = row["basis"]
    s["phase"] = "active"


def answer(s, action, reason):
    """The person at check-in 2 says go, or says what to change."""
    row = s["early"]
    if action == "approve":
        accept(s, "physicist", reason)
    else:
        row.update(tries=0, found=reason)
        s.update(phase="revision", repair=dict(actor="physicist", request=reason, basis=row["basis"],
                                               review=row["look"]["decision"]))


def card(s):
    """What a person needs to say go: both figures, what to compare, what changed and what comes next."""
    row, plan = s["early"], s["plan"]
    figures = exhibits.early(s)
    first = made(s, plan["early"]["figure"].split("/")[0])
    return dict(point="early figure", basis=row["basis"], question=s["contract"]["question"],
                ours=figures["ours.png"], published=figures["published.png"],
                source=s["contract"]["sources"][plan["early"]["published"]],
                element=plan["early"]["element"], expect=plan["early"]["expect"],
                review=row["look"]["decision"], changes=row["changes"],
                next={k: plan["steps"][k]["question"] for k in s["order"] if k not in first},
                choices=["approve", "request_changes"])

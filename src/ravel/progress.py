"""Read-only progress digest for the status view. Pure: the caller supplies the clock."""

import time

from . import board
from .bindings import handing, holds, lineage, products
from .bridge import used_up
from .graph import ENDS, WAITS, last_lines, last_word, paced, steer, sum_up

ASKED = "awaiting response"  # a person plays this role and has not answered. Compared by this name, never by its words


def outcomes(s, flow):
    """Explain each requested file without granting access or disclosing a result.

    'available' follows the last readable edition. 'state' follows today's
    proposal, even when that replacement failed without displacing the prior.
    """
    candidate = s.get("candidate") or {}
    contract = s.get("contract", {})
    plan = s["plan"].get("later", {}) | products(s) if s.get("plan") else {}
    selected = s.get("selected") or {}
    held = holds(s) if s.get("holds") and "plan" in s else set(s.get("holds", {}))
    expired = flow["state"]=="blocked" and flow["owner"]=="custodian"
    def disposition(step, problems):
        phase = s.get("phase")
        if expired or "study" in held or "release" in held or step in held:
            return "held", flow["problem"] or "evidence held"
        if phase == "unsupported":
            return "unsupported", "see negative decision"
        if s.get("draft") or not step or phase in {"revision", "planning", "research_revision"}:
            return "proposed", flow["problem"] or "awaiting commission"
        if problems:
            key = next(iter(problems))
            return "blocked", key+" "+problems[key]
        if s["work"].get(step,{}).get("status") != "applied":
            return "pending", flow["problem"] or "awaiting measurement"
        if candidate.get("status") == "failed":
            return "unread", "reader failed"
        if flow["state"]=="copying":
            return "copying", flow["problem"]
        if selected and selected["revision"] == s["revision"] and candidate.get("id") in {selected["id"], None}:
            return "delivered", "reader confirmed"
        return "computed", flow["problem"] or "awaiting disposition"
    rows = {}
    for name in contract.get("deliverables", {}):
        step = plan[name].split("/")[0] if name in plan else None
        # A hold determines access. It must not hide the failed calculation
        # underneath it or make the operator investigate the wrong component.
        parents = set(lineage(s,step)) if step else set()
        problems = {k:status for k in s.get("order", []) if k in parents
                    if (status := s["work"].get(k,{}).get("status","missing")) in {"failed","disputed","missing"}}
        state, reason = disposition(step, problems)
        if state == "delivered" and name not in selected["files"]:  # the first answer of a large request is out without it
            state, reason = "computed", "in no answer yet"
        available = selected.get("id") if not expired and name in selected.get("files", {}) else None
        rows[name] = dict(state=state, step=step, reason=reason, dependencies=problems, available=available)
    return rows


def failed_request(s, row):
    """Public diagnostics describe the remedy without copying a private model reply."""
    effect = row.get("waiting")
    if owner := board.incident(s, effect):
        return owner, s["effects"][effect]["receipt"]["failure"]
    if row.get("reply") is not None:
        return row["role"], row.get("problem", "unusable reply")
    return "coordinator", "failed request"


def incidents(s, now):
    """Read-only consistency and timing checks. Do not vote, cancel or retry."""
    result = []
    def add(problem, subject, owner="coordinator"):
        result.append(dict(subject=subject,owner=owner,problem=problem))
    fx = s.get("effects",{})
    for key in [*(arm["id"] for w in s.get("work",{}).values() for arm in w.get("arms",{}).values()), (s.get("candidate") or {}).get("reader")]:
        if owner := board.incident(s,key):
            add(fx[key]["receipt"]["failure"],key,owner)
    for k,d in board.unresolved(s, aside=True).items():
        witnesses = {tuple(sorted(x["evidence"])) for x in d["answers"] if not x["refused"] and x["evidence"]}
        if len(witnesses)>1:
            add("different supporting records",k,"adjudicator")
    for key,f in fx.items():
        if f.get("superseded") and f["status"]=="returned" and f["actor"]=="specialist":
            add("late advice",key,"adjudicator")
        if f["status"]=="unknown":
            add("uncertain effect",key)
        elif f["status"]=="issued" and now>=f.get("due",float("inf")) and not board.queued(s,f,now):
            add("a worker has run past its time",key)
    return result


def flow(s, now, alerts):
    """Explain the first actionable dependency. Parallel warnings remain visible separately."""
    def tell(state,owner="controller",problem="",subject="study"):
        return dict(state=state,owner=owner,problem=problem,subject=subject)
    if any(g["expires"] <= now for g in [*s.get("grants", []), s.get("confirmation_grant")] if g):
        return tell("blocked","custodian","authorization expired")
    if s.get("stopped") or s.get("expired") and s.get("phase") not in ENDS and not handing(s):
        # A pause is a person's to end, so a paused study has not ended. A study out of time needs the operator.
        return tell("waiting","physicist","paused until ravel continue") if s.get("stopped") else tell("blocked","operator","deadline reached")
    if (row := (s.get("steer") or [{}])[-1]).get("at"):
        return tell("waiting","host",f"the coordinator's retry of {row['answer']['step']}, {int(row['at']-now)//60+1} min from now")
    if "study" in s.get("holds",{}):
        return tell("blocked",s["holds"]["study"]["owner"],"study held")
    phase=s.get("phase")
    if phase == "delivered" and not s.get("selected") and s.get("holds"):
        k = next(iter(s["holds"]))
        return tell("blocked",s["holds"][k]["owner"],"released evidence held",k)
    if phase == "delivered" and s.get("uncopied"):
        return tell("copying","operator",s["uncopied"])
    if phase in ENDS:
        return tell(phase)
    if phase in WAITS:
        who, word = WAITS[phase]
        shown = {"checkin": lambda: s["draft"]["id"], "early": lambda: s["early"]["basis"], "awaiting_confirmation": lambda: s["frozen"]}
        return tell("working" if who == "host" else "waiting", who, word, shown.get(phase, lambda: "study")())
    if any(e["status"]=="issued" and now<e.get("due",float("inf")) for e in s["effects"].values()):
        return tell("working")
    if queued := [k for k,e in s["effects"].items() if board.queued(s,e,now)]:
        return tell("working","scheduler","waiting for its batch job",queued[0])
    for issue in alerts:
        if issue["owner"] != "adjudicator":  # what waits for the judge is heard at the decision and blocks nothing
            return dict(state="blocked",**issue)
    if s.get("holds"):
        k=next(iter(s["holds"]))
        return tell("blocked",s["holds"][k]["owner"],"affected work held",k)
    for address,row in reversed(list(s.get("requests",{}).items())):
        if row.get("overtaken") or address.startswith(("steer/", "closing/")):  # a question about the block is never the block itself
            continue
        if row.get("failure"):
            return tell("blocked",*failed_request(s,row),address)
        if {"reply","waiting","overtaken"} & row.keys():
            continue
        if k:=row.get("help"):
            return tell("waiting",s["duties"][k]["owner"],"requested evidence",k)
        models=s.get("models",{})
        if not models.get(row["role"],models.get("default")):
            return tell("waiting",row["role"],ASKED,address)
        if used_up(s,address):
            return tell("blocked","operator","model allowance exhausted",address)
    candidate=s.get("candidate") or {}
    if candidate.get("status")=="failed":
        return tell("blocked","coordinator","reader failed",candidate["reader"])
    return tell("blocked","coordinator","no runnable work")


def sentence(s, at, now=None):
    """Where the study is, what it waits for and who is at work, in words a person reads. `at` is the flow."""
    out = s.get("selected")
    against = ", and a later finding speaks against it"*bool(out and out.get("challenged"))
    said = {"delivered": "The result is delivered"+against, "copying": f"The result is accepted, but {at['problem']}. Use resume to try again, or read for a copy elsewhere",
            **dict.fromkeys(ENDS-{"delivered"}, "The study has ended" + ("" if out else " without an accepted result")),
            "blocked": f"The study is held up ({at['problem']}) until the {at['owner']} acts" if at["problem"] != "deadline reached" else
                       "The study is out of time. ravel -w STUDY continue --hours N gives it more, and ravel -w STUDY provisional DIR copies what there is",
            "waiting": f"The study waits for the {at['owner']}: {at['problem']}"}.get(at["state"], "The study is running")
    if out and at["state"] not in {"delivered", "copying"}:
        said = ("The result is delivered" if not s.get("uncopied") else f"The result is accepted, but {s['uncopied']}") + against + ". " + said
    done = sum(w["status"] == "applied" for w in s["work"].values())
    waits = s.get("queued", {})
    name = lambda e: f"{e['actor'].replace('_', ' ')}{' run' if e['body']['kind'] == 'run' else ''} on {e['body']['target']}"
    busy = sorted({name(e) for k, e in s["effects"].items() if e["status"] == "issued" and k not in waits})
    queue = sorted({f"{name(s['effects'][k])} since {time.strftime('%H:%M', time.localtime(at))}" for k, at in waits.items()})
    when = paced(s, now or time.time())
    return (said + (f". Accepted calculations: {done} of {len(s['work'])}" if s["work"] else "")
            + (". At work: " + ", ".join(busy) if busy else "")
            + (". In the queue of the batch system, until processors are free there: " + ", ".join(queue) if queue else "") + "." + " "*bool(when) + when
            + "".join(" "+x for x in s.get("silent", ())))


def ended(s, now):
    """Why nothing more will run in a study that released nothing, or nothing yet from the data that were opened for it. None while work, a person or a reply is awaited."""
    if s.get("phase") in ENDS-{"delivered"} and not s.get("selected"):
        return dict(problem=s["negative"]["reason"])
    f = flow(s, now, incidents(s, now))
    late = s["contract"]["deadline"] is not None and now >= s["contract"]["deadline"]
    if f["state"] in {"working", "waiting"} and late:
        f = dict(f, state="blocked", owner="operator", problem="deadline reached")
    if (s.get("selected") and not s.get("grants") or f["state"] not in {"blocked", "waiting"} or f["owner"] == "physicist"
            or f["problem"] == ASKED):
        return None
    return f


def over(s, now, last=True):
    """Nobody will hear any more what has come back: the time is over, a person has stopped the study, or it is at rest."""
    rest = lambda: s["phase"] in ENDS or last and flow(s, now, incidents(s, now))["state"] == "blocked"
    return not handing(s) and (s["stopped"] or s["contract"]["deadline"] is not None and now >= s["contract"]["deadline"]
                               or not any(f["status"] == "issued" for f in s["effects"].values()) and rest())


def observe(t, archive):
    """Project each committed transition. Zero model calls for normal progress or a known wait."""
    s=t["state"]
    why = (t["event"].get("last") and not t["issued"] and s["phase"] not in ENDS and not s["holds"]
           and s["contract"]["autonomy"] == "autonomous" and (f := ended(s, t["now"])) and f["owner"] != "custodian" and f)
    if why or s.get("steer"):  # nobody will start anything: the coordinator is asked first, or its open question read; else the record says so
        who = why and (s["requests"].get(why["subject"]) or s["effects"].get(why["subject"], {}).get("body") or dict(target=why["subject"]))
        steer(t, archive, why and dict(reason=why["problem"], phase="unfinished", was=s["phase"]), why and [why["problem"], who.get("role"), who["target"]])
    alerts=incidents(s,t["now"])
    route=flow(s,t["now"],alerts)
    record=s.setdefault("monitor",{})
    if record.get("flow")!=route or record.get("incidents")!=alerts:
        record.update(flow=route,incidents=alerts,since=t["now"])
        t["log"].append(["N1–4",route,alerts])
    record["observed"]=t["now"]
    if t["event"].get("type") != "hall" and t["route"] != "release":  # there the judge may accept yet
        sum_up(t, archive)
        try:
            if s.get("selected") and over(s, t["now"], t["event"].get("last")):
                last_lines(t, archive)
        except Exception as error:  # the answer is out, and what else this moment did must not be lost
            t["log"].append(["late", f"{type(error).__name__}: {error}"[:300]])
    last_word(s,t["now"])  # a correction ordered just now has its time too
    return t

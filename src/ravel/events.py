"""External inputs enter through one graph node. Model output has no operator rights."""

from uuid import uuid4
from pathlib import Path

from . import board, intake, paper, sites
from .archive import digest
from .bindings import authority, end, handing, refer, repeated, replies, seal, suspend
from .knowledge import _packaged, brief, wording
from .spec import Contract

SPENT = ("It has had its second attempt, so the study rests. If the cause lies on this machine, mend it. "
         "Then type ravel -w STUDY continue, which tries again.")


class Busy(ValueError):
    """Somebody is at work on what a person wants to change. The same words can go in when that is over."""


class Refused(ValueError):
    """This attempt may not be repeated, by rule."""


def initialize(s, event, now):
    if s:
        raise ValueError("this study already exists")
    c = Contract.model_validate(event["contract"])
    models, profiles = event["models"], event["profiles"]
    if not c.tools or set(c.tools) & set(models.values()):
        raise ValueError("actor brokers cannot be scientific tools")
    for k in set(c.tools) | set(models.values()):
        p = profiles[k]
        if not p["command"] or (k in c.tools and not p.get("root")):
            raise ValueError(f"missing isolated profile for {k}")
        if p.get("site"):
            if sites.travels(p["site"], p.get("options")) and k not in c.tools:
                raise ValueError(f"{k}: a role works in the study's folder, so it cannot be sent to machines that do not see it")
    if c.confirmation and (c.confirmation in event["ports"].values() or not event.get("custodian")):
        raise ValueError("the held source must be separate with a custodian")
    if c.disclosure and not event.get("custodian"):
        raise ValueError("missing external custodian key")
    if c.disclosure and {c.disclosure.full, c.disclosure.partial} & set(event["ports"].values()):
        raise ValueError("a protected source cannot be an ordinary input")
    brief("coordinator", c.methods)
    # Same recipe, different study. Replicates must not share job names
    # or disclosure authority. A restart uses the persisted identity.
    s.update(id=digest([event,uuid4().hex]), created=now, contract=c.model_dump(), ports=event["ports"],
             profiles=profiles, models=models, custodian=event.get("custodian"), grants=[],
             effects={}, duties={}, requests={}, work={}, holds={}, stopped=False, calls=0,
             phase="framed", selected=None, withdrawn=[], releases=[], checkins=[], reviews=[],
             overrides={}, history=[], revisions=[], access="expected", admissions=[],
             methods=sorted(_packaged("methods")))
    if event.get("ask"):
        s.update(phase="asked", frame=dict(got={}, missing={}, given=dict(ports=s["ports"], sources=c.sources, methods=c.methods, timed=bool(event.get("timed")))))
    if event.get("plan"):
        seal(s, event["plan"], "owner")


def approve(s, point, basis, actor, rationale):
    if not actor or not rationale.strip():
        raise ValueError("a check-in needs its decision and owner")
    s["checkins"].append(dict(point=point, basis=basis, actor=actor, reason=rationale,
                              audience=s["contract"]["audience"]))


def closed(s):
    """The requests whose author gave the same unusable reply twice. The graph alone never asks them again."""
    return [r for a, r in s["requests"].items() if r.get("reply") is not None and not a.startswith("steer/")
            and ("closed" in r or r.get("failure") in [n["invalid"] for n in r["notes"] if "invalid" in n])]


def unfinished(s, step):
    """What a retry of a step means: its failed attempts, and the requests nobody asks again. A role named in place of a step means its own."""
    c = s.get("candidate") or {}  # its reader can come back and still have confirmed other files
    return [*(k for k, fx in s["effects"].items() if (fx["status"] == "failed" or c.get("status") == "failed" and k == c.get("reader")) and step in (fx["body"]["target"], fx["body"].get("role"))),
            *(r["actor"] for r in closed(s) if step in (r["target"], r["role"]))]


def reopen(row, note):
    """Ask once more, and allow one more correction. The author reads both refusals and why it is asked again."""
    row.setdefault("failure", row.pop("closed", None))
    for n in row["notes"]:
        if "invalid" in n:
            n["refused"] = n.pop("invalid")
    row["notes"].append(dict(asked_again=note))


def renewed(t, archive):
    """A new signature ends the hold that graph.watch set when the old one ran out. A hold somebody asked for also names its sources, and stays."""
    hold = t["state"]["holds"].get("study", {})
    if hold.get("reason", "").endswith(" grant expired") and "sources" not in hold:
        receive(dict(t, event=dict(type="clear", target="study", reason="grant renewed", owner=hold["owner"])), archive)


def begin(t, archive, e):
    """The coordinator lets something begin that waits: a changed plan whose last reading no longer fits into the time, or a step with what one of two calculators has finished."""
    from . import early, graph
    s, name = t["state"], e["step"]
    from .bindings import holds, strict
    if (e.get("by") != "coordinator" or not s["contract"].get("repairs", True) or strict(s) or s["stopped"]
            or s["expired"] or (s["contract"]["deadline"] or float("inf")) <= t["now"] or name in holds(s) or "study" in s["holds"]):
        raise ValueError("this step cannot be started here")
    if name == "plan" and s.get("draft"):
        if s["phase"] != "sealed" or not s.get("plan") or s["contract"]["autonomy"] != "autonomous":
            raise ValueError("no changed plan waits for its critic or its judge")
        draft = s["draft"]
        if not e.get("insist") or e.get("basis") != draft["id"] or not graph.shortfall(s, t["now"], draft=draft, turns=4):
            raise ValueError("no confirmed estimate for this changed plan")
        if s["holds"] or draft.get("review") or draft.get("prerequisite") or any(
                r.get("basis") == draft["id"] and (r.get("reply") or r.get("help") or
                s["effects"].get(r.get("waiting"), {}).get("status") in {"issued", "returned", "unknown"})
                for r in s["requests"].values()):
            raise Busy("the plan has a hold, a review or a reviewer at work")
        early.agreed(s, draft["plan"])
        approve(s, "plan", s["draft"]["id"], "coordinator", e["text"])
        s["phase"] = "approved"
        return
    plan = (s.get("plan") or {}).get("steps", {})
    if s["phase"] != "active" or name not in plan or s["work"][name]["status"] != "new" or s["work"][name]["arms"]:
        raise ValueError(f"no step {name!r} waits for its inputs. These do: {', '.join(k for k in plan if s['work'][k]['status'] == 'new') or 'none'}")
    refs = {ref for ref in plan[name]["inputs"].values() if "/" in ref}
    waiting = sorted(ref for ref in refs if s["work"][ref.partition("/")[0]]["status"] not in {"applied", "observed"})
    if len(waiting) > 1 and set(e.get("files", [])) != set(waiting):
        raise ValueError("name the waiting inputs together: "+", ".join(waiting))
    late = sorted({ref.partition("/")[0] for ref in waiting})
    if not late:
        raise ValueError(f"{name} does not wait for a step of which one calculation is finished and the other is missing")
    for k in late:
        role = next((r for r, arm in s["work"][k]["arms"].items() if s["effects"][arm["id"]]["status"] == "returned"), "producer")
        if s["work"][k].get("retries"):
            raise Busy(f"{k} has a retry waiting")
        graph.once(t, archive, k, role, e["text"])


def omissions(n):
    return f". Numbers of the other calculation left out: {n}" if n else ""


def retry_notes(t, archive, s, e):
    """Filter each author separately before committing the entire retry."""
    from .repair import withheld
    notes, omitted = {}, 0
    for key in (e["id"], *e.get("also", ())):
        body = s["effects"][key]["body"]
        note = e.get("note") or (e.get("reason", "") if any(r["actor"] == key for r in closed(s)) else "")
        notes[key], count = withheld(archive, s, note, body["role"], body["target"])
        omitted += count
    for key in e.get("also", ()):
        receive(dict(t, event=dict(type="retry", id=key, reason=e["reason"], note=notes[key])), archive)
    e = dict(e, note=notes[e["id"]])
    if e.get("order"):
        e["order"] = dict(e["order"], result=e["order"]["result"]+omissions(omitted))
    return e


def receive(t, archive):
    s, e, now = t["state"], t["event"], t["now"]
    action = e["type"]
    if action == "retry" and e.get("by") == "coordinator":
        e = retry_notes(t, archive, s, e)
    if e.get("insist") and (not s["contract"].get("repairs", True) or e.get("by") != "coordinator" or not e.get("order")):
        raise Refused("no confirmed count or estimate")
    if s.get("phase") == "unfinished" and action not in {"wake", "hall"} and s["effects"].get(e.get("id") or e.get("result", {}).get("id"), {}).get("body", {}).get("target") != "closing":
        s["phase"] = s.pop("negative")["was"]  # a person or a late run takes the study up again
    if action == "open":
        initialize(s, e, now)
        t["log"].append(["open",s["id"]])
    elif not s:
        raise ValueError("study has not been opened")
    elif action == "receipt":
        r = e["result"]
        fx = s["effects"][r["id"]]
        if fx["status"] not in {"issued", "unknown"} or r["status"] not in {"failed", "returned"}:
            raise ValueError("unexpected receipt")
        if r["status"] == "returned":
            body = fx["body"]
            op = body["op"]
            if r["mounted"] != body["inputs"] or not r["outputs"] or {*r["outputs"], *r.get("missing", ())} != set(op.get("outputs", ["reply.json"])):
                raise ValueError("receipt scope differs from commission")
            for h in r["outputs"].values():
                archive.get(h)
        fx.pop("why", None)
        fx.update(status=r["status"], receipt=r, closed=now)
        if r["status"] == "returned" and fx["body"]["kind"] == "run":
            # The same program on the same inputs failed once and now succeeded. The first failure was the site's.
            same = (fx["body"]["op"], fx["body"]["inputs"])
            for old in s["effects"].values():
                if (old["status"] == "failed" and old["body"]["kind"] == "run"
                        and (old["body"]["op"], old["body"]["inputs"]) == same
                        and old.get("receipt", {}).get("failure") == "calculation"):
                    old["receipt"].update(failure="environment", first_tag="calculation", rerun=r["id"])
        if r["status"]=="returned" and fx["actor"]=="specialist" and (key:=fx.get("superseded")):
            # Late advice supplements the record. It cannot rewrite an issued turn.
            h = r["outputs"]["reply.json"]
            item = dict(author=r["id"],report=h)
            try:
                from .review import Service
                item.update(Service.model_validate(archive.read(h)).model_dump())
            except ValueError:
                item["invalid"] = True
            s["duties"][key].setdefault("late",[]).append(item)
    elif action == "unknown":
        fx = s["effects"][e["id"]]
        if fx["status"] == "issued":
            fx.update(status="unknown", why=e["reason"])
    elif action == "retired":
        fx = s["effects"][e["id"]]
        if fx["status"] != "unknown" or not e["proof"].strip():
            raise ValueError("only proven terminal effects can be retired")
        fx.update(status="failed", receipt=dict(error=e["proof"], id=e["id"]), closed=now)
    elif action == "retry" and (rows := [r for r in closed(s) if r["actor"] == e["id"]]):
        reopen(rows[0], e.get("note") or e.get("reason", ""))
    elif action == "retry":
        key = e["id"]
        fx = s["effects"][key]
        rejected = s.get("candidate") or {}
        if fx["status"] != "failed" and not (
                rejected.get("reader")==key and rejected["status"]=="failed") :
            raise Refused("only a failed attempt may repeat")
        body = fx["body"]
        target = body["target"]
        if "runtime" in e:
            # A site repair may bind a dedicated installation. It cannot change
            # a command, study permission, broker, code, or an in-flight tool.
            name = body["op"]["tool"]
            root = Path(e["runtime"])
            if (set(e) - {"type","id","reason","runtime"} or not e.get("reason","").strip()
                    or body["kind"] == "actor" or s["grants"] or s.get("confirmation_grant")
                    or not root.is_absolute() or ".." in root.parts or root in {Path("/"), Path.home(),Path("/usr")}
                    or any(f["body"]["op"]["tool"]==name and f["status"] in {"unknown","issued"}
                           for f in s["effects"].values())):
                raise ValueError("supply an idle, unprotected scientific tool, a dedicated prefix and a reason")
            s["profiles"][name] = dict(s["profiles"][name], root=str(root))
        if body["kind"] == "actor":
            row = next((r for r in s["requests"].values() if r.get("waiting")==key),None)
            if row is None:
                raise Refused("a superseded role cannot interrupt its successor")
            row.pop("waiting")
            row.pop("failure", None)
            if e.get("note"):
                row["notes"].append(dict(asked_again=e["note"]))
        elif body["kind"] == "delivery":
            if rejected.get("reader") != key:
                raise Refused("stale reader")
            s["candidate"].pop("reader")
            s["candidate"].update(attempt=s["candidate"]["attempt"]+1, status="staged")
        else:
            w = s["work"].get(target, {"arms": {}})  # a step that left the plan
            role = body["role"]
            if w["arms"].get(role, {}).get("id") != key:
                raise Refused("stale effect")
            if e.get("unattended") and any(k.startswith(f"remedy/{target}/") and r["basis"] == w["basis"] and not r.get("overtaken") for k, r in s["requests"].items()):
                # Its rebuttal is repairing it, or the repair waits at a check-in. A second attempt by rule would overtake the repair.
                raise Refused("its repair is under way")
            # Record intent immediately. A retry is new evidence, not
            # permission to interrupt a commissioned scientific writer.
            w.setdefault("retries", {})[role] = body["attempt"] + 1
            if e.get("note") and (row := s["requests"].get(f"code/{role}/{w['basis']}/{target}")) and w["code"].pop(role, None):
                row["failure"] = f"{e['note']} Its last run ended: {fx['receipt'].get('error', '')}"  # its author writes the program again
        # Retry changes one effect, never ownership of a concurrent planner or critic.
        if e.get("unattended"):
            if repeated(s, fx, use=True):  # nobody is watching
                raise Refused(SPENT)
    elif action in {"amend", "redirect"}:
        if s["contract"].get("expertise", {}).keys() - s.get("expertise", {}).keys():
            raise Busy("the opinions asked for at the start are not all in")
        # A provider exit is not consumption. A returned proposal may be
        # awaiting a partner's retry. Do not orphan that writer or a hearing.
        for row in s["requests"].values():
            if "waiting" in row and s["phase"] in {"unsupported", "unfinished"} and s["effects"][row["waiting"]]["status"] not in {"issued", "unknown"}:
                row.pop("waiting")  # it came back after the end, and nobody takes it up
            if ("waiting" in row and s["effects"][row["waiting"]]["status"]!="failed"
                    and (row["role"] in {"planner","proposer","rebuttal","evaluator"}
                         or row["target"]=="release")):
                raise Busy("a planner or a reviewer is at work on it")
        candidate = s.get("candidate") or {}
        if candidate.get("status")=="staged" and not s["stopped"]:  # also while its last readers are at work or have a question
            raise Busy("the answer is accepted and is being handed over: it is read once more first, which takes a few minutes")
        if s["phase"] == "checkin":
            raise ValueError("the plan waits for your word at this check-in: use approve or change")
        if "draft" in s and s["phase"] not in {"revision","unsupported"}:
            raise Busy("the plan is with its reviewers")
        if s["grants"] or s.get("confirmation_grant"):
            raise ValueError("protected study frozen, seek new decisions for a different plan")
        if e.get("files"):  # the coordinator names finished files of the answer that is out
            from .graph import remake
            remake(t, e["files"], e["text"], e.get("by", "physicist"), bool(e.get("insist")))
        elif action == "amend":
            seal(s, e["plan"], "owner")
        elif (s.get("plan") or s.get("draft")) and e["text"].strip() and s["phase"] not in {"early", "setting"}:
            # The planner changes the rest in the person's words. A finished step, and a running one it leaves unchanged, stay.
            # A plan turned down before anything ran is redirected too. While the host sets the paper, its next step needs the phase.
            s.update(phase="revision", repair=dict(actor=e.get("by", "physicist"), request=e["text"], basis=s.get("revision")))
            if s.get("frame") and e.get("by") != "coordinator":  # a person may ask for more than the planner may change, such as another file: intake reads the words first
                intake.again(s, e["text"])
        else:
            raise ValueError("say what to change in a study that has a plan, once its paper is set. At a check-in use change")
    elif action == "start":
        begin(t, archive, e)
    elif action == "question":
        if not e["text"].strip() or s["phase"] in {"asked", "collecting"}:
            raise ValueError("ask in words, once the request has become a study")
        if (late := s["contract"]["deadline"] is not None and now >= s["contract"]["deadline"]) or handing(s) and s["candidate"].get("reader") or replies(s) <= 0:
            raise ValueError(("Its time is over: give it more with ravel -w STUDY continue --hours N" if late else "Its answer could not be read back for its release: "
                              "ravel -w STUDY continue tries again" if (s.get("candidate") or {}).get("status") == "failed" else "The answer is being handed over, and nothing may hold it back"
                              if handing(s) else "No model reply is left in this study to answer it") + ". Or ask it as a follow-up study that starts from this one's files: ravel -w STUDY read DIR (or provisional DIR), then ravel -w NEW ask \"your question\" --profiles SITE --file DIR/FILE for each file it needs.")
        # A specialist answers it like an opinion asked for at the start. The planner, the reviewers and the check-in page see both.
        s["contract"].setdefault("expertise", {})[f"physicist-{s['seq']}"] = e["text"]  # named by the event before it
    elif action in {"approve", "request_changes"}:
        at = {"checkin": lambda: s["draft"]["id"], "early": lambda: s["early"]["basis"]}.get(s["phase"])
        if not at or e["basis"] != at():
            raise ValueError("stale plan decision")
        if not e["reason"].strip():
            raise ValueError("give the reason for this decision")
        if s["phase"] == "early":
            from .early import answer
            answer(s, action, e["reason"])
        elif action == "approve":
            approve(s, "plan", e["basis"], "physicist", e["reason"])
            s["phase"] = "approved"
        else:
            refer(s, s["draft"], e["reason"], dict(actor="physicist", request=e["reason"], basis=e["basis"]))
            if s.get("frame") and not s["work"]:
                intake.again(s, e["reason"])
    elif action == "paper":
        if s["phase"] != "delivered" or not s["selected"]:
            raise ValueError("a paper is written from a delivered result, and there is none now")
        s["contract"] = Contract.model_validate(dict(s["contract"], paper=True)).model_dump()  # the same rules as at the start
        paper.begin(s)
    elif action == "typeset":
        paper.arrived(s, e.get("made"), e.get("error"))
    elif action == "supply":
        for row in [*e["found"].values(), *(f for p in e.get("public", {}).values() for f in p["files"].values())]:
            archive.get(row["file"])
        intake.supply(s, e["found"], e["failed"], e.get("public"))
    elif action == "respond":
        row = s["requests"][e["address"]]
        if "waiting" in row or ("reply" in row and not row.get("failure")):
            raise ValueError("an active role cannot be interrupted by a second author")
        if row.get("failure"):
            row.setdefault("rejected",[]).append(dict(actor=row.pop("actor",None),reply=row.pop("reply",None),
                                                      reason=row.pop("failure")))
        row.update(reply=e["reply"], actor=e["author"])
    elif action == "ask":
        board.ask(s, e["owner"], e["target"], e["question"], source=e["source"],
                  basis=e["basis"], kind=e["kind"], material=e["material"])
    elif action in {"answer", "settle"}:
        disclosure = s["contract"].get("disclosure") or {}
        for h in e["evidence"]:
            if h in (disclosure.get("partial"), disclosure.get("full"), s["contract"].get("confirmation")):
                raise ValueError("protected samples require a signed grant, never correspondence")
            archive.get(h)
        if action == "answer":
            # Only the owner can add an external attachment. A hash in
            # arbitrary text or a consultant's references grants no access.
            if not e["refusal"] and e["evidence"]:
                allowed = s.setdefault("attachments", {}).setdefault(e["duty"], [])
                allowed.extend(h for h in e["evidence"] if h not in allowed)
            board.answer(s, e["duty"], e["actor"], e["reason"], e["evidence"], refusal=e["refusal"])
        else:
            board.settle(s, e["duty"], e["actor"], e["verdict"], e["reason"], e["evidence"])
    elif action == "hold":
        suspend(s, e["target"], e["reason"], e["owner"])
    elif action == "clear":
        hold = s["holds"][e["target"]]
        if hold["owner"] != e["owner"] or not e["reason"].strip():
            raise ValueError("only the originating authority may clear this hold")
        del s["holds"][e["target"]]
        # Clearing a false alarm is distinct from retiring a refuted result.
        released = s["releases"][-1] if s["releases"] else None
        if e.get("refuted"):
            for h in hold.get("sources", []):
                s.setdefault("invalid_sources", {})[h] = e["reason"]
            for item in (released, s.get("candidate")):
                if item and e["target"] in board.support(item):
                    s.setdefault("refuted", {})[item["id"]] = e["reason"]
                    if item is s.get("candidate"):
                        item["status"] = "refuted"
                        if "draft" not in s:
                            end(s, e["reason"], edition=item["id"])
        if (released and not s["selected"] and not board.support(released) & s["holds"].keys()
                and released["id"] not in s.get("refuted", {})):
            for h in released["files"].values():
                archive.get(h)
            s["selected"] = released.copy()
    elif action == "confirm":
        from .research import open_held
        open_held(s, e, now, archive)
        renewed(t, archive)
    elif action == "grant":
        grant = e["grant"]
        if s["stopped"] or "draft" in s or grant["stage"] not in s["plan"].get("staged_products",{}):
            raise ValueError("the frozen study must specify this stage")
        # Refresh only the very same review and population. A renewed chain
        # must be signed anew at every link, including full access if in use.
        renewing = bool(s["grants"]) and any(g["expires"] <= now for g in s["grants"])
        if renewing:
            chain = e.get("chain",[grant])
            if (not chain or chain[-1]!=grant or
                    [g["review"] for g in chain]!=[g["review"] for g in s["grants"]]):
                raise ValueError("renew the same reviewed stages")
            s["grants"] = chain
        else:
            prior = s["selected"]
            if (not prior or prior["id"]!=grant["review"] or prior["access"]!=s["access"]
                    or prior["revision"]!=s["revision"] or s["phase"]!="delivered" or s["holds"]):
                raise ValueError("review the delivered preceding stage on the current frozen revision")
            s["grants"].append(grant)
        level = authority(s, now)
        if archive.get(s["contract"]["disclosure"][level]).name != e["source"]:
            raise ValueError("protected file differs from signed source")
        if not renewing:
            s.update(access=level, phase="active", candidate=None)
        renewed(t, archive)
    elif action == "stop":
        s["stopped"] = True
    elif action == "continue":
        if (s.get("selected") or {}).get("late"):
            from .graph import last_lines
            last_lines(t, archive, continuing=True)
        s["stopped"] = False
        if e.get("hours"):  # a study whose time is over, or soon will be, gets this many hours from now
            s["contract"]["deadline"] = int(now + 3600*e["hours"])
        s.pop("repeated", None)  # a person says go on, so each gets its second attempt again
        for row in closed(s):
            reopen(row, "The study was continued.")
    elif action == "wake":
        # The host would rest now and nobody is watching. A worker still waiting for an answer decides for itself, so the study does not end with this wake.
        if e.get("last") and s["contract"]["autonomy"] == "autonomous":
            for row in board.asking(s):
                board.answer(s, row["help"], "mandate", wording("every worker: nobody will answer its question"), [])
                e["last"] = False
        if (row := (s.get("steer") or [{}])[-1]).get("at", now+1) <= now:  # the coordinator's answer (graph.steer), as a person's event
            a, refused = row.pop("at") and row["answer"], []
            first = s["contract"].get("repairs", True) and a["action"] == "redirect" and not s.get("plan") and not s.get("draft")  # there is no plan to change yet: who was to write it is asked again, with these words
            sent = [dict(type="redirect", text=a["note"] or a["reason"], by="coordinator")] if a["action"] == "redirect" and not first else [
                dict(type="retry", by="coordinator", id=k, reason=a["reason"], note=a["note"] or a["reason"]*first)
                for k in unfinished(s, "study" if first else a["step"])]
            for event in sent:
                try:
                    receive(dict(t, event=event), archive)  # the same guards: an attempt replaced since is refused
                except ValueError as err:
                    refused.append(str(err))
            if len(refused) == len(sent):  # kept for its next question, if one may be asked
                row["refused"] = (refused or [f"nothing has failed in {a['step']!r}"])[-1]
    elif action == "hall":  # what the hall monitor saw or the coordinator did about it: written down, and read by nothing that decides
        s.setdefault("hall", []).append(dict(at=now, by=e["by"], rows=e["rows"]))
    else:
        raise ValueError("unknown operator event")
    if action in {"ask","answer","settle"} and s.get("phase")=="awaiting_confirmation":
        from .research import wait_for_held
        wait_for_held(s)
    if e.get("order") and e.get("by") == "coordinator":
        s.setdefault("hall", []).append(dict(at=now, by="coordinator", rows=[e["order"]]))
    t["log"].append(["input", action])
    return t

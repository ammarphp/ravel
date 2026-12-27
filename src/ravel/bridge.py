"""Issue scoped assignments. Only the graph is allowed to call these functions."""

import io
import re
import subprocess
from collections import Counter
from contextlib import contextmanager
from itertools import islice
from statistics import median

from . import bindings as b, board, exhibits
from .archive import digest, encode
from .knowledge import brief, guide, index, reading, routes, _packaged, wording
from .papers import beside
from .review import task, Help, Service, Routing

# Reading an accepted answer back for its release takes seconds. Work ordered after it stops this long before the deadline.
CLOSING = 300


def given(**rows):
    """What there is of these. A packet never names what is missing."""
    return {k: x for k, x in rows.items() if x}


@contextmanager
def refusing(s, address, size=500):
    """A reply that cannot be used goes back to its author with the reason."""
    try:
        yield
    except ValueError as exc:
        s["requests"][address]["failure"] = str(exc)[:size]


def reserve(t, body):
    s = t["state"]
    key = digest(body)
    if key in s["effects"]:
        return key
    if s["room"][body["kind"] == "run"] <= 0 or s["stopped"] or s["expired"] and body["kind"] != "delivery" or "study" in s["holds"]:
        return None
    s["effects"][key] = dict(body=body, status="issued", actor=body["role"], due=until(s, body, t["now"]), issued=t["now"])
    s["room"][body["kind"] == "run"] -= 1
    t["issued"].append(key)
    t["log"].append(["E1–2", key, body["role"], body["target"]])
    return key


READERS = {"critic","proofreader","adjudicator","meta","evaluator","rebuttal","auditor"}


def turn_seconds(s, kind=median, roles=READERS, unknown=1):
    """How long a review turn of this study takes: a typical one, or the slowest with kind=max. Or a turn of the given roles.
    While there is none yet, this share of role_seconds stands for it."""
    return kind([f["closed"] - f["issued"] for f in s["effects"].values() if "closed" in f and f["body"]["kind"] == "actor"
                 and f["body"]["role"] in roles] or [unknown*s["contract"]["role_seconds"]])


def until(s, body, now, told=False):
    """When work that starts now must end. A batch job asks again when it starts: time in the queue is not the step's.
    With told: the end that the author of a run plans for, which is never later."""
    due = now + body["seconds"]
    for grant in [*s.get("grants", []), s.get("confirmation_grant")]:
        if grant:
            due = min(due, grant["expires"])
    if deadline := s["contract"]["deadline"]:
        leave = CLOSING if s.get("accepted") and body["kind"] != "delivery" else 0
        if body["role"] in {"producer", "independent"} and not s.get("accepted"):
            # A calculator leaves the last tenth of the study to review and delivery, and near the end half of what is left.
            # A run that needs longer than its author planned goes on until shortly before the end: without it there is no answer to review.
            leave = min((deadline - s["created"])/10, max(0, deadline - now)/2)
            if body["kind"] == "run" and not told:
                leave = min(leave, CLOSING)
        elif body["role"] in {"critic", "proofreader"} or body["role"] in {"adjudicator", "meta", "auditor"} and not s.get("accepted"):
            # For the judge who follows a critic, and for the check of the files that go out.
            leave = min(CLOSING + turn_seconds(s)*(body["role"] in {"critic", "proofreader"}), max(0, deadline - now)/2)
        # An answer accepted in time is read back even if the end comes meanwhile.
        due = min(due, max(deadline, now + CLOSING) if body["kind"] == "delivery" else deadline - leave)
    return due


def allowance(s, op, now, role="producer", kind="run", told=True):
    """The seconds the author of a run plans for: what its step asks within the site's limit, cut as `until` cuts them.
    Without told: the seconds after which the run is stopped."""
    profile = s["profiles"][op["tool"]]
    asked = min(op.get("seconds") or profile.get("seconds", s["contract"]["role_seconds"]), profile.get("max_seconds", 86400))
    return max(1, min(asked, round(until(s, dict(role=role, kind=kind, seconds=asked), now, told) - now)))


def issue(t, target, basis, role, op, inputs, attempt=0, *, kind="run", prompt=""):
    s = t["state"]
    seconds = allowance(s, op, t["now"], role, kind, told=False)
    body = dict(study=s["id"], target=target, role=role, kind=kind, basis=basis, attempt=attempt,
                op=op, inputs=inputs, seconds=seconds, prompt=prompt, profile=digest(s["profiles"][op["tool"]]))
    return reserve(t, body)


def context(archive, s, role, question, methods, focus=""):
    c = s["contract"]
    papers = lambda names: {k: dict(text=c["sources"][k], digest=s["ports"][k]) for k in names}  # each reads them whole
    available = _packaged("methods")
    # Workflow verbs such as “limit” describe a review disposition. Tools follow
    # the scientific request and the actor's permitted step, never that boilerplate.
    if role in {"specialist","investigator","coordinator"}:
        focus = question
    controlled = ["blinding"] if c.get("disclosure") or c.get("confirmation") else []
    step = [m for m in methods if m in available]
    packet = brief(role, list(dict.fromkeys(c["methods"] + controlled + step)))
    # An author reads for its own step; everybody else for the study.
    packet["reading"] = reading(role, step if role in CALCULATORS and step else list(packet["methods"]), list(packet["methods"]), controlled)
    if missing := sorted(set(methods)-available.keys()):
        packet["trace"]["unavailable"] = missing
        packet["instructions"] += " " + wording("every worker: a guide it asked for is not available", names=", ".join(missing))
    packet["tool_guidance"] = routes(" ".join([c["question"], focus]), c["tools"], packet["methods"])  # a guide brings the notes on its programs, such as recast the ready routines
    packet["access"] = {"ordinary": "expected", "protected": bool(c["disclosure"]), "authorized": s["access"],
                        **given(confirmation=c.get("confirmation") and wording("every worker: a held source for confirmation"))}
    packet["available_sources"] = papers(c["literature"])
    if role in READERS:
        packet["review_sources"] = papers(c.get("review_sources",[]))
    packet["methods_available"] = index()
    from . import intake  # numbers of our own in the description of a file, and what has taken the place of ours since. A second calculator hears that from its own protocol alone
    packet["requirements"] = {k: c[k] for k in ("question", "deliverables", "level", "mode", "review", "controls")} | given(ours=(own := ((s.get("frame") or {}).get("now") or {}).get("ours")) and dict(
        note=wording("every worker: numbers of ours in the deliverables"), numbers=own,
        **given(replaced=role != "independent" and {a: p["assumption"] for a, p in intake.fallen(s).items()})),
        refused=role != "independent" and (no := b.turned_down(s)) and dict(no, note=wording("every worker: a part of the request was refused")))
    packet["tools"] = {k: s["profiles"][k].get("description", k) for k in c["tools"]}
    return packet


def preview(archive, blobs, names=None):
    def sample(k, h):
        p = archive.get(h)
        size = p.stat().st_size
        row = dict(digest=h, bytes=size)
        # Large files remain available to the actual calculator, never in a prompt.
        # A source's name may be its file name, or its caption may be: "Supplied with the request" names no kind.
        kinds = (".json", ".txt", ".csv", ".md", ".yaml", ".log", ".cmnd", ".tcl", ".cc", ".py", ".dat", ".info", ".slha", ".yoda")
        name = next((n for n in ((names or {}).get(k, k), k) if n.endswith(kinds)), "")
        if name:
            # Scientific reports must expose the end as well as the beginning. Raw tables
            # get a header and sample only. A scoped read can request another region.
            limit = 16384 if name.endswith(".json") else 2048
            with p.open("rb") as f:
                excerpt = f.read(limit)
                if excerpt.startswith(exhibits.PNG):
                    return row
                if size > limit:
                    f.seek(-limit//3, 2)
                    excerpt = excerpt[:2*limit//3]+b"\n[excerpt omitted]\n"+f.read()
                row.update(excerpt=excerpt.decode(errors="replace"), truncated=size > limit)
        return row
    return {k: sample(k, h) for k, h in blobs.items()}


def standing(archive, s):
    """For whoever changes the plan: the plan, what the person supplied, and the files a finished step promised and did not write. Its result stands, so nobody should count on them."""
    gone = {k: rest for k, w in s["work"].items() if w["status"] == "applied"
            and (rest := [n for n in s["plan"]["steps"][k]["run"]["outputs"] if n not in w["arms"]["producer"]["outputs"]])}
    return dict(current=s["plan"], inputs=preview(archive, s["ports"], s["contract"]["sources"]), **given(never_written_by_finished_steps=gone))


def issued_context(archive, s, actor):
    """Use the worker's actual issued brief across a restart or later evidence."""
    prompt = s["effects"].get(actor,{}).get("body",{}).get("prompt")
    if prompt:
        return archive.read(prompt, float("inf"))["context"]


def used(archive, s, row, code, inputs=None, known=None):
    """The files of other steps that a program uses though the plan did not give them to its step: its author, or his colleague, had asked for them. Found by their
    content among the files that the program is given, by their name or place in its text, in the author's words on it or in a small file beside it, and by his own
    request. known: those found before, which are inputs by now. For each the name beside the program, the hash, whether its numbers were only typed in, and those
    keys of a JSON file that stand in the program. Critic and judge read this. With it the files that the program is still given: not those that are inputs by now.
    Without inputs: those of the assignment as first given."""
    turns, shown = [issued_context(archive, s, i) or {} for i in row["turns"]], {}
    if inputs is None:
        inputs = {n: x["digest"] for n, x in turns[0].get("subject", {}).get("inputs", {}).items()}
    for ref, h in [*((ref, x["digest"]) for seen in turns for ref, x in seen.get("requested", {}).items()), *code.handed.items()]:
        if ref.partition("/")[0] in s["work"]:
            shown.setdefault(ref, []).append(h)
    lay = {h for hs in shown.values() for h in hs}
    files = {n: h for n, h in code.files.items() if n not in inputs or h not in {inputs[n], *lay}}
    text = "\n".join([code.program, code.approach, code.limits, *(archive.get(h).read_text(errors="replace") for h in files.values() if h not in lay and archive.get(h).stat().st_size < 2**20)])
    asked = {d.get("requested") for d in s["duties"].values() if d["target"] == row["target"] and d.get("requester") == row["role"] and d.get("served")}
    said = set(re.findall(r"""["']([^"'\n]{1,80})["']""", code.program))
    placed = lambda ref: bool(re.search(r"(?<![\w-])"+re.escape(re.sub(r"[^A-Za-z0-9._/-]", "_", ref))+r"(?![\w-]|\.\w)", text))
    entry = lambda name, h, typed: dict(name=name, hash=h, **given(typed=typed), fields=sorted(said & {*map(str, keys(archive.glance(h, 2**25)))}))
    found = {ref: entry(x["name"], inputs[x["name"]], x["name"] not in code.program and placed(ref)) for ref, x in (known or {}).items() if x["name"] in inputs}
    for ref, hs in shown.items():
        name = next((n for n, h in files.items() if h in hs), "")
        if hs[-1] not in inputs.values() and (name or ref in asked or placed(ref)):
            found[ref] = entry(name or ref.replace("/", "-"), hs[-1], not name)
    return found, files


def keys(value):
    for k, v in value.items() if isinstance(value, dict) else enumerate(value) if isinstance(value, list) else ():
        yield k
        yield from keys(v)


AUTHORS_OF_PLANS = {"planner", "rebuttal"}


def holdings(s, role, target):
    """What this study can hand a worker that asks: its ordinary inputs and the files of finished steps and of those its own step has begun on, by name.
    Who changes the plan can have what came back meanwhile, too. Held data, a source kept for reviewers, and what the repeat of this step must not know stay out."""
    c = s["contract"]
    found = {n: h for n, h in s["ports"].items() if role in READERS or n not in c.get("review_sources", []) or n in c["literature"]}
    if not s["grants"] and not s.get("confirmation_grant"):
        # What stands on one calculation, and what was made from it, is offered to a calculator only where his step reads it: the other one may sit in the same
        # folder. In its own step the one still under way would be handed the number he is to find.
        standing = {k for k, w in s.get("work", {}).items() if w.get("once")} if role in CALCULATORS else set()
        read = {*b.lineage(s, target)} - ({target} if target in standing and s["work"][target]["once"]["role"] == role else set()) if standing else set()
        found |= {f"{k}/{n}": h for k, w in s.get("work", {}).items() if not (standing and standing.intersection(b.lineage(s, k)) - read)
                  and (w["status"] == "applied" or k != target and k in b.lineage(s, target)) and (role in READERS or target not in b.lineage(s, k))
                  for n, h in w["arms"].get("producer", {}).get("outputs", {}).items()}
        if role in AUTHORS_OF_PLANS:
            found |= {f"{k}/{n}": h for k, files in b.came_back(s).items() for n, h in files.items()}
    kept = {c.get("confirmation"), *(c.get("disclosure") or {}).values()} | unseen(s, role, target, planned=True)
    return {n: h for n, h in found.items() if h not in kept}


LACK = re.compile(r"(?i)(?:\bnot|n['\u2019]t) (?:\w+ ){0,2}(?:supplied|given|provided|available|included|handed|declared|readable|accessible|among|input|inputs|here)\b|\b(?:missing|unavailable|absent|lack(?:s|ed|ing)?|without access|no access|(?:do|did) not have|don['\u2019]t have)\b")


def lacked(words, names, own):
    """The files of these names that an author calls missing: the name and the word stand in one clause. A name that its own step has too counts only with the step it comes from."""
    short, clauses = Counter(n.rpartition("/")[2] for n in names), [x for x in re.split(r"[.;:!?](?=\s)|\n|, (?:so|but|and|while|which)\b", words) if LACK.search(x)]
    said = lambda name: any(re.search(r"(?<![\w.-])"+re.escape(name)+r"(?![\w-]|\.\w)", x) for x in clauses)
    return [n for n in names if said(n) or "/" in n and short[last := n.rpartition("/")[2]] == 1 and last not in own and said(last)]


def unseen(s, role, target, planned=False):
    """The inputs that only the first calculation of a step may see. One that its author took from another step himself is no secret of the plan: the second may ask for it as
    before, and has it from then on."""
    names = s.get("plan", {}).get("steps", {}).get(target, {}).get("implementation_inputs") or ()
    inputs, took = (s.get("work", {}).get(target, {}).get(k, {}) for k in ("inputs", "took"))
    first, second = ({x["name"] for x in took.get(r, {}).values()} for r in ("producer", "independent"))
    return {h for n, h in inputs.items() if n in names and not (planned and n in first)} - {inputs.get(n) for n in second} if role == "independent" else set()


def excerpt(archive, h, start=1, offset=0, lines=31):
    """Part of a file as text. A PDF is read as the sessions read it."""
    with archive.get(h).open("rb") as f:
        head = f.read(4096)
    if head.startswith(b"%PDF"):
        try:
            text = subprocess.run(["pdftotext", "-layout", archive.get(h), "-"], capture_output=True, check=True, timeout=60).stdout.decode(errors="replace")
            text = "\f".join(map(beside, text.split("\f")))
        except (OSError, subprocess.SubprocessError):
            text = "The text of this PDF could not be read. Open the file itself."
        rows = iter(io.StringIO(text))
    elif b"\0" in head:
        return f"This is not a text file. It has {archive.get(h).stat().st_size} bytes. Open the file itself."
    else:
        rows = archive.get(h).open(encoding="utf-8", errors="replace")
    window = "".join(islice(rows, start-1, lines and start-1+lines)).rstrip("\n")
    # A report is often one very long line, so a line number alone never reaches its end.
    text = window[offset:(end := offset+12000)]
    return text + f"\n[These lines go on. Read again with start={start}, offset={end}]"*(len(window) > end)


CALCULATORS = {"producer", "illustrator", "independent"}  # their folder and conversation go on with the next turn, see desk.main
writing_seconds = lambda s: turn_seconds(s, roles=CALCULATORS, unknown=.5)  # the middle turn that writes a program


def audience(s, address, role):
    """A helper looking up a file for a calculator has that calculator's view."""
    kind, _, key = address.partition("/")
    duty = s["duties"].get(key, {}) if kind in {"help", "refer", "inspect", "route"} else {}
    who = duty.get("for_role", duty.get("requester"))
    return who if who in CALCULATORS else role


def handed(archive, s, role, target, who=None):
    """What was asked for in this step and found. Both calculators get it, never the question, which can tell of its author's work."""
    who = who or role
    mine = [d for d in s["duties"].values() if d["target"] == target and d.get("for_role", role) == who
            and (d.get("requester") == role or {role, d.get("requester")} <= CALCULATORS)]
    may = holdings(s, who, target).values()
    files = {n: h for d in mine for n, h in d.get("served", {}).items() if h in may}
    told = [a["text"] for d in mine if d["kind"] == "clarify" and d["requester"] != role for a in d["answers"][-1:] if not a["refused"] and a["author"] != "mandate"]
    return ({"requested": preview(archive, files)} if files else {}) | ({"definitions": told} if told else {})


def references(packet):
    """A requested control is citable as a requirement, never proof of a measurement."""
    # Bind the actual context, not a second list of its fields. Keep instructions,
    # retry diagnostics and role metadata outside the scientific evidence.
    view = {k:v for k,v in packet.items()
            if k not in {"subject","role","instructions","returns"}}
    # Preserve original indices. Correction notes are not sources.
    replies = {str(i):r for i,r in enumerate(packet.get("returns", [])) if "answer" in r}
    return view | given(returns=replies) | packet["subject"]["evidence"]


def reviewed(archive, s, actor, current):
    """A model can only cite what its issued prompt contained. A direct operator
    response has no broker packet and addresses the current private evidence."""
    issued = issued_context(archive, s, actor)
    if issued is None:
        return current, current
    return issued["subject"]["evidence"], references(issued)


def consultations(s, actor):
    """Freeze the exact answer version seen by this author, never the latest message."""
    for row in s["requests"].values():
        if row.get("actor") != actor or actor not in row.get("turns",[]) or row.get("overtaken"):
            continue
        reply = row.get("reply") or {}
        for k, n in row.get("answered", {}).items():
            duty = s["duties"][k]
            if "exhibit" not in duty and duty["kind"] != "consult" and duty.get("route",{}).get("action") != "consult":
                continue
            answer = duty["answers"][n-1]
            response = (reply.get("approach") or reply.get("rationale") or
                        reply.get("inference",{}).get("because") or reply.get("test"))
            yield k, dict(actor=actor, requester=row["role"], question=duty["request"],
                          target=row["target"], expert=answer["author"], advice=answer["text"],
                          references=answer["evidence"], response=response,
                          later=duty["answers"][n:] + duty.get("late",[]),
                          **{k:duty[k] for k in ("address","exhibit") if k in duty})


def used_up(s, address=""):
    """Are the replies for this work spent? Who looks at the form of an accepted answer, or reads what its judge wrote, takes none.
    The critic and the judge of a first answer have a few turns beyond the number: without them a finished calculation is no answer."""
    if address.startswith(("result/", "decision/")) and not s["releases"] and s.get("spared", 0) < b.SPARED-address.startswith("result/"):  # the last one is the judge's
        return False
    return b.replies(s, address) <= 0 and not address.startswith(("numbers/", "delivery/", "closing/", "reading/"))


def silent(s, row):
    """Why this colleague will not answer any more. A lost session is asked for once more at once, an unusable reply is sent back once (solicit)."""
    if (fx := s["effects"].get(row.get("waiting"), {})).get("status") == "failed":
        if b.repeated(s, fx, use=True):
            return fx["receipt"]["error"]
        row.pop("waiting"), row.pop("failure", None)
    elif row.get("failure") and (b.replies(s) <= 0 or row["failure"] in [n.get("invalid") for n in row["notes"]]):
        return row["failure"]


def solicit(t, archive, address, role, target, basis, schema, objective, material, methods=None, seconds=0):
    """Idempotent request. A refusal, redirect or resumed answer keeps its address."""
    s = t["state"]
    who = audience(s, address, role)
    row = s["requests"].setdefault(address, dict(role=role, target=target, basis=basis, turns=[], notes=[]))
    if role in READERS and not methods:
        # Review the actual step procedures, even for a terse original question.
        plan = s.get("draft", {}).get("plan") or s.get("plan", {})
        steps = plan.get("steps", {})
        scope = material.get("evidence",material).get("manifest") or steps
        methods = list(dict.fromkeys(m for k in scope if k in steps for m in steps[k].get("methods",[])))
    if row.get("reply") is not None:
        if not row.get("failure"):
            return row["reply"], row["actor"]
        # A completed but unusable response can be replaced, without reissuing
        # the scientific work. Identical rejections need a different intervention.
        if row["failure"] in [n.get("invalid") for n in row["notes"]]:
            return None
        if not s["models"] or used_up(s, address) or s["room"][0] <= 0:
            return None
        row.setdefault("rejected", []).append({"actor":row.pop("actor"), "reply":row.pop("reply")})
        row.pop("problem", None)
        # A writer without its own session would otherwise have to guess what it sent.
        row["notes"].append({"invalid":row.pop("failure"), "your_reply":row["rejected"][-1]["reply"]})
    if "waiting" in row:
        response = s["effects"][row["waiting"]]
        if response["status"] == "failed":
            row["failure"] = response["receipt"]["error"]
        if response["status"] != "returned":
            return None
        actor = row.pop("waiting")
        try:
            reply = archive.read(response["receipt"]["outputs"]["reply.json"], 2**20)
        except ValueError as err:  # its author hears why
            row.update(reply={}, actor=actor, failure=f"The reply could not be used: {err}")
            return None
        if schema is Routing or role == "delivery" or not isinstance(reply,dict) or reply.get("action") not in ("consult", "read", "clarify"):
            row.update(reply=reply, actor=actor)
            return reply, actor
        try:
            req = Help.model_validate(reply)
        except ValueError as err:
            row.update(reply=reply, actor=actor, failure=str(err)[:500])
            return None
        if req.action == "clarify" and any(n.get("answer", {}).get("author") == "mandate" for n in row["notes"]):
            row.update(reply=reply, actor=actor, failure=wording("every worker: asked again though nobody will answer"))
            return None
        duty = board.ask(s, "specialist" if req.action == "consult" else "evidence",
                         target, req.question, source=actor, basis=digest([address,role,req.source,req.start,*([req.offset] if req.offset else [])]),
                         kind=req.action, material=False)
        row["help"] = duty
        d = s["duties"][duty]
        d.update(requested=req.source, requester=role)
        if who != role:
            d["for_role"] = who
        # Reading an image as text cannot answer a question about its
        # appearance. Keep this request on its existing review docket.
        figures = exhibits.products(s, role, material.get("stage"))
        if req.action in {"read","clarify"} and req.source in {*figures,*figures.values()}:
            d.update(owner="operator", referred=True, address=address,
                     exhibit={n:h for n,h in figures.items() if req.source in (n,h)})
        elif req.action == "read":
            ref = None
            if req.source in s["contract"]["literature"] or (
                    role in READERS and req.source in s["contract"].get("review_sources",[])):
                ref = s["ports"][req.source]
            elif (name := guide(req.source)) in _packaged("methods"):
                ref = archive.put(_packaged("methods")[name].read_bytes())
            elif role in CALCULATORS and req.source in material["inputs"]:
                # Resolve only from this operation's actual authorized mounts.
                ref = material["inputs"][req.source]["digest"]
            elif role in READERS:
                # Only reports supplied with this very decision can be read in full.
                views = material.get("evidence", material)
                # JSON documents are data. A digest inside a document is never
                # a capability. Follow only the graph's authenticated manifest.
                allowed = {h for step in views.get("manifest", {}).values() for made in (*(a.get("outputs", {}) for a in step["arms"].values()), *step.get("code", {}).values())
                           for h in made.values() if isinstance(h, str)}
                if req.source in allowed or req.source in views.get("attachments", {}):
                    ref = req.source
            if ref in unseen(s, who, target):
                ref = None
            if ref := ref or holdings(s, who, target).get(req.source):
                d["served"] = {req.source: ref}
                text = excerpt(archive, ref, req.start, req.offset)
                board.answer(s, duty, "evidence", text or "No such lines.", [ref], refusal=not text)
    if duty := row.get("help"):
        d = s["duties"][duty]
        asked = False
        if not d["answers"] and d["kind"] == "consult" and role != "specialist":
            field = guide(d.get("requested"))
            guides = [*(methods or []), *([field] if field in _packaged("methods") else [])]
            aid = solicit(t, archive, "help/"+duty, "specialist", target, basis, Service,
                          d["request"], {"subject": material, "specialty": field}, guides)
            if aid:
                try:
                    out = Service.model_validate(aid[0])
                    board.answer(s, duty, aid[1], out.model_dump_json(), out.references, refusal=out.refused)
                except ValueError as err:
                    board.answer(s, duty, aid[1], str(err)[:400], [], refusal=True)
            asked = not aid and not s["requests"].get("help/"+duty, {"failure": "nobody to ask"}).get("failure")  # the specialist has the question in hand: nobody is blocked
        if (not d["answers"] or d["answers"][-1]["refused"]) and not asked and role not in {"investigator","coordinator","specialist"}:
            resolve_help(t,archive,duty,row,d)
        if not d["answers"] or d["answers"][-1]["refused"]:
            return None
        row["notes"].append(dict(question=d["request"], answer=d["answers"][-1]))
        row.setdefault("answered", {})[duty] = len(d["answers"])
        # An owner may answer first. Preserve a late independent report
        # in the archive without reopening the original actor or its route.
        board.retire_help(s,duty)
        # A reply can be waiting in the outbox when the last model call is spent.
        d.update(status="answered", owner=role)
        del row["help"]
    if row.get("failure") or s["room"][0] <= 0 or row.get("overtaken"):
        return None
    profile = s["models"].get(role, s["models"].get("default"))
    if not profile or used_up(s, address):
        return None
    # A producer may have a different subquestion. A blind repeat receives
    # the neutral comparison protocol, never the revised producer's question.
    focus = material.get("protocol") if role == "independent" else (
        material.get("basis") if role in {"producer","illustrator"} else "")
    packet = context(archive, s, role, objective, methods or [], focus or "")
    packet["subject"] = material
    packet["returns"] = row["notes"]
    packet["available_sources"] = {k: v for k, v in packet["available_sources"].items() if v["digest"] not in unseen(s, who, target)}
    packet |= handed(archive, s, role, target, who)
    if role in CALCULATORS:
        packet["on_request"] = sorted(holdings(s, role, target).keys() - s["contract"]["literature"])
    if role in {"planner", "adjudicator", "meta"}:  # who orders work is told what is left for it
        packet["replies_left"] = max(0, b.replies(s)-1)
    # A tool profile requests image transport explicitly. A hash or a plotting
    # instruction is never treated as visual inspection.
    images = exhibits.select(archive,s,role,material.get("stage"),s["profiles"][profile].get("png_bytes",0))
    missing, opens = sorted(exhibits.products(s,role,material.get("stage")).keys() - images.keys()), s["profiles"][profile].get("opens_files")
    packet |= given(figures=images, **{"pictures" if opens else "withheld": missing})
    if cited := "allowed_references" in material:
        material["allowed_references"] = list(references(packet))
    packet["instructions"] = " ".join(filter(None, [packet["instructions"], images and wording("every reviewer: pictures sent with the request"),
        missing and (wording("every reviewer: pictures to open") if opens else wording("every reviewer: pictures withheld")),
        cited and wording("every reviewer: what may be cited")]))
    data = task(role, schema, objective, packet)
    if row.get("answered"):
        data["rules"] += " " + wording("every worker: after the answer to its question")
    props = data["reply_schema"]["properties"]
    if "steps" in props or material.get("stage") in {"method","prerequisite"}:
        packet["instructions"] += " " + wording("plan: the shortest way")
    if not s["contract"]["deadline"] or s["contract"]["level"]!="science" or s["contract"]["disclosure"] or s["contract"]["confirmation"]:
        props.pop("refinements", None)
    if not s.get("plan", {}).get("later"):  # who writes a plan with a long way hears of it at the desk (Plan.advice)
        props.pop("later", None)
    if not s["contract"].get("figures") or not s["contract"].get("early", True):
        props.pop("early", None)
        data["reply_schema"].get("$defs", {}).pop("Early", None)
    if role != "rebuttal":
        data["reply_schema"].get("$defs", {}).get("Step", {}).get("properties", {}).pop("decides", None)
        for name in ("Decides", "Passage"):
            data["reply_schema"].get("$defs", {}).pop(name, None)
    if not s["contract"]["disclosure"]:
        props.pop("staged_products",None)
        data["reply_schema"].get("$defs", {}).get("Step", {}).get("properties", {}).pop("stage", None)
    h = archive.put(encode(data))
    op = dict(tool=profile, seconds=min(s["contract"]["role_seconds"], seconds or s["contract"]["role_seconds"]))
    key = issue(t, target, digest(row.get("began", [basis,address])), role, op, images, len(row["turns"]), kind="actor", prompt=h)
    if key:
        # This resolves the request for information only. It does not settle a scientific finding.
        for k,n in row.get("answered", {}).items():
            d = s["duties"][k]
            if n == len(d["answers"]):
                d.update(status="resolved", relayed=key)
        row.update(waiting=key, prompt=h)
        row["turns"].append(key)
        counted = not address.startswith(("steer/", "numbers/", "delivery/", "paper/", "closing/", "reading/"))  # the coordinator's two questions (graph.steer) keep the work's replies for the round it orders
        if counted and b.replies(s, address) <= 0:  # see used_up
            s["spared"] = s.get("spared", 0)+1
        else:
            s["calls"] += counted
    return None


def resolve_help(t, archive, duty, row, d):
    """Investigate a blocked handoff once. The observer can never grant or alter data."""
    s = t["state"]
    if not {"investigator","coordinator"} <= s["models"].keys() or d.get("referred"):
        return
    view = dict(duty=duty, phase=s["phase"], owner=row["role"], target=row["target"],
                request=d["request"], source=d.get("requested",""),kind=d["kind"],
                evidence_catalog=sorted(holdings(s,row["role"],row["target"])), available_methods=sorted(_packaged("methods")),
                reasons=[x["text"] for x in d["answers"] if x["refused"]],
                work={k:w["status"] for k,w in s.get("work",{}).items()},
                pending=[e["actor"] for e in s["effects"].values() if e["status"] in {"issued","unknown"}])
    address = "inspect/"+duty
    report = solicit(t,archive,address,"investigator",row["target"],duty,Service,
        wording("investigator: a worker is blocked"),view)
    if not report:
        return
    try:
        trace = Service.model_validate(report[0])
        address = "route/"+duty
        decision = solicit(t,archive,address,"coordinator",row["target"],duty,Routing,
            wording("coordinator: a worker is blocked"),
            dict(**view,investigation=trace.model_dump()))
        if not decision:
            return
        route = Routing.model_validate(decision[0])
        d["route"] = dict(investigator=report[1],coordinator=decision[1],**route.model_dump())
        if route.action=="read":
            if h := holdings(s, row["role"], row["target"]).get(route.source):
                d["served"] = {route.source: h}
            elif (name := guide(route.source)) in _packaged("methods"):
                h = archive.put(_packaged("methods")[name].read_bytes())
            else:
                raise ValueError("use a permitted reference or refer the need to its owner")
            board.answer(s,duty,"evidence",excerpt(archive,h,lines=None),[h])
        elif route.action=="consult" and d["kind"]!="consult":
            address = "refer/"+duty
            result = solicit(t,archive,address,"specialist",row["target"],duty,Service,d["request"],view)
            if not result:
                return
            out = Service.model_validate(result[0])
            board.answer(s,duty,result[1],out.model_dump_json(),out.references,refusal=out.refused)
        d.update(referred=True,owner="operator")
    except ValueError as exc:
        s["requests"][address]["failure"] = str(exc)[:500]

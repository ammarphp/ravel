"""The hall monitor: one worker watches all the others in one conversation, and a coordinator acts on what it reports.

Both stand outside the decision graph, and nothing ever waits for them. A look that crashes, hangs or answers nonsense is dropped, and the
study goes on. What they reported and did is written down by the event `hall`. A retry or a change of the plan is the event a person sends."""

import json, os, re, shutil, signal, subprocess, sys, threading, time, uuid
from collections import Counter
from contextlib import contextmanager, suppress
from itertools import islice, takewhile
from pathlib import Path
from typing import Annotated, Literal

from pydantic import BeforeValidator, Field

from . import board, events, paper, repair
from .archive import digest, encode, tail
from .bindings import products, replies, by_author
from .bridge import AUTHORS_OF_PLANS, CALCULATORS, READERS, audience, holdings, issued_context
from .graph import ENDS, occupied, sent_back, shortfall
from .knowledge import _packaged, guide, wording
from .model import read_json
from .progress import flow, incidents, sentence
from .research import unheard
from .spec import Spec, Text

LOOK, QUIET, PAUSE = 300, 600, 5  # seconds: one look, the silence after which a command may be ended, between two glances at the clock
MEND, TRIES = 1800, 4  # seconds for a turn that changes RAVEL's own program, and how often a change is tried in one look
RUSH, GLANCE, LASTS = 180, 30, 2  # seconds between two looks that something called for and between two glances at what RAVEL refused, and how many looks a study has when it would end
ROOM = 9000  # characters of a picture
MISSING = re.compile(r"\b(missing|absent|lacks?|lacking|unable|un(?:available|readable|known)|guess\w*|assum\w*|invent\w*|my own|instead|placeholder|toy|denied|refused|no such"
                     r"|(?:not|never) (?:\w+ )?(?:there|found|given|supplied|read\w*|available|exist|come back|written|reach\w*|provided|present|installed|open\w*)|written nothing"
                     r"|can(?:not|'t|’t)|could(?: not|n't|n’t)|did(?: not|n't|n’t) (?:have|find|get|see))\b", re.I)


NOTE = re.compile(r"\.(note|read)-(\d+)-[0-9a-f]+(?:-(.+))?")  # the time, a number of chance and the step it is for


class Finding(Spec):
    who: Text
    step: str = ""
    problem: Text
    since: str = ""
    evidence: Text
    proposal: str = ""
    fault: Literal["a worker", "the plan", "an installed program", "RAVEL", ""] = ""


class Report(Spec):
    findings: list[Finding] = Field(max_length=12)


class Act(Spec):
    action: Literal["tell", "retry", "redirect", "start", "repair", "leave"]
    who: Annotated[str, BeforeValidator(lambda x: x.partition(" on ")[0] if isinstance(x, str) else x)] = ""  # RAVEL lists who works as "critic on study"
    step: str = ""
    text: Text
    files: list[Text] = []
    now: bool = False
    insist: str = ""


class Decision(Spec):
    actions: list[Act] = Field(max_length=12)


FORMS = {"monitor": (Report, "report.json"), "coordinator": (Decision, "decision.json")}


def short(text, room):
    """Cut a text to a length. A sentence that says something is missing stays, wherever it stands. The rest is kept from both ends."""
    text = " ".join(str(text).split())
    if len(text) <= room:
        return text
    parts, most = re.split(r"(?<=[.;!?])\s+", text), max(20, room//3)
    kept, left = {}, room
    for i in sorted(range(len(parts)), key=lambda i: (not MISSING.search(parts[i]), min(i, len(parts)-1-i))):
        p, at = parts[i], MISSING.search(parts[i])
        if len(p) > most:  # around the word that matters
            at = max(0, min((at.start() if at else 0)-most//3, len(p)-most))
            p = f"…{p[at:at+most]}…"
        if len(p)+3 <= left:
            kept[i] = p
            left -= len(p)+3
    return " ".join(kept.get(i, "…") for i in range(len(parts)) if i in kept or i-1 in kept or not i)[:room]


def fit(lines, room):
    """Give each line its share of the room. What a short one leaves goes to the longer ones."""
    out = {}
    for n, i in enumerate(sorted(range(len(lines)), key=lambda i: len(lines[i]))):
        out[i] = short(lines[i], max(0, room//(len(lines)-n)-1))
        room -= len(out[i])+1
    return [out[i] for i in range(len(lines)) if out[i]]


def entries(lines):
    """The JSON of each line. One in plain words is empty, and one that is cut off or being written is left out."""
    for line in lines:
        with suppress(ValueError):
            yield json.loads(line) if line.startswith("{") else {}


def moves(log):
    """What a session did, from the JSON lines of any agent program: its words, and its calls with what came back. None: still out."""
    rows, out = [], {}

    def walk(x):
        if isinstance(x, list):
            for v in x:
                walk(v)
        elif isinstance(x, dict):
            key, given = x.get("tool_use_id") or x.get("call_id") or x.get("id"), x.get("input")
            if isinstance(call := x.get("function"), dict):  # ravel.agent passes on what its server says, even one number for two calls, and gives a result without a number
                x, given, key = dict(x, **call), next(entries([str(call.get("arguments"))]), {}), f"call {len(rows)}"
            if key and (isinstance(x.get("command"), str) or isinstance(given, dict) and "name" in x):
                given = given or x
                if key not in out:
                    out[key] = dict(did=f"$ {given['command']}" if "command" in given else f"{x['name']} {json.dumps(given)}", back=None)
                    rows.append(out[key])
                if x.get("status") not in {None, "in_progress"}:
                    out.pop(key)["back"] = str(x.get("aggregated_output") or x["status"])
            elif key in out and {"content", "output"} & x.keys():  # a line that says a long command has started or ended is not its result
                back = x.get("content", x.get("output", ""))
                out.pop(key)["back"] = back if isinstance(back, str) else " ".join(str(p.get("text", "")) for p in back if isinstance(p, dict))
            elif x.get("type") == "tool" and out:
                out.pop(next(iter(out)))["back"] = str(x.get("text"))
            elif isinstance(x.get("text"), str) and x["text"].strip():
                rows.append(dict(did=x["text"], back=""))
            else:
                walk([dict(text=v) if k == "content" and isinstance(v, str) and x.get("role") == "assistant" else v for k, v in x.items() if k != "tool_use_result"])

    for x in entries(log.read_text(errors="replace").splitlines()):
        if x.get("subtype") == "init" or x.get("type") in {"thread.started", "result", "turn.completed"} or x.keys() == {"session_id"}:
            for call in out.values():  # an exchange that has ended leaves no call open
                call["back"] = "(ended)"
            out.clear()
        walk(x)
    return rows


def story(log):
    """The same as a text, long passages shortened."""
    return "\n\n".join(f"{short(r['did'], 2000)}\n> "+("(has not come back)" if r["back"] is None else short(r["back"], 2000)) for r in moves(log))


def silence(log, now):
    """Seconds since a session or a run last did something. While a command runs, the agent program goes on writing a sign of life: the command's own clock counts then."""
    x = next(entries(reversed(tail(log, 4000).splitlines())), {})
    beat = x.get("elapsed_time_seconds") or 0 if x.get("type") == "tool_progress" else 0
    return now-log.stat().st_mtime+beat


def session(root, key):
    return next(root.glob(f"workers/*/transcript-{key[:12]}.jsonl"), None)


def words(x, name=""):
    """The text of a reply, without its programs, files and citations."""
    if isinstance(x, dict):
        return " ".join(filter(None, (words(v, k) for k, v in x.items() if k not in {"program", "files", "evidence", "args"})))
    return " ".join(filter(None, map(words, x))) if isinstance(x, list) else f"{name}: {x}." if isinstance(x, str) and x else ""


def texts(x):
    """Every string in a record."""
    if isinstance(x, str):
        yield x
    for v in x.values() if isinstance(x, dict) else x if isinstance(x, list) else ():
        yield from texts(v)


def reached(s, archive, key):
    """Whose words stand in the request of this worker, the latest first: orders of the coordinator, and replies of colleagues with the parts of them that stand there."""
    fx = s["effects"][key]
    there = "\n".join(texts(archive.glance(fx["body"]["prompt"], 2**25).get("context")))
    said = [(x["closed"], x["body"]["role"], h) for x in s["effects"].values() if x["body"]["kind"] == "actor" and (h := x.get("receipt", {}).get("outputs", {}).get("reply.json"))]
    said += [(x["at"], x["by"], {r["action"]: r["text"]}) for x in s.get("hall", []) if x["by"] == "coordinator" for r in x["rows"]]
    for at, who, reply in sorted((x for x in said if x[0] <= fx["issued"]), key=lambda x: -x[0]):
        reply = archive.glance(reply) if isinstance(reply, str) else reply  # one by one: whoever asks for the last three reads no more
        held = {k: [t in there for t in texts(v) if len(t) > 40] for k, v in reply.items()}
        parts = [k if all(h) else f"{sum(h)} of {len(h)} {k}" for k, h in held.items() if h and (all(h) or any(h) and who in READERS)]
        if parts:
            yield f"{who} {clock(at)} ({'all of it' if len(held) > 1 and all(map(all, held.values())) else ', '.join(parts)})"


def notes(desk, step):
    """The coordinator's notes for this step in a worker's folder, and whether it has read them."""
    found = sorted((int(m[2]), m[1]) for p in (desk/"home").glob(".*") if (m := NOTE.fullmatch(p.name)) and m[3] in {None, step})
    return [f"{clock(at)} {'read' if kind == 'read' else 'not read yet'}" for at, kind in found]


def hidden(s):
    """Of a study with protected data only states, times and names are shown."""
    return bool(s["contract"].get("disclosure") or s["contract"].get("confirmation"))


def clock(at):
    return time.strftime("%H:%M", time.localtime(at))


def busy(s):
    return any(fx["status"] == "issued" for fx in s["effects"].values())


def keep(path, record):
    """Whole or not at all: another process may read it at any moment."""
    path.with_suffix(".part").write_bytes(encode(record))
    path.with_suffix(".part").rename(path)


def listed(s, now):
    """What the study itself holds as open: the troubles of the process first, then the points of the reviews."""
    rows = sorted([*incidents(s, now), *board.investigate(s, now)], key=lambda x: x["subject"] in s["duties"])
    return [*dict.fromkeys(f"- Open: {x.get('target') or str(x['subject'])[:24]}: {x['problem']}, for the {x['owner']}"+(f". {x['action']}" if not hidden(s) and x.get("action") else "") for x in rows)]


def deeds(s, root):
    """What was reported and what was done about it, one line each, with whether a note has been read."""
    out = []
    for row in [dict(r, at=x["at"], by=x["by"]) for x in s.get("hall", []) for r in x["rows"]]:
        note = re.search(r"\.note-[\w.-]*\w", row.get("result", ""))
        read = row.get("result") if not note else "sent and read" if any(root.glob("workers/*/home/"+note[0].replace("note", "read", 1))) else "sent, not read yet"
        out.append(f"- {clock(row['at'])} {row['by']}: "+(f"{row['who']} {row['step']}: {row['problem']}" if row["by"] == "monitor" else f"{row['action']} {row['who']} {row['step']} ({read}): {row['text']}"))
    return out


def picture(s, archive, now, seen):
    """Where the study is, who does what and what is new since the last look: a pure function of the record, the folders and the clock."""
    c, open_, root = s["contract"], not hidden(s), archive.root
    age = lambda at: f"{max(0, now-at)/60:.0f} min"
    s = dict(s, queued=queued(root, s))
    who = lambda b: f"{b['role']}{' run' if b['kind'] == 'run' else ''} on {b['target']}"
    effects = sorted(s["effects"].items(), key=lambda kv: kv[1]["issued"])
    full = occupied(s, True) >= c["parallel"]
    plan = s.get("plan") or dict(steps={})
    asked = [*products(s).items(), *plan.get("later", {}).items()] if s.get("plan") else []
    head = [f"It is {clock(now)}. The study has run {age(s['created'])}"+(f" and has {(c['deadline']-now)/60:.0f} min left" if c.get("deadline") else "")
            + f". {replies(s)} model replies are left. A recorded run takes none. This study has {len(os.sched_getaffinity(0))} of the machine's {os.cpu_count()} processors. `nproc` prints only the share of one worker.", sentence(s, flow(s, now, incidents(s, now)), now)]
    points = listed(s, now) if open_ else []
    head += [short(x, 190) for x in points[:4]]+[f"- and {len(points)-4} more: /study/open.txt"]*(len(points) > 4)
    steps, workers, files, new, back = [], [], [], [], {}
    for row in s["requests"].values():  # replies that RAVEL could not use, and why
        why = [(n.get("your_reply"), n.get("invalid") or n.get("refused")) for n in row["notes"] if isinstance(n, dict) and ("invalid" in n or "refused" in n)]
        back |= {x["actor"]: y for x in row.get("rejected", []) for reply, y in why if reply == x["reply"]} | ({row["actor"]: row["failure"]} if row.get("failure") and "actor" in row else {})
    for k, step in plan["steps"].items():
        state, arms = s["work"].get(k, {}).get("status", "not begun").replace("observed", "finished, and compared after what it reads"), []
        for role in ("producer", "independent", "illustrator"):
            if own := [fx for _, fx in effects if fx["body"]["target"] == k and fx["body"]["role"] == role]:
                last, n = own[-1], sum(fx["body"]["kind"] == own[-1]["body"]["kind"] for fx in own)
                arms.append(f"{role}: {'run' if last['body']['kind'] == 'run' else 'program'} {last['status']} since {clock(last.get('closed') or last['issued'])}, attempt {n}"
                            + f", no run yet, all {c['parallel']} places for programs are taken"*(full and state != "applied" and (last["body"]["kind"], last["status"]) == ("actor", "returned")))
        gives = [n for n, ref in asked if ref.startswith(k+"/")]
        steps.append(f"- {k} ({state})"+(f". {'; '.join(arms) or 'Nobody has begun it'}. {'Gives the requested '+', '.join(gives) if gives else 'No requested file comes from it'}. "
                                         f"Reads {', '.join(step['inputs'].values()) or 'nothing'}."+f" {step['question']}"*open_)*(state != "applied"))
    for key, fx in effects:
        b, d = fx["body"], root/"spool"/key
        if key in s["queued"]:
            workers.append(f"- {who(b)}: waits in the queue of the batch system since {clock(fx['issued'])}. All processors there are taken. That is no fault of the run, a new attempt would wait as well, and its time begins with its start")
        elif fx["status"] == "issued":
            logs = [d/"out", d/"err"] if b["kind"] == "run" else [session(root, key)]
            still = min((silence(p, now) for p in logs if p and p.exists()), default=None)
            line = f"- {who(b)}: at work {age(fx['issued'])}, {(fx['due']-now)/60:.0f} min left; "
            line += "it has not begun" if still is None else f"it has written nothing for {still/60:.0f} min" if still > 60 else "it is writing"
            before = [("its request holds", [*islice(reached(s, archive, key), 3)]), ("coordinator's note", notes(logs[0].parent, b["target"])[-3:] if logs[0] else [])] if open_ and b["kind"] == "actor" else []
            line += "".join(f"; {what}: {', '.join(rows)}" for what, rows in before if rows)
            rows = moves(logs[0]) if still is not None and open_ and b["kind"] == "actor" else []
            rows = [r for r in rows[:-3] if r["back"] is None][-3:]+rows[-3:]
            workers.append(line+"".join(f"; {'has not come back: '*(r['back'] is None)}{short(r['did'], 110)}" for r in rows))
        elif (fx.get("closed") or 0) > seen.get("at", 0):
            r = fx.get("receipt", {})
            h, err = r.get("outputs", {}).get("reply.json"), r.get("logs", {}).get("err")
            said = "" if not open_ else (words(archive.read(h)) if h and b["kind"] == "actor" else "") if fx["status"] == "returned" else r.get("error", "")+" "+tail(err and archive.get(err), 700)
            unfit = ", and RAVEL could not use the reply"+f" ({short(back[key], 400)})"*open_ if key in back else ""
            new.append(f"- {clock(fx['closed'])} {who(b)} {fx['status']}{unfit}"+f": {said}"*bool(said.strip()))
    new += [f"- The plan changed: {x['found']}"+f". {x['why']}"*open_ for x in (paper.changes(s["revisions"]) if s.get("revisions") else [])[seen.get("plans", 0):]]
    given = {n for n in ((s.get("frame") or {}).get("given") or s).get("ports", {}) if n not in c.get("literature", [])}  # everybody reads the literature
    for n, what in c["deliverables"].items():
        step = dict(asked).get(n, "").partition("/")[0]
        lost = sorted(given-set(plan["steps"].get(step, {}).get("inputs", {}).values()), key=lambda f: (f != n and f not in str(what), f))
        files.append(f"- {n}: "+(f"written by {step}"+f". Supplied, but {step} does not read: {', '.join(lost)}"*bool(lost) if step else "no step writes it yet")
                     + f". A form of this name was supplied"*(n in given))
    out = "\n".join(fit(head, 1300))
    for title, lines, room in (("Steps", steps, 1500), ("At work now", workers, 3200), ("Requested files", files, 700), ("Reported and done so far", deeds(s, root)[-12:] if open_ else [], 800), ("New since the last look", new, ROOM)):
        if lines:
            out += f"\n\n## {title}\n"+"\n".join(fit(lines, min(room, ROOM-len(out)-len(title)-5)))
    return out


def lay(s, archive, text):
    """The read-only folder for a closer look."""
    here = archive.root/"workers"/"monitor"/"study"

    def put(name, text, *source):
        """A copy is as old as the last thing its source did: a fresh date would pass for a sign of life."""
        (here/name).parent.mkdir(parents=True, exist_ok=True)
        (here/name).write_text(text)
        if source := [f for f in source if f.exists() and f.stat().st_size]:
            os.utime(here/name, (time.time()-min(silence(f, time.time()) for f in source),)*2)

    put("picture.md", text)
    if hidden(s):
        return
    put("open.txt", "\n".join(listed(s, time.time())))
    put("done.txt", "\n".join(deeds(s, archive.root)))
    put("plan.json", json.dumps(s.get("plan"), indent=1, ensure_ascii=False))
    made = {f"supplied/{n}": archive.objects/h for n, h in s["ports"].items()}
    for key, fx in s["effects"].items():
        b, d = fx["body"], archive.root/"spool"/key
        name = f"{time.strftime('%d-%H%M', time.localtime(fx['issued']))}-{b['role']}-{b['target']}-{key[:8]}"
        outputs = {n: archive.objects/h for n, h in fx.get("receipt", {}).get("outputs", {}).items()}
        if b["kind"] != "actor":
            made |= {f"{name}/{n}": p for n, p in outputs.items()}
            put(f"logs/{name}.txt", tail(d/"out", 3000)+"\n\nerrors:\n"+tail(d/"err", 3000), d/"out", d/"err")
            continue
        if not (here/"requests"/f"{name}.json").exists():  # what differs from worker to worker comes first
            asked = archive.glance(b["prompt"], 2**25).get("context", {})
            asked |= dict(methods=[*asked.get("methods", ())])  # their text is in /guides
            put(f"requests/{name}.json", json.dumps({k: asked[k] for k in sorted(asked, key=lambda k: (k != "subject", len(str(asked[k]))))}, indent=1, ensure_ascii=False), archive.objects/b["prompt"])
        if outputs:
            put(f"replies/{name}.json", outputs["reply.json"].read_text())
        old = here/"sessions"/f"{name}.txt"
        if (log := session(archive.root, key)) and not (old.exists() and old.stat().st_mtime > log.stat().st_mtime-1):  # a finished session is long and stays as it is
            put(f"sessions/{name}.txt", story(log), log)
    put("files.txt", "\n".join(f"{n}  {p.stat().st_size} bytes" for n, p in made.items()))
    shutil.rmtree(here/"supplied", ignore_errors=True)  # a file can be replaced under its name, or withdrawn
    (here/"supplied").mkdir()
    for n, h in s["ports"].items():
        os.link(archive.objects/h, here/"supplied"/n)


def ask(study, s, role, text, stop, seconds=LOOK):
    """One turn of a role in its own folder and conversation. Its checked answer, or None if it gave none."""
    desk, end = study.store.root/"workers"/role, min(time.time()+seconds, s["contract"]["deadline"] or float("inf"))
    if end <= time.time() or stop.is_set():
        return None
    desk.mkdir(parents=True, exist_ok=True)
    command = [a if a != "ravel.desk" else "ravel.hall" for a in s["profiles"][s["models"].get(role) or s["models"]["default"]]["command"]]
    if "ravel.hall" not in command:
        raise ValueError(f"the {role} needs a profile whose command is a working session")
    (desk/"answer.json").unlink(missing_ok=True)
    keep(desk/"order.json", dict(role=role, text=text, end=end))
    with (desk/"order.json").open() as order, (desk/"log").open("ab") as log:
        p = subprocess.Popen(command, stdin=order, stdout=log, stderr=log, cwd=desk, start_new_session=True, env=repair.environ(repair.now(), {"PATH": "/usr/bin:/bin"}))
    while p.poll() is None:
        if stop.wait(.5) or time.time() > end:
            os.killpg(p.pid, signal.SIGKILL)  # its sandbox dies with it
            p.wait()
    return json.loads((desk/"answer.json").read_text()) if (desk/"answer.json").exists() and time.time() <= end and not stop.is_set() else None


def arrived(study, s, key):
    """A first calculation or the word of an evaluator has come while somebody changes the plan. What he was given when he began does not hold it, so it is laid before him with a note.
    Seen live: he knew a result only from the coordinator's words, and its file was refused."""
    fx = s["effects"][key]
    b, files = fx["body"], {n: study.store.get(h).stat().st_size for n, h in fx["receipt"].get("outputs", {}).items()}
    writers = {f["body"]["role"]: k for k, f in s["effects"].items() if f["status"] == "issued" and f["body"]["kind"] == "actor"
               and f["body"]["role"] in AUTHORS_OF_PLANS and f.get("issued", 0) <= fx.get("closed", 0)}
    if fx["status"] != "returned" or not writers:
        return
    if b["kind"] == "run" and by_author(s["work"].get(b["target"], {"arms": {}}))["arms"].get("producer", {}).get("id") == key:
        large = [f"{n} ({size/1e6:.0f} MB)" for n, size in files.items() if size >= 2e7]
        said = wording("planner: a result came back while the plan is changed", step=b["target"])+f" Too large to be laid here: {', '.join(large)}."*bool(large)
        files = [f"{b['target']}/{n}" for n, size in files.items() if size < 2e7]
    elif found := next(((tests, x) for a, tests, x in unheard(study.store, s) if s["requests"][a].get("waiting", s["requests"][a].get("actor")) == key), None):
        tests, x = found
        said, files = wording("planner: a word came while the plan is changed", tests=", ".join(tests), action=x["action"], said=" ".join(filter(None, [
            x["inference"]["claim"], x["inference"].get("because"), x.get("discriminator"), *(f"Asked of {k}: {q}" for k, qs in (x.get("questions") or {}).items() for q in qs)]))), []
    else:
        return
    for who in sorted(writers):
        writer = writers[who]
        back = (issued_context(study.store, s, writer) or {}).get("subject", {}).get("came_back", {})
        if b["kind"] == "run":
            sent = back.get("results", {}).get(b["target"], {})
            if sent and all(sent.get(n, {}).get("digest") == h for n, h in fx["receipt"]["outputs"].items()):
                continue
        elif x in back.get("words", []):
            continue
        tell(study, s, Act(action="tell", who=who, step="study", files=files, text=said), time.time(), own=True, notice=digest([key, writer]))


def tell(study, s, act, looked, own=False, notice=None, sent=None):
    """Lay a note, and files this role may see, into the worker's folder. It reads the note with its next command, see desk.prepare.
    If nobody works on that step now, a note to its author waits for the next turn on it, see unread. No other role can be told anything while it is not at work."""
    root = study.store.root/"workers"
    live = {k: fx["body"]["target"] for k, fx in s["effects"].items() if fx["status"] == "issued" and fx["body"]["kind"] == "actor" and fx["body"]["role"] == act.who}
    # Outside the steps a role has one place of work at a time, whatever the coordinator calls it.
    step = act.step if act.who in CALCULATORS or len(live) != 1 else next(iter(live.values()))
    if first := act.who == "planner" and not live and not s.get("plan") and not s.get("draft"):  # the first plan is still to come
        step = "study"
    log = next((session(root.parent, k) for k, target in live.items() if target == step), None)
    if not first and step not in {*live.values(), *(k for k, w in s["work"].items() if act.who in CALCULATORS and w["status"] != "applied")}:
        busy_now = sorted({f"{fx['body']['role']} on {fx['body']['target']}" for fx in s["effects"].values() if fx["status"] == "issued" and fx["body"]["kind"] == "actor"})
        raise ValueError(f"no {act.who} works on {step!r}. At work now: {', '.join(busy_now) or 'nobody'}")
    desk = log.parent if log else root/"waiting"/f"{act.who}-{step}"
    # It may be at work on another step in the same conversation, so a file must be open to it in each of them.
    def recipient(key):
        return next((audience(s, a, act.who) for a, r in s["requests"].items() if r.get("waiting") == key), act.who)
    readers = {(recipient(k), target) for k, target in live.items()} | {(act.who, step)}
    allowed = [holdings(s, who, target) for who, target in readers]
    guides = {f: guide(f) for f in act.files if guide(f) in _packaged("methods")}
    barred = [f for f in act.files if f not in guides and not all(f in a for a in allowed)]  # the words go out all the same
    act = act.model_copy(update=dict(files=[f for f in act.files if f not in barred]))
    attached = [allowed[0][f] for f in act.files if f not in guides]
    words, count = act.text, 0
    for who, target in sorted(readers):
        words, n = repair.withheld(study.store, s, words, who, target, files=attached)
        count += n
    act = act.model_copy(update=dict(text=words))
    if notice:
        for home in {root/"waiting"/f"{act.who}-{step}", desk, *(root/f"{act.who}-{k[:12]}" for k in live)}:
            for note in (home/"home").glob(".*-"+step):
                if NOTE.fullmatch(note.name) and (f"-{notice}-" in note.name or re.match(r"\.\w+-\d+-[0-9a-f]{8}-", note.name) and not note.is_symlink() and "\n"+act.text+"\n" in note.read_text(errors="replace")):
                    return
    stamp = f"{time.time():.0f}-{notice or uuid.uuid4().hex[:8]}-{step}"
    named = [f"/guides/{g}.md" for g in guides.values()]
    for f in [f for f in act.files if f not in guides]:
        there = desk/"work"/f"from-coordinator-{stamp}"/f.replace("/", "-")
        there.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(study.store.get(allowed[0][f]), there)
        named.append(f"/work/{there.parent.name}/{there.name}")
    (desk/"home").mkdir(parents=True, exist_ok=True)
    files = ", ".join(named) or "none"
    (desk/"home"/f".draft-{stamp}").write_text((wording("every worker: a note from the study", step=step, text=act.text, files=files) if own else
                                               wording("every worker: a note from the coordinator", step=step, text=act.text, files=files))+"\n")
    (desk/"home"/f".draft-{stamp}").rename(desk/"home"/f".note-{stamp}")
    if sent is not None and act.who in CALCULATORS:
        sent.update(text=words, handed=attached)
    now = act.now and log and time.time()-silence(log, time.time()) <= looked  # nothing has moved since the coordinator looked: the command it saw still runs
    if now:  # carried out in the session itself, see desk.called
        keep(desk/"now", [QUIET, f".note-{stamp}"])
    return f"sent to {desk.relative_to(root)}/home/.note-{stamp}"+f". It waits there for the next turn of the {act.who} on {step}"*(not log)+(f". Its command is ended once it has been silent for {QUIET//60} minutes, unless a later one has shown the note" if now else ". The command you saw has ended by itself"*act.now)+f". Not attached, because the {act.who} may not see it or nobody has it: {', '.join(barred)}"*bool(barred)+events.omissions(count)


def past(rows, act, count, estimate, basis):
    """One named limit on the same order. Counts are spent across aliases of the target. A count gives way at once, an estimate of the time when the order comes again with a reason."""
    reasons = [r.removeprefix("Not tested: ").rstrip(".") for r in (count, estimate) if r]
    if len(reasons) > 1:
        raise ValueError(" and ".join(reasons)+". Two limits stand in the way")
    if not reasons:
        return ""
    why = reasons[0]
    prompt = f"{why}. {wording('coordinator: a count or an estimate stands in the way')}"
    plain = lambda x: re.sub(r"had about \d+ minutes", "had about # minutes", x, count=1)
    same = [r for r in rows if r["action"] == act.action]
    if any(r["result"].startswith("sent, although ") and (act.action == "redirect" and bool(act.files) == bool(r.get("files"))
           or act.action != "redirect" and r["step"] == act.step) for r in same):
        raise ValueError(f"{why}. You went past this once already")
    if count:
        return f", although {why}"
    if not act.insist.strip() or not any(plain(r["result"]) == plain("refused: "+prompt) and r.get("basis", basis) == basis
            and r["text"] == act.text and r["step"] == act.step and r["files"] == act.files for r in same):
        raise ValueError(prompt)
    return f", although {why}"


def retryable(s, step):
    """Discard superseded failures before counting the attempts an order would reopen."""
    active = {r.get("waiting") for r in s["requests"].values()} | {r["actor"] for r in events.closed(s)}
    active.update(arm["id"] for w in s["work"].values() for arm in w.get("arms", {}).values())
    active.add((s.get("candidate") or {}).get("reader"))
    return [k for k in events.unfinished(s, step) if k in active]


def subject(s, act=None):
    return [(s.get("draft") or {}).get("id"), s.get("revision"), (s.get("selected") or {}).get("id"),
            retryable(s, act.step) if act and act.action == "retry" else None]


def relevant(s, act):
    if act.action == "redirect" and not any(s.get(k) for k in ("accepted", "selected", "releases")):
        return act.model_copy(update=dict(step="", files=[]))
    if act.action == "retry" or act.action == "start" and act.step == "plan" and s.get("draft"):
        return act.model_copy(update=dict(files=[]))
    return act


def carry(study, s, act, looked=float("inf"), rest=False, ticket=None, audit=None):
    """Do what the coordinator chose when it looked, by the guards that hold for a person. Say what came of it. `rest` means its driver waits for this at its end."""
    if act.action == "leave":
        return "left"
    beyond, rows = "", [r for x in s.get("hall", []) if x["by"] == "coordinator" for r in x["rows"]]
    try:
        enabled = s["contract"].get("repairs", True)
        act = relevant(s, act)
        if act.action == "repair" or act.action == "start" and not enabled:
            raise ValueError("this order is not enabled here")
        if act.action == "tell":
            return tell(study, s, act, looked, sent=audit)
        if s["stopped"] or s["expired"] or (s["contract"]["deadline"] or float("inf")) <= time.time() or s["phase"] in {"delivered", "unsupported"} or not rest and (s["phase"] in ENDS or not busy(s)):  # at rest the study itself asks what to do (graph.steer), and its driver may be gone
            raise ValueError("the study rests, is paused or has ended")
        if act.action == "redirect" and any(s.get(k) for k in ("accepted", "selected", "releases")):
            out, refs = next(iter(s["releases"][-1:]), {}).get("files", {}), {ref: n for n, ref in s["plan"]["products"].items()}
            if not (files := [refs.get(f, f) for f in act.files]) or not {*files} <= out.keys():
                raise ValueError(wording("coordinator: an order after an accepted answer", files=", ".join(sorted(out)) or "none is out yet"))
            twice = sum(bool(r["action"] == "redirect" and r.get("files") and r["result"].startswith("sent")) for r in rows) >= 2
            beyond = past(rows, act, "finished files went back two times already"*twice, shortfall(s, time.time(), programs=1, turns=2), subject(s))
            sent = [dict(type="redirect", text=act.text, files=files, **({"insist": True} if beyond and not twice else {}))]
        elif act.action == "redirect":
            if not s.get("plan") and not s.get("draft") and not (shut := [k for k in retryable(s, "study") if s["effects"].get(k, {}).get("actor") == "planner"]):  # nothing is lost: who writes the first plan reads the words beside its request
                return "for the first plan: "+tell(study, s, act.model_copy(update=dict(who="planner")), looked)
            twice = sum(r["action"] == "redirect" and r["result"].startswith("sent") for r in rows) >= 2
            beyond = past(rows, act, "the plan was sent back two times already"*twice, s.get("plan") and sent_back(s, time.time()), subject(s))
            sent = [dict(type="redirect", text=act.text)] if s.get("plan") or s.get("draft") else [dict(type="retry", id=k, reason=act.text, note=act.text) for k in shut]
        elif act.action == "start":
            if act.step == "plan" and s.get("draft"):
                if not (short := shortfall(s, time.time(), draft=s["draft"], turns=4)):
                    raise ValueError("there is time for the critic and the judge of the changed plan")
                beyond = past(rows, act, "", short, subject(s))
            sent = [dict(type="start", step=act.step, files=act.files, text=act.insist if beyond else act.text,
                         **(dict(insist=True, basis=s["draft"]["id"]) if beyond else {}))]
        else:
            sent = [dict(type="retry", id=k, reason=act.text, note=act.text) for k in retryable(s, act.step)]
            if enabled and sent:
                repeated = any(fx.get("status") == "failed" and events.repeated(dict(s), fx)
                               for ev in sent if (fx := s["effects"].get(ev["id"])))
                beyond = past(rows, act, "this attempt has had its second try"*repeated, "", subject(s, act))
        if beyond and (not enabled or not rest and (not busy(s) or s["phase"] in ENDS) or s["holds"] or hidden(s)):
            raise ValueError("cannot insist here")
        if beyond and len(sent) != 1:
            raise ValueError("only one order may go past a limit")
        if not sent:
            raise ValueError(f"nothing has failed in {act.step!r}, and a sound program is not sent back. If it does less than its step asks, a redirect brings the rest, and its run goes on")
        ev = sent[0]
        if len(sent) > 1:
            ev["also"] = [r["id"] for r in sent[1:]]
        if ticket is not None or beyond or act.action == "retry":
            ev["order"] = dict(act.model_dump(), result="sent"+beyond, ticket=ticket, basis=subject(s, act))
        after, _ = study.store.apply(study.graph, dict(ev, by="coordinator"), uuid.uuid4().hex, s["seq"])
        return after["hall"][-1]["rows"][0]["result"] if "order" in ev else "sent"
    except (ValueError, OSError) as err:
        return f"refused: {err}"


def doubts(s, root):
    """What a calculator holds wrong in the plan, in its own words, under the key of its reply."""
    for k, fx in s["effects"].items():
        b, h = fx["body"], (fx.get("receipt") or {}).get("outputs", {}).get("reply.json")
        if b["kind"] == "actor" and b["role"] in CALCULATORS and h and not hidden(s):
            with suppress(OSError, ValueError):
                if said := json.loads((root/"objects"/h).read_bytes()).get("plan_is_wrong"):
                    yield f"{k} plan", f"The {b['role']} on {b['target']} holds the plan wrong: {short(said, 700)}", True


def blocked(s, root):
    """What RAVEL refused, dropped or could not do, in its own words: each under a key of its own, with whether it calls for a look at once."""
    who, open_, duties = lambda b: f"the {b['role']} on {b['target']}", not hidden(s), s["duties"]
    why = lambda x: f". Its reason: {short(x, 500)}"*bool(open_ and x)
    for a, r in s["requests"].items():
        if (said := repair.refusals(r)) and not a.startswith("steer/"):  # what comes back to the coordinator there is a question
            yield f"{a} {min(len(said), 2)}", f"It refused the reply of {who(r)} {len(said)} times{why(said[-1])}", len(said) > 1
        if r.get("closed"):
            yield f"{a} closed", f"It does not ask {who(r)} any more{why(r['closed'])}", True
        if duties.get(r.get("help"), {}).get("status") == "open":
            yield r["help"], f"{who(r)} asks for help"+f": {duties[r['help']]['request']}"*open_, True
    for f in root.glob("spool/*/refused"):
        if f.parent.name in s["effects"] and (said := repair.lines(f)):
            yield f"{f.parent.name} {min(len(said), 2)}", f"In its session it refused the answer of {who(s['effects'][f.parent.name]['body'])} {len(said)} times{why(said[-1])}", len(said) > 1
    for k, fx in s["effects"].items():
        if fx["status"] == "unknown":
            yield k, f"It does not know what became of {who(fx['body'])}{why(fx.get('why'))}", True
    for x in s.get("hall", []):
        if x["by"] == "ravel":
            yield f"back {x['at']}", "It took a change of its own program back"+why(x["rows"][0]["text"]), True
    for k, d in duties.items():
        if d["status"] == "limited" and d.get("owner") == "coordinator" and d.get("reason"):
            yield k, f"It left this open, and no judge has seen it: {d['target']}"+f": {d['request']}"*open_+why(d["reason"]), True
    yield from doubts(s, root)


def attended(s):
    """Only a site file that names the monitor has one."""
    return bool(s["models"].get("monitor") and s["contract"].get("monitor_minutes", 10))


def urgent(study, about, text="", error=False):
    """RAVEL could not do something: a look at once, beside the work, one time for each cause. Its end, or nothing if nobody looks."""
    if study.calls is None or about in study.known or not study.state()["contract"].get("repairs", True):
        return None
    study.known.add(about)
    study.calls.append((text, error, over := threading.Event()))
    return over


def last(study, error=""):
    """The study would end without a file that was asked for, or its driver stops over an error. One look now, because nothing else goes on. Whether there is something to go on with."""
    s, now, memory = study.state(), time.time(), study.store.root/"workers"/"monitor"/"seen.json"
    lost = [n for n in s["contract"]["deliverables"] if n not in ((s.get("selected") or {}).get("files") or {})]
    if (not s["contract"].get("repairs", True) or not study.mends and not error or not attended(s) or s["stopped"] or s["expired"] or (s["contract"]["deadline"] or float("inf"))-now < 2*LOOK
            or not error and (not lost or s["phase"] == "unsupported" or s["contract"]["autonomy"] != "autonomous" or flow(s, now, incidents(s, now))["state"] == "waiting")):
        return False
    with study.looking:  # one that is under way may bring it
        seen = json.loads(memory.read_text()) if memory.exists() else {}
        if repair.chosen(study.store.root) != repair.now():
            return True
        if seen.get("lasts", 0) >= LASTS:
            return False
        memory.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        keep(memory, {**seen, "tried": now, "lasts": seen.get("lasts", 0)+1})
        try:
            no = s.get("negative") or {}
            return look(study, threading.Event(), error or wording("hall monitor: the study would end", files=", ".join(lost), reason=(no.get("reason") or "none")
                        + " This is the coordinator's own word, and no reviewer has judged it."*(no.get("by") == "coordinator")), bool(error), True)
        except Exception as err:
            print(f"The hall monitor's last look failed: {type(err).__name__}: {err}.", file=sys.stderr, flush=True)
            return False


def look(study, stop, said="", error=False, rest=False):
    """One look, and what the coordinator makes of it. `said`: what RAVEL could not do, in its own words. An error of its own goes to the coordinator without
    the monitor. Whether something was done that the driver has to take up."""
    with study.looking:
        return _look(study, stop, said, error, rest)


def _look(study, stop, said, error, rest):
    home = study.store.root/"workers"/"monitor"
    home.mkdir(mode=0o700, parents=True, exist_ok=True)
    s, now, memory = study.state(), time.time(), home/"seen.json"
    seen = json.loads(memory.read_text()) if memory.exists() else {}
    keep(memory, dict(seen, tried=now))
    enabled = s["contract"].get("repairs", True)
    if hidden(s) and said:
        said = "RAVEL encountered a problem in a protected study. Details withheld."
    rows = {k: line for k, line, _ in blocked(s, study.store.root)} if enabled else {}
    new = [*filter(None, [said]), *(f"- {line}" for k, line in rows.items() if k not in seen.get("said", ()))]
    text = f"## What RAVEL refused, dropped or could not do since the last look\n{chr(10).join(fit(new, 3000))}\n\n"*bool(new)+picture(s, study.store, now, seen)
    lay(s, study.store, text)
    if error:
        report = dict(findings=[dict(who="RAVEL", step="", problem=said.partition("\n")[0], since="", evidence=said, proposal="", fault="RAVEL")])
    elif (report := ask(study, s, "monitor", wording("hall monitor: a look at the study", picture=text, minutes=LOOK//60), stop)) is None:
        return  # what was new is new again at the next look
    else:
        keep(memory, dict(seen, tried=now, at=now, plans=len(s.get("revisions", []))-1, said=[*rows]))
    if report["findings"]:
        note(study, "monitor", report["findings"])
    s, looked = study.state(), time.time()
    # Findings the coordinator never answered are put to it again.
    if stop.is_set() or not (waiting := [r for x in takewhile(lambda x: x["by"] == "monitor", (x for x in reversed(s.get("hall", [])) if x["by"] != "ravel")) for r in x["rows"]]):
        return
    ours, bar = any(r.get("fault") == "RAVEL" for r in waiting), repair.barred(s, study.store)
    seconds = MEND if ours and not bar else LOOK
    asked = wording("coordinator: the hall monitor reports", findings=json.dumps(waiting, indent=1, ensure_ascii=False), picture=picture(s, study.store, now, seen), minutes=seconds//60)
    if ours:
        asked += "\n\n"+(wording("coordinator: RAVEL cannot be changed here", why=bar) if bar else wording("coordinator: a fault of RAVEL itself", tries=TRIES))
    return decide(study, s, asked, looked, stop, seconds, rest)


def carried(study, acts, looked=float("inf"), rest=False, prefix=""):
    """Record successful orders with the event itself, including across a restart."""
    done = []
    for i, a in enumerate(acts):
        s, ticket = study.state(), f"{prefix}/{i}" if prefix else ""
        if prefix and any(r.get("ticket") == ticket for x in s.get("hall", []) for r in x["rows"]):
            continue
        a = relevant(s, a)
        row = dict(a.model_dump(), ticket=ticket, basis=subject(s, a))
        result = row["result"] = carry(study, s, a, looked, rest=rest, ticket=ticket, audit=row)
        if a.action not in {"start", "retry", "redirect"} or not result.startswith("sent"):
            note(study, "coordinator", [row])
        done.append(row)
    return done


def decide(study, s, asked, looked, stop, seconds=LOOK, rest=False):
    """The coordinator's decision. What was refused comes back to it once. A change of RAVEL's own program is tried on a copy of the study, and comes back
    with what the trial showed: sent once more as it is, it is put in force, and what else the decision holds is done by the changed program."""
    place, tried, trials, again, moved = study.store.root/"workers"/"coordinator"/"work"/"ravel", "", 0, False, False
    bar = repair.barred(s, study.store) or ("no finding of a RAVEL fault" if seconds != MEND else "")
    until = time.monotonic()+MEND
    if may := not bar:
        repair.lay(place)
    while (left := until-time.monotonic()) > 0 and (decision := ask(study, study.state(), "coordinator", asked, stop, min(seconds, left))):
        if stop.is_set() or time.monotonic() >= until or repair.chosen(study.store.root) != repair.now():
            break
        acts = [Act.model_validate(a) for a in decision["actions"]]
        mend, others = next((a for a in acts if a.action == "repair"), None), [a for a in acts if a.action != "repair"]
        later = [a.model_dump() for a in others if mend and a.action in {"retry", "redirect", "start"}]
        if mend and may and (found := repair.mark(place, [a.model_dump() for a in acts])) != tried and trials < TRIES:
            sound, said = repair.attempt(study, place, later, stop)
            tried, trials, seconds = found if sound else "", trials+1, MEND
            asked = wording("coordinator: what the trial of a repair showed", said=said, left=TRIES-trials, minutes=MEND//60)+("\n\n"+wording("coordinator: how a repair is put in force"))*sound
            continue
        done = carried(study, [a for a in others if a.model_dump() not in later], looked, rest)
        moved |= any(r["action"] in {"retry", "redirect", "start"} and r["result"].startswith("sent") for r in done)
        if mend and not (may and found == tried):  # its orders were meant for a changed program
            done.append(dict(mend.model_dump(), result="refused: "+(bar or f"none of {TRIES} tries held")))
        if mend and done and done[-1]["action"] == "repair":
            note(study, "coordinator", done[-1:])
        if mend and may and found == tried:
            return repair.take(study, place, mend.text, later, stop=stop)
        if again or not (lost := [a for a in done if a["result"].startswith("refused")]):
            break
        again, asked = True, wording("coordinator: what did not go out", refused=json.dumps(lost, indent=1, ensure_ascii=False))
    return moved


def ordered(study):
    """What the coordinator wanted done as soon as its change of the program is in force."""
    if repair.now() and (acts := repair.record(folder := Path(repair.now()).parent).get("then")):
        carried(study, [Act.model_validate(a) for a in acts], rest=True, prefix=f"program/{folder.name}")


def note(study, by, rows):
    study.store.apply(study.graph, dict(type="hall", by=by, rows=[{k: short(v, 1000) if isinstance(v, str) else v for k, v in r.items()} for r in rows]), uuid.uuid4().hex)


def watch(study, stop):
    s, memory = study.state(), study.store.root/"workers"/"monitor"/"seen.json"
    period = 60*s["contract"].get("monitor_minutes", 10)
    seen = json.loads(memory.read_text()) if memory.exists() else dict(tried=s["created"])
    due, soon, glance = seen["tried"]+period, 0, 0
    study.known.update(seen.get("said", ()))
    while not stop.wait(PAUSE):
        if repair.chosen(study.store.root) != repair.now():
            return
        try:
            if s["contract"].get("repairs", True) and time.time() >= glance:
                glance = time.time()+GLANCE
                for about, _, calls in blocked(study.state(), study.store.root):
                    calls and urgent(study, about)
            if study.calls and time.time() >= soon:
                called, soon, due = study.calls[:], time.time()+RUSH, time.time()+period
                try:
                    look(study, stop, "\n\n".join(text for text, _, _ in called if text), any(error for _, error, _ in called))
                finally:
                    del study.calls[:len(called)]
                    for *_, over in called:
                        over.set()
            if time.time() < due:
                continue
            s = study.state()
            if busy(s) and flow(s, time.time(), [])["state"] != "waiting":
                due = time.time()+period
                look(study, stop)
        except Exception as err:  # whatever it is, the study goes on
            print(f"The hall monitor's look failed: {type(err).__name__}: {err}. The study goes on.", file=sys.stderr, flush=True)


@contextmanager
def watching(study):
    """Lives as long as the study's driver, beside it."""
    stop = threading.Event()
    if not attended(study.state()):
        yield
        return
    study.calls = []
    thread = threading.Thread(target=watch, args=(study, stop), name="hall monitor", daemon=True)
    thread.start()
    try:
        yield
    finally:
        stop.set()
        thread.join(5)
        study.calls = None


def told(s):
    """What was seen and what was done, for the page and the status. Empty if nothing was reported."""
    seen, done = ([r for x in s.get("hall", []) if x["by"] == by for r in x["rows"]] for by in ("monitor", "coordinator"))
    if not seen:
        return ""
    verbs = dict(tell="told the {who}", retry="had {step} tried again", redirect="had the plan changed", start="had {step} begin", repair="changed RAVEL's own program for this study", leave="left it")
    return (f"The hall monitor reported {len(seen)} fault{'s'*(len(seen) > 1)} of the process while the study ran. Last: "+" ".join(f"{r['who']} {r['step']}: {short(r['problem'], 130)}." for r in seen[-2:])
            + (" The coordinator "+"; ".join(verbs[r["action"]].format(**r)+" (refused)"*r["result"].startswith("refused")+f": {short(r['text'], 130)}" for r in done[-2:])+"." if done else ""))


def changed(s):
    """For the page and the end of the report: what was changed in RAVEL's own program while the study ran, by whom, when and why, and where a limit of RAVEL was gone past. One line each."""
    for x, r in ((x, r) for x in s.get("hall", []) for r in x["rows"]):
        if r.get("action") == "repair" and x["by"] == "ravel":
            yield f"At {clock(x['at'])} RAVEL took the change back: {r['text'].rstrip('.')}."
        elif r.get("action") == "repair" and r["result"].endswith("in force"):
            yield f"RAVEL's own program was changed while this study ran. At {clock(x['at'])} the {x['by']} changed {', '.join(r['files'])}: {r['text'].rstrip('.')}. The difference is in workflow/repairs/{r['result'].split()[-4]}/changes.patch."
        elif r.get("action") == "start" and r["result"] == "sent":
            yield f"At {clock(x['at'])} the coordinator let {r['step']} proceed on one calculation, not yet compared."
        elif r.get("result", "").startswith("sent, although "):
            yield f"At {clock(x['at'])} the {x['by']} went past a limit of RAVEL ({r['result'].partition(', although ')[2]}): {(r.get('insist') or r['text']).rstrip('.')}."
    if any(r.get("fault") == "RAVEL" for x in s.get("hall", []) for r in x["rows"]) and (bar := repair.barred(s)):
        yield f"The hall monitor found a fault of RAVEL itself. RAVEL's program could not be changed in this study: {bar}."


def tokens(root):
    """What both sessions used. They have no receipt, so their folders keep the sum."""
    files = [p for role in FORMS if (p := root/"workers"/role/"tokens.json").is_file()]
    return dict(sum((Counter(json.loads(p.read_text())) for p in files), Counter()))


def queued(root, s):
    """The runs that wait in the queue of the batch system, by the scheduler's own word, and since when."""
    out = {}
    for key, e in s["effects"].items():
        with suppress(OSError):  # it runs on this machine, or was not sent yet
            if e["status"] == "issued" and e["body"]["kind"] == "run" and (root/"spool"/key/"queue").read_text() == "queued":
                out[key] = e["issued"]
    return out


def unanswered(root, s):
    """Whose model does not answer, or did not until its time was over, and what its program said last. The desk keeps that until its next try."""
    out, last = [], {(e["body"]["role"], e["body"]["target"]): k for k, e in sorted(s["effects"].items(), key=lambda x: x[1]["issued"])}
    for key, e in ((k, s["effects"][k]) for k in last.values()):
        for p in root.glob(f"workers/*/transcript-{key[:12]}.silent") if (now := e["status"] == "issued") or e["status"] == "failed" else ():
            with suppress(OSError, ValueError):  # the next try has begun
                x = json.loads(p.read_text())
                out.append(f"The model of the {e['actor'].replace('_', ' ')} {'does' if now else 'did'} not answer. Its program said: {x['said']}."
                           + f" RAVEL tries again at {time.strftime('%H:%M', time.localtime(x['again']))}."*now)
    return out


def unread(desk, role, step):
    """The notes for this step that no command has shown yet. Each is taken one time.
    One for another step, which the last turn here left unread, waits for the next turn on its own. What has waited for this step comes along."""
    waiting = lambda k: desk.parent/"waiting"/f"{role}-{k}"
    for here in (desk, waiting(step)):
        for note in [*(here/"home").glob(".note-*")]:
            meant = (NOTE.fullmatch(note.name) or [step]*4)[3] or step
            to = desk if meant == step else waiting(meant)
            for p in [*here.glob("work/from-coordinator-"+note.name[len(".note-"):]), note]:
                (to/p.parent.name).mkdir(parents=True, exist_ok=True)
                p.rename(to/p.parent.name/p.name)
    for p in sorted((desk/"home").glob(".note-*")):
        if not p.is_symlink():
            yield p.read_text(errors="replace")
        p.rename(p.with_name(p.name.replace("note", "read", 1)))


def main(config):
    """The turn itself, in the sandbox and the folder of its role. Its folder is the working directory."""
    from . import desk as room
    c, order, here = json.loads(Path(config).read_text()), json.load(sys.stdin), Path.cwd()
    form, name = FORMS[order["role"]]
    room.prepare(here, str(int(time.time())))
    c["env"] = {**c.get("env", {}), **c.get("calculators", {})}  # its one conversation goes on after every pause, as a calculator's does
    card, answer = _packaged("roles")[order["role"]].read_text(), here/"work"/name
    own, data = room.noted(config)
    if own:  # the same page as every role
        (here/"work"/"brief"/"notes.md").write_text(own)
        c["mounts"], card = [*c.get("mounts", []), *data], card+"\n\nbrief/notes.md holds what a person of this place wrote down for every study."
    text = order["text"] if (here/"conversation").is_file() else card+"\n\n"+order["text"]
    (here/"work"/"brief"/"role.md").write_text(card)
    if c.get("notes"):
        shutil.copyfile(c["notes"], here/"work"/"brief"/"software.md")
    answer.unlink(missing_ok=True)
    for _ in range(2):
        room.say(c, here, {str(here.parent/"monitor"/"study"): "/study", str(repair.HERE): "/ravel"}, text, order["end"], here/"transcript.jsonl")
        try:  # a monitor that writes nothing found everything in order
            found = read_json(answer.read_text()) if answer.exists() or order["role"] != "monitor" else dict(findings=[])
            return keep(here/"answer.json", form.model_validate(found).model_dump())
        except (OSError, ValueError) as err:
            text = wording("hall monitor and coordinator: the answer cannot be used", name=name, problem=str(err)[:1500])
    raise SystemExit(f"no usable {name}")


if __name__ == "__main__":
    os.umask(0o077)
    main(sys.argv[1])

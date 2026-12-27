"""Give one study role a working session: its own folder, a shell, the software and the files it may see.

A model profile names this module with a site's session file: ["python3", "-m", "ravel.desk", "session.json"].
The assignment arrives on stdin. One JSON reply goes to stdout, after it has been tried on a copy of the study.
Roles never share a folder. Each calculator and the first reader keep one folder and one conversation through the whole study. Any other role has
them for one request, and a further turn of that request goes on there. All are in workers/ inside the study's folder.
"""

import ast
import fcntl
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from collections import Counter
from contextlib import suppress
from difflib import get_close_matches
from pathlib import Path

from . import account, bindings, delivery, early, exhibits, hall, lookup, papers, proof, repair, review, samples, spec
from .archive import Archive
from .bridge import CALCULATORS, given, holdings, lacked, references, until
from .comparison import absent, repeat_view
from .engine import AWAY, box, isolate, processors, programs, script
from .graph import METHOD_STAGES
from .knowledge import wording
from .model import read_json

PACKAGE = Path(__file__).parent
# The ravel helpers a session can import. A site that runs programs for the record mounts the same files.
HELPERS = ("__init__.py", "papers.py", "lookup.py", "terms.json", "figures.py", "checks.py", "samples.py", "comparison.py", "press.py", "evidence.py", "likelihood.py", "model.py")
FIRST = wording("every worker: opening message of a working session")
AGAIN = wording("every worker: opening message of a later turn, put in front") + "\n\n"
PROGRAM = "\n" + wording("calculator: a complete program is the reply")
SECOND = "\n" + wording("second calculator: take the numbers from their sources")
PLAN = "\n" + wording("planner and rebuttal: time for the study")
EVENTS = "\n" + wording("planner and calculator: how many events")
PLANS = ("Plan", "Revision", "Change")
CHECKER = "\n" + wording("referee and auditor: open the files and repeat the calculation")
REVIEWER = "\n" + wording("reviewer: open the files and repeat the calculation")
JUDGE = REVIEWER + "\n" + wording("judge of an answer: an end for its own calculations")
DROPPED = wording("every worker: the connection dropped")
CLOSING = wording("every worker: time nearly up")
TOO_LATE = 1200  # seconds before the end of a turn in which a reply that can be used is not sent back for its list

NAMED = {"inputs", "outputs", "files", "early", "figures", "paper", "exhibit", "published"}  # where the graph names a file by its hash alone


def files(value, path=()):
    """The files the graph names for this role: inputs, outputs, figures, sources and what answers a question. What a report says names no file."""
    for k, v in value.items() if isinstance(value, dict) else enumerate(value) if isinstance(value, list) else ():
        if isinstance(v, str) and re.fullmatch("[a-f0-9]{64}", v):
            if k == "digest" and {"bytes", "text"} & value.keys() or k in {"program.py", "events.txt", "report"} or NAMED & {*path[-2:]}:
                yield (*path, str(k)), v
        elif k == "evidence" and "refused" in value:  # an answer: a calculation or a person gives files, a specialist only cites
            if not value["text"].startswith('{"finding"'):
                yield from (((*path, k, str(i)), h) for i, h in enumerate(v))
        # A JSON file that was read stands here with its content (hearing.evidence), any other file with its digest and size.
        elif isinstance(v, dict) and "digest" in v and ("bytes" in v or path in {("available_sources",), ("review_sources",)}) or not (str(k).endswith(".json") or {*path[-1:]} & {"calculations", "attachments"}):
            yield from files(v, (*path, str(k)))


def evidence(archive, role, context):
    """Everybody has the papers they may read. Calculators also see their declared inputs and what their own side wrote before, never a colleague's program or result."""
    worker, subject = role in CALCULATORS, context["subject"]
    papers = {k: context[k] for k in ("available_sources", "review_sources", "requested") if k in context}
    names, mounts, seen = {}, {}, {}
    for path, h in files(({k: subject[k] for k in ("inputs", "former") if k in subject} if worker else subject) | papers):
        parts = [p for p in path if p not in {"digest", "evidence", "arms", "outputs", "inputs" if worker else ""}]
        name = "/evidence/"+re.sub(r"[^A-Za-z0-9._/-]", "_", "/".join(parts))+".png"*(parts[-1:] == ["png"])  # a picture any reader shows
        key = ".".join(p for p in path if p != "digest").removeprefix("evidence.")
        if h in seen:  # one file, such as the same report of two calculations: shown once and listed under each of its names
            names[key] = seen[h]
            continue
        while name in names.values() or name == "/evidence/":  # another file whose cleaned name is the same
            name += "_"
        with suppress(ValueError, OSError):  # a file that is gone is not listed
            mounts[str(archive.get(h))] = names[key] = seen[h] = name
    # The author's own run that did not finish: what it wrote is there to go on from. An input leaves an empty file in that folder.
    if worker and subject.get("last_run") and (view := archive.root/"spool"/subject["last_run"]/"view").is_dir():
        mounts[str(view)] = "/evidence/last_run"
        names |= {f"last_run/{p.name}": f"/evidence/last_run/{p.name}" for p in sorted(view.iterdir())[:2000] if p.is_dir() or p.is_file() and p.stat().st_size}
    return names, mounts


def code_form(orders, measured, left):
    """A session leaves the program in program.py and says in "ready" whether its author stands behind it. Its reply form says the same, with a place
    for each of the reviewers' orders, by its number, for the estimate of a number that is compared, and for the files that the last run left."""
    form = review.Code.model_json_schema()
    rows = dict(form["properties"], ready=dict(type="boolean"), still_to_write=dict(type="string", description=wording("calculator: the place for what is still to be written")), last_run=dict(type="string", description=wording("calculator: the place for the files of the last run")),
                open=dict(type="array", items=dict(type="string"), description=wording("calculator: the place for what a source leaves open")))
    rows["orders"] = dict(type="object", description=rows["orders"]["description"], properties={str(n): {"$ref": "#/$defs/Done"} for n in orders}, required=[str(n) for n in orders])
    asked = dict(orders=orders, estimate=measured, last_run=left)
    return dict(form, required=["approach", "limits", "ready", *(k for k, x in asked.items() if x)], properties={k: x for k, x in rows.items() if asked.get(k, True)})


def how_it_ended(state, key):
    """How the run ended whose files an author finds."""
    fx = state["effects"][key]
    why = (fx.get("receipt") or {}).get("error") or ""
    return "ended well" if fx["status"] == "returned" else "failed: "+why[:300] if why and not why.startswith("nobody waits") else "was stopped, because the plan changed this step"


def known_as(x, names):
    """A file may be cited by its path or with the outer 'evidence.'. The study knows it by its key. A JSON file that was read stands in the packet
    with its content and has no path on the desk, and yet a worker names one for it."""
    keys = {v: k for k, v in reversed(names.items())}  # of several names, the first: the one it is mounted for
    return keys.get(x) or (x.removeprefix("/evidence/").replace("/", ".") if x.startswith("/evidence/") else x.removeprefix("evidence."))


def citations(value, names, own=lambda f: f):
    if isinstance(value, list):
        return [citations(v, names, own) for v in value]
    if not isinstance(value, dict):
        return value
    return {k: [own(known_as(x, names)) if isinstance(x, str) else x for x in v]
            if k == "evidence" and isinstance(v, list) else citations(v, names, own) for k, v in value.items()}


def prepare(desk, turn):
    """Keep earlier work aside. An old rehearsal must never vouch for a new program."""
    work = desk/"work"
    for d in (work/"brief", desk/"home"):
        d.mkdir(parents=True, exist_ok=True)
    # Bash reads this before each command of the worker (BASH_ENV). The command gets an empty input, so that one that waits for input ends
    # instead of blocking its author. The programs it starts keep the input it gives them.
    (desk/"home"/".command").write_text('[ -n "${RAVEL_INPUT-}" ] || { export RAVEL_INPUT=empty; exec </dev/null; '
        # It also shows a waiting note of the coordinator one time, on the error output, so that nothing a command captures is spoiled.
        '(for n in /home/agent/.note-*; do mv "$n" "${n/note/read}" 2>/dev/null && cat "${n/note/read}" >&2; done); }\n'
        # The text of a command names what it stops or waits for, so a search by name found the command itself: it ended before its next line, or waited for ever.
        # An older pgrep does not know -A.
        'by_name() { command "$1" -A "${@:2}" 2>/dev/null; local r=$?; [ $r -lt 2 ] || { command "$@"; r=$?; }; return $r; }\n'
        'pgrep() { by_name pgrep "$@"; }; pkill() { by_name pkill "$@"; }\n')
    for old in ("reply.json", "program.py", "rehearsal", "yours"):
        if (work/old).exists():
            aside = work/"earlier"/turn[:12]
            aside.mkdir(parents=True, exist_ok=True)
            # A turn that is run a second time has kept a folder of this name already, and one folder is not moved onto another.
            (work/old).rename(aside/(f"{old}-{time.time_ns()}" if (aside/old).is_dir() else old))


def grid_folder(c):
    """Beside the sign-in folders, where a person puts a grid proxy and the experiment's settings (guides/griddata.md). Only the clients
    open these files. A recorded run never sees them."""
    folder = c.get("login") and Path(c["login"]).with_name("login-grid")
    return folder if folder and folder.is_dir() else None


def sandbox(c, desk, mounts, command):
    """The system and the named software are read-only. Only this role's folder can be written."""
    options = [("--proc", "/proc", "--dev", "/dev", "--tmpfs", "/tmp", "--tmpfs", "/run", "--symlink", "usr/bin", "/bin"),
               ("--share-net", "--ro-bind-try", "/run/systemd/resolve", "/run/systemd/resolve") if c.get("network", True) else (),
               *(("--ro-bind-try", p, p) for p in ("/usr", "/lib", "/lib64", "/etc")),
               *(("--dev-bind-try", p, p) for p in c.get("devices", [])),  # so that a worker can rehearse on the GPU the study uses
               ("--bind", desk/"work", "/work"), ("--bind", desk/"home", "/home/agent")]
    if c.get("login"):
        # The sign-in is shared. Conversations live in folders beside it, and each role has its own.
        login = Path(c["login"])
        options.append(("--bind", login, "/login"))
        for name in {"projects", "sessions", *(p.name for p in login.iterdir() if p.is_dir() and p.suffix != ".lock")}:
            for d in (login/name, desk/"login"/name):
                d.mkdir(parents=True, exist_ok=True)
            options.append(("--bind", desk/"login"/name, f"/login/{name}"))
    if grid := grid_folder(c):
        options.append(("--ro-bind", grid, "/grid"))
    shown = [*((PACKAGE/name, f"/opt/ravel/ravel/{name}") for name in HELPERS), (PACKAGE/"methods", "/guides"), *c.get("mounts", []), *mounts.items()]
    return box(c, [*options, *(("--ro-bind", here, there) for here, there in shown), ("--chdir", "/work")], command)


def environment(c):
    """Set here and not on the command line, which other users of the machine can read."""
    grid = grid_folder(c)
    # pyAMI keeps its session cookie in the last of these: in memory, not in the role's folder of the study.
    grid = dict(X509_USER_PROXY="/grid/x509up", RUCIO_CONFIG="/grid/rucio.cfg", PYAMI_CONFIG_DIR="/tmp/pyami", GRID_FOLDER=str(grid)) if grid else {}
    # SHLVL: an outermost bash whose input is a socket, as some agent programs start it, leaves BASH_ENV unread.
    return processors({"HOME": "/home/agent", "SHELL": "/bin/bash", "BASH_ENV": "/home/agent/.command", "SHLVL": "1", "PATH": "/usr/bin:/bin", "USER": "ravel", "LOGNAME": "ravel", "LANG": "C.UTF-8", "PYTHONDONTWRITEBYTECODE": "1",
            "PYTHONPATH": "/opt/ravel", "OPENBLAS_NUM_THREADS": "1", "OMP_NUM_THREADS": "1", **grid, **c.get("env", {})})


def argv(c, desk):
    """Start the model, or go on with the conversation it had."""
    known = desk/"conversation"
    return [a.replace("{id}", known.read_text()) for a in c["resume"]] if known.is_file() else c["command"]


NAME = re.compile(r'"(?:session|thread)_id": ?"([^"]+)"')


def talks(desk):
    """The transcripts of the sessions in this folder. Those named asked are of what a worker's own programs asked."""
    return [p for p in desk.glob("transcript-*.jsonl") if not p.name.startswith("transcript-asked-")]


def cut_off(desk):
    """Did the last turn here end with its machine? Then its transcript is younger than the note that every exchange leaves of its conversation.
    The next turn goes on with the conversation that the transcript names."""
    known = desk/"conversation"
    last = max(talks(desk), key=lambda p: p.stat().st_mtime, default=None)
    if not last or known.is_file() and known.stat().st_mtime >= last.stat().st_mtime or not (said := NAME.findall(last.read_text(errors="replace"))):
        return False
    known.write_text(said[-1])
    return True


PLAN_MINUTES = dict(intake=12, planner=30, critic=25)  # nine in ten first turns of two faster models took less, in 113 recorded studies. A slow one took up to 90
PLAN_ENDS = dict(intake=40, planner=45, critic=30, adjudicator=30)  # and here RAVEL ends the turn of a small model itself, in a study of ten hours and more


def turns_of(state, key):
    """The turns of the request that this turn belongs to, in their order."""
    return next((row["turns"] for row in state["requests"].values() if key in row["turns"]), [key])


def first_turn(state, role, key):
    """The turn that names the folder. A further turn of a request works where the first one did and goes on with its conversation.
    The first reader corrects its own text through the whole study."""
    if role != "intake":
        return turns_of(state, key)[0]
    return min(((fx["issued"], k) for k, fx in state["effects"].items() if fx["body"]["role"] == role), default=(0, key))[1]


def question(title, reply):
    """The reply asks a colleague or for a source and waits for it. The route of a blocked worker and a delivery have actions of their own."""
    return title not in {"Routing", "Delivery"} and reply.get("action") in ("consult", "read", "clarify")


def to_change(title, reply):
    """Is the last reply there, to be changed? A question holds nothing that the next reply keeps."""
    if not reply.is_file():
        return False
    with suppress(ValueError, AttributeError):  # one that cannot be read is there to be mended
        return not question(title, read_json(reply.read_text()))
    return True


def further(state, key, context, title, desk, end, unix, cpus):
    """The message of a further turn. The assignment stands in the conversation, so only what came back and where the last reply is."""
    turns, returns = turns_of(state, key), context.get("returns") or []
    at, last, back = turns.index(key), returns[-1] if returns else None, ""
    if at and state["effects"][turns[at-1]]["status"] == "failed":
        back = wording("every worker: further turn after one without a reply")
    elif isinstance(last, dict) and "invalid" in last:
        back = wording("every worker: further turn after a refused reply", why=last["invalid"])
    elif returns:
        back = wording("every worker: further turn with something come back")
    elif context["subject"].get("returned"):  # the first reader's new request has nothing under returns
        back = wording("every worker: further turn of the first reader")
    kept = to_change(title, desk/"work"/"earlier"/key[:12]/"reply.json")
    reply = wording("every worker: further turn, the last reply is there", turn=key[:12]) if kept else wording("every worker: further turn, no last reply to change")
    return wording("every worker: opening message of a further turn on the same work", back=back, reply=reply, end=end, unix=unix, cpus=cpus)


def handed_in(archive, state, earlier):
    """The last reply with a program among the earlier turns of an assignment, or None."""
    for k in reversed(earlier):
        with suppress(OSError, ValueError, LookupError, AttributeError):  # that turn handed in nothing that can be read
            reply = archive.read(state["effects"][k]["receipt"]["outputs"]["reply.json"], 2**20)
            if isinstance(reply.get("program"), str) and reply["program"]:
                return reply


def lay_again(archive, reply, folder):
    """What an author handed in, as the record holds it: the program, the files that it reads, and the rest of the reply."""
    folder.mkdir()
    files = reply["files"] if isinstance(reply.get("files"), dict) else {}  # a refused reply can have any form
    for name, h in files.items():
        with suppress(OSError, ValueError, TypeError):  # a file that is gone, or that is not named as one
            if Path(name).name == name:  # never outside this folder
                shutil.copyfile(archive.get(h), folder/name)
    (folder/"program.py").write_text(reply["program"])
    rest = {k: x for k, x in reply.items() if k not in {"program", "handed", "rehearsed"}} | given(files={n: f"/work/yours/{n}" for n in files})
    (folder/"reply.json").write_text(json.dumps(rest, indent=1, ensure_ascii=False))


def apart(usage):
    """The token numbers with the cached input beside the rest, as Claude counts it. OpenAI's way counts it inside input_tokens, and thinking inside the output."""
    used = {k: n for k, n in usage.items() if k.endswith("_tokens") and isinstance(n, int) and k != "reasoning_output_tokens"}
    for inside, beside in (("cached_input_tokens", "cache_read_input_tokens"), ("cache_write_input_tokens", "cache_creation_input_tokens")):
        if inside in used:
            used[beside] = used.pop(inside)
            used["input_tokens"] -= used[beside]
    return used


def count(out, tally=Path("tokens.json"), total=Path("total.json")):
    """Add up the usage lines the model program prints when an exchange ends. The working folder is the request's spool: its receipt takes the sum.

    An exchange stopped at the time limit prints no such line. Its replies are then counted once each: the stream gives a reply's input
    exactly and its output only as far as it had come when the reply began, so that part is a lower bound.
    Codex prints the sum of the whole conversation at each end. `total` keeps the last one, and what was added since is counted."""
    used = Counter(json.loads(tally.read_text()) if tally.is_file() else {})
    ends, replies = [], {}
    for m in hall.entries(line for line in out.splitlines() if '"usage"' in line):  # only the top level: a message inside repeats part of the sum
        if isinstance(m.get("usage"), dict):
            ends.append(usage := apart(m["usage"]))
            if m.get("type") == "turn.completed":
                last = json.loads(total.read_text()) if total.is_file() else {}
                hall.keep(total, usage)
                if all(usage.get(k, 0) >= n for k, n in last.items()):  # otherwise the sum began again
                    ends[-1] = {k: n-last.get(k, 0) for k, n in usage.items()}
            elif cost := m.get("total_cost_usd"):  # Claude's program states the list price of the whole conversation so far
                last = json.loads(total.read_text()) if total.is_file() else {}
                hall.keep(total, dict(session=m.get("session_id"), usd=cost))
                usage["usd"] = cost-(last.get("usd", 0) if last.get("session") == m.get("session_id") else 0)
        elif isinstance(m.get("message"), dict) and isinstance(m["message"].get("usage"), dict):
            replies[m["message"].get("id")] = apart(m["message"]["usage"])
    for usage in ends or replies.values():
        used.update(usage)
    if used:
        hall.keep(tally, used)


class Gone(Exception):
    """The agent program no longer has the conversation: it removes old ones, and a copied study may come without them."""


GONE = re.compile(r"no (conversation|rollout|saved session) found|(thread|conversation) not found", re.I)

LIFE = re.compile(r'"type": ?"(?:assistant|user|tool_progress|item\.\w+)"')
QUIET = 1200  # seconds. One answer of a model takes seconds to a few minutes, and a running command gives signs of life


def say(c, desk, mounts, text, end, transcript, heard=[0]):
    """One exchange. A dropped connection or a spent allowance is waited out, and the conversation goes on. Until the next try, or for good if there is none, the person can read why.
    `heard` keeps the time at which the model, or a command of its session, last gave a sign of life."""
    silent = transcript.with_suffix(".silent")
    for n in range(1000):
        left = end-time.time()
        if left < 5:
            raise TimeoutError("the time for this turn is spent")
        silent.unlink(missing_ok=True)
        with transcript.open("ab") as log:
            begun = log.tell()
            try:
                code = subprocess.run(sandbox(c, desk, mounts, argv(c, desk)), input=text.encode(), stdout=log, stderr=log,
                                      timeout=left, env=environment(c), start_new_session=True).returncode
            except subprocess.TimeoutExpired:
                code = None
        with transcript.open("rb") as log:
            log.seek(begun)
            out = log.read().decode(errors="replace")
        if any(LIFE.search(x) and "<synthetic>" not in x for x in out.splitlines()):  # not the start of the program, nor its own words about a lost connection
            heard[0] = transcript.stat().st_mtime
        said = NAME.findall(out)
        count(out, total=desk/"total.json")
        for p in sorted((desk/"work"/".asked").glob("*.jsonl")):  # what a program of the worker asked its model, see ravel.model
            if p.is_file() and not p.is_symlink():
                count(p.read_text(errors="replace"), total=desk/"asked.json")
                (desk/"asked.json").unlink(missing_ok=True)
                p.rename(desk/f"transcript-asked-{p.name}")
        if code and GONE.search(out[-3000:]) and (desk/"conversation").is_file():
            (desk/"conversation").unlink()
            raise Gone("the agent program no longer has this conversation")
        if said:
            (desk/"conversation").write_text(said[-1])
        if code is None:
            raise TimeoutError("the time for this turn is spent")
        if not code:
            return
        if (last := out.strip().splitlines()[-1:]) and last[0].startswith(("bwrap:", "The model cannot be used:")):
            raise SystemExit(last[0])  # a program that is not there, a wrong key or an unknown model: waiting mends nothing
        wait = max(0, min(900, c.get("pause", 30)*2**min(n, 5), end-time.time()))
        silent.write_text(json.dumps(dict(said=(last or ["it ended without a word"])[0][:600], again=time.time()+wait)))
        time.sleep(wait)
        text = DROPPED if (desk/"conversation").is_file() else text


def unseen(dark):
    """What a program has to leave so that RAVEL can read what became of its events: what is missing, and nothing else."""
    parts, why = dict(line.split(": ", 1) for line in wording("calculator: what tells of the events").splitlines()), " ".join(dark)
    signs = dict(log=re.escape(samples.MISSING["log"]), events=f"{re.escape(samples.MISSING['log'])}|{re.escape(samples.MISSING['events'])}", card=re.escape(samples.MISSING["card"]))
    return wording("calculator: nothing tells what became of the events", why=why, what="; ".join([parts[k] for k, sign in signs.items() if re.search(sign, why)] or parts.values()))


def rehearsal(c, desk, mounts, subject, state, target, given=()):
    """Catch a missing file or field in a small run, before the full one is spent."""
    work, small = desk/"work", desk/"work"/"rehearsal"
    out = []
    if not (small/"program.py").is_file() or (small/"program.py").read_bytes() != (work/"program.py").read_bytes():
        out.append("rehearsal/program.py is missing or is not the program you are returning. Copy it there and run it again.")
    name = not out and script(dict(subject, program=True), given, lambda n: (small/n).exists())
    stored = name and name != "program.py" and small/name
    if stored:  # the recorded run stores the program itself under this name, see engine.collect
        if os.path.lexists(stored):  # the author's own file of that name comes back below
            stored.rename(desk/"own.py")
        shutil.copyfile(small/"program.py", stored)
    out += [f"rehearsal/{n} is missing or empty." for n in subject["outputs"]
            if n != "stdout.log" and not ((small/n).is_file() and (small/n).stat().st_size)]
    made = [ref.partition("/") for _, ref in bindings.asked(state["plan"])]
    # The repeat works on the same step but writes only its report: the delivered files are read where this run writes them.
    own = [n for (step, _, name), (n, _) in zip(made, bindings.asked(state["plan"])) if step == target and n == name in subject["outputs"] and "obligations" in subject]
    report = subject.get("compare") and (subject.get("report") or "result.json")
    for name in (n for n in dict.fromkeys([report or "", *own]) if (small/n).is_file() and (n == report or n.endswith(".json"))):
        try:
            found = json.loads((small/name).read_text())
            if "obligations" not in subject:  # the second calculator, whose fields may stand under "compare"
                found, _ = repeat_view(found, subject["compare"])
            if name == report and (gone := absent(found, subject["compare"])):
                out.append(f"{name} lacks these fields: {gone}")
            if name in own:  # it goes out as it is
                json.dumps(found, allow_nan=False)
        except ValueError as e:
            out.append(f"{name} is not valid JSON: {e}. Write null for NaN or infinity")
    reader = state["contract"]["reader"]
    if not out and reader.get("program") and len(own) == len(made):
        (desk/"reader.py").write_text(reader["program"])
        p = subprocess.run(sandbox(c, desk, mounts | {str(desk/"reader.py"): "/opt/reader.py"},
                                   ["/bin/sh", "-c", 'cd /work/rehearsal && exec "$@"', "-", *c.get("python", ["python3"]),
                                    "/opt/reader.py", *reader.get("args", [])]),
                           capture_output=True, text=True, timeout=900, env=environment(c))
        if p.returncode:
            out.append("The delivery check refused the rehearsal: "+" ".join(p.stderr.strip().splitlines()[-1:])[:600])
    if stored:  # the next program would find an old copy
        stored.unlink()
        if os.path.lexists(desk/"own.py"):
            (desk/"own.py").rename(stored)
    return out


def alone(archive, desk, profile, subject, program, files, seconds):
    """Run the rehearsed program once more the way the study will: offline, in a new folder, with only the inputs and the named files.

    A module or file that it misses there and that lies beside it in the rehearsal comes along. The author hears of any other, and why the program stopped.
    Then RAVEL reads what this run did to its events, as it will read the recorded one, its report and its time."""
    work, small, files, end = desk/"work", desk/"work"/"rehearsal", dict(files), time.time()+seconds
    profile = dict(profile, env={**profile.get("env", {}), "REHEARSAL": "1"})
    op, inputs = dict(program=program, args=subject["args"]), {n: x["digest"] for n, x in subject["inputs"].items()}

    def beside(name):
        there = os.readlink(small/name) if (small/name).is_symlink() else name
        return work/there[6:] if there.startswith("/work/") else small/there

    def look(folder, spent=0):
        report = Path(folder)/(subject.get("report") or "result.json")
        return dict(events=samples.look(folder, programs(archive, op, inputs | files), max(10, min(120, seconds/2)), samples.needed((s := archive.state()).get("plan")), account.settings(s)),
                    report=report.read_text(errors="replace") if report.is_file() else "null", spent=spent)

    while True:
        with tempfile.TemporaryDirectory(dir=desk, ignore_cleanup_errors=True) as clean:
            start = time.time()
            try:
                p = subprocess.run(isolate(archive, profile, op, inputs | files, clean), capture_output=True, text=True, errors="replace",
                                   timeout=max(0, end-time.time()), start_new_session=True)
            except (OSError, ValueError, subprocess.TimeoutExpired):  # the tool is on another machine, or the sample takes longer
                return files, [], look(small)
            said = p.stdout[-3000:]+"\n"+p.stderr[-3000:]
            named = [n.rstrip(".").removeprefix("/work/") for n in re.findall(r"[\w./+-]+", said)]
            named += [m+kind for m in re.findall(r"No module named '(\w+)", said) for kind in (".py", "")]
            lost = [n for n in dict.fromkeys(named) if n.strip("./") and not n.startswith("/") and (n not in subject["outputs"] or n.endswith(".py"))
                    and os.path.lexists(small/n) and not os.path.exists(Path(clean)/n)]
            for line in said.splitlines():
                if re.search("no such file|not found|does not exist|(can.?t|cannot|could not) open", line, re.I):
                    lost += [n for n in re.findall(r"/(?:work|evidence|tmp|home/agent)/[\w./+-]*\w", line)
                             if not (n.startswith("/work/") and (n[6:] in lost or os.path.exists(Path(clean)/n[6:])))]
            unwritten = [n for n in subject["outputs"] if n != "stdout.log" and (small/n).is_file() and not (Path(clean)/n).exists() and n != script(dict(subject, program=program), files, lambda n: (Path(clean)/n).exists())]
            if not p.returncode:
                spent = time.time()-start
                (Path(clean)/"the program's own words").write_text(p.stdout)
                return files, [wording("calculator: the recorded run would not write a file", names=", ".join(unwritten))] if unwritten else [], look(clean, spent)
        along = {n: archive.put(beside(n)) for n in lost if re.fullmatch(r"\w[\w.-]*", n) and beside(n).is_file()
                 and beside(n).resolve().is_relative_to(work.resolve())}
        if rest := [n for n in dict.fromkeys(lost) if n not in along]:
            return files | along, [wording("calculator: the recorded run would miss a file", names=", ".join(rest))], {}
        if not along:
            return files, [wording("calculator: the recorded run would stop", said=(p.stderr.strip() or p.stdout.strip())[-1500:])], {}
        files |= along


def noted(config):
    """What a person wrote down for every study: the page notes.md beside the folder of the site files, and the files and folders that its lines "Data: /full/path" show."""
    page = Path(config).absolute().parent.with_name("notes.md")
    text = page.read_text(encoding="utf-8", errors="replace") if page.is_file() else ""  # a person wrote it, with any editor
    return text, [[p, p] for p in re.findall(r"^\W*Data: *(/.*\S)", text, re.M) if Path(p).exists()]


def main(config):
    os.nice(5)  # a session tries things out on the processors that the recorded runs need as well: those go first
    c, (own, data) = json.loads(Path(config).read_text()), noted(config)
    c["mounts"] = [*c.get("mounts", []), *data]
    # RAVEL's own look-up runs in this process, beside the session. The installation's programs, such as the reader of PDFs, are on the session's path only.
    os.environ["PATH"] = ":".join(p for p in (os.environ.get("PATH"), c.get("env", {}).get("PATH")) if p)
    turn = json.load(sys.stdin)
    spool = Path.cwd()
    archive = Archive(spool.parents[1])
    state = archive.state()
    intent = json.loads((spool/"intent.json").read_text())
    key, target, body = spool.name, intent["body"]["target"], intent["body"]
    # A session that runs as a batch job counts its time from its start, by the rule engine.launch applies to it.
    end = (until(state, body, time.time()) if state["profiles"][body["op"]["tool"]].get("site") else intent["due"]) - 15
    # The last minutes are kept for an answer. A worker caught in a long command would otherwise leave nothing.
    stop = end-min(300, max(0, end-time.time())/3)
    role, context, title = turn["role"], turn["context"], turn["reply_schema"].get("title")
    subject, contract = context["subject"], spec.Contract.model_validate(state["contract"])
    # A small model fills the time that it is given, whatever it is told: one took 87 of 90 minutes for a plan and 38 of 45, where faster ones took 8 of either.
    ends = c.get("small") and contract.deadline and (role in ("intake", "planner") or subject.get("stage") in {"frame", *METHOD_STAGES}) and PLAN_ENDS.get(role)
    if ends:
        stop = min(stop, time.time()+60*ends*min(1, max(.6, (contract.deadline-time.time())/36000)))
    over = stop if ends else end  # from then on advice is not worth another round
    desks = archive.root/"workers"  # inside the study: a study in the next folder has its own calculators
    desks.mkdir(mode=0o700, exist_ok=True)
    # Whoever repeats a step must not read its first result in the next one, which begins with it: until both are compared the next one has a folder of its own.
    # So has whoever reads a step that stands on one calculation while the other is under way (graph.once): else its author would learn the number he is to find.
    apart = (role == "independent" and ("former" in subject and body["basis"] or any(state["work"][k]["status"] != "applied" for k in {*bindings.lineage(state, target)} & state["work"].keys() - {target}) and key)
             or role in CALCULATORS and any(state["work"][k].get("once") for k in {*bindings.lineage(state, target)} & state["work"].keys() - {target}) and key)
    desk = desks/(role if role in CALCULATORS and not apart else f"{role}-{(apart or first_turn(state, role, key))[:12]}")
    if apart != key:  # a later turn can come to this folder as well
        # Most folders are one request's. Their locks are hidden files, so that a role's name still finds its folders only.
        lock = (desks/(f"{desk.name}.lock" if role in CALCULATORS else f".{desk.name}.lock")).open("a")
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            desk = desks/f"{role}-{key[:12]}"  # A colleague with a parallel step is busy there, or an earlier turn that was given up.
    prepare(desk, key)
    cut, work = cut_off(desk), desk/"work"
    names, mounts = evidence(archive, role, context)
    left = title == "Code" and any(n.startswith("last_run/") for n in names)  # files that its author may take over, or say why not
    # An author that goes on with an assignment can be in another folder than before, or other steps have been worked on in this one since.
    turns, recall = turns_of(state, key), ""
    if role in CALCULATORS and (earlier := turns[:turns.index(key)]):
        if reply := handed_in(archive, state, earlier):
            lay_again(archive, reply, work/"yours")
            recall = "\n"+wording("calculator: what you handed in for this assignment")
        # A turn that ended with a question or without a reply left its draft where it worked. A folder of its own holds nothing but that.
        if not handed_in(archive, state, earlier[-1:]) and (log := hall.session(archive.root, earlier[-1])) and log.parent not in (desk, desks/role):
            mounts[str(log.parent/"work")] = names["unfinished"] = "/evidence/unfinished"
            recall += "\n"+wording("calculator: a turn before handed in no program")
    c["env"] = {**c.get("env", {}), **(c.get("calculators", {}) if role in CALCULATORS else {}), "RAVEL_HOSTS": " ".join(contract.hosts), "RAVEL_DOWNLOAD_MB": str(contract.download_mb)}  # for ravel.papers
    c["env"]["RAVEL_MODEL"] = json.dumps(dict(command=c["command"], env=[*environment(c), "RAVEL_MODEL"], folder="/work/.asked", end=int(stop)))  # for ravel.model
    aside = {"instructions", "subject", "methods", "methods_available", "trace", "reading"}  # the guides and their index are in /guides
    read = context.get("reading") or dict(first=list(context["methods"]), later={})  # a turn that was asked before this version
    table = title == "Code" and next((x["account"] for x in (subject.get("account") or {}).values()), None)  # what enters the numbers of this step
    # What the reviewers ordered from this author. The second calculator hears no order. It reads each row of the account at its source and shows where.
    owed = title == "Code" and (subject.get("obligations") or table and role == "independent" and account.to_read(table)) or {}
    at = {r["name"]: n for n, r in enumerate(table["rows"] if table else (), 1) if r["name"] in owed} or {k: n for n, k in enumerate(owed, 1)}  # a row has one number, that of the table
    contents = {r["name"] for r in table["rows"] if r["kind"] in account.HOLD} if table and role == "independent" else ()
    brief = {"role.md": context["instructions"]+"\n\n"+turn["rules"],
             "task.json": dict(objective=(wording("calculator: what the last run of this step left", ended=how_it_ended(state, subject["last_run"]))+"\n\n" if left else "")+turn["objective"], **{k: v for k, v in context.items() if k not in aside},
                               guides_to_read_first=[f"/guides/{m}.md" for m in read["first"]],
                               guides_to_open_when_their_subject_comes_up={f"/guides/{m}.md": x for m, x in read["later"].items()}),
             "subject.json": account.light(subject), "evidence.json": names, "reply_schema.json": code_form([*at.values()], subject.get("compare"), left) if title == "Code" else turn["reply_schema"], "help_schema.json": turn["help_schema"]}
    if public := lookup.rows(state.get("frame")):
        brief["public.json"] = public
    if c.get("notes"):
        brief["software.md"] = Path(c["notes"]).read_text()
    if own:
        brief["notes.md"] = own
    for name, x in brief.items():
        (work/"brief"/name).write_text(x if isinstance(x, str) else json.dumps(x, indent=1, ensure_ascii=False))
    # A program's author reads the limit and processors of its own step's run. A planner reads the longest run a step may ask for.
    profile = state["profiles"][subject["tool"] if title == "Code" else contract.tools[0]]
    limit, cpus, batch = subject.get("seconds") or profile.get("max_seconds") or profile.get("seconds") or contract.role_seconds, processors({"CPUS": str(c.get("cpus", 4))})["CPUS"], profile.get("options", {})
    # A run on this machine shares its processors. A batch job has those it asks for on a node of its own.
    env = profile.get("env", {}) if profile.get("site") else processors(profile.get("env", {}))
    processes = batch.get("cpus-per-task") or batch.get("request_cpus") or env.get("CPUS") or cpus
    asked = {}
    for part in ((state.get("frame") or {}).get("now") or {}).get("parts", ()):
        asked.setdefault(part.get("statistical_error"), []).extend(part["products"])
    asked.pop(None, None)  # a frame from before this field
    events = EVENTS.replace("{errors}", "; ".join(f"{100*e:g}%"+f" for {', '.join(files)}"*(len(asked) > 1) for e, files in asked.items())).replace("{least}", f"{min(asked):g}") if asked else ""
    extra = {"Code": PROGRAM+(SECOND if role == "independent" else "")+events, **dict.fromkeys(PLANS, PLAN+events), "Report": CHECKER,
             "Review": JUDGE, **dict.fromkeys(("MethodReview", "Critique"), REVIEWER)}.get(title, "")
    placed = account.to_read(table) if table and role == "independent" else {}  # the table above has the words and the place of these rows
    orders = [f"{at[k]}. {k if k in placed else x}" for k, x in owed.items()]  # they stand in the message, which is never cut
    opening = FIRST.replace("{extra}", extra).format(
        role=role, duty=brief["role.md"], turn=key[:12], cpus=cpus, processes=processes, end=time.ctime(stop), unix=int(stop), own=time.ctime(stop-0.75*(stop-time.time())), work=contract.role_seconds//60,
        limit=limit if title == "Code" else limit//60, study=time.ctime(contract.deadline)+". "+wording("planner and rebuttal: a study with an end time", parallel=contract.parallel) if contract.deadline else "no fixed time",
        web=" and the web" if c.get("network", True) or c.get("web") else "",
        notes="\n  4. brief/software.md    the installed software"*bool(c.get("notes"))+"\n  5. brief/notes.md       what a person of this place wrote down for every study. Read it whole. Where you use it, say so"*bool(own),
        orders="" if not orders else "\n"+(wording("second calculator: the rows at their sources", orders="\n".join(orders)) if role == "independent" else wording("author: orders of the reviewers", orders="\n".join(orders))),
        account="" if not (shown := account.message(subject)) else "\n"+(
            wording("calculator: the account of the numbers", table=shown) + ("\n\n"+wording("calculator: a number for each row", report=subject["report"]) if subject.get("report") else "") if table else
            wording("planner: the account so far", table=shown) if title in {"Plan", "Change", "Revision"} else
            wording("critic of the plan: the account of the numbers", table=shown) if subject.get("stage") in {"method", "prerequisite"} else
            wording("reviewer: the account of the numbers", table=shown))+"\n")
    opening += recall
    text = opening
    if (desk/"conversation").is_file():  # a calculator reads its whole assignment again: its next turn is often other work. So does a turn that is run once more
        text = AGAIN.format(turn=key[:12])+opening if role in CALCULATORS or (desk/f"transcript-{key[:12]}.jsonl").is_file() else further(state, key, context, title, desk, end=time.ctime(stop), unix=int(stop), cpus=cpus)
    # A small or slow model, named so in its session file, hears how long the work before the calculations may take: only RAVEL knows the study's hours. Nothing is held or refused.
    if c.get("small") and role in PLAN_MINUTES and contract.deadline and (room := min(contract.deadline, stop)-(now := time.time())) > 0 and (role != "critic" or subject.get("stage") in METHOD_STAGES):
        again = first_turn(state, role, key) != key or role == "planner" and title == "Change"  # a plan that came back
        minutes = PLAN_MINUTES[role]*min(1, max(.4, (contract.deadline-now)/36000))*(.5 if again else 1)
        by = now+min(60*minutes, room/2)
        text += "\n"+wording("every worker: a reply before the calculations", now=time.ctime(now), by=time.ctime(by), hours=f"{(contract.deadline-by)/3600:.1f}", study=time.ctime(contract.deadline))
    text = (DROPPED+"\n\n")*cut+text
    told, tried, looked, handed, listed = set(), {}, {}, {}, []
    sent, usable = {}, []  # a reviewer's remarks that came back to it for a second look, and what could go out as it stood when advice sent it back

    def once(topic):
        """Advice is given one time. The worker then decides."""
        new = topic not in told
        told.add(topic)
        return new

    def refused(reply):
        try:
            why = repair.refusal(archive.root, key, reply)
        except Exception as e:
            print(f"reply not tried in advance: {type(e).__name__}: {e}", file=sys.stderr)
            why = None
        known = "".join(f". The names nearest to {n}: {', '.join(get_close_matches(n, sorted({*references(context), *names}), 5, 0))}"
                        for n in re.findall(r"'([^']+)'", str(why)) if "unseen evidence" in str(why))
        return [f"The study would refuse this reply: {why}{known}"] if why else []

    def misshapen(name, made):
        """A file that fills a supplied form has lost part of it. Its author hears that one time."""
        form = name in contract.deliverables and name in state["ports"].keys()-{*contract.review_sources} and delivery.read(archive.get(state["ports"][name]))
        lost = delivery.lost(form, text) if form and (text := delivery.read(made)) else []
        return [wording("every worker: a supplied form lost something", file=name, lost=", ".join(lost[:20]))] if lost and once("form "+name) else []

    def stored(field, where, here=work):
        """Put a file that the worker made on record. It is copied as a stream, of any size."""
        file = (here/where.removeprefix("/work/").removeprefix("/evidence/last_run/")).resolve()  # a link may lead out of the folder
        if not file.is_relative_to(here.resolve()) or not file.is_file():
            raise ValueError(f"{field}: {where} is not a file under /work" + (" or /evidence/last_run" if title == "Code" else ""))
        return archive.put(file)

    def on_record(f):
        """A file that a reviewer made and cites goes on record, and its contents are named."""
        return stored("evidence", f) if f not in names and len(f) < 200 and (f.startswith("/work/") or (work/f).is_file()) else f

    def known(f):
        """The key of a file that a judge names by its key or its path. One that has several is always called by the same, as a delivered file if it is one."""
        f = known_as(f, names)
        return on_record(min((k for k, v in names.items() if v == names.get(f, f)), key=lambda k: not k.startswith("products."), default=f))

    def placed(rulings):
        """The files that a judge names for its open points, as the study knows them."""
        for r in rulings.values():
            for x in r.get("open") or ():
                x["shown"] = [*map(known, x.get("shown") or ())]
                for w in (x[n] for n in ("delivered", "other", "same_sample") if x.get(n)):
                    w.update(record=f) if review.HASH.fullmatch(f := known(w["file"])) else w.update(file=f)
            if r.get("settled"):
                r["settled"] = {n: known(f) for n, f in r["settled"].items()}

    def answered(reply):
        """The reviewers' orders under their own keys, as the study knows them. An answer whose words stand nowhere shows nothing: only what its author
        says about it is kept. What is missing. Authors shorten what they quote and join several places, so one piece of it is enough. They name the
        picture, which holds no text: its words stand in the data beside it, in the program that draws it or in another output. That place is kept."""
        said, missing, flat = reply.get("orders") or {}, [], lambda text: re.sub(r"\s+", "", text).lower()
        reply["orders"] = {k: x for k, n in at.items() if (x := said.get(str(n)) or said.get(k))}
        for row, k in zip(orders, owed):
            if not (x := reply["orders"].get(k)):
                missing.append(f"{row}\n  It has no answer.")
            elif x.get("file") and not re.match(r"https?://", x["file"]):  # nobody here has a page of the web
                name, words, cut = x["file"].removeprefix("/work/").removeprefix("rehearsal/"), x.get("words", ""), r"\.{3}|\u2026|[;,=\n]"
                pieces = [flat(p) for p in re.split(cut, words) if p.strip()]
                bare = [re.sub(r"^\s*[\w./-]+\.\w+:\s", "", words), *re.findall(r"[\"'\u201c\u2018]([^\"'\u201c\u201d\u2018\u2019]+)[\"'\u201d\u2019]", words)]  # with the name of its place in front, or a remark behind it
                pieces += [p for y in bare for p in map(flat, re.split(cut+r"|\s\(", y)) if len(p) >= 12]
                supplied = {n: Path(f) for f, n in mounts.items() if role == "independent" and n.startswith("/evidence/")}  # a source stands there, and not in what this author made
                for place in dict.fromkeys([name, *supplied, f"{Path(name).with_suffix('')}.json", "program.py", *subject.get("outputs", [])]):
                    file = supplied.get(place) or next((f for f in ((work/"rehearsal"/place).resolve(), (work/place).resolve()) if f.is_file()), work)
                    text = file.read_text(errors="replace") if (place in supplied or file.is_relative_to(work.resolve())) and file.is_file() and file.stat().st_size < 2e7 else ""
                    with suppress(ValueError):  # a JSON file may write a sign as its number
                        text += json.dumps(json.loads(text), ensure_ascii=False)
                    if any(p in flat(text) for p in pieces if len(p) >= min(6, max(map(len, pieces)))):
                        x["file"] = place
                        break
                else:
                    missing.append(f"{row}\n  Nothing of these words stands in {x['file']} of your rehearsal: {x.get('words', '')[:300]!r}")
                    x.update(file="", words="")
        missing += [f"{row}\n  holds is empty. Say what this number has in it already, or nothing." for row, k in zip(orders, owed) if k in contents and k in reply["orders"] and not reply["orders"][k].get("holds")]
        return missing

    def lay(reply):
        """The files of the study's own list that its author calls missing, put into its folder. Seen live: it wrote what it lacked and could not settle for that, and never asked."""
        there = {n: h for n, h in holdings(state, role, target).items() if n in context.get("on_request", ())}
        words = "\n".join([*(reply.get(k, "") for k in ("approach", "limits", "plan_is_wrong")), *(str(x.get("did", "")) for x in (reply.get("orders") or {}).values())])
        gone = lacked(words, there, {*subject.get("outputs", ()), *subject.get("inputs", ()), *(reply.get("files") or ())})
        for n in gone:
            (place := work/"handed"/n).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(archive.get(there[n]), place)
            handed[n] = there[n]
        return gone

    def unopened():
        """The pictures laid out for a judge or critic of them that no call of its session names. Only a program that opens files by a call of its own shows it.
        A further turn goes on in the conversation of the first, so what was opened there has been seen."""
        logs = talks(desk)
        if role not in {*exhibits.READERS, "figure_reviewer"} or not context.get("pictures") or not any(re.search(r'"tools":\s*\[[^]]*"Read"', p.read_text(errors="replace")) for p in logs):
            return []
        calls = "\n".join(r["did"] for p in logs for r in hall.moves(p))
        files = ([f for k, f in names.items() if re.fullmatch(rf"(\w+\.)?{re.escape(p.replace('/', '.'))}(\.png)?", k)] for p in context["pictures"])
        return [there[0] for there in files if there and not any(f in calls for f in there)]

    def sought(reply, still):
        """What the reply says a publication leaves open, RAVEL looks for at once, and its author goes on with what stands there. The rest stays open, with the places searched."""
        held = state.get("frame") or {}
        rows, laid = lookup.rows(held), {n: x["file"] for p in held.get("public", {}).values() for n, x in p["files"].items()}
        asked = lookup.opened(reply, still) if rows else []
        new = [q for q in asked if q not in looked][:14]
        if new and end-time.time() > 900 and len(told & {"open 1", "open 2"}) < 2:
            once("open 2" if "open 1" in told else "open 1")
            library = papers.Library(desks/"public")
            laid |= {n: x["file"] for n, x in held.get("got", {}).items() if n.endswith((".txt", ".tex", ".md"))}
            with tempfile.TemporaryDirectory(prefix="ravel-shelf-", ignore_cleanup_errors=True) as folder:
                searched, lost = lookup.shelve(library, rows, {n: archive.get(h) for n, h in laid.items()}, Path(folder), contract.hosts, time.time()+240)
            looked.update({q: (lookup.answer(q, library, 3 if len(new) < 6 else 1), len(searched), lost) for q in new})
        for q in (q for q in asked if q in looked):
            lookup.note(reply, q, *looked[q])
        return [wording("every worker: what RAVEL found on an open point", found="\n".join(f"{n}. {q}\n"+"\n".join(
            f"   {h['at']}, {h['file']}, line {h['line']}:\n"+"\n".join("      "+x for x in h["text"].splitlines()) for h in looked[q][0]) for n, q in enumerate((q for q in new if looked.get(q, [()])[0]), 1)))] \
            if any(looked.get(q, [()])[0] for q in new) else []

    def beside(reply):
        """A paper that the plan names and beside which nobody has looked: RAVEL looks now, so that its author goes on with what stands there."""
        held = state.get("frame") or {}
        if not held or end-time.time() < 900 or not once("beside"):
            return []
        got = [lookup.lay(number, contract.question, [p["means"] for p in held["now"]["parts"]], contract.hosts, n, contract.download_mb*10**6) for n, number in enumerate(lookup.missing(reply, held.get("public", {})))]
        (work/"public").mkdir(exist_ok=True)
        for name, (data, _) in (x for g in got if g for x in g["files"].items()):
            (work/"public"/name).write_bytes(data)
        return [wording("planner: what is public beside a paper it rests on", found="\n\n".join(next(words for n, (_, words) in g["files"].items() if n.startswith("public-")) for g in got if g))]*any(got)

    def published(reply):
        """What is published nearest to each proposed idea. Its author reads that once and decides, and the evaluator of the ideas gets it too. Of the work that he names RAVEL adds the title."""
        ideas, new = reply["ideas"], {}
        if title == "Places":
            known = papers.records([x["paper"] for x in ideas if x.get("paper")], silent := [])
            for x in ideas:
                x["record"] = papers.entry(known[x["paper"]], 0).partition("\n")[0] if x.get("paper") in known else ""
            new = {n: [f"{x['paper']}: neither INSPIRE nor arXiv knows this number"] for n, x in enumerate(ideas, 1) if x.get("paper") and x["paper"] not in {*known, *silent}}
            return [wording("evaluator: a work that nobody knows", works="; ".join(w for x in new.values() for w in x))]*bool(new and once("published"))
        for n, x in enumerate(ideas, 1):
            for y in (x, *x.get("nearest", ()), *x.get("ends", ())):  # what RAVEL says there, and nobody else
                [y.pop(k, None) for k in ("record", "stands", "found")]
            if (key := json.dumps(x, sort_keys=True)) not in looked:
                new[n] = lookup.near(x, proof.Files(names, mounts, work), papers.Library(desks/"public"), time.time()+min(300, (end-time.time())/3))
                looked[key] = x
            ideas[n-1] = looked[key]
        return [wording("proposer: what is published beside its ideas", found="\n\n".join(f"Idea {n}, {ideas[n-1].get('title') or ideas[n-1]['assumption'][:120]}\n"+"\n".join(f"- {w}" for w in [*wrong, *ideas[n-1]["found"]])
                                                                                          for n, wrong in new.items()))] if new and end-time.time() > 300 and once("published") else []

    def nearby(reply):
        """What others published close to the sources of a first reading, by their citations. Its reader goes through the list, and each work that matters comes
        back with words of its own. RAVEL looks whether they stand there: about a paper that nobody has opened there is nothing to say."""
        library, before = papers.Library(work/"papers"), (subject.get("previous") or {}).get("related")
        if reply.get("related") is None and before is not None:  # its critic sent it back, and it has been answered
            reply["related"] = before
        if (said := reply.get("related")) is None:
            if stop-time.time() < 600 or not once("near") and not (once("near again") and listed):
                return []
            listed[:] = listed or map(papers.near, papers.around([x["address"] for x in reply.get("sources", ())], [row[0] for row in library.contents()], **dict(n=30) if c.get("small") else {}))
            return [wording("intake: what stands close to its sources", n=len(listed), found="\n".join(listed))]*bool(listed)
        lost, bare = [], lambda name: re.sub(r"^arxiv:|v\d+$", "", name.strip().lower())
        for n, x in enumerate(said):
            x.setdefault("words", "")
            name = next((row[0] for row in library.contents() if bare(row[0]) == bare(x["paper"])), "")
            if not name and x["words"]:  # RAVEL opens it for its reader
                with suppress(OSError, ValueError, EOFError, subprocess.SubprocessError):
                    name = library.add(x["paper"])["paper"]
            if x["words"] and not library.holds(name, x["words"]):
                lost.append(f"{x['paper']}: {x['words'][:300]!r}"+" (the paper could not be opened)"*(not name))
                said[n] = dict(x, words="")
        return [wording("intake: words that do not stand in the paper", lost="\n".join(lost))]*bool(lost and once("near words"))

    def check():
        """The reply can be used as it stands. Say exactly what is wrong otherwise."""
        try:
            reply = read_json((work/"reply.json").read_text())
        except (OSError, ValueError) as e:
            return None, [f"/work/reply.json cannot be read as JSON: {e}"]
        try:
            if not isinstance(reply, dict):
                raise ValueError("reply.json must hold one JSON object")
            reply, bad, still = citations(reply, names, *[on_record]*(title in {"Review", "MethodReview", "Critique"})), [], []

            if title == "Review":
                placed(reply.get("rulings") or {})  # a form that does not hold is named by the study's own check below
            if question(title, reply):
                return review.Help.model_validate(reply).model_dump(), []
            if title == "Plan" and isinstance(steps := reply.get("steps"), dict):
                reply.setdefault("order", list(steps))  # the record sorts every name
            if title == "Code":
                ready, taken, still = reply.pop("ready", None), str(reply.pop("last_run", "")).strip(), reply.pop("open", None) or []
                if not isinstance(ready, bool):
                    raise ValueError('reply.json needs "ready": true or false')
                gone = str(reply.pop("still_to_write", None) or "").strip()
                if gone and not re.fullmatch(r"(?i)\W*(none|no|n/a|nothing( (is )?(left|missing|remaining)| remains)?( to (be )?(write|written|do|done))?)\W*", gone):
                    ready, reply["still_to_write"] = False, gone
                program = work/"program.py"
                reply |= dict(program=program.read_text() if program.is_file() else reply.get("program", ""), handed=handed)
                ast.parse(review.Code.model_validate(reply).program)
                bad = rehearsal(c, desk, mounts, subject, state, target, reply.get("files", {}))
                for name, where in reply.get("files", {}).items():
                    reply["files"][name] = stored("files", where, work if not where.startswith("/evidence/last_run/") else archive.root/"spool"/str(subject.get("last_run"))/"view")
                if not bad:  # one time for each version of the program: its author then decides
                    version = (reply["program"], *sorted(reply.get("files", {}).items()))
                    if version not in tried:
                        files, bad, trial = alone(archive, desk, state["profiles"][subject["tool"]], subject, reply["program"], reply.get("files", {}), min(300, (end-time.time())/4))
                        tried[version], events = (files, trial), trial.get("events", [])
                        if marks := [f"{x['mark']} {x['says']}" for x in events if x.get("mark") and once(x["mark"])]:
                            bad.append(wording("calculator: the events are not what was meant", found="\n".join(f"- {m}" for m in marks)))
                        if (dark := [*dict.fromkeys(x["says"].removeprefix("unknown: ") for x in events if x["says"].startswith("unknown"))]) and once("events in the dark"):
                            bad.append(unseen(dark))
                        if (mine := [x["says"] for x in events if x.get("own")]) and once("own detector"):
                            bad.append(wording("calculator: not the installed detector", said=" ".join(mine)))
                    reply["files"], trial = tried[version]
                    with suppress(ArithmeticError, LookupError, OSError, TypeError, ValueError):  # a statement holds nothing up
                        if any(x["kind"] == "generation" for x in trial.get("events", [])) and "reach" not in told and (
                                said := samples.reach(json.loads(trial["report"]), subject.get("compare"), reply.get("events"), trial["spent"], limit, processes)) and once("reach" if reply.get("events") else "how many events"):
                            bad.append(wording("calculator: how far the events reach", said=said))
                for name, ref in () if bad else bindings.asked(state["plan"]):  # advice comes last: at the end of its time the program goes out with its files
                    if role != "independent" and ref.partition("/")[0] == target and (made := ref.partition("/")[2]) in subject["outputs"]:
                        bad = bad+misshapen(name, work/"rehearsal"/made)
                if taken:
                    reply["limits"] += "\nFiles of the last run: "+taken
                elif left and once("last run"):
                    bad.append(wording("calculator: the files of the last run were not named"))
                if not ready:
                    reply["limits"] = early.UNREADY+" "+reply["limits"]
                    if once("unready") and end-time.time() > contract.role_seconds/5:
                        bad.append(wording("calculator: told the result is not ready", minutes=int(end-time.time())//60))
                if "handed" not in told and end-time.time() > contract.role_seconds/5 and (gone := lay(reply)) and once("handed"):
                    bad.append(wording("author: files that it called missing", files=", ".join(f"/work/handed/{n}" for n in gone)))
                if (missing := answered(reply)) and once("orders"):
                    bad.append(wording("author: orders without an answer", orders="\n".join(missing)))
                if table and (made := work/"rehearsal"/str(subject.get("report"))).is_file():
                    reply["rehearsed"], report = archive.put(made), json.loads(made.read_text())
                    try:
                        if (gone := account.missing(table, report, role)) and once("account"):
                            bad.append(wording("calculator: rows of the account are missing", rows="; ".join(f"{n}: {', '.join(x)}" for n, x in gone.items())))
                        if (gone := account.unkept(report, work/"rehearsal", subject["outputs"])) and once("events"):
                            bad.append(wording("calculator: the table of selected events", gone="; ".join(gone)))
                    except Exception as e:  # as below. No program waits for an odd report
                        print(f"The account in the rehearsal's report could not be read: {e!r}", file=sys.stderr)
                if subject.get("compare") and len(re.findall(r"\d+", reply.get("estimate", ""))) < 2 and once("estimate"):
                    bad.append(wording("calculator: the estimate by hand is missing"))
            elif title == "Review" and isinstance(texts := reply.get("text"), dict):
                own = {n: x["digest"] if isinstance(x, dict) and {"digest", "bytes"} <= x.keys() else x  # a JSON file stands here with its content
                       for n, x in subject["evidence"].get("products", {}).items() if n.endswith(review.TEXTS+review.DATA)}
                if other := texts.keys() - own.keys():
                    raise ValueError(f"text: {', '.join(sorted(other))} is neither a text for a reader nor a table. You can correct: {', '.join(own) or 'none here'}")
                reply["text"] = {n: stored("text", str(where)) for n, where in texts.items()}
                bad = [x for n, h in reply["text"].items() for x in [n.endswith(review.DATA) and delivery.altered(archive, n, own[n], h, bindings.compared(state, n), delivery.own(state["candidate"] or {}).get(n), state["work"]), *misshapen(n, archive.get(h))] if x]
            elif title == "Delivery" and isinstance(made := reply.get("files", {}), dict) and isinstance(places := reply.get("folders", {}), dict):
                reply["files"] = {n: stored("files", str(where)) for n, where in made.items()}
                reply["folders"] = {p: x if x in subject["finished"] else stored("folders", str(x)) for p, x in places.items()}
                bad = [x for n, h in reply["files"].items() for x in misshapen(n, archive.get(h))]
            if sent:
                proof.looked(reply, sent)
            else:
                reply.pop("second_look", None)  # it is only asked for below
            bad = bad or refused(reply)
            if not bad:
                usable.append(reply)
            if (closed := unopened()) and once("pictures"):
                bad.append(wording("reviewer: pictures not opened", names=", ".join(closed)))
            asks, found = [], {}
            if role == "proofreader":
                try:
                    wanted = context.get("requirements") or {}
                    wanted = dict(wanted, deliverables={n: x.partition(spec.REPRODUCES)[0] for n, x in wanted.get("deliverables", {}).items()})  # the first reader's list is no word of the request
                    asks, note = proof.checked(proof.Files(names, mounts, work), json.dumps(wanted, ensure_ascii=False))
                except Exception as e:  # never a reason to hold a reply, but whoever reads the review is told
                    print(f"The look at the list of numbers failed: {e!r}", file=sys.stderr)
                    note = wording("second reviewer's list: nobody looked")
                reply["limitation"] = " ".join(filter(None, [reply["limitation"], note]))
            if title == "Critique" and subject.get("stage") in {"result", "numbers"} and not sent:
                try:
                    found = proof.remarks(reply, subject["evidence"])
                except Exception as e:  # as above. The remarks then go on as they are
                    print(f"The search for what the study says beside the remarks failed: {e!r}", file=sys.stderr)
                asks += [wording("reviewer: a second look at its remarks", remarks="\n\n".join("\n".join([f"{n}. {x['field']}, {x['target']}: {x['remark']}", *(
                    f"   {a}) {p}: \u201c{t}\u201d" for a, (p, t) in zip("abc", x["beside"]))]) for n, x in found.items()))]*bool(found)
            if asks and end-time.time() > TOO_LATE and once("look"):
                sent.update(found)
                return reply, asks+bad
            if not bad and title in {"Code", "Review", "Proposal", "Places", "Frame", *PLANS}:
                try:
                    bad = published(reply) if title in {"Proposal", "Places"} else (c.get("network", True) and nearby(reply)) if title == "Frame" else title in PLANS and beside(reply) or sought(reply, still)
                except Exception as e:  # what the web gives can be anything, and no reply waits for it
                    print(f"nothing was looked up: {type(e).__name__}: {e}", file=sys.stderr)
            return reply, bad
        except (ArithmeticError, AttributeError, LookupError, OSError, SyntaxError, TypeError, ValueError, subprocess.TimeoutExpired) as e:
            return None, [str(e)[:1500]]

    talked, ended, heard = desk/f"transcript-{key[:12]}.jsonl", [], [time.time()]
    much = min(QUIET, (end-heard[0])/2)

    def called(*_):
        """The coordinator ends a command that hangs: once it has been silent for as long as the order says, unless a later command has shown
        the note. The exchange stops as it does at the time limit."""
        if (desk/"now").exists():
            quiet, note = json.loads((desk/"now").read_text())
            if not (desk/"home"/note).exists():
                (desk/"now").unlink()
            elif hall.silence(talked, time.time()) >= quiet:
                ended.append(note)
                raise subprocess.TimeoutExpired("a command", 0)
        signal.alarm(2)

    def talk(text):
        """One exchange. A note that no command has shown goes in front, and after a hanging command the conversation goes on with it."""
        while True:
            (desk/"now").unlink(missing_ok=True)
            signal.alarm(2)
            try:
                return say(c, desk, mounts, "\n\n".join([*hall.unread(desk, role, target), text]), stop, talked, heard)
            except (TimeoutError, subprocess.TimeoutExpired):
                if not ended:
                    raise
                ended.clear()
                text = DROPPED if (desk/"conversation").is_file() else text
            except Gone:  # a new one gets the whole assignment
                text = opening+text.partition(opening)[2] if opening in text else opening+"\n\n"+text
            finally:
                signal.alarm(0)

    signal.signal(signal.SIGALRM, called)
    try:
        for _ in range(7):
            try:
                talk(text)
            except TimeoutError:
                if stop == end or not (desk/"conversation").is_file():
                    raise
                if ends and not usable: reply, bad = check()
                if ends and usable:
                    break
                stop = end = min(end, over+600)  # one closing exchange, even when the early end came during a command
                text = CLOSING.format(left=int(stop-time.time()))+(" " + wording("calculator: time nearly up, program unfinished") if title == "Code" else "")
                continue
            reply, bad = check()
            if not bad or usable and time.time() > over:
                break
            text = wording("every worker: the reply cannot be used yet", problems="\n- ".join(bad))
    except TimeoutError as e:
        print(e, file=sys.stderr)
        reply, bad = check()
    if usable and (reply is None or bad and refused(reply)):  # nothing better came of the advice
        reply = usable[-1]
        if sent and "second_look" not in reply:
            proof.looked(reply, sent)
    if reply is None:
        if (quiet := time.time()-heard[0]) > much:
            raise SystemExit(f"{AWAY} for the last {quiet/60:.0f} minutes")
        raise SystemExit("No usable reply: "+"; ".join(bad))
    print(json.dumps(reply))


if __name__ == "__main__":
    os.umask(0o077)
    main(sys.argv[1])

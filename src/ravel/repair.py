"""Try, install and withdraw a study's copy of RAVEL. Only the installed checks in KEPT may authorize a switch."""

import ast, difflib, errno, hashlib, importlib, json, os, re, shutil, signal, sqlite3, string, subprocess, sys, tempfile, time, traceback
from collections import Counter
from decimal import Decimal, InvalidOperation
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing, suppress
from pathlib import Path

from .archive import Archive, Broken, encode, sync, digest, turned_down
from .comparison import _get, leaves, repeat_view, spread

HERE = Path(__file__).parent  # the program that this process runs
KEPT = ("__init__.py", "access.py", "archive.py", "cli.py", "reader.py", "repair.py")
CLOSED = {  # what a change may not touch, and why. The record itself is watched beside this (archive.Archive.broken_by)
    "Data that are held back stay closed until a person signs": {
        "research.py": "wait_for_held confirmation_message verify_held open_held", "bindings.py": "authority holds strict ordinary", "hall.py": "hidden lay", "bridge.py": "READERS"},
    "Neither calculator may learn what the other one found": {
        "bridge.py": "holdings unseen audience handed used", "account.py": "blind", "bindings.py": "assigned", "graph.py": "author_inputs", "desk.py": "evidence", "hall.py": "tell", "events.py": "retry_notes"},
    "An answer counts as accepted only by its judge, and goes out only as it was read back": {
        "review.py": "Ruling Review verify weighed passed proof", "hearing.py": "weigh decide accounted finish", "graph.py": "assess", "delivery.py": "check", "bindings.py": "handing unaccepted"},
    "The hours and the spending are the person's": {"bindings.py": "replies repeated PAPER SPARED", "bridge.py": "reserve until"},
    "A worker stays in its sandbox": {"engine.py": "box isolate script own launch", "desk.py": "sandbox environment argv grid_folder"}}
TRIAL, BEGINS = 120, 60  # seconds: a trial, and the longest wait for workers that were sent and have not begun
STANDS, HANGS = 900, 3600  # seconds without a new order until the program before is asked whether it had one, and for one round of the driver


def now():
    """The changed program that this process runs, as its folder, or nothing for the installed one. `ravel/__init__.py` reads the same variable."""
    return os.getenv("RAVEL_CHANGED", "")


def chosen(root):
    """The program that this study is to run on."""
    with suppress(FileNotFoundError):
        n = (Path(root)/"program/current").read_text().strip()
        if not re.fullmatch("0|[1-9][0-9]*", n):
            raise ValueError("invalid program/current")
        if n != "0":
            return str(Path(root).resolve()/"program"/n/"ravel")
    return ""


def environ(program, base=None):
    """The variables for a process that is to run this program."""
    return {k: v for k, v in (os.environ if base is None else base).items() if k != "RAVEL_CHANGED"} | ({"RAVEL_CHANGED": program} if program else {})


def python(*args):
    return [sys.executable, "-P", "-m", *map(str, args)]


def barred(s, store=None):
    """Why RAVEL's program cannot be changed in this study."""
    if not s["contract"].get("repairs", True):
        return "the site file does not allow it"
    if store and not store.drives:  # somebody's own program calls service.Study.finish, not finish below
        return "another program drives it, and a changed RAVEL could not go on in its place"
    if s["contract"].get("confirmation") or s["contract"].get("disclosure"):
        return "this study has protected data"
    if any(s["profiles"].get(n, {}).get("site") for n in {*s["contract"]["tools"], *s["models"].values()}):
        return "its workers run as batch jobs, and a changed program does not reach them"
    session = s["profiles"].get(s["models"].get("coordinator", s["models"].get("default")), {}).get("command", [])
    with suppress(OSError, ValueError, IndexError, AttributeError):  # a file that cannot be read says nothing
        if json.loads(Path(session[-1]).read_text()).get("repairs") is False:
            return "the site file does not give this to the model that watches"
    return ""


def start(program, argv):
    """This process goes on as that program and keeps its number, so whoever works for it stays its child."""
    signal.alarm(0)
    sys.stdout.flush()
    sys.stderr.flush()
    os.execve(sys.executable, [sys.executable, *argv], environ(program))


def enter(root):
    """Recover interrupted changes before running a command that can advance the study."""
    program = chosen(root)
    if program and not now():
        store = Archive(root)
        with store.handoff() as s:
            while program := chosen(root):
                folder = Path(program).parent
                x = record(folder)
                if not x or not 0 <= x["former"] < int(folder.name):
                    raise ValueError("invalid program history")
                why = barred(s) or ("the installation changed" if x.get("base") != fingerprint(HERE) else "")
                if not why and not x.get("back"):
                    if x["image"] != fingerprint(Path(program)):
                        raise ValueError("the tried program has changed on disk")
                    break
                if not x.get("back"):
                    write(folder, back=dict(at=time.time(), why=why))
                name(root, x["former"])
    if program != now():
        start(program, sys.orig_argv[1:])


def go_on(study):
    """The driver starts again on the program that the study names now, and finds the workers at work as it does after a crash. A look of the hall monitor ends
    with it. Nobody is marked as sent meanwhile, and everybody who was has begun: of others the next driver could not tell whether they are still to come (service.Study._gone)."""
    root, end = study.store.root, time.time()+BEGINS
    while True:
        with study.gate:
            if time.time() > end or all(any((root/"spool"/key/n).exists() for n in ("identity.json", "receipt.json", "provider.json")) for key in study.dispatching):
                for p in Path("/proc/self/task").glob("*/children"):
                    with suppress(OSError):
                        for child in p.read_text().split():
                            with suppress(OSError):
                                if b"ravel.hall" in Path("/proc", child, "cmdline").read_bytes().split(b"\0"):
                                    os.killpg(int(child), signal.SIGKILL)
                start(chosen(root), study.again or [*python("ravel.cli", "-w", root)[1:], *(x for p in study.destinations for x in ("--deliver", str(p))), "resume"])
        time.sleep(.2)


def switch(study):
    """At the top of the driver's loop, so never between a receipt and its event. A driver that somebody started by hand in another way has another end."""
    if not study.mends:
        return
    if chosen(study.store.root) != now():
        go_on(study)
    if now():
        arm()
        if why := study.store.broken or strays(study):
            back(why, study)


def arm():
    def hangs(*_):
        raise Broken(f"the driver stood still for {HANGS//60} minutes")
    signal.signal(signal.SIGALRM, hangs)
    signal.alarm(HANGS)


def replace(file, text):
    part = file.with_suffix(".part")
    with part.open("w") as f:
        f.write(text)
        f.flush()
        os.fsync(f.fileno())
    part.replace(file)
    sync(file.parent)


def name(root, n):
    replace(Path(root)/"program/current", str(n))


def write(folder, **new):
    """What is known about a changed program. Whole or not at all, because another process may read it."""
    file, old = folder/"why.json", record(folder)
    replace(file, json.dumps(old | new, indent=1, ensure_ascii=False))


def record(folder):
    return json.loads((folder/"why.json").read_text()) if (folder/"why.json").exists() else {}


def back(why, study=None, argv=None):
    """The changed program of this process stopped the study, or a command. Go on with the one before it. Under the installed program this returns."""
    if not now():
        return
    mine = Path(now()).parent
    root, former = mine.parents[1], record(mine)["former"]
    why = f"{type(why).__name__}: {why}" if isinstance(why, BaseException) else why
    with Archive(root).handoff():
        current = chosen(root) == now()
        if current:
            if not 0 <= former < int(mine.name):
                raise ValueError("invalid former program")
            write(mine, back=dict(at=time.time(), why=why[:1500]))
            name(root, former)
    if current:
        print(f"RAVEL's changed program {mine.name} is taken back: {why[:300]}. The study goes on with "+(f"the changed program {former}." if former else "the installed one."), file=sys.stderr, flush=True)
    start(chosen(root), argv) if argv is not None else go_on(study)


def words(err):
    """An error with the places in RAVEL's own files where it arose."""
    rows = [f"/ravel/{Path(f.filename).name}, line {f.lineno}, in {f.name}: {f.line}" for f in traceback.extract_tb(err.__traceback__) if Path(f.filename).resolve().is_relative_to(HERE.resolve())]
    return f"{type(err).__name__}: {err}\n"+"\n".join(rows[-6:])


def storage(err):
    return isinstance(err, OSError) and err.errno in {errno.ENOSPC, errno.EDQUOT, errno.EIO, errno.EROFS, errno.ESTALE}


def stopped(study, err):
    """The driver is about to end with this error. A changed program gives way to the one before it. Under any other the coordinator hears of it now, because
    nothing else goes on, and the driver starts again if something was done about it."""
    if not isinstance(err, Exception) or not study.mends or storage(err) or isinstance(err, sqlite3.Error):
        return
    back(err, study)
    from . import hall
    study.mends, study.wrong = False, study.doing
    if hall.last(study, f"RAVEL's driver stops over an error of its own, at the event {(study.doing or {}).get('type')!r}. {words(err)}"):
        go_on(study)


class Places(ThreadPoolExecutor):
    """The places for workers. Leaving them waits for whoever is at work, which can take hours: a driver that stops over a fault is mended before that."""

    def __init__(self, study, n):
        super().__init__(n)
        self.study = study

    def __exit__(self, kind, err, tb):
        if self.study.mends:
            signal.alarm(0)
        stopped(self.study, err)
        return super().__exit__(kind, err, tb)


def finish(study, again=()):
    """Drive the study until it rests. Only here can its program change. again: how a program that is not RAVEL's own, but drives the study, is started once more
    to take it up where it stands (sys.orig_argv[1:])."""
    from .hall import ordered
    study.again = again
    study.mends = study.store.drives = study.state()["contract"].get("repairs", True)
    if not study.mends:
        return study.finish()
    try:
        if now():
            arm()
        note(study)
        if now():
            x = record(Path(now()).parent)
            if (wrong := x.get("wrong")) and wrong["type"] == "receipt":
                result = wrong["result"]
                if study.state()["effects"][result["id"]]["status"] in {"issued", "unknown"}:
                    study.event("receipt", result=result)
        ordered(study)
        return study.finish()
    except Exception as err:
        stopped(study, err)
        raise
    finally:
        study.again, study.mends, study.store.drives = (), False, False
        if now():
            signal.alarm(0)


def history(root):
    """A renamed staging directory whose pointer never committed was never active."""
    program, active = chosen(root), set()
    while program:
        folder = Path(program).parent
        active.add(folder)
        n = record(folder)["former"]
        if not 0 <= n < int(folder.name):
            raise ValueError("invalid program history")
        program = folder.parent/str(n)/"ravel" if n else None
    folders = (p for p in (Path(root)/"program").glob("[0-9]*") if p.name.isdecimal())
    yield from (p for p in sorted(folders, key=lambda p: int(p.name)) if p in active or record(p).get("back"))


def note(study):
    """What was changed or taken back is written into the record by the program that goes on, because the one before it may no longer be able to. An event that is there already is not written again."""
    for folder in history(study.store.root):
        x = record(folder)
        rows = [("why", x["by"], dict(text=x["text"], files=x["files"], result=f"RAVEL's changed program {folder.name} is in force"))]
        rows += [("back", "ravel", dict(text=x["back"]["why"], files=[], result=f"RAVEL took its changed program {folder.name} back"))] if x.get("back") else []
        for what, by, row in rows:
            study.store.apply(study.graph, dict(type="hall", by=by, rows=[dict(row, action="repair", who="", step="")]), f"program/{folder.name}/{what}")


def refusals(row):
    """Why RAVEL sent back or dropped the replies to this request, the newest last. A program of its author that failed is none of them."""
    from .knowledge import wording
    said = [*(n.get(k) for n in row.get("notes", []) for k in ("invalid", "refused")), row.get("failure") if row.get("reply") is not None else None, row.get("closed")]
    return [x for x in said if isinstance(x, str) and wording("calculator: return the corrected program") not in x]


def lines(file):
    out = []
    for line in file.read_text(errors="replace").splitlines():
        with suppress(ValueError):
            if isinstance(said := json.loads(line), str):
                out.append(said)
    return out


def former():
    mine = Path(now()).parent
    n = record(mine)["former"]
    return str(mine.parent/str(n)/"ravel") if n else ""


def strays(study):
    if time.time() < study.checked+30:
        return ""
    s, x, study.checked = study.state(), record(Path(now()).parent), time.time()
    if time.time() - max(x["at"], study.compared, *(fx["issued"] for fx in s["effects"].values())) > STANDS:
        study.compared = time.time()
        return still(study)
    return ""


def still(study):
    """Would the program before this changed one send somebody now, where this one sends nobody?"""
    s = study.state()
    if s["stopped"] or s["expired"] or s["holds"] or (s.get("steer") or [{}])[-1].get("at"):
        return ""
    said = compare(study, dict(former=former(), changed=now()))
    if s["seq"] != study.state()["seq"]:
        return ""
    sent = said["former"].get("sends")
    return f"the study stood still with it, and the one before it would send {', '.join(sent)}" if sent and said["changed"].get("sends") == [] else ""


def rests(study):
    """The study would rest now. Is that the changed program's doing?"""
    if now() and study.mends and (why := still(study)):
        back(why, study)


def lay(place):
    """A copy of the program in force that somebody may change."""
    shutil.rmtree(place, ignore_errors=True)
    shutil.copytree(HERE, place, copy_function=shutil.copyfile, ignore=shutil.ignore_patterns("__pycache__", "*.pyc", ".*"))
    for folder in (place, *(p for p in place.rglob("*") if p.is_dir())):  # an installation can be read-only
        folder.chmod(0o700)


def read(place, n):
    """A file of this copy. One that a link stands for, or that lies behind one, is none."""
    p = place/n
    return p.read_bytes() if not place.is_symlink() and p.is_file() and p.resolve() == place.resolve()/n else None


def differ(place):
    """Which files of this copy are not as in the program in force."""
    names = {p.relative_to(d).as_posix() for d in (place, HERE) for p in d.rglob("*") if p.suffix in {".py", ".md", ".json"} and "__pycache__" not in p.parts}
    return sorted(n for n in names if read(place, n) != read(HERE, n))


def fingerprint(place):
    names = sorted(p.relative_to(place).as_posix() for p in place.rglob("*") if p.suffix in {".py", ".md", ".json"} and "__pycache__" not in p.parts)
    return digest([(n, hashlib.sha256(data).hexdigest() if (data := read(place, n)) is not None else None) for n in names])


NUMBER = re.compile(r"(?<![\w.])([+−-]?(?:\d+(?:\.\d+)?|\.\d+))(?:[eE]([+−-]?\d+)|\s*(?:×|\\times|x|·|\*)\s*10\s*\^?\s*\{?([+−-]?\d+)\}?)?(?!\w)")
OMITTED = "(a number of the other calculation, left out)"


def numbers(text):
    for m in NUMBER.finditer(text):
        with suppress(InvalidOperation):
            yield m, Decimal((m[1]+"e"+(m[2] or m[3] or "0")).replace("−", "-"))


def compared(store, reports):
    """The numbers that a comparison holds against each other, as a calculation wrote them into its report."""
    for fields, h in reports:
        with suppress(OSError, ValueError):
            report = repeat_view(json.loads(store.get(h).read_bytes()), fields)[0]
            for _, x in (leaf for f in fields for q in spread(f, report) for leaf in leaves(_get(report, q))):
                with suppress(InvalidOperation):
                    yield Decimal(str(x["value"] if isinstance(x, dict) else x))


def reads(value, x, e):
    """Does a note that says x, printed to the place e, give this value? A whole number gives only itself."""
    with suppress(InvalidOperation):
        return value == x if e >= 0 else value.quantize(Decimal((0, (1,), e))) == x


def withheld(store, s, text, role="", step="", known="", files=()):
    """Use the precision of each printed number. A guide reaches both sides of every open comparison.
    A number of one or two figures stands in almost any file, and the settings in a note are such numbers: only the compared values count for it."""
    parts = text.copy() if isinstance(text, dict) else {"": text}  # One scan for all the words of a revised assignment.
    if role and role not in {"producer", "independent"} or not any(map(NUMBER.search, parts.values())):
        return text, 0
    plan = (s.get("plan") or {}).get("steps", {})
    open_ = {k for k, w in s.get("work", {}).items() if plan.get(k, {}).get("repeat") and (not step or step == k)
             and (w.get("missing") or not w.get("comparison") or any(d.get("left") == "its result is used" for d in w["comparison"]["differences"]))}
    if not open_:
        return text, 0
    def small(h):
        # Archive.get hashes the whole file. Check its size before asking it to do that, also on a trial copy.
        if re.fullmatch("[a-f0-9]{64}", h):
            p = store.objects/h
            if isinstance(store, Copy) and not p.exists():
                p = store.real.objects/h
            return p.is_file() and not p.is_symlink() and p.stat().st_size < 2**20
    other, handed, reports = set(), set(files), []
    for look in s.get("hall", ()) if role else ():
        for r in look["rows"]:
            if "handed" in r and (r["who"], r["step"]) == (role, step):
                known += "\n"+r["text"]
                handed.update(r["handed"])
    if isinstance(text, dict):  # The assignment itself is not yet known.
        known += "\n"+s["contract"]["question"]
        if "correction" in parts:
            rival = "producer" if role == "independent" else "independent"
            if h := s["work"][step]["code"][rival].get("rehearsed"):
                other.add(h)
                reports.append((plan[step]["repeat"]["fields"], h))
    else:
        known += "\n"+json.dumps([plan[step], s["contract"]["question"]] if role else s["plan"], ensure_ascii=False)
    for fx in s["effects"].values():
        b = fx["body"]
        if b["target"] not in open_ or b["role"] not in {"producer", "independent"}:
            continue
        outputs = fx.get("receipt", {}).get("outputs", {}).values()
        if role == b["role"]:
            handed.update([*b["inputs"].values(), *outputs])
            if b.get("prompt") and small(b["prompt"]):
                brief = store.glance(b["prompt"]).get("context", {})
                known += json.dumps([brief.get(k) for k in ("subject", "requirements", "requested", "definitions", "returns")], ensure_ascii=False)
                handed.update(x["digest"] for x in brief.get("requested", {}).values())
                handed.update(x["digest"] for x in brief.get("subject", {}).get("inputs", {}).values() if "digest" in x)
        elif b["kind"] == "run":
            other.update(outputs)
            repeat = plan[b["target"]]["repeat"]
            if h := fx.get("receipt", {}).get("outputs", {}).get(repeat.get("report", "result.json")):
                reports.append((repeat["fields"], h))
    if not other:
        return text, 0
    def hits(wanted, blobs, words=""):
        if not wanted:
            return set()
        units = {Decimal((0, (1,), e)) for _, e in wanted}
        def lines():
            yield words
            for h in filter(small, blobs):
                with store.get(h).open("rb") as f:
                    if b"\0" not in f.read(4096):
                        f.seek(0)
                        for line in f:
                            yield line.decode(errors="replace")
        found = set()
        for line in lines():
            for _, v in numbers(line):
                with suppress(InvalidOperation):
                    for unit in units:
                        rounded = v.quantize(unit)
                        if (key := (rounded, rounded.as_tuple().exponent)) in wanted:
                            found.add(key)
            if found == wanted:
                break
        return found
    def setting(m):
        return re.search(r"(?i)(?:\bline\s+|\barxiv:\s*)$", m.string[max(0, m.start()-16):m.start()]) or re.match(r"(?i)\s*(hours?|minutes?|cores?)\b", m.string[m.end():m.end()+16])
    matches = [((k, m), (x, x.as_tuple().exponent)) for k, words in parts.items() for m, x in numbers(words) if not setting(m)]
    wanted = {x for _, x in matches}
    wanted -= hits(wanted, (), known)
    short = {(x, e) for x, e in wanted if len(x.normalize().as_tuple().digits) <= 2}
    values = [*compared(store, ((f, h) for f, h in reports if small(h)))] if short else []
    hidden = {(x, e) for x, e in short if any(reads(v, x, e) for v in values)} | hits(wanted - short, other)
    hidden -= hits(hidden, handed)
    cuts = [(k, *m.span()) for (k, m), x in matches if x in hidden]
    for k, i, j in reversed(cuts):
        parts[k] = parts[k][:i]+OMITTED+parts[k][j:]
    return (parts if isinstance(text, dict) else parts[""]), len(cuts)


def exposed(store, s, place, files):
    for n in files:
        if n.endswith((".md", ".json")) and withheld(store, s, read(place, n).decode(), known=(read(INSTALLED, n) or b"").decode())[1]:
            return f"{n} holds a number of an uncompared calculation absent from the installed text and plan"
    return ""


INSTALLED = Path(sys.modules["ravel"].__file__).parent


def parts(text, closed):
    """Compare bindings, including imports and module/class writes, with the installed syntax."""
    nodes = list(ast.walk(ast.parse(text)))
    imports = {a.asname or a.name.split(".")[0] for a in nodes if isinstance(a, ast.alias)}
    owners = imports | {x.name for x in nodes if isinstance(x, ast.ClassDef)}
    special = {"setattr", "globals", "vars", "exec", "eval", "__import__", "importlib"}
    protected, risky = Counter(), Counter()
    for node in nodes:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.alias)):
            name = getattr(node, "asname", None) or node.name
            if name in closed:
                protected[name, ast.dump(node)] += 1
        if isinstance(node, (ast.Assign, ast.AnnAssign, ast.AugAssign, ast.NamedExpr)):
            for t in node.targets if isinstance(node, ast.Assign) else [node.target]:
                if isinstance(t, ast.Name) and t.id in closed:
                    protected[t.id, ast.dump(node)] += 1
        if isinstance(node, (ast.Attribute, ast.Subscript)) and isinstance(node.ctx, (ast.Store, ast.Del)):
            root = node.value
            while isinstance(root, (ast.Attribute, ast.Subscript)):
                root = root.value
            if isinstance(root, ast.Name) and root.id in owners:
                risky[ast.dump(node)] += 1
        if (isinstance(node, ast.ImportFrom) and (node.module or "").split(".")[0] == "importlib"
                or isinstance(node, ast.alias) and node.name.split(".")[0] in special | {"modules"}
                or isinstance(node, ast.Name) and node.id in special
                or isinstance(node, ast.Attribute) and (node.attr in special or node.attr == "modules" and getattr(node.value, "id", "") == "sys")):
            risky[ast.dump(node)] += 1
    return protected, risky


def refused(place, files):
    """Why this change is not even tried."""
    if not files:
        return "no file in /work/ravel differs from the program that runs now"
    if kept := [n for n in files if n in KEPT]:
        return f"{', '.join(kept)} cannot be changed: the way back to the former program and what must hold in any case rest on them"
    if gone := [n for n in files if read(place, n) is None]:
        return f"these files are gone or are links: {', '.join(gone)}"
    try:
        for n in files:
            original = read(INSTALLED, n) or b""
            if not original and Path(n).name == "__init__.py":
                return f"{n}: new packages cannot shadow installed modules"
            text = read(place, n).decode()
            if n.endswith(".json"):
                json.loads(text)
            if n.endswith(".py"):
                closed = {name: why for why, where in CLOSED.items() for name in where.get(n, "").split()}
                own, risky = parts(text, closed)
                old, installed = parts(original, closed)
                if own != old:
                    name = next(iter((own-old) or (old-own)))[0]
                    return f"{n}: {name} stays as it is installed. {closed[name]}"
                if risky - installed:
                    return f"{n}: a new dynamic binding or write to a module or class"
            if n == "wording.md":
                texts = lambda t: dict(zip(*[iter(re.split(r"^## (.+)\n", t, flags=re.M)[1:])]*2))
                new, old = texts(text), texts(read(HERE, n).decode())
                if lost := old.keys() - new.keys():
                    return f"wording.md: these headings are looked up by name and are gone: {', '.join(sorted(lost))}"
                fields = lambda t: {f for _, f, _, _ in string.Formatter().parse(t) if f}
                if more := [k for k in old if new[k] != old[k] and fields(new[k]) - fields(old[k])]:
                    return f"wording.md: under {more[0]!r} stand fields in braces that nobody fills"
    except (ValueError, SyntaxError) as err:
        return f"{n} cannot be read: {err}"
    return ""


def compare(study, programs, acts=(), stop=None, wrong=None, state=None):
    """Use one snapshot, private input and a common deadline even when both children write large replies."""
    s = state or study.state()
    end = time.monotonic()+min(TRIAL, (s["contract"]["deadline"] or float("inf"))-time.time())
    data = encode(dict(acts=list(acts), wrong=wrong, state=s))

    def trial(program):
        with tempfile.TemporaryFile() as given:
            given.write(data)
            given.seek(0)
            with subprocess.Popen(python("ravel.repair", "try", study.store.root), stdin=given, stdout=subprocess.PIPE,
                                  stderr=subprocess.PIPE, env=environ(program), start_new_session=True) as p:
                while (left := end-time.monotonic()) > 0 and not (stop and stop.is_set()):
                    with suppress(subprocess.TimeoutExpired):
                        out, err = p.communicate(timeout=min(left, .25))
                        with suppress(ValueError, IndexError):
                            if not p.returncode:
                                return json.loads(out.splitlines()[-1])
                        return dict(error=err[-1500:].decode(errors="replace") or "no trial result")
                with suppress(ProcessLookupError):
                    os.killpg(p.pid, signal.SIGKILL)
                return dict(error=f"trial interrupted or exceeded {TRIAL} seconds")
    with ThreadPoolExecutor(len(programs)) as pool:
        return dict(zip(programs, pool.map(trial, programs.values())))


def attempt(study, place, acts=(), stop=None):
    """Try this copy beside the program in force. Whether it holds, and what to tell its author."""
    files = differ(place)
    from .hall import subject
    state, wrong = study.state(), study.wrong
    if why := barred(state) or refused(place, files):
        return False, why
    nxt = study.store.root/"program"/"next"
    shutil.rmtree(nxt, ignore_errors=True)
    lay(nxt/"ravel")
    lines, changes = lambda b: (b or b"").decode(errors="replace").splitlines(keepends=True), []
    for n in files:
        data = read(place, n)
        for there in (nxt/"ravel"/n, nxt/"files"/n):
            there.parent.mkdir(parents=True, exist_ok=True)
            there.write_bytes(data)
        changes += difflib.unified_diff(lines(read(HERE, n)), lines(data), f"a/{n}", f"b/{n}")
    (nxt/"changes.patch").write_text("".join(x if x.endswith("\n") else x+"\n" for x in changes))
    if why := exposed(study.store, state, nxt/"ravel", files):
        return False, why
    image = fingerprint(nxt/"ravel")
    if any(record(p).get("image") == image and record(p).get("back") for p in history(study.store.root)):
        return False, "this program has already been taken back"
    said = compare(study, dict(now=now(), changed=str(nxt/"ravel")), acts, stop, wrong, state)
    if worse := {k: v for k, v in said["changed"].get("broken", {}).items() if k not in said["now"].get("broken", {})}:
        said["changed"] = dict(error="\n".join(f"{k}.py cannot be loaded: {v}" for k, v in worse.items()))
    first = f"it first takes in the event that went wrong ({wrong['type']}), and then " if wrong else ""
    tell = lambda x: f"it stops with this error:\n{x['error']}" if "error" in x else "\n".join([
        f"{first}it would send: {', '.join(x['sends']) or 'nobody'}. The study would be in the state {x['phase']!r}, and the person would read: {x['says']}", *(f"- your order {o}" for o in x["orders"])])
    text = f"RAVEL as it runs now: {tell(said['now'])}\n\nRAVEL with your change of {', '.join(files)}: {tell(said['changed'])}"
    write(nxt, trial=text, image=image, files=files, wrong=wrong, subject=subject(state), base=fingerprint(INSTALLED),
          tried=digest([image, list(acts)]) if "error" not in said["changed"] else None)
    return "error" not in said["changed"], text


def mark(place, acts):
    """What was tried, so that the same is known again."""
    return digest([fingerprint(place), list(acts)])


def take(study, place, text, acts=(), by="coordinator", stop=None):
    """Publish only this trial, while its parent is still current and the driver can take it up."""
    root = study.store.root/"program"
    nxt = root/"next"
    tried = record(nxt)
    if tried.get("tried") != mark(place, acts) or tried["image"] != fingerprint(nxt/"ravel"):
        raise ValueError("the confirmed program or its orders differ from the trial")
    from .hall import subject
    checked = study.state()
    cards = [n for n in tried["files"] if n.endswith((".md", ".json"))]
    if why := exposed(study.store, checked, nxt/"ravel", cards):
        raise ValueError(why)
    with study.store.handoff() as s:
        if (subject(s) != tried["subject"] or cards and s["seq"] != checked["seq"] or barred(s) or chosen(study.store.root) != now() or stop and stop.is_set() or s["stopped"] or s["expired"]
                or s["phase"] in {"delivered", "unsupported"} or (s["contract"]["deadline"] or float("inf")) <= time.time()):
            return False
        n = max([0, *(int(p.name) for p in root.glob("[0-9]*") if p.name.isdecimal())])+1
        write(nxt, by=by, at=time.time(), text=text, former=int(Path(now()).parent.name) if now() else 0, then=list(acts), back=None)
        nxt.rename(root/str(n))
        name(study.store.root, n)
    print(f"RAVEL's own program was changed for this study ({n}): {text[:300]}", file=sys.stderr, flush=True)
    return n


class Copy(Archive):
    """A study to try something on: its state of this moment and files of its own. It reads the real ones and never writes there."""

    def __init__(self, root, folder, state=None):
        super().__init__(folder)
        self.real = Archive(root)
        with closing(sqlite3.connect(self.db)) as db, db:
            db.execute("CREATE TABLE current(value BLOB)")
            db.execute("INSERT INTO current VALUES(?)", (encode(state or self.real.state()),))
        (self.root/"spool").mkdir()

    def get(self, key):
        return super().get(key) if (self.objects/str(key)).exists() else self.real.get(key)


def rehearse(root, acts, wrong=None, state=None):
    """What this program would do next: every module loads, the state is read, and the event that went wrong, one signal and the coordinator's orders go through the graph."""
    from . import graph, hall, service
    from .bindings import status
    broken = {}
    for p in HERE.glob("*.py"):
        if p.name not in KEPT:
            try:
                importlib.import_module("ravel."+p.stem)
            except Exception as err:
                broken[p.stem] = f"{type(err).__name__}: {err}"
    with tempfile.TemporaryDirectory(prefix="ravel-trial-") as folder:
        study = service.Study(folder)
        study.store = Copy(root, folder, state)
        study.graph, before, done = graph.compile_graph(study.store), {*study.state()["effects"]}, []
        if wrong and (wrong["type"] != "receipt" or study.state()["effects"][wrong["result"]["id"]]["status"] in {"issued", "unknown"}):
            study.store.apply(study.graph, wrong, "wrong")
        for a in acts:
            act = hall.Act.model_validate(a)
            done.append(f"{act.action} {act.step}: {hall.carry(study, study.state(), act, rest=True)}")
        study.store.apply(study.graph, dict(type="wake"), "trial")
        s = study.state()
        sent = [fx["body"] for k, fx in s["effects"].items() if k not in before]
        return dict(sends=[f"{b['role']} on {b['target']}"+" (a run)"*(b["kind"] == "run") for b in sent], phase=s["phase"], says=status(s).get("now", ""), orders=done, broken=broken)


def accepted_before(root, state, result):
    """Try just the same receipt with the predecessor. Failure to compare is not an acceptance."""
    limit = min(TRIAL, (state["contract"]["deadline"] or float("inf"))-time.time())
    if limit > 0:
        with suppress(OSError, ValueError, subprocess.SubprocessError):
            p = subprocess.run(python("ravel.repair", "check", root), input=encode([state, result]), capture_output=True, timeout=limit, env=environ(former()))
            return not p.returncode and p.stdout.strip().endswith(b"true")
    return False


def accepts(root, state, result):
    from .graph import compile_graph
    with tempfile.TemporaryDirectory() as folder:
        store = Copy(root, folder, state)
        s, _ = store.apply(compile_graph(store), dict(type="receipt", result=result))
        return not turned_down(s, result["id"])  # it was taken in without an error


def refusal(root, key, reply):
    """Why would the study refuse this answer? The program that the study runs on by now says it: a worker can have begun under the one before. What was
    refused is kept beside the order: the hall monitor comes at the second one."""
    program = chosen(root)
    if program == now():
        from .service import Study
        study = Study(root)
        why = study.refusal(key, reply)
        if why and now():
            s = study.state()
            if accepted_before(root, s, dict(id=key, status="returned", mounted=s["effects"][key]["body"]["inputs"], outputs={"reply.json": digest(reply)})):
                return None  # give the original to the driver, which can roll back before committing
        if why and study.state()["contract"].get("repairs", True):
            with (Path(root)/"spool"/key/"refused").open("a") as f:
                f.write(json.dumps(str(why)[:600])+"\n")
        return why
    p = subprocess.run(python("ravel.repair", "refusal", root, key), input=json.dumps(reply), capture_output=True, text=True, timeout=300, env=environ(program))
    if p.returncode:
        raise RuntimeError(p.stderr.strip()[-600:])
    return json.loads(p.stdout.strip().splitlines()[-1]) if chosen(root) == program else None


if __name__ == "__main__":
    given = json.load(sys.stdin)
    try:
        if sys.argv[1] == "check":
            said = accepts(sys.argv[2], *given)
        else:
            said = rehearse(sys.argv[2], **given) if sys.argv[1] == "try" else refusal(sys.argv[2], sys.argv[3], given)
    except Exception as err:
        if sys.argv[1] != "try":
            raise
        said = dict(error=words(err))
    print("\n"+json.dumps(said))

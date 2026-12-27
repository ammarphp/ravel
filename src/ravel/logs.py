"""The log of one study that a person can send to us: how RAVEL behaved, without the person's data, sign-ins or result files.

It only reads the study, and of it only study.sqlite3, driver-errors.txt, spool/KEY/, program/N/ and, with texts, what the state itself holds.
Nothing is sent. Everything that is written passes one redaction, and whatever is left out is said."""

import difflib, getpass, hashlib, importlib.metadata, io, json, os, platform, re, sqlite3, sys, tarfile, tempfile, time
from collections import Counter
from contextlib import closing
from pathlib import Path

HEX64 = re.compile(r"[0-9a-f]{64}")
# Everything is cleaned as plain text, before it is cut or becomes JSON (_json); what is JSON already is never cleaned again, which would break it.
# The boundary before a key keeps words such as "risk-based-selection" whole. A Python repr or a JSON string holds a line break as a written \n.
COLOUR = re.compile(r"(?:\x1b|\\x1b|\\u001b)\[[0-9;]*m")  # a key in colour would begin right after a letter
KEY_PAT = re.compile(r"(?:(?<![A-Za-z0-9])|(?<=\\[ntr]))(?:ya29\.[\w-]{20,}|(?:gsk_|xai-)[A-Za-z0-9]{20,}|sk-ant-[A-Za-z0-9_-]{8,}|sk-[A-Za-z0-9_-]{17,}|(?:ghp|gho|ghu|ghs|hf)_[A-Za-z0-9]{16,}|github_pat_\w{20,}"
                     r"|xox[abprs]-[A-Za-z0-9-]{10,}|AKIA[0-9A-Z]{16}|AIza[A-Za-z0-9_-]{20,}|eyJ[\w-]{10,}\.eyJ[\w-]{10,}\.[\w-]+|(?i:bearer)\s+[A-Za-z0-9._~+/=-]{12,})")
# What stands after a telling word; a quote around either side may carry backslashes, as in JSON inside a string.
_IS, _VALUE = r"""(?:\\*["'])?\s*[=:]\s*(?:\\*["'])?""", r"""(?:[^\s"'&,;\\]|\\/)"""
SET_TO = [re.compile(rf"(?i)((?:password|passwd|passphrase|secret|secret_access_key){_IS})(?!\[removed\]){_VALUE}{{3,}}"),
          re.compile(rf"(?i)((?:token|api[_-]?key){_IS})(?={_VALUE}*\d){_VALUE}{{6,}}"),
          re.compile(rf"(?i)(authorization{_IS}(?:(?:bearer|basic|token|apikey)\s+)?)(?!\[removed\]|bearer|basic){_VALUE}{{4,}}")]
IN_URL = re.compile(r"""(?:(?<=://)|(?<=:\\/\\/))[^\s/:@'"]*:[^\s/'"]+(?=@)""")  # a name and password inside an address, as of a proxy
MAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)*\.[A-Za-z]{2,}")
SECRET_NAME = re.compile(r"KEY|TOKEN|SECRET|PASS|AUTH|COOKIE|CREDENTIAL", re.I)
COMMON = {"user", "root", "home", "admin", "work", "runner", "ubuntu", "study", "trial", "guest", "test", "nobody", "ravel", "agent"}  # no names of persons
NAMES = ("role", "target", "step", "status", "id", "by")  # short words of an event
CHOICES = ("mode", "level", "review", "autonomy", "journal")  # words of the contract with a fixed set of values. Any other text can name the subject

def _d(x): return x if isinstance(x, dict) else {}
def _l(x): return x if isinstance(x, list) else []
def _num(v): return isinstance(v, (int, float)) and not isinstance(v, bool)
def _after(s, c): return round(s - c, 1) if _num(s) and _num(c) else None
def _numbers(d): return {k: v for k, v in _d(d).items() if _num(v)}
def _dec(v): return v.decode("utf-8", "replace") if isinstance(v, (bytes, bytearray)) else v
def _cut(v, n=120): return v if len(v) <= n else f"{v[:n]} … [{len(v) - n} characters left out]"
def _short(v): return v[:12] if HEX64.fullmatch(v) else _cut(v)
def _is_file(p): return p is not None and p.is_file() and not p.is_symlink()
def _is_dir(p): return p.is_dir() and not p.is_symlink()
def _jsonl(rows, clean): return "".join(_json(r, clean) + "\n" for r in rows).encode("utf-8", "replace")
def _hidden(s): return bool(_d(s.get("contract")).get("disclosure") or _d(s.get("contract")).get("confirmation"))  # as hall.hidden
def _failed(fx): return fx.get("status") in ("failed", "unknown") or _d(fx.get("receipt")).get("status") == "failed"

def _clip(t, most):
    """The beginning and the end, and how much lies between them."""
    return t if len(t) <= most else f"{t[:most // 2]}\n[{len(t) - 2 * (most // 2)} characters left out]\n{t[-(most // 2):]}"

def _effects(state):
    """The effects in the order in which they were issued."""
    rows = [(str(k), v) for k, v in _d(state.get("effects")).items() if isinstance(v, dict)]
    return sorted(rows, key=lambda kv: (kv[1].get("issued") if _num(kv[1].get("issued")) else 0, kv[0]))

def _installations(state):
    """The folders in which RAVEL and its tools are installed, by this process and by the study's own profiles."""
    found = [Path(sys.prefix).parent] if sys.prefix != sys.base_prefix else []
    for p in _d(state.get("profiles")).values():
        for word in [w for w in _l(_d(p).get("command")) if isinstance(w, str)]:
            if word.endswith("/ravel/bin/python"): found.append(Path(word).parents[2])
            elif word.endswith(".json") and Path(word).parent.name == "site": found.append(Path(word).parents[1])
        root = _d(p).get("root")
        if isinstance(root, str) and Path(root).parent.name == "tools": found.append(Path(root).parents[1])
    return [p for p in found if p.is_absolute() and len(p.parts) >= 3]

def _logins():
    """The names under which the person may stand in a path or a message."""
    names = {os.environ.get("USER"), os.environ.get("LOGNAME"), Path.home().name}
    try: names.add(getpass.getuser())
    except (OSError, KeyError, ImportError): pass
    return sorted((n for n in names if n and len(n) >= 4 and n.lower() not in COMMON), key=len, reverse=True)

def _redaction(raw_root, root, state):
    """One function that every text passes. Folders first, the longest first, then secrets, then the person's names."""
    folders = [(root, "STUDY"), (Path(os.path.abspath(raw_root)), "STUDY"), (Path.home(), "HOME"), (Path.home().resolve(), "HOME")]
    folders += [(q, "INSTALL") for p in _installations(state) for q in (p, p.resolve())]
    paths = sorted({(str(p), label) for p, label in folders if len(p.parts) >= 3 or label == "HOME" and str(p) != "/"}, key=lambda x: -len(x[0]))
    # A value of a profile's environment is removed, unless it is only a path: those are in most messages of a program.
    secrets = {v for p in _d(state.get("profiles")).values() for k, v in _d(_d(p).get("env")).items()
               if isinstance(v, str) and len(v) >= 8 and (SECRET_NAME.search(k) or not v.startswith("/"))}
    secrets |= {v for k, v in os.environ.items() if SECRET_NAME.search(k) and len(v) >= 8 and not v.startswith("/")}
    secrets = sorted(secrets | {json.dumps(v)[1:-1] for v in secrets} | {repr(v)[1:-1] for v in secrets}, key=len, reverse=True)  # as written in JSON and in Python
    names = [(re.compile(rf"(?:/[^\s/'\":,;()=]+)*?/{re.escape(n)}(?![\w-])"), re.compile(rf"(?:(?<![A-Za-z])|(?<=\\[ntr])){re.escape(n)}(?![A-Za-z])")) for n in _logins()]

    def clean(text):
        text = COLOUR.sub("", text)
        for found, label in paths: text = text.replace(found, label)
        for secret in secrets: text = text.replace(secret, "[removed]")
        text = KEY_PAT.sub("[removed]", text)
        for found in SET_TO: text = found.sub(r"\1[removed]", text)
        text = MAIL.sub("[mail address]", IN_URL.sub("[removed]", text))
        for folder, name in names: text = name.sub("USER", folder.sub("USERDIR", text))
        return text
    return clean

def _scrub(obj, clean):
    """Every string in a JSON value, keys too."""
    if isinstance(obj, str): return clean(obj)
    if isinstance(obj, (list, tuple)): return [_scrub(v, clean) for v in obj]
    if isinstance(obj, dict): return {clean(str(k)): _scrub(v, clean) for k, v in obj.items()}
    return obj

def _json(value, clean, **how):
    """The one way into a JSON file: every string is cleaned first, then written."""
    return json.dumps(_scrub(value, clean), ensure_ascii=False, default=str, **how)

def _read_db(root):
    """Open study.sqlite3 read-only and return state, event rows, and what could not be read."""
    state, events, problems, db_path = {}, [], [], root / "study.sqlite3"
    if not _is_file(db_path): return state, events, ["study.sqlite3 is missing"]
    try:
        with closing(sqlite3.connect(f"{db_path.as_uri()}?mode=ro", uri=True, timeout=5)) as db:
            row = db.execute("SELECT value FROM current").fetchone()
            state = _d(json.loads(_dec(row[0]))) if row and row[0] is not None else {}
            if not row: problems.append("the current state is missing")
            try: events = db.execute("SELECT seq, id, stamp, event, changes FROM events ORDER BY seq").fetchall()
            except sqlite3.Error as exc: problems.append(f"the events cannot be read: {exc}")
    except (sqlite3.Error, ValueError, OSError) as exc: problems.append(f"study.sqlite3 cannot be read: {exc}")
    return state, events, problems

def _version(pkg):
    """The version of the package, and a mark of the code that ran."""
    try: named = importlib.metadata.version("ravel")
    except importlib.metadata.PackageNotFoundError: named = "unknown"
    code = hashlib.sha256()
    for p in sorted(p for p in pkg.rglob("*") if p.suffix in (".py", ".md", ".json") and _is_file(p)):
        try: code.update(p.relative_to(pkg).as_posix().encode() + b"\0" + p.read_bytes())
        except OSError: pass
    return named, code.hexdigest()[:12]

def _model(profile):
    """The word after --model in the command of a profile, or of the session file that a desk profile names. Nothing else of either."""
    words = [w for w in _l(_d(profile).get("command")) if isinstance(w, str)]
    if "--model" not in words and words and words[-1].endswith(".json"):
        try: words = [w for w in _l(_d(json.loads(Path(words[-1]).read_text())).get("command")) if isinstance(w, str)]
        except (OSError, ValueError): return "not found: the session file is not where this log was written"
    at = words.index("--model") + 1 if "--model" in words else len(words)
    return words[at] if at < len(words) and re.fullmatch(r"[\w.:/@\[\]-]{1,100}", words[at]) else "not named"

def _version_doc(state, pkg, repairs, hidden, clean):
    """version.json: what ran, with which limits, and how it stands."""
    by_role = {}
    for _, fx in _effects(state):
        by_role.setdefault(str(_d(fx.get("body")).get("role", "unknown")), Counter())[str(fx.get("status", "unknown"))] += 1
    models = {str(r): n for r, n in _d(state.get("models")).items() if isinstance(n, str)}
    named, code = _version(pkg)
    holds = {t: None if hidden else _cut(clean(str(_d(h).get("reason", ""))), 600) for t, h in _d(state.get("holds")).items()}
    created = state.get("created")
    return {"ravel": named, "code": code, "python": platform.python_version(), "platform": platform.platform(), "processors": os.cpu_count(),
            "study_began": time.strftime("%Y-%m-%d %H:%M %z", time.localtime(created)) if _num(created) else None,  # the monitor writes the time of day
            "models": models, "model_names": {n: _model(_d(state.get("profiles")).get(n)) for n in sorted(set(models.values()))},
            "contract": {k: v for k, v in _d(state.get("contract")).items() if isinstance(v, (int, float, bool)) or k in CHOICES and isinstance(v, str)},
            "now": {"phase": state.get("phase"), "stopped": state.get("stopped"), "time_over": state.get("expired"), "holds": holds},
            "counts": {"effects": {r: dict(c) for r, c in sorted(by_role.items())}, "requests": len(_d(state.get("requests"))),
                       "releases": len(_l(state.get("releases"))), "repairs": repairs}}

def _did(changes, hidden, clean):
    """What the graph noted that it did on one event: who was started, what was decided."""
    try: rows = _scrub(_l(json.loads(_dec(changes))), clean) if changes else []
    except (TypeError, ValueError): return [["not readable"]]
    out = []
    for row in rows:
        if not isinstance(row, list) or not row or row[0] == "input": continue
        words = [_short(v) if isinstance(v, str) else v for v in row if isinstance(v, str) or _num(v)]
        for v in row:
            if isinstance(v, dict) and v.get("problem"):
                words.append({k: _cut(str(v.get(k, "")), 300) for k in (("state", "owner") if hidden else ("state", "owner", "problem"))})
        if len(words) > 1: out.append(words)
    return out

def _course_rows(state, events, created, hidden, clean):
    """course.jsonl: the events in order, then the effects, then every step that a plan has named."""
    rows = []
    for seq, _, stamp, raw, changes in events:
        row = {"seq": seq, "after": _after(stamp, created)}
        try: ev = _d(_scrub(json.loads(_dec(raw)), clean))
        except (TypeError, ValueError):
            rows.append(dict(row, error="this event cannot be read"))
            continue
        row["type"] = ev.get("type")
        row.update({f: _short(ev[f]) for f in NAMES if isinstance(ev.get(f), str)})
        if back := _d(ev.get("result")):
            row.update({f: _short(str(back[f])) for f in ("id", "status", "failure") if back.get(f)})
        if did := _did(changes, hidden, clean): row["did"] = did
        rows.append(row)
    for key, fx in _effects(state):
        body, receipt = _d(fx.get("body")), _d(fx.get("receipt"))
        row = {"effect": key[:12], "role": body.get("role"), "kind": body.get("kind"), "target": body.get("target"),
               "status": fx.get("status"), "issued": _after(fx.get("issued"), created), "closed": _after(fx.get("closed"), created)}
        row.update({k: receipt[k] for k in ("failure", "away") if receipt.get(k)})
        row.update({k: n for k in ("usage", "tokens") if (n := _numbers(receipt.get(k)))})
        rows.append(row)
    return rows + _step_rows(state, created)

def _step_rows(state, created):
    """One line for each step that any plan named, so that a step that never began is seen."""
    plans = [_d(state.get("plan")), *(_d(_d(r).get("plan")) for r in _l(state.get("revisions")))]
    orders = [*_l(state.get("order")), *(x for r in _l(state.get("revisions")) for x in _l(_d(r).get("order")))]
    work, rows = _d(state.get("work")), []
    for step in dict.fromkeys([*orders, *(x for p in plans for x in _d(p.get("steps"))), *work]):
        if not isinstance(step, str): continue
        began = [fx.get("issued") for _, fx in _effects(state) if _d(fx.get("body")).get("target") == step]
        row = {"step": step, "status": _d(work.get(step)).get("status", "no longer in the plan")}
        if attempts := _d(work.get(step)).get("attempts"): row["attempts"] = attempts
        rows.append(dict(row, workers_and_runs=len(began), first_began=_after(began[0], created) if began else None))
    return rows

def _refused_rows(state, created, hidden, clean):
    """refused.jsonl: every worker or run that failed, and every reply that RAVEL sent back or gave up on."""
    words = lambda v: _clip(clean(v) if isinstance(v, str) else _json(v, clean), 4000)
    rows = []
    for key, fx in _effects(state):
        if not _failed(fx): continue
        body, receipt = _d(fx.get("body")), _d(fx.get("receipt"))
        stamp = fx.get("closed") if _num(fx.get("closed")) else fx.get("issued")
        row = {"kind": "worker or run failed", "effect": key[:12], "role": body.get("role"), "target": body.get("target"),
               "after": _after(stamp, created), "failure": receipt.get("failure") or fx.get("status")}
        if receipt.get("away"): row["away"] = True
        if not hidden and (why := receipt.get("error") or fx.get("why")): row["error"] = words(why)
        rows.append(row)
    for address, req in sorted(_d(state.get("requests")).items()):
        if not isinstance(req, dict): continue
        said = [("reply sent back", n.get("invalid") or n.get("refused")) for n in _l(req.get("notes")) if isinstance(n, dict) and (n.get("invalid") or n.get("refused"))]
        said += [(kind, req[key]) for key, kind in (("failure", "reply not used"), ("closed", "not asked again")) if req.get(key)]
        for kind, why in said:
            row = {"kind": kind, "address": clean(str(address))[:60], "role": req.get("role"), "target": req.get("target")}
            rows.append(row if hidden else dict(row, reason=words(why)))
    return rows

def _error_rows(root, state, clean):
    """errors.jsonl: the errors that stopped RAVEL's own driver, then the end of what each failed worker or run wrote, and of the scheduler's error file of its job."""
    rows, spool, own = [], root / "spool", root / "driver-errors.txt"
    if _is_file(own):
        try:
            text = clean(own.read_text("utf-8", "replace"))
            rows.append({"file": "RAVEL's own driver", "characters_before": max(0, len(text) - 6000), "tail": text[-6000:]})
        except OSError as exc: rows.append({"file": "RAVEL's own driver", "unreadable": clean(str(exc))})
    for key, fx in _effects(state):
        if not _failed(fx) or not HEX64.fullmatch(key) or not _is_dir(spool): continue
        body = _d(fx.get("body"))
        for name in ("err", f"{key}.err"):
            err = spool / key / name
            if not _is_dir(spool / key) or not _is_file(err): continue
            row = {"effect": key[:12], "role": body.get("role"), "target": body.get("target"), "file": "err" if name == "err" else "the scheduler's"}
            try:
                if text := clean(err.read_text("utf-8", "replace")):
                    rows.append(dict(row, characters_before=max(0, len(text) - 3000), tail=text[-3000:]))
            except OSError as exc: rows.append(dict(row, unreadable=clean(str(exc))))
    return rows

def _monitor_rows(state, created, hidden):
    """monitor.jsonl: what the hall monitor saw and what was done about it."""
    rows = []
    for entry in _l(state.get("hall")):
        if not isinstance(entry, dict): continue
        base = {"by": entry.get("by"), "after": _after(entry.get("at"), created)}
        rows.extend(dict(base) if hidden else {**base, **item} for item in _l(entry.get("rows")) if isinstance(item, dict))
    return rows

def _repairs(root, pkg, clean):
    """repairs/N/: the changes of RAVEL's own program while the study ran, each as a patch against what ran before it, and why.

    program/N/files holds what differs, program/N/ravel the whole program N, and why.json names the one before (`former`, 0 for the installed one)."""
    files, program = {}, root / "program"
    if not _is_dir(program): return files, 0
    dirs = sorted((p for p in program.iterdir() if p.name.isdigit() and _is_dir(p)), key=lambda p: int(p.name))
    for pdir in dirs:
        n, why, changed = int(pdir.name), pdir / "why.json", pdir / "files"
        if _is_file(why):
            try:
                said = why.read_text("utf-8", "replace")
                try: files[f"repairs/{n}/why.json"] = _json(json.loads(said), clean).encode("utf-8", "replace")
                except ValueError: files[f"repairs/{n}/why.txt"] = f"The study's file is not JSON; it stands here as text.\n{clean(said)}".encode("utf-8", "replace")
            except OSError as exc: files[f"repairs/{n}/why.json"] = _json({"unreadable": str(exc)}, clean).encode("utf-8")
        if not _is_dir(changed): continue
        chunks = []
        try: former = _d(json.loads(why.read_text())).get("former", n - 1)
        except (OSError, ValueError): former = n - 1
        for new in sorted(p for p in changed.rglob("*") if _is_file(p) and "__pycache__" not in p.parts):
            rel = new.relative_to(changed)
            before = [program / str(former) / kept / rel for kept in ("ravel", "files")] if former else []
            base = next((p for p in before if _is_file(p)), pkg / rel)
            try:
                old = base.read_text("utf-8", "replace").splitlines(keepends=True) if _is_file(base) else []
                lines = difflib.unified_diff(old, new.read_text("utf-8", "replace").splitlines(keepends=True), fromfile=f"a/{rel.as_posix()}", tofile=f"b/{rel.as_posix()}")
                chunks.append("".join(x if x.endswith("\n") else x + "\n\\ No newline at end of file\n" for x in lines))
            except OSError as exc: chunks.append(f"# {rel.as_posix()} cannot be read: {exc}\n")
        files[f"repairs/{n}/change.patch"] = clean("".join(chunks)).encode("utf-8")
    return files, len(dirs)

def _texts(state, clean):
    """texts/: the request, the plans, the workers' replies and the programs that ran. Not what the workers were given to read."""
    out = {}
    def put(name, value):
        text = clean(value) if isinstance(value, str) else _json(value, clean, indent=1)
        if name.endswith(".json") and len(text) > 200000:
            name, text = name + ".txt", "Too long to stand here whole: its middle is left out, so it is text and no JSON.\n" + _clip(text, 200000)
        out[f"texts/{name}"] = _clip(text, 200100).encode("utf-8", "replace")
    safe = lambda *words: re.sub(r"[^\w.-]+", "-", "-".join(str(w) for w in words))[:100]
    put("request.txt", str(_d(state.get("contract")).get("question", "")))
    put("plans.json", {"in force": state.get("plan"), "drafts and revisions": state.get("revisions")})
    for n, (address, req) in enumerate(sorted(_d(state.get("requests")).items()), 1):
        if not isinstance(req, dict): continue
        sent_back = [_d(r).get("reply") for r in _l(req.get("rejected"))]
        if req.get("reply") is None and not sent_back: continue
        put(f"replies/{safe(f'{n:03}', req.get('role'), req.get('target'))}.json", {"address": address, "reply": req.get("reply"), "sent_back_before": sent_back})
    seen = set()
    for key, fx in _effects(state):
        body = _d(fx.get("body"))
        code = _d(body.get("op")).get("program")
        if body.get("kind") != "run" or not isinstance(code, str) or code in seen: continue
        seen.add(code)
        put(f"programs/{safe(body.get('role'), body.get('target'), key[:12])}.py", code)
    return out

def _readme(hidden, texts, problems):
    """README.txt, at most 15 lines."""
    lines = ["RAVEL study log, for the people who develop RAVEL. RAVEL has sent nothing: read it, then send it yourself if you choose to.",
             f"Written: {time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())}. Times inside are seconds after the study began.",
             "version.json: what ran. course.jsonl: events, workers and runs, steps. refused.jsonl: what failed or was sent back.",
             "errors.jsonl: ends of error output. monitor.jsonl: the hall monitor. repairs/: changes made to RAVEL during the study.",
             "Of this study data are still closed to its workers: it holds the course and the counts only, and no text of any message." if hidden else
             "texts/: the request, the plans, the workers' replies and programs." if texts else "Without texts: the request, plans, replies and programs are not in it.",
             "Not in it: sign-ins, keys, environment variables, supplied files, event files, result files, what workers were given to read.",
             "Folders are shown as STUDY, INSTALL, HOME or USERDIR, the login name as USER. Keys that look like keys are removed.",
             "Error messages and reports are quoted as they are: they can name the subject, quote numbers and lines of your files."]
    if problems: lines.append(f"Could not be read: {_cut('; '.join(problems), 300)}".replace("\n", " "))
    return ("\n".join(lines) + "\n").encode("utf-8")

def _write_tar(out, files):
    """Whole or not at all, and readable by its owner only."""
    out.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(dir=out.parent, prefix=f".{out.name}.", suffix=".part")
    os.close(fd)
    try:
        with tarfile.open(tmp_name, "w:gz") as tar:
            for rel, data in sorted(files.items()):
                info = tarfile.TarInfo(name=f"ravel-log/{rel}")
                info.size, info.mode, info.uid, info.gid, info.uname, info.gname, info.mtime = len(data), 0o600, 0, 0, "", "", int(time.time())
                tar.addfile(info, io.BytesIO(data))
        os.replace(tmp_name, out)
    except BaseException:
        if os.path.exists(tmp_name): os.unlink(tmp_name)
        raise

def pack(root, out, *, texts=False) -> Path:
    """Pack the log of the study in the folder `root` into the archive `out`."""
    raw_root, root, out = Path(root), Path(root).resolve(), Path(out)
    # The installed package, also where this module is itself a changed copy: the repairs are compared with what was installed.
    pkg = Path(getattr(sys.modules.get(__package__ or ""), "__file__", None) or __file__).resolve().parent
    state, events, problems = _read_db(root)
    hidden, created, clean = _hidden(state), state.get("created"), _redaction(raw_root, root, state)
    repairs, count = _repairs(root, pkg, clean)
    files = {"README.txt": _readme(hidden, texts, [clean(p) for p in problems]),
             "version.json": (_json(_version_doc(state, pkg, count, hidden, clean), clean, indent=1) + "\n").encode("utf-8", "replace"),
             "course.jsonl": _jsonl(_course_rows(state, events, created, hidden, clean), clean),
             "refused.jsonl": _jsonl(_refused_rows(state, created, hidden, clean), clean),
             "monitor.jsonl": _jsonl(_monitor_rows(state, created, hidden), clean)}
    if not hidden:  # a reason for a change quotes what was seen, so the changes stay behind too while data are closed
        files.update(repairs)
        files["errors.jsonl"] = _jsonl(_error_rows(root, state, clean), clean)
        if texts: files.update(_texts(state, clean))
    _write_tar(out, files)
    return out

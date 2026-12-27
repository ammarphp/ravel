"""One durable writer per study. Immutable bytes outside the short transaction."""

import hashlib
import io
import json
import os
import sqlite3
import tempfile
import time
from contextlib import closing, contextmanager
from pathlib import Path


def encode(x):
    return json.dumps(x, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def digest(x):
    return hashlib.sha256(encode(x)).hexdigest()


def file_hash(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def tail(path, most=1500):
    """The end of a file. Of a log it can be a small part."""
    with path.open("rb") if path and path.is_file() else io.BytesIO() as f:
        f.seek(max(0, f.seek(0, 2)-most))
        return f.read(most).decode(errors="replace").strip()


HOST = {"wake", "receipt", "unknown", "hall", "retry", "redirect", "start", "supply", "typeset"}  # what its driver tells a study by itself. Everything else is a person's word
FRAMED = {"deliverables", "sources", "figures", "literature", "reader", "methods", "expertise", "mode", "question"}  # the reading of a request writes these, before there is a plan and when a person has added something


class Broken(Exception):
    """A changed program did what no change of RAVEL may bring about. The study goes back to the program before it (repair)."""


class Rejected(Exception):
    """An uncommitted reply needs comparison with the preceding program."""


def turned_down(s, key):
    """A reply that the graph took in and sent back or closed. A run and the coordinator open no request, so theirs is none."""
    return any(r.get("actor") == key and (r.get("failure") or r.get("closed")) or any(x.get("actor") == key for x in r.get("rejected", [])) for r in s["requests"].values())


def sync(directory):
    fd = os.open(directory, os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def place(path, chunks, key=None):
    """Atomic create, or False if the file is there. With a key the content must have that hash, and nobody writes to it again."""
    fd, temp = tempfile.mkstemp(dir=path.parent)
    try:
        h = hashlib.sha256()
        with os.fdopen(fd, "wb") as f:
            for block in chunks:
                h.update(block)
                f.write(block)
            f.flush()
            os.fsync(f.fileno())
        if key:
            if h.hexdigest() != key:
                raise ValueError("source changed while importing")
            os.chmod(temp, 0o400)
        os.link(temp, path)
        sync(path.parent)
        return True
    except FileExistsError:
        return False
    finally:
        os.unlink(temp)


def once(path, value):
    """The same content may come twice, as from two workers returning the same receipt. Another one is refused."""
    raw = encode(value)
    if not place(path, (raw,)) and path.read_bytes() != raw:
        raise ValueError(f"conflicting receipt {path.name}")


class Archive:
    def __init__(self, root):
        self.root = Path(root).resolve()
        self.objects = self.root / "objects"
        self.objects.mkdir(parents=True, exist_ok=True, mode=0o700)
        self.db = self.root / "study.sqlite3"
        self.drives, self.broken = False, None  # used by the driver of a study, and what its changed program broke

    def put(self, value):
        with io.BytesIO(value) if isinstance(value, bytes) else value.open("rb") as f:
            key = hashlib.file_digest(f, "sha256").hexdigest()
            if not (self.objects/key).exists():
                f.seek(0)
                place(self.objects/key, iter(lambda: f.read(2**20), b""), key)
        return self.get(key).name

    def get(self, key):
        if len(key) != 64 or any(c not in "0123456789abcdef" for c in key):
            raise ValueError("bad object identifier")
        p = self.objects / key
        if p.is_symlink() or not p.is_file() or file_hash(p) != key:
            raise ValueError(f"missing or corrupt object {key}")
        return p

    def read(self, key, limit=2**25):
        p = self.get(key)
        if p.stat().st_size > limit:
            raise ValueError("structured report too large, attach data separately")
        # A report must survive the same encoding as the journal. NaN and Infinity, as programs write them, stand for a number that
        # does not exist, as null does. Python also accepts 1e500 here, which would otherwise abort the whole turn.
        record = json.loads(p.read_bytes(), parse_constant=lambda _: None)
        encode(record)
        return record

    def glance(self, key, limit=2**20):
        """What a JSON file holds, or nothing if it is too large to quote from or no strict JSON. For a view that must not fail."""
        try:
            return self.read(key, limit)
        except (ValueError, OSError):
            return {}

    def state(self):
        if not self.db.exists():
            return {}
        with closing(sqlite3.connect(self.db, timeout=30)) as db:
            if not db.execute("SELECT 1 FROM sqlite_master WHERE name='current'").fetchone():
                return {}
            row = db.execute("SELECT value FROM current").fetchone()
            return json.loads(row[0]) if row else {}

    def history(self, after=0):
        with closing(sqlite3.connect(self.db, timeout=30)) as db:
            for n, key, stamp, event, changes in db.execute(
                "SELECT * FROM events WHERE seq>? ORDER BY seq", (after,)
            ):
                yield dict(seq=n, id=key, time=stamp, event=json.loads(event), changes=json.loads(changes))

    @contextmanager
    def _writer(self):
        with closing(sqlite3.connect(self.db, timeout=30)) as db, db:
            db.execute("PRAGMA synchronous=FULL")
            db.execute("BEGIN IMMEDIATE")
            yield db

    @contextmanager
    def handoff(self):
        """Only the transfer itself is atomic with withdrawals. Never hold this while computing."""
        with self._writer() as db:
            yield json.loads(db.execute("SELECT value FROM current").fetchone()[0])

    def broken_by(self, was, s, event):
        """What holds under any changed program: only a person changes the contract, the tools, the models and who may see held-back data. An answer goes out with its
        judge's word and as it was read back. And no calculator is handed what the other one made for the same step."""
        own, effects = event["type"] in HOST and "runtime" not in event, s["effects"]
        if self.drives and not own:
            return f"the driver gave the study a person's word: {event['type']}"
        free = FRAMED if was["phase"] in {"asked", "collecting"} else {"deliverables", "reader"} if s.get("refused") != was.get("refused") else set()
        frame = s.get("frame") or {}
        if free is FRAMED and frame.get("time") != (was.get("frame") or {}).get("time") and not frame.get("given", {}).get("timed"):
            free = free | {"deadline"}  # intake.pace recognized a time in the person's own question
        held = lambda s: {k: v for k, v in s["contract"].items() if k not in free} | {k: s.get(k) for k in ("profiles", "models", "custodian", "grants", "access", "confirmation_grant")}
        old, new = held(was), held(s)
        if own and (moved := sorted(k for k in old.keys() | new.keys() if k not in new or k not in old or encode(new[k]) != encode(old[k]))):
            return f"{', '.join(moved)} of the study changed without a person's word"
        if own and (s["calls"] < was["calls"] or any(effects.get(k, {}).get("body") != fx["body"] or effects[k].get("due") != fx.get("due") for k, fx in was["effects"].items())):
            return "a spent call or issued order changed"
        if s.get("selected") and not any(x["id"] == s["selected"]["id"] and x["files"] == s["selected"]["files"] for x in s["releases"]):
            return "selection differs from the release"
        for x in s["releases"][len(was["releases"]):]:
            judge, reader = (effects.get(k, {}) for k in ((x.get("decision") or {}).get("actor"), x.get("reader")))
            basis = x.get("id")
            if s["contract"]["level"] != "inspection":
                if judge.get("actor") not in {"adjudicator", "meta"} or judge["status"] != "returned":
                    return "an answer went out without its judge's word"
                verdict = x["decision"]
                staged = (was.get("candidate") or {}).get("decision") or {}
                # A new ruling can select the same bytes again without commissioning a second readback.
                prior = next((p for p in was["releases"] if p["reader"] == x["reader"] and p["files"] == x["files"]
                              and digest([p["id"], verdict["address"]]) == x["id"]), None) if verdict["decision"].get("earlier") else None
                if prior:
                    basis = prior["id"]
                fresh = prior and event.get("result", {}).get("id") == verdict["actor"]
                if (not verdict["address"].startswith("decision/") or judge["body"]["target"] != "release"
                        or not fresh and (staged.get("actor") != verdict["actor"] or staged.get("address") != verdict["address"])
                        or not any(v["actor"] == verdict["actor"] and v["address"] == verdict["address"]
                                   and v["decision"]["action"] == "proceed" for v in (s if fresh else was)["reviews"])
                        or verdict["decision"]["action"] != "proceed"):
                    return "the judge did not accept this answer"
            if (reader.get("status") != "returned" or reader["body"]["kind"] != "delivery" or reader["body"]["basis"] != basis
                    or reader["body"]["inputs"] != x["files"] or self.read(reader["receipt"]["outputs"]["receipt.json"]) != x.get("receipt")):
                return "an answer went out that was not read back"
        other = {"producer": "independent", "independent": "producer"}
        for b in (effects[k]["body"] for k in effects.keys() - was["effects"].keys()):
            if b["role"] in other:
                theirs, free = set(), {*s["ports"].values()}  # the same content can also come from another step, or from its own hand
                for fx in effects.values():
                    (theirs if (fx["body"]["role"], fx["body"]["target"]) == (other[b["role"]], b["target"]) else free).update(fx.get("receipt", {}).get("outputs", {}).values())
                request = json.dumps(b["inputs"])+(self.get(b["prompt"]).read_text() if b.get("prompt") else "")
                if any(h in request for h in theirs - free):
                    return f"the {b['role']} of {b['target']} was handed what the {other[b['role']]} made for the same step"
        from .bindings import PAPER, SPARED
        # Count new commissions independently of the changed driver's counter (bridge.solicit).
        new = effects.keys() - was["effects"].keys()
        addresses = {k: a for a, row in s["requests"].items() for k in row.get("turns", ()) if k in new}
        paid = sum(effects[k]["body"]["kind"] == "actor" and not addresses.get(k, "").startswith(
            ("steer/", "numbers/", "delivery/", "paper/", "closing/", "reading/")) for k in new)
        if spared := s.get("spared", 0) - was.get("spared", 0):  # the critic and the judge of a first answer, when no reply is left (bridge.used_up)
            reviews = sum(a.startswith({"critic": "result/", "adjudicator": "decision/", "meta": "decision/"}.get(b["role"], ())) for k, a in addresses.items() if (b := effects[k]["body"])["kind"] == "actor" and b["target"] == "release")
            if not 0 < spared <= reviews or s["spared"] > SPARED or was["releases"] or s["calls"] < s["contract"]["model_calls"]:
                return "more replies than the study allows beyond their number"
            paid -= spared
        extra = s["calls"] - s["contract"]["model_calls"]
        paper = sum(len(r["turns"]) for a, r in s["requests"].items() if a.startswith("paper/"))
        if (s["calls"] != was["calls"] + paid or paper + max(0, extra) > PAPER
                or paid and extra > 0 and (not (s.get("paper") or {}).get("reopened") or paper + extra > PAPER-2)):
            return "model calls exceed the study or paper allowance, or are unaccounted for"
        if deadline := s["contract"]["deadline"]:
            for k in new:
                fx, candidate = effects[k], s.get("candidate") or {}
                # bridge.until reserves five minutes for the final readback, even at expiry.
                delivery = fx["body"]["kind"] == "delivery" and candidate.get("reader") == k and candidate["id"] == fx["body"]["basis"]
                if fx["due"] > (max(deadline, fx["issued"]+300) if delivery else deadline):
                    return "order outlasts the study deadline"
        return ""

    def apply(self, graph, event, key=None, expected=None, *, compared=False):
        """Commit an input and all intent changes together. Never execute tools here."""
        raw = encode(event)
        key = key or digest(event)
        with self._writer() as db:
            db.execute("CREATE TABLE IF NOT EXISTS current(value BLOB)")
            db.execute("CREATE TABLE IF NOT EXISTS events(seq INTEGER PRIMARY KEY, id TEXT UNIQUE,"
                       " stamp REAL, event BLOB, changes BLOB)")
            prior = db.execute("SELECT value FROM current").fetchone()
            state = json.loads(prior[0]) if prior else {}
            seen = db.execute("SELECT event FROM events WHERE id=?", (key,)).fetchone()
            if seen:
                if seen[0] != raw:
                    raise ValueError("different events reused an id")
                return state, []
            if expected is not None and expected != state.get("seq", 0):
                raise ValueError("stale study view")
            now = time.time()
            turn = graph.invoke(dict(state=state, event=event, now=now, log=[], issued=[]),
                                {"recursion_limit": 1000})
            state = turn["state"]
            if os.getenv("RAVEL_CHANGED") and prior and (why := self.broken_by(json.loads(prior[0]), state, event)):
                self.broken = Broken(why)
                raise self.broken
            if self.drives and os.getenv("RAVEL_CHANGED") and not compared and event["type"] == "receipt" and event["result"]["status"] == "returned":
                if turned_down(state, event["result"]["id"]):
                    raise Rejected(json.loads(prior[0]))
            state["seq"] = state.get("seq", 0) + 1
            db.execute("INSERT INTO events VALUES(?,?,?,?,?)", (state["seq"], key, now, raw, encode(turn["log"])))
            db.execute("DELETE FROM current")
            db.execute("INSERT INTO current VALUES(?)", (encode(state),))
            return state, turn["issued"]

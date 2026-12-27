"""Durable driver. Only the graph emits work. This module transports it and returns receipts."""

import json, os, re, shutil, signal, socket, subprocess, sys, tempfile, threading, time, uuid
from concurrent.futures import wait, FIRST_COMPLETED
from contextlib import suppress
from itertools import count
from pathlib import Path

from . import delivery, events, hall, intake, lookup, page, paper, papers, press, repair, sites, travel, workflow
from .archive import Archive, Broken, Rejected, encode, once, place, sync, tail, file_hash
from .bindings import status, handing, holds, authority, provisional as snapshot, unaccepted, by_author
from .graph import compile_graph, ENDS
from .spec import Name
from .logs import pack as pack_log
import traceback


def _settings(config):
    """The site file. A recorded run may read what the person's notes show, as every session may."""
    from .desk import noted
    settings, (_, data) = json.loads(Path(config).read_text()), noted(config)
    for p in settings["profiles"].values():
        if "mounts" in p:
            p["mounts"] += data
    return settings


def at_place(path, files):
    try:
        return file_hash(path) == files.get(path.name)
    except OSError:
        return False


def idle(s, key, body):
    """Nobody will use this work: the step that a program, or the session writing it, works for was replaced, left the plan or has another run by now."""
    if body["kind"] == "run":  # a changed plan can keep the run of whom it tells nothing new (bindings.keep_begun)
        return by_author(s["work"].get(body["target"], {"arms": {}}))["arms"].get(body["role"], {}).get("id") != key  # one that goes on beside a standing result is wanted
    row = next((r for a, r in s["requests"].items() if a.startswith("code/") and r.get("waiting") == key), {})
    return bool(row) and s["work"].get(row["target"], {}).get("basis") != row["basis"]


def logged(run):
    """Wherever a study rests or ends, also when our own program stops it, it leaves its log."""
    from functools import wraps
    @wraps(run)
    def and_log(self, *args, **kwargs):
        error = None
        try:
            return run(self, *args, **kwargs)
        except Exception as err:
            error = err
            raise
        finally:
            self.log(error)
    return and_log


class Study:
    def __init__(self, root, *, deliver=()):
        self.destinations = tuple(Path(p).absolute() for p in deliver)
        self.store = Archive(root)
        self.graph = compile_graph(self.store)
        self.copied = {}
        self.gate, self.mends, self.doing, self.wrong = threading.Lock(), False, None, None  # for a change of RAVEL's program (repair): nobody is sent during it,
        self.checked = self.compared = 0  # whether this driver may change it, the event it takes in and the one that went wrong, and when it was looked at last
        self.looking, self.calls = threading.RLock(), None  # for the hall monitor: one look at a time, what calls for one at once,
        self.known = set()  # and what has called already
        self.dispatching, self.again = set(), ()  # again: see repair.finish
        self.asked, self.over = {}, set()  # batch jobs of workers on other machines: when the scheduler was last asked, and which ended
        self.released = 0  # releases that the log has seen

    def state(self):
        return self.store.state()

    def event(self, action, *, token=None, version=None, **fields):
        ev = {"type": action, **fields}
        # One fresh signal can reassess a changing deadline. Receipts themselves are idempotent.
        key = token or (None if action in {"open", "receipt"} else uuid.uuid4().hex)
        if not self.copied and self.destinations:  # noted before any release, so that a restart after a crash knows them
            self.copied = self._places()
            self._note()
        self.doing = ev
        try:
            s, issued = self.store.apply(self.graph, ev, key, version)
        except Rejected as failure:
            prior = failure.args[0]
            if repair.accepted_before(self.store.root, prior, ev["result"]):
                raise Broken("the previous program accepts this reply") from None
            s, issued = self.store.apply(self.graph, ev, key, prior["seq"], compared=True)
        self.doing = None
        self.deliver(s)
        if len(s.get("releases") or ()) > self.released:
            self.released = len(s["releases"])
            self.log()
        return s, issued

    def log(self, error=None):
        """Where the study asks for it, the log a tester can send is written anew. An error that stops our own driver is kept for it. Nothing stops over it."""
        try:
            if self.state().get("contract", {}).get("logs"):
                if error and not getattr(error, "noted", False):  # once, although it leaves through drive and finish
                    error.noted = True
                    with (self.store.root/"driver-errors.txt").open("a") as f:
                        f.write(time.strftime("%Y-%m-%d %H:%M %z\n")+"".join(traceback.format_exception(error)))
                pack_log(self.store.root, self.store.root/"ravel-log.tar.gz")
        except Exception as err:
            print(f"The log could not be written: {' '.join(str(err).split())[:300]}. The study goes on.", file=sys.stderr, flush=True)

    def _places(self):
        """The places the person named last, each with what became of its copy. A restart and other processes know them from the record."""
        try:
            old = {p: x for p, x in json.loads((self.store.root/"copies.json").read_bytes()).items() if Path(p).is_absolute()}  # an older record can hold places that were relative to its start
        except (OSError, ValueError):
            old = {}
        return {p: self.copied.get(p) or old.get(p, "") for p in map(str, self.destinations or old)}

    def _note(self):
        try:
            with tempfile.TemporaryDirectory(dir=self.store.root) as tmp:
                (Path(tmp)/"copies.json").write_bytes(encode(self.copied))
                (Path(tmp)/"copies.json").replace(self.store.root/"copies.json")
        except OSError as err:
            print(f"The places for the copies could not be written down: {err}. The study goes on.", file=sys.stderr, flush=True)

    def deliver(self, s):
        """Copy the released files to the places the person named and read each copy back. One that fails, or is damaged later, is made again at the next event."""
        files, before = (s.get("selected") or {}).get("files"), dict(self.copied)
        for p in self._places() if files else ():
            target = Path(p)
            try:
                if not at_place(target, files):
                    self._copy(target, provisional=False, named=True)
                    if not at_place(target, files):
                        raise OSError("the copy there reads back differently")
                self.copied[p] = files[target.name]
            except Exception as err:  # whatever it is, the study and its accepted files are safe here
                self.copied[p] = f"{type(err).__name__}: {err}"
                if self.copied[p] != before.get(p):
                    print(f"The copy to {target} failed: {err}. The study goes on and tries it again.", file=sys.stderr, flush=True)
        if self.copied != before:
            self._note()

    def view(self):
        """The state as it is told. A named copy that is not at its place is named, so that nobody hears delivered too early."""
        s = self.state()
        s = dict(s, aside=used) if (used := hall.tokens(self.store.root)) else s
        s = dict(s, silent=silent) if s and (silent := hall.unanswered(self.store.root, s)) else s
        s = dict(s, queued=waits) if s and (waits := hall.queued(self.store.root, s)) else s
        files = (s.get("selected") or {}).get("files")
        wrong = {p: x if ": " in x else "the file there is missing or changed" for p, x in self._places().items() if not at_place(Path(p), files)} if files else {}
        return dict(s, uncopied=f"the copy to {', '.join(wrong)} failed ({'. '.join(dict.fromkeys(wrong.values()))})") if wrong else s

    def refusal(self, key, answer):
        """Why would the study refuse this answer? Its author can still correct it. Nothing is recorded."""
        s = self.state()
        result = dict(id=key, status="returned", mounted=s["effects"][key]["body"]["inputs"],
                      outputs={"reply.json": self.store.put(encode(answer))})
        s = self.graph.invoke(dict(state=s, event=dict(type="receipt", result=result), now=time.time(), log=[], issued=[]),
                              {"recursion_limit": 1000})["state"]
        return next((r["failure"] for r in s["requests"].values() if r.get("actor") == key and r.get("failure")), None)

    def open(self, path, config):
        path = Path(path)
        record = json.loads(path.read_text())
        settings = _settings(config)
        # A source is a path, or a path with the text that describes it, such as a figure's caption.
        rows = {n: v if isinstance(v, dict) else dict(file=v, text=v) for n, v in record["contract"].get("sources", {}).items()}
        ports = {n: self.store.put((path.parent / v["file"]).resolve(strict=True)) for n, v in rows.items()}
        site = {} if settings.get("study", {}).get("repairs", True) else dict(repairs=False)
        return self.event("open", contract=dict(record["contract"], sources={n: v["text"] for n, v in rows.items()}, **site),
                          plan=record.get("plan"), ports=ports, profiles=settings["profiles"],
                          models=settings.get("models", {}), custodian=settings.get("custodian"))

    def ask(self, question, config, files=(), *, checkins=None, paper=True, hours=None, early=True, logs=None):
        """Start from one request. The site file says which tools and how much work a study may use."""
        if paper:
            press.ready()
        settings = _settings(config)
        site = {k: v for k, v in settings["study"].items() if k != "hours"}
        if limit := hours or settings["study"].get("hours"):  # a time the person names goes before the site's
            site["deadline"] = int(time.time()+3600*limit)
        if logs is not None:  # the person's word goes before the site's
            site["logs"] = logs
        if checkins is not None:
            site["autonomy"] = "assisted" if checkins else "autonomous"
        named = [Path(f).name for f in files]
        # A study knows each file by its name alone, as a role, a step and the delivery do. Say so before anything is written.
        for n in named:
            if named.count(n) > 1 or not re.fullmatch(Name.__metadata__[0].pattern, n):
                raise ValueError(f"two files are called {n!r}. Rename one" if named.count(n) > 1 else f"{n!r} cannot be the name of a file in a study. "
                                 "Rename it with letters, digits, '.', '_' and '-' only, beginning with a letter or digit")
        if not self.destinations and (patterns := os.getenv("RAVEL_DELIVER_INPUTS")):
            self.destinations = tuple(Path(f).absolute() for f in files if any(Path(f).match(p) for p in json.loads(patterns)))
        files = {Path(f).name: Path(f).resolve(strict=True) for f in files}
        reader = dict(tool=site.pop("reader", site["tools"][0]), program=Path(__file__).with_name("reader.py").read_text(),
                      args=list(intake.ANSWER), outputs=["receipt.json"], seconds=600)
        contract = dict(site, question=question, paper=paper, early=early, deliverables=intake.ANSWER, reader=reader, sources={n: "Supplied with the request" for n in files},
                        figures=[n for n in files if n.endswith(".png")], literature=[n for n in files if n.endswith(intake.READABLE)])
        return self.event("open", ask=True, timed=bool(hours), contract=contract, ports={n: self.store.put(p) for n, p in files.items()},
                          profiles=settings["profiles"], models=settings["models"], custodian=settings.get("custodian"))

    def collect(self):
        """Fetch the sources intake named. The bytes and the caption come from the publisher, never from the model."""
        found, failed, kept, s = {}, {}, {}, self.state()
        for name, address in s["wanted"].items():
            try:
                data, text = papers.fetch(address, name, kept, s["contract"].get("hosts", ()), s["contract"].get("download_mb", 60))
                found[name] = dict(file=self.store.put(data), text=text)
            except (OSError, ValueError, EOFError, subprocess.SubprocessError) as err:
                failed[name] = f"{address}: {err}"[:600]
        public, c = {}, s["contract"]
        for n, number in enumerate(s["frame"].get("look", ())):
            try:  # those that the question names come first, then its sources in their order
                got = lookup.lay(number, c["question"], [p["means"] for p in s["frame"]["now"]["parts"]], c.get("hosts", ()), n, c.get("download_mb", 60)*10**6, kept) or dict(rows=[], files={})
            except Exception as err:  # a page of the web can hold anything, and no study may end on it
                name, words = f"public-{re.sub(r'[^A-Za-z0-9.-]', '-', number)}.md", f"RAVEL could not look up what is public beside {number}: {str(err)[:300]}. Look yourself: find-analysis {number}"
                got = dict(rows=[], files={name: (words.encode(), words)})
            public[number] = dict(rows=got["rows"], files={k: dict(file=self.store.put(data), text=words) for k, (data, words) in got["files"].items()})
        return self.event("supply", found=found, failed=failed, public=public)

    def typeset(self):
        """Set the paper. A wrong reference, a wrong quotation or a LaTeX error goes back to the writer."""
        try:
            made = dict(made=paper.produce(self.store, self.state()))
        except (OSError, ValueError, subprocess.SubprocessError) as err:
            made = dict(error=str(err)[:1500])
        return self.event("typeset", **made)

    def _dispatch(self, key, fx, profile):
        directory = self.store.root / "spool" / key
        directory.mkdir(parents=True, exist_ok=True, mode=0o700)
        once(directory / "intent.json", dict(body=fx["body"], due=fx["due"]))
        # An atomic issue mark closes the crash gap between a transaction and a provider.
        # Losing the worker after this point requires a receipt or external proof of retirement.
        with self.gate:
            if not place(directory/"sent", (f"{socket.gethostname()} {os.getpid()} {time.time()} {os.getenv('SLURM_JOB_ID', '')}".encode(),)):
                return
            self.dispatching.add(key)
        argv = [sys.executable,"-IB","-m","ravel.engine",str(self.store.root),key]
        if site := profile.get("site"):
            options, along = profile.get("options"), {}
            if sites.travels(site, options):
                argv[-3:], along = ["ravel.travel", key], dict(files=travel.pack(self.store, key), seconds=fx["body"]["seconds"]+600)
            for n in count():  # a scheduler that is away gets the job when it is back. Its key marks one that was taken without a word
                try:
                    found = sites.lookup(site,key,directory)
                    if found and not n:
                        raise RuntimeError("scheduler already has this key")
                    job = found[0] if found else sites.submit(site,key,argv,directory,options=options,**along)
                    break
                except sites.Away:
                    s = self.state()
                    if s["stopped"] or s["expired"] or idle(s, key, fx["body"]):
                        raise
                    time.sleep(min(300, 15*2**min(n, 5)))
            once(directory/"provider.json",dict(site=site, job=job))
        else:
            try:  # the worker ends its calculation at the limit itself, and may then need minutes to store large files
                subprocess.run(argv, cwd=directory, check=True, timeout=max(1,fx["due"]-time.time()+600))
            except subprocess.SubprocessError as err:
                if not (directory/"receipt.json").exists():
                    self._over(key, f"the worker ended without a receipt ({type(err).__name__})")

    def _over(self, key, why, away=False):
        """The worker is provably gone and left no receipt. Say so in its place, so that the run can be tried again. If the batch job of an
        earlier host took it along, that was no attempt of its own, see bindings.repeated."""
        with suppress(ValueError):  # a shared disk can show the receipt of a job half a minute late: that one stands
            once(self.store.root/"spool"/key/"receipt.json", dict(id=key, status="failed", outputs={}, failure="environment", error=why, **({"away": True} if away else {})))

    def _home(self, key, job, how):
        """Take in what a job brought back from a machine that does not see this folder. A slow disk may show it late, so the second look decides."""
        for wait in (0, 20):
            time.sleep(wait)
            if not (lost := travel.home(self.store, key)):
                return
        self._over(key, f"the scheduler ended job {job} ({how}) and {lost}{self._words(key)}")

    def _words(self, key):
        """The end of the error file that the scheduler keeps for a job: a program that is not there, the limit of its memory or of its time."""
        said = tail(self.store.root/"spool"/key/f"{key}.err", 300)
        return f". Its error file ends: {said}" if said else ""

    def _gone(self, key):
        """Why this worker can no longer answer. On this machine it carries the key in its command. On another one the batch job it ran in is
        over by the scheduler's own word, asked once a minute at most. In any doubt it is still at work."""
        d, why = self.store.root/"spool"/key, "the worker on this machine is gone and left no receipt"
        try:
            starter = job = None
            if (d/"identity.json").exists():
                began = json.loads((d/"identity.json").read_bytes())
                machine, job = began["host"], began.get("job")
            else:  # it never began. Whoever sent it may be about to start it
                machine, starter, _, *jobs = (d/"sent").read_text().split()
                job = jobs[0] if jobs else None
            if machine != socket.gethostname():
                if job and job not in self.over and time.time() > self.asked.get(job, 0) + 60:
                    try:
                        self.over |= {job} if sites.ended(job) else set()
                    finally:
                        self.asked[job] = time.time()  # a scheduler that answers slowly is asked once for all its workers
                if job not in self.over:
                    return None
                why = f"batch job {job} on {machine}, in which this worker ran, is over, and it left no receipt"
            elif not Path("/proc/self/cmdline").read_bytes() or (starter and Path("/proc", starter).exists()
                    and not (self.mends and starter == str(os.getpid()) and key not in self.dispatching)):
                return None
        except (OSError, RuntimeError, ValueError, KeyError, subprocess.SubprocessError):
            return None
        for p in Path("/proc").glob("[0-9]*/cmdline"):
            with suppress(OSError):  # it ended meanwhile
                if key.encode() in p.read_bytes():
                    return None
        return None if (d/"receipt.json").exists() else (why, bool(job) and job != os.getenv("SLURM_JOB_ID"))  # its last act may have been its receipt

    def _end(self, key):
        """Stop the program or the session of a worker on this machine. Its receipt says how it ended."""
        with suppress(OSError, ValueError):  # it has not begun, or is storing its files
            worker = json.loads((self.store.root/"spool"/key/"identity.json").read_bytes())
            for child in Path(f"/proc/{worker['pid']}/task/{worker['pid']}/children").read_text().split() if worker["host"] == socket.gethostname() else ():
                os.killpg(int(child), signal.SIGKILL)

    def study(self):
        if s := self.state():
            return s
        raise ValueError("no study in this workspace")

    @logged
    def drive(self, *, poll=2.0, wait_for_jobs=True):
        """Reconcile even on shutdown. Commit one receipt as soon as it arrives."""
        s = self.study()
        writers = [f.get("issued", 0) for f in s["effects"].values() if f["status"] == "issued" and f["body"]["role"] in hall.AUTHORS_OF_PLANS]
        if writers:
            for key, fx in s["effects"].items():
                if fx["status"] == "returned" and fx.get("closed", 0) >= min(writers) and (fx["body"]["kind"] == "run" or fx["body"]["role"] == "evaluator"):
                    try:
                        hall.arrived(self, s, key)
                    except Exception as err:
                        print(f"What came back of {fx['body']['target']} could not be laid before the planner: {err!r}. The study goes on.", file=sys.stderr, flush=True)
        # A question or an accepted answer the graph let through beside busy programs must not wait here until one of them ends.
        with hall.watching(self), repair.Places(self, 2*s["contract"]["parallel"]) as runs, repair.Places(self, max(1, s["contract"]["model_calls"])) as turns:
            futures, terminal, cancelled, queue, kept = {}, {}, set(), {}, {}
            repair.switch(self)
            s, _ = self.event("wake")
            while True:
                repair.switch(self)
                if s["phase"] in {"collecting", "setting"} and not s["stopped"] and not s["expired"]:
                    s, _ = self.collect() if s["phase"] == "collecting" else self.typeset()
                    continue
                watching, changed = False, False
                for key, fx in s["effects"].items():
                    if fx["status"] not in {"issued","unknown"}:
                        continue
                    if key in kept and not (kept[key].is_set() or s["stopped"] or s["expired"]):  # the coordinator looks into why this reply could not be taken in
                        watching = True
                        continue
                    d = self.store.root / "spool" / key
                    profile = s["profiles"][fx["body"]["op"]["tool"]]
                    try:
                        if (d / "receipt.json").exists():
                            futures.pop(key, None)
                            r = json.loads((d/"receipt.json").read_bytes())
                            if r["id"] != key:
                                raise ValueError("incorrect receipt identity")
                            if r.get("status") == "failed" and idle(s, key, fx["body"]):  # no fault for the hall monitor to look into
                                r["error"] = f"nobody waits for this any more ({r.get('error', '')})"
                            # Is the receipt sound? Tried first on a copy, so that a fault after it is known to be ours.
                            try:
                                events.receive(dict(state=self.state(), event=dict(type="receipt", result=r), now=time.time(), log=[]), self.store)
                            except Exception as err:
                                if repair.now() and repair.accepted_before(self.store.root, self.state(), r):
                                    raise Broken(str(err)) from err
                                raise
                            changed = True
                            s, _ = self.event("receipt", result=r)
                            try:
                                hall.arrived(self, s, key)
                            except Exception as err:  # a note holds nothing up
                                print(f"What came back of {fx['body']['target']} could not be laid before the planner: {err!r}. The study goes on.", file=sys.stderr, flush=True)
                            if any(q.get("actor") == key and q.get("failure") for q in s["requests"].values()):  # asked once more at once, whatever else runs
                                s, _ = self.event("wake")
                            break
                        if key in futures:
                            if not futures[key].done():
                                watching = True
                                if not profile.get("site") and idle(s, key, fx["body"]):
                                    self._end(key)
                                continue
                            futures.pop(key).result()
                        if not profile.get("site") and (d / "sent").exists() and (lost := self._gone(key)):
                            self._over(key, *lost)
                            changed = True
                            break
                        if fx["status"] == "unknown" and not profile.get("site"):  # a scheduler can still say how it ended
                            continue
                        if not (d / "sent").exists():
                            if s["stopped"] or s["expired"] and fx["body"]["kind"] != "delivery" or "study" in s["holds"] or fx["body"]["target"] in holds(s):
                                continue
                            futures[key] = (runs if fx["body"]["kind"] == "run" else turns).submit(self._dispatch,key,fx,profile)
                        elif site := profile.get("site"):
                            found = sites.lookup(site,key,d)
                            if found and queue.get(key) != found[1]:  # for whoever looks at the study: a run that only waits for processors has no fault (hall.queued)
                                queue[key] = found[1]
                                (d/"queue").write_text(found[1])
                            if found and found[1] == "held" and (why := sites.held(found[0])):  # nobody would let it go on
                                sites.cancel(site, found[0])
                                self._over(key, f"HTCondor held job {found[0]}: {why}")
                                changed = True
                                break
                            # The scheduler and shared filesystem become consistent at
                            # different times. Wait across polls without holding up other
                            # work. Neither successful accounting nor silence is a receipt.
                            if found and found[1] in {"queued","running","held"}:
                                terminal.pop(key, None)
                                # Nobody will use this job: the study stopped or ran out (an accepted answer is still read back), or see idle.
                                # Or it outlived its own limit, counted from its start, by more than the minutes to store its files.
                                body = fx["body"]
                                late = (d/"identity.json").exists() and json.loads((d/"identity.json").read_bytes())["started"] + body["seconds"] + 600 < time.time()
                                if key not in cancelled and (s["stopped"] or s["expired"] and body["kind"] != "delivery" or late or idle(s, key, body)):
                                    cancelled.add(key)  # once: a refused cancel must not repeat on every poll
                                    sites.cancel(site, found[0])
                            elif found and found[1] != "unknown" and sites.travels(site, profile.get("options")):
                                futures[key] = runs.submit(self._home, key, *found)
                            elif (time.monotonic() - terminal.setdefault(key, time.monotonic()) >= 20
                                  and not (d / "receipt.json").exists()):
                                if not found and not (d/"provider.json").exists():  # whoever sent it ended before the scheduler took it
                                    self._over(key, "the scheduler never got this job. "+fx.get("why", ""))
                                    changed = True
                                    break
                                if not found or found[1] == "unknown":
                                    raise RuntimeError(f"scheduler returned {found} without a receipt")
                                self._over(key, f"the scheduler ended job {found[0]} ({found[1]}) and it left no receipt{self._words(key)}")
                        elif time.time() > fx["due"] + 600:
                            raise RuntimeError("overdue local worker without a terminal receipt")
                        watching = True
                    except sites.Away:  # nothing is known of this job until the scheduler answers. A study whose time is over does not wait for that
                        watching = watching or not (s["stopped"] or s["expired"])
                    except (ArithmeticError, AttributeError, LookupError, OSError, RuntimeError, TypeError, ValueError, subprocess.SubprocessError) as err:
                        if changed:
                            # A step of ours failed on a sound receipt, and nothing was recorded. It counts as a reply that cannot be used, so
                            # its author gets another turn and the others go on. If that fails as well, the fault lies elsewhere: a restart
                            # takes the receipt in. The host ends once the other workers have answered, so say it now.
                            why = f"{type(err).__name__}: {err}"
                            if repair.storage(err) or self.state()["effects"][key]["status"] not in {"issued", "unknown"}:
                                raise
                            repair.switch(self)
                            repair.back(err, self)  # a changed program gives way to the one before it, which takes the reply in
                            self.wrong = dict(type="receipt", result=r)
                            if key not in kept and (look := hall.urgent(self, repair.words(err).partition("\n")[2], f"RAVEL could not take in the reply of the {fx['body']['role']} on {fx['body']['target']}, and keeps it. {repair.words(err)}", error=True)):
                                kept[key] = look  # if RAVEL is changed meanwhile, the next driver takes it in
                                break
                            try:
                                s, _ = self.event("receipt", result=dict(r, status="failed", outputs={}, failure="calculation", ravel=True, error=f"RAVEL could not process this reply: {why}"[:600]))
                            except Exception:
                                print(f"{why}. The study stops here and keeps the reply.", file=sys.stderr, flush=True)
                                raise err from None
                            print(f"{why}. The study goes on without this reply of {fx['body']['role']} on {fx['body']['target']}.", file=sys.stderr, flush=True)
                            break
                        # Preserve the suspect evidence. One unreadable receipt must never starve siblings.
                        if fx["status"] == "unknown":
                            continue
                        s, _ = self.event("unknown", id=key, reason=str(err)[:600])
                        changed = True
                        break
                if changed:
                    continue
                if not watching or not wait_for_jobs:
                    for pause in (5, 30) if wait_for_jobs else ():  # a full disk or a slow share can recover
                        if "uncopied" in self.view():
                            time.sleep(pause)
                            self.deliver(self.state())
                    return status(self.view())
                if futures:
                    wait(futures.values(), timeout=poll, return_when=FIRST_COMPLETED)
                else:
                    time.sleep(poll)
                s = self.state()
                # The early figure's time to itself is over, a correction is not back in time, an action the coordinator timed is due, or the
                # study's time has just ended.
                if any(at and time.time() >= at for at in (s.get("early_until"), s.get("last_word"), (s.get("steer") or [{}])[-1].get("at"),
                                                           not s["expired"] and s["contract"]["deadline"])):
                    s, _ = self.event("wake")

    @logged
    def finish(self):
        """Drive with nobody watching. Each failed connection or run gets one more attempt before the study rests."""
        while True:
            result = self.drive()
            repair.switch(self)
            s = self.state()
            if s["phase"] in ENDS-{"unfinished"} or s["stopped"] or s["expired"] and not handing(s):
                if hall.last(self):
                    continue
                return result
            again, spent = False, []
            # A delivery check can return and still not confirm the files. Then the candidate failed, not the run.
            unread = (s.get("candidate") or {}).get("reader") if (s.get("candidate") or {}).get("status") == "failed" else None
            for key in sorted((k for k, fx in s["effects"].items() if fx["status"] == "failed" or k == unread), key=lambda k: (s["effects"][k]["issued"], s["effects"][k]["body"]["target"], s["effects"][k]["body"]["role"])):
                try:
                    self.event("retry", id=key, reason="second attempt", unattended=True)
                    again = True
                except events.Refused as err:  # it was replaced since, or had its second attempt. Any other error is ours and shows
                    spent += [s["effects"][key]]*(err.args == (events.SPENT,))
            # A refused reply is asked again only on a wake, and nobody else will send one. The first last wake answers whoever waits for an answer, the second ends the study.
            if not again and not self.event("wake")[1] and not repair.rests(self) and not any(self.event("wake", last=True)[1] for _ in range(2)):
                if at := (self.state().get("steer") or [{}])[-1].get("at"):  # the coordinator's retry, after a fault of the machine
                    if self.mends:
                        signal.alarm(0)
                    time.sleep(max(0, min(at, s["contract"]["deadline"] or at) - time.time()))  # the next wake takes it in, or ends the study
                    continue
                if hall.last(self):
                    continue
                for fx in spent:
                    print(f"Failed twice: {fx['body']['role']} on {fx['body']['target']}: {fx['receipt'].get('error', 'nothing is known of the cause')}", file=sys.stderr, flush=True)
                if spent:
                    print(events.SPENT, file=sys.stderr, flush=True)
                return result

    def read(self, path):
        """Materialize an immutable edition. Never merge with a stale directory."""
        return self._copy(path, provisional=False)

    def provisional(self, path):
        """Save unfinished work for the operator without authorizing a release."""
        return self._copy(path, provisional=True)

    def workflow(self, path):
        """The folder that calculates the answer again, alone and for a study of any age. Before a delivery it shows the best files there are."""
        s = self.study()
        draft = not (s.get("selected") or {}).get("files")
        selected = snapshot(s) if draft else s["selected"]
        authority(s, time.time())
        return workflow.write(s, self.store, Path(path)/"workflow", selected, draft=draft)

    def _copy(self, path, *, provisional, named=False):
        s = self.study()
        selected = snapshot(s) if provisional else s.get("selected")
        if not provisional and not (selected or {}).get("files"):  # an ending without files is still a page, but nothing to copy
            raise ValueError("no current delivery"+(
                ". The study ended with an unaccepted result. Use provisional or checkin" if unaccepted(s) else ""))
        authority(s, time.time())
        dest = path.parent if named else Path(path)
        dest.mkdir(parents=True, mode=0o700, exist_ok=True)
        name = f"provisional-{s['id']}-{s['seq']}" if provisional else selected["id"]+"-paper"*("paper" in selected)+"-late"*("late" in selected)
        final = path if named else dest / name
        for n in count(2) if provisional else ():  # a second draft at the same moment lies beside the first
            if not final.exists():
                break
            final = dest / f"{name}-{n}"
        with tempfile.TemporaryDirectory(dir=dest) as tmp:
            bundle = Path(tmp) / "bundle"
            out = bundle / "files" if provisional else bundle
            out.mkdir(mode=0o700, parents=True)
            if provisional:
                once(bundle / "manifest.json", selected)
            files = selected["files"]
            if named and final.name not in files:
                raise ValueError(f"No released file named {final.name}. Choose from {list(files)}")
            for name,h in ({final.name:files[final.name]} if named else files).items():
                shutil.copyfile(self.store.get(h),out/name)
                if file_hash(out/name) != h:
                    raise ValueError("materialized bytes changed")
                with (out/name).open("rb") as f:
                    os.fsync(f.fileno())
            for place, name in {} if named or provisional else delivery.told(s, delivery.own(selected)).get("folders", {}).items():
                target = out/"requested"/place  # as the request names it
                target.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
                shutil.copyfile(out/name if (out/name).is_file() else self.store.get(name), target)
            sync(out)
            if not named:
                try:
                    workflow.write(s, self.store, bundle/"workflow", selected, draft=provisional)
                    for _, text, left in page.beside(s, self.store) if provisional and not s.get("selected") else ():  # a study that ended without an answer: what it measured and what is missing
                        told = "\n".join(text)
                        for n in left:
                            told = told.replace(f"]({n})", f"](files/{n})")
                        (bundle/"unaccepted.md").write_text(told)
                    if not provisional:  # it says what is open, also in the paper, and where the paper corrects the report
                        page.free(out/"result.md", files).write_text("\n".join(page._result(s, self.store)))
                        for more in page.beside(s, self.store):
                            page.lay(self.store, out, *more)
                except Exception as error:  # the answer goes out all the same
                    print(f"The page result.md or the folder workflow/ could not be written: {type(error).__name__}: {error}", file=sys.stderr, flush=True)
            # Copying never blocks science. Check selection and time-sensitive access
            # again under the same short writer lock as an intervening withdrawal.
            with self.store.handoff() as current:
                # A draft says which moment it shows, and stays true of it while the study goes on.
                if not provisional and current["selected"] != selected:
                    raise ValueError("selection changed before publication")
                if not named and final.exists():
                    raise FileExistsError(final)
                authority(current, time.time())
                (out/final.name if named else bundle).rename(final)
            sync(dest)
        return final

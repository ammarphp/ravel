"""Run exactly one committed operation. Access is defined outside model-authored work."""

import json
import os
import platform
import signal
import socket
import subprocess
import sys
import time
from contextlib import suppress
from pathlib import Path

from . import __file__ as installed, account, bindings, bridge, exhibits, repair, samples
from .archive import Archive, digest, encode, once, tail

def box(site, options, command):
    """The one way into a sandbox, for a recorded run and for a working session. Nothing exists inside unless an option shows it.

    A tool profile or a session file names the sandbox program in "sandbox" on a machine that keeps it elsewhere."""
    return [site.get("sandbox", "/usr/bin/bwrap"), "--die-with-parent", "--unshare-all", "--new-session", *(os.fspath(x) for option in options for x in option), *command]


def processors(env):
    """Lower each processor count to the processors granted here. A site file may name the whole node, and `nproc` repeats what it reads in OMP_NUM_THREADS."""
    granted = len(os.sched_getaffinity(0))
    return {k: str(min(int(v), granted)) if k in {"CPUS", "OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"} and str(v).isdigit() else v for k, v in env.items()}


def script(op, given, wrote):
    """Which asked .py file is the program that ran, if one is. A file the run was given keeps its own content, and one that it made again out of its former version is what it wrote.
    Of several, it is the one the run did not write."""
    asked = [n for n in op["outputs"] if n.endswith(".py") and n not in given and not ("before-"+n in given and wrote(n))]
    left = [n for n in asked if n == "program.py"] or (asked if len(asked) == 1 else [n for n in asked if not wrote(n)])
    return left[0] if op["program"] and len(left) == 1 else None


def isolate(root, profile, op, inputs, work):
    """Only explicitly granted files and the selected runtime exist inside the tool."""
    prefix = Path(profile["root"]).resolve(strict=True)
    if prefix in {Path("/"), Path.home(), root.root} or root.root.is_relative_to(prefix):
        raise ValueError("use a dedicated tool environment")
    # The user id has no name in here (no password file), and getpass.getuser(), which Snakemake and PyTorch call, stops with KeyError unless USER is set.
    env = {"HOME": "/tmp", "PATH": "/tool/bin:/usr/bin:/bin", "USER": "ravel", "LOGNAME": "ravel", "MPLCONFIGDIR": "/tmp/mpl",
           "OPENBLAS_NUM_THREADS": "1", "OMP_NUM_THREADS": "1", **profile.get("env", {})}
    # A requested program may itself be called program.py. The one that reads it back then runs under another name.
    program = {"ravel-program.py" if "program.py" in inputs else "program.py": root.put(op["program"].encode())} if op["program"] else {}
    return box(profile, [*(("--ro-bind", p, p) for p in ("/usr", "/lib", "/lib64") if Path(p).exists()),
                ("--symlink", "usr/bin", "/bin", "--proc", "/proc", "--dev", "/dev", "--tmpfs", "/tmp"),
                ("--ro-bind", prefix, "/tool", "--bind", work, "/work", "--chdir", "/work", "--clearenv"),
                # Devices a site grants, such as a GPU and the capability files of its shared slice. One absent on this node is skipped.
                *(("--dev-bind-try", p, p) for p in profile.get("devices", [])),
                # A site can list other read-only folders that its software expects at fixed paths.
                *(("--ro-bind", own(here), there) for here, there in profile.get("mounts", [])),
                *(("--setenv", name, value) for name, value in processors(env).items()),
                *(("--ro-bind", root.get(h), f"/work/{name}") for name, h in [*inputs.items(), *program.items()])],
               [*profile["command"], *program, *op["args"]])


def own(path):
    """A site file names the helpers of the installed program. A study that runs on a changed copy of it shows its runs that one's."""
    return repair.HERE/Path(path).name if Path(path).parent.resolve() == Path(installed).parent.resolve() else path


class DispatchExpired(TimeoutError):
    """No process was started during this lease."""


def launch(archive, key, intent, cmd, directory, data=None):
    """Preserve both logs, terminate the group on a real monotonic timeout."""
    with (directory / "out").open("xb") as out, (directory / "err").open("xb") as err:
        # Slow hashing, scheduler delay and isolation setup can all outlive a grant.
        with archive.handoff() as s:
            row = s["effects"][key]
            if row["status"] != "issued" or row["due"] != intent["due"] or row["body"] != intent["body"]:
                raise ValueError("no matching live commission")
            if s["stopped"] or row["body"]["target"] in bindings.holds(s) or "study" in s["holds"] or (
                    s.get("plan") and bindings.rejected(s,s)):
                raise PermissionError("withdrawn before execution")
            try:
                bindings.authority(s,time.time())
            except ValueError as error:
                raise PermissionError("authorization changed before launch") from error
            due = bridge.until(s, row["body"], time.time()) if s["profiles"][row["body"]["op"]["tool"]].get("site") else row["due"]
            if due <= time.time():
                raise DispatchExpired("expired before dispatch")
            p = subprocess.Popen(cmd, stdin=subprocess.PIPE if data else subprocess.DEVNULL, stdout=out,
                                 stderr=err, cwd=directory, start_new_session=True, env=repair.environ(repair.now(), {"PATH": "/usr/bin:/bin"}))
        try:
            p.communicate(input=data, timeout=max(0, due - time.time()))
        except BaseException:
            with suppress(ProcessLookupError):
                os.killpg(p.pid, signal.SIGKILL)
            p.wait()
            raise
        if p.returncode:
            raise RuntimeError(f"exit status {p.returncode}")


AWAY = "The model gave no answer"  # a session whose service was silent up to its end


def diagnostic(error, directory, profile, *, private=False):
    """Keep setup failures out of physics review. Preserve raw logs in the archive."""
    if isinstance(error, DispatchExpired):  # a wait in the queue says nothing about the cost of the program
        return "environment", "its time ran out before it started"
    if isinstance(error, (TimeoutError, subprocess.TimeoutExpired)):
        return "timeout", "execution lease expired"
    said = tail(directory/"err", 1200).splitlines() if isinstance(error, RuntimeError) else []
    if private:
        # Broker stderr and gated rows belong in the operator archive alone.
        # A turn that ended without a usable reply ran out of time; it is not a physics result.
        lost = any(line.startswith("No usable reply") for line in said[-3:])
        if silent := next((line for line in said[-3:] if line.startswith(AWAY)), None):
            return "environment", silent
        return ("authority" if isinstance(error, PermissionError) else
                "environment" if isinstance(error, FileNotFoundError) else
                "timeout" if lost else "calculation"), "see private receipt"
    if isinstance(error, PermissionError):
        return "authority", str(error)
    tag = "environment" if isinstance(error, FileNotFoundError) else "calculation"
    detail = str(error)
    if said:
        # A generated program can invent an import. Only a promised dependency
        # is a site incident. An unfamiliar library remains the author's problem.
        final = said[-1]
        if final.startswith(("NameError:", "UnboundLocalError:", "SyntaxError:", "IndentationError:",
                             "ModuleNotFoundError:")):
            tag = "program"
        promised = final.startswith("ModuleNotFoundError: No module named ") and final.split()[-1].strip("'") in profile.get("provides", [])
        if promised or final.startswith("bwrap:"):
            tag = "environment"
        detail += " · " + final[:480]
    return tag, detail


def collect(archive, op, given, directory, receipt):
    """Store each asked file: what the run wrote, and the requested program, which is the one that made the numbers."""
    program = script(op, given, lambda n: (directory / "view" / n).exists())
    for name in op["outputs"]:
        p = directory / "out" if name == "stdout.log" else directory / "view" / name
        if name in given or name == program:
            receipt["outputs"][name] = given.get(name) or archive.put(op["program"].encode())
        elif not p.is_symlink() and p.is_file() and p.stat().st_size:
            receipt["outputs"][name] = archive.put(p)


def programs(archive, op, inputs):
    """The text of all that a run executes and RAVEL knows: its program and the programs among its inputs."""
    return "\n".join([op["program"] or "", *(archive.get(h).read_text(errors="replace") for n, h in inputs.items() if n.endswith(samples.PROGRAMS))])


def processor():
    """Its name, since the last digits of a result can depend on it."""
    try:
        return next(line.split(":", 1)[1].strip() for line in Path("/proc/cpuinfo").read_text().splitlines() if line.startswith("model name"))
    except (OSError, StopIteration):
        return platform.machine()


def execute(root, key):
    """Only the winner of an exclusive claim can reach an external effect."""
    archive = Archive(root)
    directory = archive.root / "spool" / key
    intent = json.loads((directory / "intent.json").read_bytes())
    if digest(intent["body"]) != key:
        raise ValueError("effect identity changed")
    try:
        work = directory / "view"
        work.mkdir(mode=0o700)
    except FileExistsError:
        return
    effect = intent["body"]
    start = time.time()
    pid = dict(host=socket.gethostname(), pid=os.getpid(), started=start, job=os.getenv("SLURM_JOB_ID"), processor=processor())
    once(directory / "identity.json", pid)
    receipt = dict(id=key, status="failed", outputs={}, started=start, provider=pid)
    profile = {}
    private = True
    try:
        s = archive.state()
        private = effect["kind"] == "actor" or s.get("confirmation_grant")
        op = effect["op"]
        profile = s["profiles"][op["tool"]]
        if digest(profile) != effect["profile"]:
            raise PermissionError("site profile changed after commission")
        if effect["kind"] == "actor":
            # Operators supply a dedicated, credential-isolated no-tools broker.
            prompt = archive.get(effect["prompt"]).read_bytes()
            launch(archive, key, intent, profile["command"], directory, exhibits.content(archive,effect["inputs"],prompt))
            record = json.loads((directory / "out").read_bytes())
            if not isinstance(record, dict):
                raise ValueError("agent reply must be one JSON object")
            receipt["outputs"]["reply.json"] = archive.put(encode(record))
        else:
            cmd = isolate(archive, profile, op, effect["inputs"], work)
            launch(archive, key, intent, cmd, directory)
            collect(archive, op, effect["inputs"], directory, receipt)
            receipt.update({"missing": gone} if (gone := [n for n in op["outputs"] if n not in receipt["outputs"]]) else {})
            # One file that is missing or empty leaves the others standing. The graph asks for it where somebody needs it.
            if not receipt["outputs"] or effect["kind"] != "run" and "missing" in receipt:
                raise ValueError(f"missing or empty regular output {', '.join(receipt['missing'])}")
            if not private and (found := samples.look(directory, programs(archive, op, effect["inputs"]), precision=samples.needed(s.get("plan")), public=account.settings(s))):  # what the run did to its events, read while its logs and event files are there
                receipt["effective"] = found
            repeat = ((s.get("plan") or {}).get("steps", {}).get(effect.get("target")) or {}).get("repeat") or {}
            with suppress(ArithmeticError, LookupError, OSError, TypeError, ValueError):  # what more events would still have improved
                if not private and (said := samples.errors(json.loads(archive.get(receipt["outputs"][repeat.get("report", "result.json")]).read_bytes()), repeat.get("fields"))):
                    receipt["effective"] = [*receipt.get("effective", []), *said]
        receipt.update(status="returned", mounted=effect["inputs"])
    except Exception as error:
        receipt["failure"], detail = diagnostic(error, directory, profile, private=private)
        receipt["error"] = f"{type(error).__name__}: {detail}"[:800]
        receipt.update({"away": True} if detail.startswith(AWAY) else {})
        if not private:  # what a failed run has finished is kept, for its author and for a provisional copy
            with suppress(OSError, ValueError):
                collect(archive, effect["op"], effect["inputs"], directory, receipt)
    finally:
        if (directory / "tokens.json").is_file():  # what a working session counted, see desk.count
            receipt["tokens"] = json.loads((directory / "tokens.json").read_bytes())
        receipt.update(finished=time.time(), logs={p: archive.put(directory / p) for p in ("out", "err")
                                                   if (directory / p).is_file()})
        once(directory / "receipt.json", receipt)


if __name__ == "__main__":
    execute(*sys.argv[1:])

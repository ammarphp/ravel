"""Run MadGraph, or a Python program that uses it, in the conditions of a recorded run: the whole installation read-only, no network,
one folder to write."""
import os, re, shutil, subprocess
from pathlib import Path

BWRAP = shutil.which("bwrap", path=f"{os.environ.get('USER_PATH', '')}:/usr/bin:{os.environ.get('TOOLS', '')}/bubblewrap/bin")


def run(argv, work, limit=900, readonly=True, cpus=2, also=()):
    """The output of the program (stdout and stderr, without colours), or TIMEOUT. It runs in `work`, the only place it can write when `readonly`,
    with the folders in `also`."""
    work = Path(work).resolve()
    (work / "tmp").mkdir(parents=True, exist_ok=True)
    if readonly:
        assert BWRAP, "bubblewrap (bwrap) is needed to test the models as a recorded run sees them"
        argv = [BWRAP, "--die-with-parent", "--unshare-all", "--ro-bind", "/", "/", "--dev", "/dev", "--proc", "/proc", "--bind", str(work), str(work),
                *[x for d in also for x in ("--bind", str(Path(d).resolve()), str(Path(d).resolve()))], "--chdir", str(work), *argv]
    try:
        p = subprocess.run(argv, cwd=work, capture_output=True, text=True, timeout=limit, stdin=subprocess.DEVNULL, errors="replace",
                           env=dict(os.environ, CPUS=str(cpus), HOME=str(work), TMPDIR=str(work / "tmp")))
        return re.sub(r"\x1b\[[0-9;]*m", "", p.stdout + p.stderr)
    except subprocess.TimeoutExpired:
        return "TIMEOUT"


def session(command, work, commands, limit=900, readonly=True, cpus=2, also=()):
    """One MadGraph session on a list of commands, run in `work`."""
    Path(work).mkdir(parents=True, exist_ok=True)
    (Path(work) / "c.mg5").write_text("set automatic_html_opening False\n" + "\n".join(commands) + "\n")
    return run([command, "c.mg5"], work, limit, readonly, cpus, also)

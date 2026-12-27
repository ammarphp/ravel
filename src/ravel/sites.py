"""Slurm and HTCondor adapters: submit, look up and cancel one keyed job.

The root owns approval, polling, retries and cleanup; this module only runs the
site's own commands once and reports what they say. A 64-hex key marks exact
intent: the Slurm job name, the HTCondor ``RavelKey`` ClassAd attribute and the
``<key>.out/.err/.log`` files in cwd. Any doubt (query error, duplicate, array or
odd ID, other workdir, key files without a scheduler record) raises, because
a missing receipt alone never proves non-submission.
"""

import pathlib
import re
import shlex
import shutil
import subprocess

SITES = ("slurm", "condor")
JOB_ID = {"slurm": re.compile(r"\d+"), "condor": re.compile(r"\d+\.\d+")}
# Resource requests and one named machine, for software licensed to one node; arrays, dependencies, other users or scripts are refused.
OPTIONS = {
    "slurm": {"partition", "account", "qos", "time", "mem", "cpus-per-task", "gres", "constraint", "nodelist"},
    "condor": {"request_cpus", "request_memory", "request_disk", "request_gpus", "requirements", "should_transfer_files"},
}
SUFFIXES = (".out", ".err", ".log")
SLURM_STATE = {
    **dict.fromkeys(["PENDING", "REQUEUED", "REQUEUE_FED", "REQUEUE_HOLD", "RESV_DEL_HOLD"], "queued"),
    **dict.fromkeys(
        ["RUNNING", "CONFIGURING", "COMPLETING", "RESIZING", "SIGNALING", "STAGE_OUT", "STOPPED", "SUSPENDED"],
        "running",
    ),
    "COMPLETED": "succeeded",
    **dict.fromkeys(
        ["FAILED", "TIMEOUT", "NODE_FAIL", "OUT_OF_MEMORY", "BOOT_FAIL", "DEADLINE", "PREEMPTED", "SPECIAL_EXIT"],
        "failed",
    ),
    "CANCELLED": "cancelled",
}
# JobStatus 4 (completed) is split by ExitCode in _parse; why a job is held (5) says held().
CONDOR_STATE = {"1": "queued", "5": "held", "2": "running", "6": "running", "7": "running", "3": "cancelled"}
WAITS = {"1", "15", "16"}  # held by a person, submitted so, or its files are on their way into the queue: somebody lets it go on. No other held job runs again by itself
# What a client says when its scheduler is busy or away. A refusal of the job itself reads otherwise.
UNREACHED = re.compile("unable to contact|zero bytes|timed? ?out|connection|communication|temporarily|standby|try again|failed to connect", re.I)
UNSAFE = re.compile(r"[\x00-\x1f]")  # a newline would start a new submit-description line


class Away(RuntimeError):
    """The scheduler gave no answer, or none now. That says nothing about a job: ask again later."""


def settings(site: str, options: dict | None) -> dict[str, str]:
    """The options as text. A site file is written by hand, so a study asks this when it opens and not first at its first job."""
    if site not in SITES:
        raise ValueError(f"site must be one of {SITES}, not {site!r}")
    if extra := set(options or {}) - OPTIONS[site]:
        raise ValueError(f"options not allowed for {site}: {sorted(extra)}")
    options = {k: str(v) for k, v in (options or {}).items()}
    if (move := options.get("should_transfer_files", "NO")).upper() not in {"YES", "NO"}:
        raise ValueError(f"should_transfer_files is YES, for machines that do not see this folder, or NO, not {move}")
    return options


def travels(site: str, options: dict | None) -> bool:
    """Do the files of a run go along with its job, because the machine it runs on does not see the study's folder?"""
    return settings(site, options).get("should_transfer_files", "NO").upper() == "YES"


def submit(
    site: str, key: str, argv: list[str], cwd: pathlib.Path, *, options: dict[str, str] | None = None, files: list[str] = (), seconds: int = 0
) -> str:
    """Submit argv once as job ``key`` running in cwd; return the scheduler job ID. ``files`` of cwd go along to a machine that does
    not see it, the folder ``back`` returns, and only the scheduler can end there a job that outlives ``seconds``.

    Call lookup first. If this raises after the scheduler accepted the job, the key
    still marks it: recover with lookup, never with a blind resubmit.
    """
    _check(site, key)
    cwd = cwd.resolve(strict=True)
    opts = settings(site, options)
    texts = [*argv, *opts.values(), str(cwd)]
    if not argv or any(UNSAFE.search(t) or (site == "condor" and "$" in t) for t in texts):
        raise ValueError("argv must be non-empty, without control characters, and without '$' for condor")
    if found := _key_files(key, cwd):
        raise RuntimeError(f"{found} exist in {cwd} from an earlier attempt; reconcile them before further action")
    if site == "slurm":
        out = _run(
            ["sbatch", "--parsable", "--export=NIL", f"--job-name={key}", f"--chdir={cwd}", f"--output={key}.out",
             f"--error={key}.err", "--no-requeue", *(f"--{k}={v}" for k, v in opts.items()),
             f"--wrap={shlex.join(argv)}"],  # sbatch runs --wrap via sh; shlex.join keeps argv literal
            cwd,
        )
        ids = re.findall(r"^(\d+)(?:;\S+)?$", out, re.M)
    else:
        exe = shutil.which(argv[0])  # resolved on the submit host; the installation has the same path on every machine
        if not exe or "$" in exe or UNSAFE.search(exe):
            raise ValueError(f"{argv[0]!r} is not a usable executable on this host")
        # HTCondor argument syntax: each arg in '', with ' and " doubled; '$' was refused above.
        args = " ".join("'" + a.replace("'", "''").replace('"', '""') + "'" for a in argv[1:])
        opts["should_transfer_files"] = "YES" if files else "NO"
        desc = [
            "universe = vanilla", f"executable = {exe}", "transfer_executable = false",
            *(("when_to_transfer_output = ON_EXIT", f"transfer_input_files = {', '.join(files)}", "transfer_output_files = back",
               f"allowed_execute_duration = {seconds}") if files else ()), f'arguments = "{args}"', f"initialdir = {cwd}",
            f"output = {key}.out", f"error = {key}.err", f"log = {key}.log", f'+RavelKey = "{key}"',
            *(f"{k} = {v}" for k, v in opts.items()), "queue 1",
        ]
        out = _run(["condor_submit", "-terse"], cwd, "\n".join(desc) + "\n")
        found_ids = re.findall(r"^(\d+)\.(\d+) - (\d+)\.(\d+)$", out, re.M)
        ids = [f"{c}.{p}" for c, p, c2, p2 in found_ids if (c, p) == (c2, p2)]
    if len(ids) != 1:
        raise RuntimeError(f"expected one {site} job ID, got {out!r}; run lookup before any retry")
    return ids[0]


def lookup(site: str, key: str, cwd: pathlib.Path) -> tuple[str, str] | None:
    """Return (job ID, normalized state) for key, or None only when no evidence exists."""
    _check(site, key)
    cwd = cwd.resolve()
    # Live queue first: a job that leaves it between the two queries is then in history.
    if site == "slurm":
        live = _run(["squeue", "--me", "-h", "-t", "all", "-n", key, "-o", "%i|%j|%T|%Z"])
        old = _run(["sacct", "-X", "-n", "-P", "-S", "now-7days", "--name", key,
                    "--format=JobID,JobName,State,WorkDir"])
    else:
        query = ["-constraint", f'RavelKey == "{key}"', "-af:jt", "RavelKey", "JobStatus", "ExitCode", "Iwd"]
        live = _run(["condor_q", *query])
        old = _run(["condor_history", *query])
    jobs = {**_parse(site, key, cwd, old), **_parse(site, key, cwd, live)}  # live state is newer
    if len(jobs) > 1:
        raise RuntimeError(f"duplicate {site} jobs for one key: {sorted(jobs)}")
    if jobs:
        return next(iter(jobs.items()))
    if found := _key_files(key, cwd):
        raise RuntimeError(f"{found} exist in {cwd} but {site} has no record (expired history or other site)")
    return None


def ended(job: str | None) -> bool:
    """Does Slurm itself say that this batch job is over? Whatever ran in it ended with it. Any other answer is no proof."""
    if not job or not JOB_ID["slurm"].fullmatch(job):
        return False
    said = [line.split("|") for line in _run(["sacct", "-X", "-n", "-P", "-j", job, "--format=JobID,State"], timeout=60).splitlines()]
    states = {SLURM_STATE.get((f[1].split() or [""])[0]) for f in said if len(f) == 2 and f[0] == job}
    return bool(states) and states <= {"succeeded", "failed", "cancelled"}


def held(job: str) -> str | None:
    """Why HTCondor holds this job, or None if somebody will let it go on."""
    code, _, why = _run(["condor_q", job, "-af:t", "HoldReasonCode", "HoldReason"]).strip().partition("\t")
    return None if code in WAITS or not code else " ".join(why.split())[:400]


def cancel(site: str, job_id: str) -> None:
    """Ask the scheduler to cancel one job; errors propagate to the root."""
    if site not in SITES or not JOB_ID[site].fullmatch(job_id):
        raise ValueError(f"not a {site} job ID: {job_id!r}")
    _run(["scancel" if site == "slurm" else "condor_rm", job_id])


def _parse(site: str, key: str, cwd: pathlib.Path, text: str) -> dict[str, str]:
    jobs = {}
    for line in text.splitlines():
        if key not in line:
            continue  # banners, warnings, and steps named batch/extern
        f = line.split("|", 3) if site == "slurm" else line.split("\t", 4)
        if site == "slurm" and "." in f[0]:
            continue  # step (123.0) of a job that has its own line
        if len(f) != (4 if site == "slurm" else 5) or f[1] != key or not JOB_ID[site].fullmatch(f[0]):
            raise RuntimeError(f"unparseable or ambiguous {site} record: {line!r}")
        if pathlib.Path(f[-1].rstrip()) != cwd:
            raise RuntimeError(f"{site} job {f[0]} has this key but works in {f[-1]!r}")
        if site == "slurm":
            jobs[f[0]] = SLURM_STATE.get((f[2].split() or [""])[0], "unknown")  # "CANCELLED by 123"
        elif f[2] == "4":
            jobs[f[0]] = "succeeded" if f[3] == "0" else "failed"  # ExitCode is undefined after a signal
        else:
            jobs[f[0]] = CONDOR_STATE.get(f[2], "unknown")
    return jobs


def _check(site: str, key: str) -> None:
    settings(site, None)
    if not re.fullmatch(r"[0-9a-f]{64}", key):
        raise ValueError("key must be 64 lowercase hex characters (sha256)")


def _key_files(key: str, cwd: pathlib.Path) -> list[str]:
    return [f"{key}{s}" for s in SUFFIXES if (cwd / f"{key}{s}").exists()]


def _run(args: list[str], cwd: pathlib.Path | None = None, stdin: str | None = None, timeout=300) -> str:
    try:
        p = subprocess.run(args, cwd=cwd, input=stdin, capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired as late:
        raise Away(f"{args[0]} gave no answer in {timeout} s") from late
    if p.returncode:
        said = f"{args[0]} exited {p.returncode}: {p.stderr.strip()[-2000:]}"
        raise (Away if args[0] in {"squeue", "sacct", "condor_q", "condor_history"} or UNREACHED.search(p.stderr) else RuntimeError)(said)
    return p.stdout

"""Run one step of this folder again in the box it was recorded in, and compare the numbers. Any python3 and a RAVEL installation are enough."""

import csv, hashlib, json, math, os, re, shlex, shutil, subprocess, sys, tempfile
from pathlib import Path
from statistics import NormalDist

HERE = Path(__file__).resolve().parent


def paths(key):
    """The paths that config.yaml gives for this key, on its line or as a list below it."""
    text = re.search(rf"(?ms)^{key}:(.*?)(^\w|\Z)", (HERE/"config.yaml").read_text())[1]
    words = shlex.shlex(text, posix=True)
    words.whitespace, words.whitespace_split = words.whitespace+"[],", True
    return [os.path.expanduser(p) for p in words if p.startswith(("~", "/"))]


def installation():
    home = Path((paths("ravel") or [os.path.expanduser(os.environ.get("RAVEL_HOME") or "/nowhere")])[0])
    if not (home/"site/normal.json").is_file():
        sys.exit(f"There is no RAVEL installation in {home}. Write its folder after `ravel:` in config.yaml, or into the variable RAVEL_HOME.")
    return home, json.loads((home/"site/normal.json").read_text())["profiles"]


def box(run, work, threads):
    """The same command as engine.isolate. The reader's installation stands at its own place and at the one the programs were written for."""
    home, site = installation()
    then, now = run["profile"], site.get(run["tool"]) or next(p for p in site.values() if "root" in p)
    named = [Path(p["root"]).parents[1] for p in (then, now) if Path(p["root"]).parent.name == "tools"]

    def local(path):
        return next((home/Path(path).relative_to(old) for old in named if Path(path).is_relative_to(old)), Path(path))
    mounts = [(local(here), there) for p in (then, now) for here, there in p.get("mounts", [])]
    if gone := [str(there) for here, there in mounts if not here.exists()]:
        print("Recorded folders that this machine does not have:", *gone, file=sys.stderr)
    mounts += [(p.partition(":")[0], p.partition(":")[2] or p) for p in paths("show")]
    env = {"HOME": "/tmp", "PATH": "/tool/bin:/usr/bin:/bin", "USER": "ravel", "LOGNAME": "ravel", "MPLCONFIGDIR": "/tmp/mpl",
           "OPENBLAS_NUM_THREADS": "1", "OMP_NUM_THREADS": "1", **now.get("env", {}), **then.get("env", {})}
    env.update({k: threads for k in ("CPUS", "OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS") if k in then.get("env", {})})
    program = {"ravel-program.py" if "program.py" in run["inputs"] else "program.py": f"steps/{run['name']}/program.py"} if run["program"] is not None else {}
    root = next(p for p in (local(then["root"]), local(now["root"])) if p.exists())
    sandbox = local(now.get("sandbox", "/usr/bin/bwrap"))
    options = [*(("--ro-bind", p, p) for p in ("/usr", "/lib", "/lib64") if Path(p).exists()),
               ("--symlink", "usr/bin", "/bin", "--proc", "/proc", "--dev", "/dev", "--tmpfs", "/tmp"),
               ("--ro-bind", root.resolve(), "/tool", "--bind", work, "/work", "--chdir", "/work", "--clearenv"),
               *(("--dev-bind-try", p, p) for p in now.get("devices", [])),
               *(("--ro-bind-try", here, there) for here, there in mounts),
               *(("--setenv", name, value) for name, value in env.items()),
               *(("--ro-bind", HERE/p, f"/work/{name}") for name, p in [*run["inputs"].items(), *program.items()])]
    return [str(x) for x in (sandbox if sandbox.exists() else shutil.which("bwrap") or sandbox, "--die-with-parent", "--unshare-all", "--new-session",
                             *(x for option in options for x in option), *then["command"], *program, *run["args"])]


def again(step, threads):
    run = dict(json.loads((HERE/"steps"/step/"run.json").read_text()), name=step)
    for path, file in run["away"].items():
        found = hashlib.sha256()
        if (HERE/path).is_file():
            with (HERE/path).open("rb") as f:
                for part in iter(lambda: f.read(2**20), b""):
                    found.update(part)
        if found.hexdigest() != file["sha256"]:
            sys.exit(file["says"])
    for folder in ("logs", f"results/{step}"):
        (HERE/folder).mkdir(parents=True, exist_ok=True)
    logs = [HERE/"logs"/f"{step}.{end}" for end in ("out", "err")]
    work = Path(tempfile.mkdtemp(prefix=f".{step}-", dir=HERE))
    with logs[0].open("wb") as out, logs[1].open("wb") as err:
        try:
            ended = subprocess.run(box(run, work, threads), stdin=subprocess.DEVNULL, stdout=out, stderr=err, env={"PATH": "/usr/bin:/bin"}, timeout=10*run["seconds"]).returncode
        except subprocess.TimeoutExpired:  # a slower machine has time enough, and a program that hangs ends
            sys.exit(f"The step {step} was ended after ten times its recorded limit of {run['seconds']} s. Its files are in {work}.")
    missing = []
    for name in run["outputs"]:
        made = (HERE/run["inputs"][name] if name in run["inputs"] else HERE/"steps"/step/"program.py" if name in (run["program"] or ())
                else logs[0] if name == "stdout.log" else work/name)
        if made.is_symlink() or not made.is_file() or not made.stat().st_size:
            missing.append(name)
        elif not ended:
            shutil.copyfile(made, HERE/"results"/step/name)
    if ended or missing:
        last = logs[1].read_text(errors="replace").splitlines()[-15:]
        sys.exit("\n".join([f"The step {step} ended with exit status {ended}" + f" and without {', '.join(missing)}"*bool(missing) + f". Its files are in {work}. Its last lines:", *last]))
    shutil.rmtree(work, ignore_errors=True)


def given(x):
    """Without the entries that say nothing: {value, uncertainty: null} is a number whose uncertainty nobody knows."""
    return {k: given(v) for k, v in x.items() if v is not None} if isinstance(x, dict) else [given(v) for v in x] if isinstance(x, list) else x


def load(path):
    if path.suffix == ".json":
        return json.loads(path.read_text())
    if path.suffix == ".csv":
        def number(x):
            try:
                return float(x)
            except ValueError:
                return x
        with path.open(newline="") as f:
            rows = list(csv.reader(f))
        return [{name: number(x) for name, x in zip(rows[0], row)} if len(set(rows[0])) == len(row) else [number(x) for x in row] for row in rows]
    # Only the installation is sure to have a reader for YAML.
    home, site = installation()
    return json.loads(subprocess.run([home/"tools/main/bin/python3", "-c", "import json, sys, yaml; print(json.dumps(list(yaml.safe_load_all(open(sys.argv[1]))), default=str))", path],
                                     check=True, stdout=subprocess.PIPE).stdout)


def whole(path):
    """Whether a file that holds no table of numbers is there and opens."""
    data = path.read_bytes()
    return bool(data.strip()) and (path.suffix != ".png" or data[:4] == b"\x89PNG" and b"IEND" in data[-16:]) and (path.suffix != ".pdf" or data[:5] == b"%PDF-" and b"%%EOF" in data[-1024:])


def check(second):
    from comparison import AGREES, ASIDE, _MISSING, _field, _get, _measured, _quantity, leaves, repeat_view, resolved, spread
    rows, planned, absent, moved, many, tables, said = [], [], [], [], [0, 0], [], {}
    steps = [dict(json.loads(p.read_text()), name=p.parent.name) for p in sorted((HERE/"steps").glob("*/run.json"))]

    def show(x):
        m = _measured(x)
        return f"{m[0]:.5g} ± {m[1]:.2g} {x.get('unit', '')}".rstrip() if m else f"{x:.6g}" if isinstance(x, (int, float)) else "missing" if x is _MISSING else str(x)[:40]

    def row(where, what, old, new, rtol, atol, own, exact=None):
        old, new = given(old), given(new)
        found, every = ([] if repr(old) == repr(new) else list(_field(what, old, new, exact, *terms)) for terms in ((rtol, atol, own), (0., 0., {})))
        difference = max((r["max_rel_error"] for r in every if "max_rel_error" in r), default=None if every else 0.)
        result = dict(file=where, quantity=what, delivered=show(old), again=show(new), difference=difference, agrees=True)
        rows.append(result)
        if exact is not None:
            planned.append(result)
        many[exact is None] += sum(bool(_measured(x)) for _, x in leaves(old))
        if errors := [r for r in found if r["reason"] not in AGREES]:
            result.update(agrees=False, reason=errors[0]["reason"])
            if all(r["reason"] in ("tolerance", "exact") for r in errors):
                if not exact:  # an uncertainty may stand there under another name than the study's comparison knows: stat, err
                    there = dict(leaves(new, what))
                    errors = [r for p, x in leaves(old, what) for r in _field(p, x, there.get(p, _MISSING), exact, rtol, atol, own) if r["reason"] not in AGREES]
                moved.append((result, errors, exact is None))
        return result

    def twice(old, new):
        """A supplied form often asks for the bare number. Its uncertainty stands where the study gives the same number elsewhere, if both came out the same again."""
        for one, two in ((_measured(x), _measured(new.get(p))) for p, x in old.items()):
            if one and two:
                for form in (".1f", ".2f", ".3f", ".4f", ".3g", ".4g", ".5g", ".6g"):
                    pair = tuple(f"{float(format(x, form)):.6g}" for x in (one[0], two[0]))
                    said[pair] = max(one[1], two[1], said.get(pair, 0))
        return old, new

    aside = 0
    for run in (r for r in steps if r["second"] == second):
        made = HERE/"results"/run["name"]
        if c := run["compare"]:
            old, new = (repeat_view(load(folder/c["report"]), c["fields"])[0] for folder in (HERE/"expected/measured"/run["name"], made))
            twice(dict(leaves(old)), dict(leaves(new)))
            own = resolved(c.get("tolerances", {}), old, new)
            for field, keys, quantity in ((f, q, "/".join(q)) for f in c["fields"] for q in spread(f, old, new)):
                where, (then, now) = f"{run['name']}/{c['report']}", ((_get if field.startswith("=") else _quantity)(x, keys) for x in (old, new))
                if then is now is _MISSING:
                    absent.append(f"{where} {quantity}")
                else:
                    row(where, quantity, then, now, c["rtol"], c["atol"], own, field.startswith("="))
        for name, output in run["delivered"].items():
            if Path(name).suffix in {".json", ".yaml", ".yml", ".csv"}:
                try:
                    tables.append((name, *twice(*(dict(leaves(load(p))) for p in (HERE/"expected"/name, made/output))), run["tolerance"], own if c and output == c["report"] else {}))
                except (ValueError, subprocess.CalledProcessError):  # one such file leaves the table of the others standing
                    rows.append(dict(file=name, quantity="the file", delivered="", again="is no readable table of numbers", difference=None, agrees=False))
            else:
                good = whole(made/output)
                rows.append(dict(file=name, quantity="the file", delivered="", again="opens" if good else "is empty or damaged", difference=None, agrees=good))
    for name, old, new, tolerance, own in tables:
        for p in {**old, **new}:
            if any(ASIDE.search(x) for x in p.split("/")):
                aside += 1
                continue
            one, two = old.get(p, _MISSING), new.get(p, _MISSING)
            if all(isinstance(x, (int, float)) for x in (one, two)) and max(len(f"{abs(x):.6g}".strip("0.")) for x in (one, two)) > 1 and (error := said.get((f"{one:.6g}", f"{two:.6g}"))):
                one, two = (dict(value=x, uncertainty=error) for x in (one, two))
            was, parts = row(name, p, one, two, *tolerance, own), p.split("/")
            fewer = new if two is _MISSING else old  # a contour or a scan may come out with another number of points
            if was.get("reason") == "missing" and isinstance(one if two is _MISSING else two, (int, float)) and name.endswith(".json") and any(
                    x.isdigit() and "/".join([*parts[:i], "0", *parts[i+1:]]) in fewer for i, x in enumerate(parts)):
                was["agrees"] = None
    # Allow a one percent tail across the measured leaves in each group, however the plan grouped the rows.
    z = [NormalDist().inv_cdf(1-.005/max(1, n)) for n in many]
    for result, errors, other in moved:
        said = set()
        for error in errors:
            pair, sigma = (error["left"], error["right"]), error.get("combined_uncertainty", 0)
            if not sigma and all(v >= 10 and v == int(v) for v in pair):  # a bare whole number is a count of events, unless it is small
                sigma = math.sqrt(sum(pair))
            if error["max_abs_error"] > z[other]*sigma:  # a table that was asked for has to come out again, also where it gives no uncertainty
                said.add(False if sigma or not other or not result["file"].endswith(".json") else None)
        result["agrees"] = False if False in said else None if said else True
        result["count"] = result["agrees"] and "±" not in result["delivered"]
    percent = lambda x: "" if x is None else f"{100*x:.2g} %"
    bad, open_ = ([r for r in rows if r["agrees"] is x] for x in (False, None))
    most = max(open_, key=lambda r: r["difference"] or 0, default=None)
    agreed = sum(r["delivered"] not in {"", "None"} and r["agrees"] is True for r in rows)
    verdict = (f"{len(bad)} of {len(rows)} quantities disagree with the delivered answer: {', '.join(r['file']+' '+r['quantity'] for r in bad[:5])}{' and more'*(len(bad) > 5)}."
               + f" Every quantity that the plan of the study compares agrees ({len(planned)})."*(bool(planned) and all(r["agrees"] for r in planned)) if bad
               else "Inconclusive. No quantities could be verified." if not agreed
               else f"{agreed} {'quantity agrees' if agreed == 1 else 'quantities agree'} with the recorded {'second '*second}calculation.")
    if most:
        verdict += (f" {len(open_)} further {'number was' if len(open_) == 1 else 'numbers were'} delivered without an uncertainty and moved beyond tolerance, most of all "
                    f"{most['file']} {most['quantity']} ({percent(most['difference'])}).")
    lines = ["# The numbers, calculated again", "", verdict, "", "| File | Quantity | Recorded | Again | Difference | Agrees |", "|---|---|---|---|---|---|"]
    for file in dict.fromkeys(r["file"] for r in rows):
        mine = [r for r in rows if r["file"] == file]
        words, shown = {True: "yes", False: "NO", None: "no uncertainty given"}, 0
        for answer, most in ((False, 100), (None, 10), (True, 0)) if len(mine) > 30 else (("all", 30),):  # a long file keeps its table short: the largest differences, and one line for the rest
            these = mine if answer == "all" else sorted((r for r in mine if r["agrees"] is answer), key=lambda r: -(r["difference"] or 0))
            lines += [f"| {file} | {r['quantity']} | {r['delivered']} | {r['again']} | {percent(r['difference'])} | {words[r['agrees']]}{', as a count'*bool(r.get('count'))} |" for r in these[:most]]
            shown += len(these[:most])
            if rest := these[most:]:
                lines += [f"| {file} | {len(rest)} {'further '*bool(shown)}numbers{', see check.json'*(not answer)} | | | at most {percent(max(r['difference'] or 0 for r in rest))} | {words[answer]} |"]
    limits = " and ".join(f"{x:.1f} for the {n} {what}" for x, n, what in zip(z, many, ("quantities that the plan compares", "others")) if n)
    lines += ["", "The check uses the plan's tolerances. For measurements it also allows combined standard deviations"+f": {limits}"*bool(limits)+"."
              " The thresholds account for the number of measurements. See check.json for every comparison."
              + " A whole number without an uncertainty is taken as a count of events, which scatters by its square root."*any(r.get("count") for r in rows)
              + f" {aside} entries are seeds, dates or running times and stay out of the comparison."*bool(aside)
              + f" {len(absent)} {'quantities that the plan names were' if len(absent) > 1 else 'quantity that the plan names was'} not measured in the study either: {', '.join(absent[:20])}{f' and {len(absent)-20} more'*(len(absent) > 20)}."*bool(absent)]
    target = "check-second" if second else "check"
    (HERE/f"{target}.md").write_text("\n".join(lines)+"\n")
    (HERE/f"{target}.json").write_text(json.dumps(dict(verdict=verdict, agrees=not bad and bool(agreed), quantities=rows), indent=1))
    print(verdict)
    return bool(bad) or not agreed


if __name__ == "__main__":
    if sys.argv[1] == "run":
        again(sys.argv[2], sys.argv[3])
    else:
        sys.exit(check("second" in sys.argv[2:]))

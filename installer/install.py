"""Install the tools of tools.toml into one folder, start each of them once, and write the software page and the site files.
Started by the file `install`, which sets every cache inside the folder first. RECIPES.md says how a tool is described."""

import argparse, collections, concurrent.futures as cf, fcntl, fnmatch, glob, graphlib, hashlib, json, os, re, shutil, signal, subprocess, sys, threading, time
import tomllib, urllib.parse, urllib.request
from pathlib import Path

SRC, P = Path(__file__).resolve().parent, Path(os.environ["PREFIX"])
TOOLS, SETS = P/"tools", ["core", "default", "full"]
TABLE = tomllib.loads((SRC/"tools.toml").read_text())
FILES = [dict(zip("row name version address file size sha256 licence state".split(), line.split("\t")))
         for line in (SRC/"files.tsv").read_text().splitlines()[1:]]
MIRROR = os.environ.get("MIRROR")  # a folder that already holds the same files, laid out as in files.tsv
CORES = len(os.sched_getaffinity(0))
BWRAP = shutil.which("bwrap", path=os.environ["USER_PATH"]+":/usr/bin") or str(TOOLS/"bubblewrap/bin/bwrap")  # the machine's own, else the installer's
# What sessions, recorded runs and readiness checks all have.
VIEW = dict(PATH=f"{TOOLS}/bin:{TOOLS}/main/bin:/usr/bin:/bin", SHELL="/bin/bash", LANG="C.UTF-8", LHAPDF_DATA_PATH=f"{TOOLS}/pdf", TOOLS=str(TOOLS))
KEY = """bash -c 'umask 077; read -rsp "Paste the key, then Enter: " k; echo "$k" > {login}/key'"""  # neither on the screen nor in the shell's history
# For each provider, the template of its session file in sites/, its sign-in folder, how to sign in there, and the address of a model without a program.
PROVIDERS = dict(claude=("claude", "login", "CLAUDE_CONFIG_DIR={login} claude auth login", ""),
                 codex=("codex", "login-codex", "CODEX_HOME={login} codex login --device-auth", ""),
                 gemini=("agent", "login-gemini", KEY, "https://generativelanguage.googleapis.com/v1beta/openai"))
running, one_conda, one_file = set(), threading.Lock(), collections.defaultdict(threading.Lock)


def run(command, log, **kw):
    """A child has its own process group, so that a stop ends all of it."""
    with open(log, "ab") as out:
        p = subprocess.Popen(command, stdout=out, stderr=out, stdin=subprocess.DEVNULL, start_new_session=True, **kw)
        running.add(p)
        code = p.wait()
        running.discard(p)
    if code:
        tail = Path(log).read_text(errors="replace").strip().splitlines()[-6:]
        raise RuntimeError("\n      ".join([f"stopped with status {code}. The whole log is {log}. It ends with:", *tail]))


def stop(*_):
    for p in list(running):
        try:
            os.killpg(p.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
    print("\nStopped. Give the same command again to go on from here.", flush=True)
    os._exit(130)


def sha(path):
    with open(path, "rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def fetch(row):
    with one_file[row["file"]]:  # two tools can want the same file
        fetch_one(row)


def fetch_one(row):
    """One file from its owner's address, checked. A container registry hands out a pass on the first refusal."""
    path, want = P/"downloads"/row["file"], row["sha256"]
    if path.is_file() and sha(path) == want:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    part, token = path.with_name(path.name+".part"), None
    try:
        if MIRROR and (Path(MIRROR)/row["file"]).is_file():
            shutil.copyfile(Path(MIRROR)/row["file"], part)
        elif urllib.parse.urlsplit(row["address"]).hostname == "www.hepdata.net":
            # HEPData refuses other programs and its own instructions use curl: curl fetches it, under its own name, as ravel.papers does.
            got = subprocess.run(["curl", "-sSfL", "--retry", "5", "--max-time", "1800", "-o", str(part), row["address"]], capture_output=True, text=True)
            if got.returncode:
                raise OSError(got.stderr.strip()[-300:] or f"curl stopped with status {got.returncode}")
        else:
            head = {"User-Agent": "ravel-installer/2.0", "Accept": "*/*, application/vnd.oci.image.index.v1+json, application/vnd.oci.image.manifest.v1+json, "
                    "application/vnd.docker.distribution.manifest.list.v2+json, application/vnd.docker.distribution.manifest.v2+json"}
            for attempt in range(6):
                ask = urllib.request.Request(row["address"], headers=head)
                if token:
                    ask.add_unredirected_header("Authorization", "Bearer "+token)  # the store it sends us to refuses a pass
                try:
                    with urllib.request.urlopen(ask, timeout=120) as r, open(part, "wb") as f:
                        shutil.copyfileobj(r, f, 1 << 20)
                    break
                except (OSError, EOFError) as e:
                    code = getattr(e, "code", 0)
                    asked = dict(re.findall(r'(\w+)="([^"]*)"', code == 401 and e.headers.get("WWW-Authenticate") or ""))
                    if "realm" in asked and not token:
                        with urllib.request.urlopen(asked.pop("realm")+"?"+urllib.parse.urlencode(asked), timeout=120) as r:
                            token = json.load(r)["token"]
                    elif attempt == 5 or 400 <= code < 500 and code != 429:
                        raise
                    else:
                        time.sleep(5*2**attempt)
        if sha(part) != want:
            raise ValueError("the file that came is not the expected one (its checksum differs)")
        part.replace(path)
    except (OSError, ValueError) as e:
        refused = getattr(e, "code", 0) or "returned error: 4" in str(e)  # the address answered and said no, rather than no answer at all
        what = (f"Open {row['address']} in a browser, save the file as {path}, then give the same command again." if refused else
                "Check the network connection, then give the same command again.")
        raise RuntimeError(f"could not fetch {row['name']}: {e}.\n      {what}") from e


def wanted(name):
    return [r for r in FILES if any(fnmatch.fnmatch(r["file"], g) for g in TABLE[name].get("files", []))]


def mark(name):
    """What a finished tool was made from. If any of it changes, the tool is made again."""
    parts = [SRC/"env"/f"{name}.lock", SRC/"env"/f"{name}.requirements.txt", SRC/"recipes"/f"{name}.sh"]
    made = [p.read_text() for p in parts if p.is_file()]+[r["sha256"] for r in wanted(name)]
    # Python's byte-code caches are left out: a program run from the source folder makes them, and they are no source.
    made += [p.read_text() for g in TABLE[name].get("made_from", []) for p in sorted(SRC.parent.glob(g)) if p.is_file() and "__pycache__" not in p.parts]
    made += [mark(n) for n in TABLE[name].get("needs", [])]+[TABLE[name].get("bin", "")]
    return hashlib.sha256(json.dumps(made).encode()).hexdigest()


def done(name):
    return (TOOLS/name/".done").is_file() and (TOOLS/name/".done").read_text() == mark(name)


def install(name):
    """Files, then the environment of the lock file, then the recipe. The mark comes last, so a half-made tool is made again."""
    if done(name):
        return print(f"  {name}: here already", flush=True)
    start, folder, log, build = time.time(), TOOLS/name, P/"log"/f"{name}.log", P/"tmp"/f"build-{name}"
    for old in (folder, build):
        shutil.rmtree(old, ignore_errors=True)
    log.unlink(missing_ok=True)
    build.mkdir(parents=True)
    with cf.ThreadPoolExecutor(6) as pool:
        list(pool.map(fetch, wanted(name)))
    lock, pip, recipe = SRC/"env"/f"{name}.lock", SRC/"env"/f"{name}.requirements.txt", SRC/"recipes"/f"{name}.sh"
    env = dict(os.environ, T=str(folder), TOOLS=str(TOOLS), D=str(P/"downloads"), SRC=str(SRC), J=str(max(1, CORES//2)))
    bash = ["/bin/bash", "-euo", "pipefail", "-c"]
    if lock.is_file():
        text = lock.read_text()
        if MIRROR:
            text = re.sub(r"https://conda.anaconda.org/conda-forge/(\S+?)#", lambda m: f"file://{MIRROR}/conda/{m[1]}#"
                          if (Path(MIRROR)/"conda"/m[1]).is_file() else m[0], text)
        (build/"lock").write_text(text)
        with one_conda:  # two at once can spoil the package cache
            run([str(P/"conda/bin/conda"), "create", "-y", "-q", "-p", str(folder), "--file", str(build/"lock")], log, cwd=build)
    else:
        folder.mkdir()
    if pip.is_file():
        near = f"--find-links {MIRROR}/pypi" if MIRROR else ""  # what the mirror lacks comes from PyPI; the hashes are checked either way
        run([*bash, f". {TOOLS}/bin/in-env; use {name}; python -m pip install --no-deps --no-build-isolation --require-hashes {near} -r {pip}"], log, cwd=build, env=env)
    for command in TABLE[name].get("bin", "").split():
        wrapper = TOOLS/"bin"/command
        wrapper.write_text(f'#!/bin/bash\nexec "${{BASH_SOURCE[0]%/*}}/in-env" {name} {command} "$@"\n')
        wrapper.chmod(0o755)
    if recipe.is_file():
        run([*bash, f". {TOOLS}/bin/in-env; . {recipe}"], log, cwd=build, env=env)
    shutil.rmtree(build, ignore_errors=True)
    (folder/".done").write_text(mark(name))
    print(f"  {name}: done in {(time.time()-start)/60:.0f} min", flush=True)


def fonts():
    """The pictures of published figures are drawn with the fonts of the environment main."""
    if (rules := TOOLS/"main/etc/fonts/conf.d").is_dir():
        shutil.copy(SRC/"symbol-font.conf", rules/"31-symbol-font.conf")


def mounts():
    """What a worker's session and a recorded run see of this folder, at the same path as here. A recipe can add folders in the file `mounts`."""
    more = [line for f in TOOLS.glob("*/mounts") for line in f.read_text().split()]
    return [str(TOOLS), *more]


def machine():
    """What runs see of this machine beyond its system folders: its graphics cards with /sys, which the CUDA driver reads at its start (error 304
    without it), and /etc/alternatives, where awk and its relatives point. The site files name the same (devices, mounts), and RAVEL passes them on."""
    cards = sorted(glob.glob("/dev/nvidia*"))
    return cards, [[p, p] for p in [*(["/sys"] if cards else []), "/etc/alternatives"] if Path(p).is_dir()]


def sandbox(work, record, command):
    """The same view as a recorded run, or as a worker's session, which also has the network and /etc."""
    cards, more = machine()
    cmd = [BWRAP, "--die-with-parent", "--unshare-all", "--new-session", "--ro-bind", "/usr", "/usr", "--symlink", "usr/bin", "/bin",
           "--proc", "/proc", "--dev", "/dev", "--tmpfs", "/tmp", "--clearenv", *(x for k, v in VIEW.items() for x in ("--setenv", k, v)), "--setenv", "HOME", "/tmp",
           "--setenv", "USER", "ravel", "--setenv", "LOGNAME", "ravel"]  # as in RAVEL: the user id has no name here, and getpass.getuser() would stop Snakemake
    cmd += [x for c in cards for x in ("--dev-bind-try", c, c)]
    for p in ("/lib", "/lib64", *([] if record else ["/etc"])):
        cmd += ["--ro-bind-try", p, p]
    cmd += [] if record else ["--share-net", "--ro-bind-try", "/run/systemd/resolve", "/run/systemd/resolve"]
    for here, there in [*([p, p] for p in mounts()), *more]:
        cmd += ["--ro-bind", here, there]
    return [*cmd, "--bind", str(work), "/work", "--chdir", "/work", *command]


def lacks():
    """Why the sandbox program does not start here, in plain words, or nothing."""
    if not Path(BWRAP).exists():
        return f"The sandbox program bubblewrap (bwrap) is not here. Give {SRC}/install bubblewrap {P}. RAVEL runs no calculation without it."
    p = subprocess.run(sandbox(P/"tmp", True, ["/bin/true"]), capture_output=True, text=True)
    if p.returncode:
        return (f"bubblewrap is here but this machine does not let you start it: {p.stderr.strip()}\n  Ask the administrator to allow unprivileged user namespaces "
                f"for {BWRAP} (on Ubuntu 24.04 this is an AppArmor profile; the one for /usr/bin/bwrap comes with the package 'bubblewrap').")


LATE = "no answer in time"


def probe(name, where, seconds=600):
    """Start the tool once: here, in a worker's session, or in a recorded run. Gives (it works, the last line it wrote)."""
    work = P/"tmp"/f"check-{name}-{where}"
    shutil.rmtree(work, ignore_errors=True)
    work.mkdir(parents=True)
    command = ["/bin/bash", "-euo", "pipefail", "-c", TABLE[name]["check"]]
    env = VIEW | dict(HOME=str(work), TMPDIR=str(work))
    try:
        p = subprocess.run(command if where == "here" else sandbox(work, where == "record", command), cwd=work, env=env, text=True, errors="replace",
                           stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=seconds)
        good, text = p.returncode == 0, p.stdout
    except subprocess.TimeoutExpired:
        good, text = False, LATE
    (P/"log"/f"check-{name}-{where}.log").write_text(text)
    if good:  # a failed check keeps its folder: the tool's own words are there
        shutil.rmtree(work, ignore_errors=True)
    return good, (text.strip().splitlines() or [""])[-1][:160]


def check(failed, left):
    """Start every installed tool, say what works, what is missing and what to do, and write the software page."""
    old = {n for n in TABLE if not done(n) and (TOOLS/n/".done").is_file() and n not in failed and n not in left}  # made by an earlier version, still in place
    lack, here, pages, gone, lines = lacks(), [n for n in TABLE if done(n) or n in old], {}, [], []
    places = ["here"] if lack else ["here", "session", "record"]
    with cf.ThreadPoolExecutor(min(8, CORES)) as pool:
        jobs = {(n, w): pool.submit(probe, n, w) for n in here if "check" in TABLE[n] for w in places}
    result = {k: v.result() for k, v in jobs.items()}
    for k in [k for k, (good, _) in result.items() if not good]:  # a shared disk serves many tools slowly at once, and a licence may allow one kernel: ask again, alone
        result[k] = probe(*k, seconds=1800)
    for n, t in TABLE.items():
        bad = [w for w in places if (n, w) in result and not result[n, w][0]]
        names = dict(here="on this machine", session="in a worker's session", record="in a recorded run")
        if n not in here:
            why = failed.get(n) or left.get(n) or t.get("otherwise") or f"not installed. It is in the {t['set']} set: {SRC}/install {n} {P}"
            lines.append(f"  {'FAILED ' if n in failed else 'absent '} {n}: {why}")
        elif bad:
            lines.append(f"  FAILED  {n}: does not start {' nor '.join(names[w] for w in bad)}: {result[n, bad[0]][1]}\n"
                         f"      Read {P}/log/check-{n}-{bad[0]}.log, and the files it left in {P}/tmp/check-{n}-{bad[0]}. To build it again, remove {TOOLS/n} and give the install command again.")
        else:
            lines.append(f"  works   {n}" + (f": {result[n, 'here'][1]}" if (n, "here") in result else "")
                         + (f"\n      Made by an earlier version. This makes it again: {SRC}/install {n} {P}" if n in old else ""))
        if n not in here or bad and (lack or "session" in bad):
            # The page names only what this machine lacks (a kernel, a card). A tool switched off in its table, or left out of the set, is not named.
            gone += [t["otherwise"]] if t.get("only_if", "false") != "false" and "page" in t else []
        elif t.get("page"):
            section, text = t["page"]
            pages.setdefault(section, []).append(text.strip()+("\n    Only in your session, not in a recorded run." if "record" in bad else ""))
    page = (SRC/"software.md").read_text()
    page = re.sub(r"## .+\n\{\{(.+?)\}\}\n\n?", lambda m: m[0].replace(m[0].split("\n")[1], "\n".join(pages.pop(m[1]))) if m[1] in pages else "", page)
    assert not pages, f"software.md has no place for {list(pages)}"
    page = page.replace("{ABSENT}", "; ".join(gone)) if gone else re.sub(r".*\{ABSENT\}.*\n", "", page)
    (P/"software.md").write_text(page.replace("{TOOLS}", str(TOOLS)))
    text = "\n".join([*lines, lack or "  works   the sandbox program", f"The software page is {P}/software.md"])
    (P/"log/check.txt").write_text(text+"\n")
    print(text)
    return bool(lack or any(" FAILED" in x for x in lines))


def choose(want, accept, yes):
    """The tools to install, with what they need. The licences that a person must accept are asked for once, before anything is fetched."""
    if want in ("check", "site"):
        return [], {}
    names = [n for n, t in TABLE.items() if SETS.index(t["set"]) <= SETS.index(want)] if want in SETS else want.split(",")
    if bad := [n for n in names if n not in TABLE]:
        sys.exit(f"No tool is called {', '.join(bad)}. Use core, default, full, check, site or names from: {', '.join(TABLE)}")
    out, why = [], {}
    for n in names:
        test = TABLE[n].get("only_if")
        if not (test and want in SETS and not done(n) and subprocess.run(["/bin/bash", "-c", test], env=dict(os.environ, SRC=str(SRC)), capture_output=True).returncode):
            out.append(n)
    texts = {n: sorted((SRC/"licences"/n).glob("*")) for n in out}
    asked = [n for n in out if texts[n] and n not in accept and not (P/"accepted"/n).exists()]
    if asked and not yes and sys.stdin.isatty():
        print("\nThese tools have licences of their own. Read the texts in these folders:\n" + "".join(f"  {n}: {SRC/'licences'/n}\n" for n in asked))
        answer = input("Type yes to accept them all, no to leave them out, or the names of those you accept: ").strip()
        accept = [*accept, *(asked if answer == "yes" else answer.replace(",", " ").split())]
    for n in asked:
        if n not in accept:
            why[n] = f"left out: its licence is not accepted. Read {SRC/'licences'/n}, then give the command again with --accept {n}"
            out.remove(n)
    for n in out:
        if texts[n] and not (P/"accepted"/n).exists():
            (P/"accepted"/n).write_text(time.ctime()+"\n"+"\n".join(f"{sha(t)} {t.name}" for t in texts[n])+"\n")
    for n in out:
        out += [m for m in TABLE[n].get("needs", []) if m not in out]
    return out, why


def ask(question, suggestion, given, yes):
    if given or yes or not sys.stdin.isatty():
        return given or suggestion
    return input(f"{question}\n  Press Enter for: {suggestion}\n  ").strip() or suggestion


def fill(template, values):
    """Put the values into a template. An option without a value is left out."""
    if isinstance(template, dict):
        return {k: v for k, t in template.items() if (v := fill(t, values)) is not None}
    if isinstance(template, list):
        return [fill(t, values) for t in template]
    return values.get(template[1:-1]) if isinstance(template, str) and re.fullmatch(r"\{(?!id)\w+\}", template) else template


def models(text):
    """--models as {session file: (model, provider)}: the calculators, the other roles, then ROLE=MODEL for a single role. Any other text ends the installer."""
    roles, found = {p.stem for p in (SRC.parent/"src/ravel/roles").glob("[a-z]*.md")}, {}
    for n, part in enumerate(text.split(",")):
        role, name, address = re.fullmatch(r"\s*(?:(\w+)\s*=)?\s*(.*?)\s*(?:@(https?://\S+))?\s*", part).groups()
        kind, colon, rest = name.partition(":")
        if address:
            at = re.sub("[^a-zA-Z0-9.]+", "-", address.split("/")[2])
            provider = ("agent", f"login-{at}", "" if re.match(r"(localhost|127\.|-)", at) else KEY, address)
        elif colon and kind in PROVIDERS:
            name, provider = rest.strip(), PROVIDERS[kind]
        else:
            provider = PROVIDERS["claude"]
        why = (f"{role} is no role. The roles are {', '.join(sorted(roles))}" if role and role not in roles else
               "The first two are the model of the calculators and the model of the other roles. After them, write ROLE=MODEL" if bool(role) != (n > 1) else
               f"No model is named in '{part.strip()}'" if not name else
               f"{name} names no provider I know. Before a colon stands {', '.join(PROVIDERS)}, and an address begins with http:// or https://"
               if not address and kind not in PROVIDERS and re.search(r":(?!\d+$)|@.*[:/]", name) else "")
        if why:
            sys.exit(f"--models {text}: {why}.")
        found[role or ("worker", "reader")[n]] = name, provider
    return found if len(found) > 1 else sys.exit(f"--models {text}: Name two models with a comma, for the calculators and for the other roles.")


def program(name):
    """Where the agent program is: on the path, else in the folder bin of the installation, for all who use it. Codex needs the files beside it, so its folder;
    what npm puts on the path only starts the program deeper in its package."""
    if file := shutil.which(name, path=f"{os.environ['USER_PATH']}:{P}/bin"):
        file = Path(file).resolve()
        if name == "codex" and file.suffix == ".js":
            file = next((f for f in file.parents[1].rglob("codex") if f.is_file()), file)
        return str(file.parent if name == "codex" else file)


def commands(args, mine, job):
    """What a person starts: with --mine a `ravel` whose caches are one's own, and on Slurm the same command as a batch job, because the roles work where it runs."""
    (mine/"bin").mkdir(exist_ok=True)
    texts = {"ravel": (P/"bin/ravel").read_text().replace(f'"{P}/cache', f'"{mine}/cache')} if args.mine else {}
    if job:
        asked = " ".join(f"--{k}={v}" for k, v in job["options"].items())
        texts["ravel-job"] = f"""#!/bin/bash
#SBATCH --job-name=ravel --output=ravel-%j.log {asked}
# The command `ravel` as a batch job: sbatch {mine}/bin/ravel-job -w STUDY ask "Your question" --profiles {mine}/site/normal.json
# What you write between `sbatch` and the name of this file goes before the line above, such as --time=12:00:00.
exec {mine}/bin/ravel "$@"
"""
    for name, text in texts.items():
        (mine/"bin"/name).write_text(text)
        (mine/"bin"/name).chmod(0o755)
    if args.mine and os.access(P/"cache/tectonic", os.R_OK | os.X_OK):  # the typesetter's files, so that a first paper fetches nothing
        shutil.copytree(P/"cache/tectonic", mine/"cache/tectonic", dirs_exist_ok=True)


def site(args):
    """The site files and the session files, written once. sites/README.md explains them. With --mine they lie in a folder of one's own, with the sign-in,
    the caches and the command `ravel`: who uses somebody else's installation can neither write there nor sign in for its owner."""
    mine = Path(args.mine).resolve() if args.mine else P
    out, read = mine/"site", lambda name: json.loads((SRC/"sites"/f"{name}.json").read_text())
    if (out/"large.json").exists():  # the last one written
        return print(f"The site files in {out} stay as they are. Remove that folder to have them written again.")
    kind, *given = (args.site or "local").split()  # asked for nowhere: one machine unless --site names a batch system (sites/README.md)
    given, gpu = (dict(x.split("=", 1) for x in xs) for xs in (given, args.gpu.split()))
    if given.get("should_transfer_files", "").upper() == "YES":  # the runs then write on the disk of their node, and HTCondor grants no more than the files it sent
        given.setdefault("disk", "20GB")
    if gpu and kind == "local":
        sys.exit("--gpu names the part of a batch system that has GPUs. Give it with --site. The cards of a single machine are found without it.")
    chosen, missing = models(args.models), {}
    out.mkdir(parents=True, exist_ok=True)
    (cards, more), main = machine(), TOOLS/"main"
    share = [*([p, p] for p in mounts()), *more]
    threads = lambda n: {k: str(n) for k in ("CPUS", "OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS")}
    here = 16 if kind == "slurm" else max(1, CORES//2)  # two tasks side by side on this machine. On a cluster they work in a job of their own (commands)
    helpers = json.loads(subprocess.check_output([P/"ravel/bin/python", "-c", "import json; from ravel.desk import PACKAGE, HELPERS; "
                                                  "print(json.dumps([[str(PACKAGE/n), '/opt/ravel/ravel/'+n] for n in HELPERS]))"]))
    for name, (model, (kind_of, folder, _, address)) in chosen.items():
        (mine/folder).mkdir(mode=0o700, exist_ok=True)
        if not (at := str(Path(helpers[0][0]).with_name("agent.py")) if address else program(kind_of)):
            missing.setdefault(kind_of, []).append(f"{out}/{name}.json")
        s = fill(read(kind_of), dict(model=model, address=address, login=str(mine/folder), notes=str(P/"software.md"), program=at or f"/path/to/{kind_of}"))
        s.update(mounts=[*share, *s["mounts"]], cpus=min(here, 16), devices=cards, env={**s["env"], **VIEW, **threads(min(here, 16))}, sandbox=BWRAP)
        (out/f"{name}.json").write_text(json.dumps(s, indent=1))
    desk = lambda name: dict(command=[str(P/"ravel/bin/python"), "-m", "ravel.desk", str(out/f"{name}.json")], opens_files=True)
    def batch(cpus, seconds, values={}, extra={}):
        """How a run is sent to the batch system: the template of the site with the values given, and a few more options."""
        if kind == "local":
            return {}
        b = fill(read(kind), given | values | dict(cpus=str(cpus), minutes=str(seconds//60+10)))
        return b | dict(options=b["options"] | extra)
    commands(args, mine, batch(min(2*here, int(given.get("cpus", 2*here))), 26*3600) if kind == "slurm" else {})
    (out/"asked.json").write_text(json.dumps(dict(models=args.models, site=args.site, gpu=args.gpu)))  # for those who use this installation with --mine
    for name, limit in read("limits").items():
        cpus, seconds = min(int(given.get("cpus", here if kind == "local" else 10**6)), limit.pop("cpus")), limit.pop("step_seconds")
        physics = dict(description=f"Runs a Python program with the software on the page of installed software. {cpus} processors, at most {seconds} s per run, no network",
                       root=str(main), command=["python3"], seconds=seconds, max_seconds=seconds, sandbox=BWRAP, mounts=[*share, *helpers], devices=cards,
                       env={**VIEW, **threads(cpus), "PYTHONPATH": "/opt/ravel", "PYTHONDONTWRITEBYTECODE": "1"}, **batch(cpus, seconds))
        tools, reader = dict(physics=physics), {}
        if kind != "local":  # what takes seconds does not wait in the queue: the check of the finished files, a figure
            tools["here"] = {k: v for k, v in physics.items() if k not in ("site", "options")} | dict(seconds=600, max_seconds=600, env=physics["env"] | threads(2),
                description="Runs a short Python program, such as a figure or a table, on the machine that drives the study: no queue, 2 processors, at most 600 s per run, no network")
            reader = dict(reader="here")
        if gpu:  # the cards are on other machines than this one, and a run skips a device file that its machine lacks
            n, own = gpu.get("cpus", cpus), {k: v for k, v in gpu.items() if "{"+k+"}" not in json.dumps(read(kind))}
            tools["training"] = physics | dict(description=f"Trains networks on one GPU. {n} processors, at most {seconds} s per run, no network",
                devices=[f"/dev/nvidia{x}" for x in ("ctl", "-uvm", "-uvm-tools", "-modeset", "-caps", *range(16))], mounts=[*physics["mounts"], ["/sys", "/sys"]],
                **batch(n, seconds, gpu, ({"gres": "gpu:1"} if kind == "slurm" else {"request_gpus": "1"}) | own))
        (out/f"{name}.json").write_text(json.dumps(dict(
            profiles=dict(tools, **{name: desk(name) for name in chosen}),
            # A refused request for a source or advice reaches the investigator and the coordinator only where both are named (bridge.resolve_help).
            models=dict(default="reader", investigator="reader", coordinator="reader", proofreader="reader",
                        **dict.fromkeys(("producer", "independent", "illustrator", "writer", "delivery", "monitor"), "worker")) | {name: name for name in [*chosen][2:]},
            study=dict(reader, tools=[*tools], review="focused", hosts=read("hosts"), monitor_minutes=10, **limit)), indent=1))
        if name == "normal" and kind != "local":  # one more profile to copy into a site file, bound to the machine that holds a licence
            node = {"nodelist": "NODE"} if kind == "slurm" else {"requirements": 'Machine == "NODE"'}
            (out/"examples.json").write_text(json.dumps(dict(
                licensed=physics | dict(description=f"Runs a program licensed to the machine NODE. {cpus} processors, at most {seconds} s per run", **batch(cpus, seconds, {}, node))), indent=1))
    print(f"The site files are in {out}. The programs of a study run {'on this machine' if kind == 'local' else 'as ' + kind + ' jobs'}; "
          f"{SRC/'sites/README.md'} says how to change that and the limits.")
    if kind != "local" and not gpu:
        print('  To let studies train networks on a GPU of this cluster, remove that folder and add --gpu "partition=P" to --site.')
    for name, files in missing.items():
        print(f"  The program {name} was not found. Install it, then write {'the folder it is in' if name == 'codex' else 'its path'} in {' and '.join(files)}, where /path/to/{name} stands.")
    for _, folder, how, address in dict.fromkeys(provider for _, provider in chosen.values()):
        if how:
            print(f"  {'Store the key of ' + address if address else 'Sign in'} once for studies, in a folder of their own: {how.format(login=mine/folder)}")
    print(f"  Then: {'sbatch ' if kind == 'slurm' else ''}{mine}/bin/ravel{'-job' if kind == 'slurm' else ''} -w my-study ask \"Your question\" --profiles {out}/normal.json")


def main():
    ap = argparse.ArgumentParser(prog="install")
    ap.add_argument("want")
    ap.add_argument("folder")
    ap.add_argument("--accept", default="", help="names of tools whose licence you have read and accept")
    ap.add_argument("--site", default="", help='where recorded runs go, such as "local" or "slurm partition=P account=A"')
    ap.add_argument("--gpu", default="", help='the part of that batch system with GPUs, for runs that train networks, such as "partition=P qos=Q cpus=16"')
    ap.add_argument("--models", default="", help="the models for calculators and for the other roles, such as sonnet,sonnet,intake=opus,planner=opus (docs/models.md)")
    ap.add_argument("--yes", action="store_true", help="take every suggestion without asking")
    ap.add_argument("--mine", default="", metavar="MY-FOLDER", help="with site: FOLDER is somebody else's installation. Your site files, sign-in and caches go into MY-FOLDER")
    args = ap.parse_args()
    # Who installed for others has named the batch system and the models of this place. They hold for everybody who says nothing else.
    here = json.loads((P/"site/asked.json").read_text()) if args.mine and (P/"site/asked.json").is_file() else {}
    which = lambda: ask("RAVEL's colleagues are AI models. Which model writes and runs the calculations, and which plans and reviews them? "
                        "Two names with a comma: a Claude model as it is, others as codex:NAME, gemini:NAME or NAME@ADDRESS", here.get("models", "sonnet,sonnet,intake=opus,planner=opus"), args.models, args.yes)
    if args.mine:
        if args.want != "site":
            ap.error("--mine goes with site: install site INSTALLATION --mine MY-FOLDER")
        if not args.site:
            args.site, args.gpu = here.get("site", ""), args.gpu or here.get("gpu", "")
        if not (Path(args.mine)/"site/large.json").exists():
            args.models = which()
        os.umask(0o077)  # these files start programs in this person's name, and the folder will hold the sign-in and the studies
        sys.exit(site(args))
    lock = open(P/".lock", "w")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        sys.exit(f"Another installer is at work in {P}.")
    signal.signal(signal.SIGINT, stop)
    signal.signal(signal.SIGTERM, stop)
    shutil.copy(SRC/"in-env", TOOLS/"bin/in-env")
    (names, left), failed = choose(args.want, args.accept.split(","), args.yes), {}
    if not (P/"site/large.json").exists() and (done("ravel") or "ravel" in names):  # the second question, also at the start, so that the build can run alone
        args.models = which()
        models(args.models)
    order = graphlib.TopologicalSorter({n: TABLE[n].get("needs", []) for n in names})
    order.prepare()
    if names:
        print(f"Installing {len(names)} tools into {P} with {CORES} processors. The full set takes about an hour on 30 processors, and several on a shared disk; each tool says when it is done.\n"
              "You may stop at any time (Ctrl-C) and give the same command again later.", flush=True)
    with cf.ThreadPoolExecutor(4) as pool:
        jobs = {}
        while order.is_active():
            for n in order.get_ready():
                missing = [m for m in TABLE[n].get("needs", []) if m in failed or m in left]
                if missing:
                    failed[n] = f"not tried, because it needs {', '.join(missing)}"
                    order.done(n)
                else:
                    jobs[pool.submit(install, n)] = n
            for job in cf.wait(jobs, return_when=cf.FIRST_COMPLETED).done if jobs else []:
                n = jobs.pop(job)
                try:
                    job.result()
                except Exception as e:
                    failed[n] = f"{e}"
                    print(f"  {n}: FAILED. {e}", flush=True)
                order.done(n)
    fonts()
    if bad := args.want != "site":
        print("\nReadiness check")
        bad = check(failed, left)
    if done("ravel"):
        site(args)
    sys.exit(bool(bad or failed))


if __name__ == "__main__":
    main()

"""The folder workflow/ beside an answer: with it a reader calculates the numbers again. Written from the record alone, for a study of any age."""

import hashlib, json, keyword, re, shutil
from importlib import metadata
from math import ceil, inf
from pathlib import Path

from . import bindings, repair
from .review import DATA

LARGE = 50_000_000  # bytes. A larger supplied file is named with its checksum and stays where it is. What a calculator made always comes along
START = "RAVEL_HOME=~/ravel-install ~/ravel-install/tools/main/bin/snakemake --cores 16"


def runs(s, files):
    """The runs behind these files, found backwards by name and content: first those of the answer, then the second calculations of the same steps.

    Also says which run made each input, and each delivered file."""
    ran = {k: f for k, f in s["effects"].items() if f["body"]["kind"] == "run" and f["status"] == "returned"}
    counted = {a.get("id"): step for step, w in s["work"].items() if w for a in w["arms"].values()}
    made, chosen, source = {}, {}, {}
    for k, f in ran.items():
        for name, h in f["receipt"]["outputs"].items():
            made.setdefault(h, []).append((k, name))

    def walk(h, ref, before=inf):
        """Prefer the recorded binding. Older records may have only the bytes and the order of the runs. A file that the review corrected before it was read has its maker by name."""
        able = [(k, n) for k, n in made.get(h) or sum(made.values(), []) if ran[k].get("closed", 0) <= before and (h in made or ref == f"{counted.get(k)}/{n}")]

        def rank(pair):
            k, n = pair
            body = ran[k]["body"]
            return (ref == f"{counted.get(k, body['target'])}/{n}", k in counted, body["role"] == "producer", k in chosen, ran[k].get("closed", 0))

        if able and ref not in s["ports"] and ("/" in ref or h not in s["ports"].values()):
            k, n = max(able, key=rank)
            return follow(k), n

    def follow(k):
        if k not in chosen:
            chosen[k] = ran[k]
            body = ran[k]["body"]
            refs = s["plan"]["steps"].get(counted.get(k, body["target"]), {}).get("inputs", {})
            source.update({(k, n): walk(h, refs.get(n, ""), ran[k]["issued"]) for n, h in body["inputs"].items()})
        return k

    products = bindings.products(s)
    makers = {n: walk(files[n], products.get(n, "")) for n in sorted(files, key=lambda n: n not in products)}
    main = set(chosen)
    for k in main:
        body = ran[k]["body"]
        if twins := [j for j, f in ran.items() if f["body"]["role"] != body["role"] and all(f["body"][x] == body[x] for x in ("target", "basis"))]:
            follow(max(twins, key=lambda j: (j in counted, ran[j].get("closed", 0))))
    return dict(sorted(chosen.items(), key=lambda pair: pair[1]["issued"])), main, makers, source


def unique(name, taken):
    while name in taken:
        name += "_2"
    return name


def write(s, store, folder, selected, *, draft=False):
    """A new folder, whole or not at all."""
    folder.mkdir(mode=0o700, parents=True)
    try:
        fill(s, store, folder, selected, draft)
    except BaseException:
        shutil.rmtree(folder, ignore_errors=True)
        raise
    return folder


def fill(s, store, folder, selected, draft):
    files = selected.get("measured", selected["files"])
    s = dict(s, access=selected.get("access", "expected"))
    if any(r["id"] == selected.get("revision") and "order" in r for r in s["revisions"]):
        row, work = bindings.behind(s, dict(selected, access=s["access"]))
        s = dict(s, plan=row["plan"], work=work)
    chain, main, makers, source = runs(s, files)
    plan = s["plan"]["steps"]
    repeats = {k: (plan.get(f["body"]["target"]) or {}).get("repeat") for k, f in chain.items()}
    loosest = max(((r["rtol"], r["atol"]) for r in repeats.values() if r), default=(1e-6, 0))  # for a file whose step has no comparison of its own
    protected = {*(s["contract"].get("disclosure") or {}).values(), s["contract"].get("confirmation")}
    fetched = (s.get("frame") or {}).get("got", {})
    names, rules, inputs, programs = {}, {}, {}, []
    for k, f in chain.items():
        names[k] = unique(f["body"]["target"] + "-second"*(k not in main), names.values())
        rule = re.sub(r"\W", "_", names[k])
        rules[k] = unique("step_"*(rule[0].isdigit() or keyword.iskeyword(rule) or rule in {"all", "second"}) + rule, rules.values())
    for sub in ("steps", "inputs", "expected/measured"):
        (folder/sub).mkdir(parents=True)
    ports = {h: n for n, h in s["ports"].items()}
    snake = []
    chips = sorted({p for f in chain.values() if (p := f["receipt"].get("provider", {}).get("processor"))})
    for k, f in chain.items():
        body, op, made = f["body"], f["body"]["op"], f["receipt"]["outputs"]
        profile, repeat, step, out = s["profiles"][op["tool"]], repeats[k], folder/"steps"/names[k], f"results/{names[k]}/"
        limit = max(body["seconds"], op.get("seconds") or 0)  # near the end of a study a run was given less than it asked for
        step.mkdir()
        (step/"program.py").write_text(op["program"] or "")
        given, away = {}, {}
        for n, h in body["inputs"].items():
            if (pair := source[k, n]) and chain[pair[0]]["receipt"]["outputs"][pair[1]] == h:  # what the review corrected comes along as it was read
                given[n] = f"results/{names[pair[0]]}/{pair[1]}"
                continue
            if h not in inputs:
                name = ports.get(h, n)
                name = f"{h[:8]}-{name}" if name in {"README.md", *(x["name"] for x in inputs.values())} else name
                size = store.get(h).stat().st_size
                kept = (size <= LARGE or h not in ports) and h not in protected
                address = fetched.get(name, {}).get("address", "")
                inputs[h] = dict(name=name, kept=kept, size=size, address=address,
                                 says=f"Put the file {name} into inputs/. It has {size} bytes and the sha256 {h}." + f" Its address is {address}"*bool(address))
                if kept:
                    shutil.copyfile(store.get(h), folder/"inputs"/name)
            given[n] = "inputs/"+inputs[h]["name"]
            if not inputs[h]["kept"]:
                away[given[n]] = dict(sha256=h, says=inputs[h]["says"])
        text = hashlib.sha256((op["program"] or "").encode()).hexdigest()
        compared = repeat and repeat["report"] in made and {x: repeat[x] for x in ("report", "fields", "rtol", "atol", "tolerances") if x in repeat}
        (step/"run.json").write_text(json.dumps(dict(
            step=body["target"], second=k not in main, tool=op["tool"], args=op["args"], seconds=limit, inputs=given, away=away, outputs=list(made),
            program=[n for n, h in made.items() if h == text and n not in given] if op["program"] else None,  # an asked file that is the program itself
            compare=compared or None, delivered={n: pair[1] for n, pair in makers.items() if pair and pair[0] == k},
            tolerance=(repeat["rtol"], repeat["atol"]) if repeat else loosest,
            processor=f["receipt"].get("provider", {}).get("processor"),
            profile={x: profile[x] for x in ("root", "command", "env", "mounts", "devices") if x in profile}), indent=1))
        if compared:
            (folder/"expected/measured"/names[k]).mkdir()
            shutil.copyfile(store.get(made[repeat["report"]]), folder/"expected/measured"/names[k]/repeat["report"])
        site = profile.get("site") or {}
        cores = str(profile.get("env", {}).get("CPUS") or (site.get("cpus-per-task") if isinstance(site, dict) else None) or 1)
        gpu = ", gpu=1"*bool(profile.get("devices") or "gpu" in json.dumps(site))
        snake.append(f"""rule {rules[k]}:
    input: {json.dumps([f"steps/{names[k]}/program.py", f"steps/{names[k]}/run.json", *(p for p in dict.fromkeys(given.values()) if p not in away)])[1:-1]}
    output: {json.dumps([out+n for n in made])[1:-1]}
    log: "logs/{names[k]}.out", "logs/{names[k]}.err"
    threads: {cores if cores.isdigit() else 1}
    resources: runtime={ceil(limit/60)}{gpu}
    shell: "python3 rerun.py run {names[k]} {{threads}}"
""")
        commands, known = ({p.name for p in (Path(profile["root"]).parent/x).glob("*")} - {"in-env"} for x in ("bin", "."))  # as long as the recorded installation stands
        used = sorted(({x for x in re.findall(r"""(?:/tools/|in-env\W+|TOOLS["'\]})+ ]*/)([A-Za-z][\w.-]+)""", op["program"] or "") if x in known or not known} | commands & set(re.findall(r"""["'/]([\w.+-]+)["']""", op["program"] or ""))) - {"bin"})
        took = f["receipt"].get("finished", 0) - f["receipt"].get("started", 0)
        programs.append(f"| {names[k]} | `steps/{names[k]}/program.py` | {op['tool']}{': '*bool(used)}{', '.join(used)} | {ceil(took/60)} min |")
    for name, h in files.items():
        if name.endswith(DATA) or store.get(h).stat().st_size <= LARGE:
            shutil.copyfile(store.get(h), folder/"expected"/name)
    results = lambda second: json.dumps([f"results/{names[k]}/{n}" for k, f in chain.items() if (k not in main) == second for n in f["receipt"]["outputs"]])[1:-1]
    # The two checks name no output: Snakemake would remove the table of a check that finds a difference.
    (folder/"Snakefile").write_text("# One rule for each recorded run of the answer. README.md says how to start it.\nworkdir: workflow.basedir\nlocalrules: all, second\n\n" + "".join(
        f"rule {rule}:\n    input: {results(second)}\n    shell: \"python3 rerun.py check{' second'*second}\"\n\n" for rule, second in (("all", False), ("second", True))) + "\n".join(snake))
    (folder/"config.yaml").write_text("# The folder of your RAVEL installation, for example ~/ravel-install. When it is empty, the variable RAVEL_HOME names it.\nravel:\n"
                                      "# Further folders of your machine that the programs read, for example [/opt/data]. HERE:THERE shows a folder at another place.\nshow: []\n")
    (folder/"inputs/README.md").write_text("# Supplied files and fetched sources\n\n| File | Bytes | sha256 | Address |\n|---|---|---|---|\n" + "".join(
        f"| {x['name']} | {x['size']} | {h} | {x['address']} |\n" for h, x in inputs.items())
        + "".join(f"\n{x['says']}\n" for x in inputs.values() if not x["kept"]))
    for name in ("rerun.py", "comparison.py"):
        shutil.copyfile(Path(__file__).with_name(name), folder/name)
    tools = [Path(s["profiles"][f["body"]["op"]["tool"]]["root"]).parents for f in chain.values()]
    if page := next((p[1]/"software.md" for p in tools if len(p) > 1 and (p[1]/"software.md").is_file()), None):
        shutil.copyfile(page, folder/"software.md")
    for there in repair.history(store.root):  # RAVEL's own program was changed while the study ran (repair)
        shutil.copytree(there/"files", folder/"repairs"/there.name/"files")
        for name in ("changes.patch", "why.json"):
            shutil.copyfile(there/name, folder/"repairs"/there.name/name)
    unmade = [n for n, k in makers.items() if not k]
    changed = [n for n, h in files.items() if selected["files"].get(n) != h]
    (folder/"README.md").write_text(f"""# Calculate the numbers again

{"This folder belongs to a draft: a provisional copy of a study, taken before its release." if draft else "This folder belongs to a delivered answer."} With one RAVEL installation on your machine, type in this folder:

    {START}

Put the place of your installation for `~/ravel-install`, or write it once into `config.yaml`. The programs in `steps/` run again from the files in `inputs/`, each in the closed box it was recorded in. The new files go to `results/` and what the programs print to `logs/`. At the end the numbers are compared with the recorded ones in `expected/`, by the tolerances of the study's own plan. There each file stands as it was calculated. If the review withdrew a number later, only the delivered file shows that. `check.md` is the table and `check.json` holds every number. The command ends with an error when a number disagrees. A simulation draws other random events on another kind of processor, or when one of its programs had no fixed seed, so read the quantities that carry an uncertainty first.

    {START} second

This runs the second, independent calculations of the same steps and compares them with their own recorded numbers, in `check-second.md`.

On a cluster, submit this command as one batch job. To give each step a job of its own, install the Snakemake plugin of your batch system, such as `snakemake-executor-plugin-slurm`, and add `--executor slurm --jobs 10`. Each step names its processors, its minutes and its GPU. The folder must then lie on a disk that every node sees.

## The steps

| Step | Program | Environment and the tools it names | Took |
|---|---|---|---|
{chr(10).join(programs)}

`run.json` beside each program holds its arguments, inputs, outputs and time limit. {"`software.md` lists the installed software. " if page else ""}A step also runs by hand, without RAVEL, where the packages and programs that it names are installed: copy its `program.py` and the files under `inputs` into a new folder `results/STEP`, each input under the name before the colon, and start `python3 program.py` there with the words of `args`. When all steps are done, `python3 rerun.py check` compares the numbers. A program that draws with `ravel.figures` needs RAVEL's Python package beside it. RAVEL {metadata.version("ravel-hep")} wrote this folder from the record of study {s["id"]}.{f" The recorded runs used {', '.join(chips)}. Another processor can change the last digits." if chips else ""}
""" + f"\n{', '.join(f'`{n}`' for n in changed)}: changed by the review after the calculation. The check covers the numbers as they were calculated.\n"*bool(changed)
        + (f"\n{', '.join(f'`{n}`' for n in unmade)}: no recorded run, so the file is only in `expected/`.\n" if unmade else "")
        + "\n`repairs/` holds what was changed in RAVEL's own program while the study ran, each change with its reason. Your installation does not have it.\n"*(folder/"repairs").exists())

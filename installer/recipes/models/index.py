"""The index of the model library: one line per model, made after build.py, by MadGraph's own reading of each model.
    index.py TOOLFOLDER INSTALLERFOLDER JOBS      writes TOOLFOLDER/INDEX.tsv
Columns: id, loads in, what it describes, paper, test process, test result, good for, source.
Every statement comes from the model's own files, from MadGraph's reading of them, from the FeynRules page of the model (pages.json) or from
the address the archive was fetched from. The test process is run: 100 events in the version of MadGraph that loads the model."""
import concurrent.futures as cf, glob, gzip, json, re, shutil, subprocess, sys
from pathlib import Path

import mgrun

T, SRC, JOBS = Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3])
TOOLS = T.parent
MG = {"3.7.0": (TOOLS / "madgraph-3.7/mg5", "mg5_aMC"), "2.9.27": (TOOLS / "madgraph-2.9/mg5", "mg5_aMC-2.9")}
WORK = Path.cwd() / "index-work"
PAGES = json.loads((SRC / "recipes/models/pages.json").read_text())
ADDRESS = {Path(r[4]).name: r[3] for r in (l.split("\t") for l in (SRC / "files.tsv").read_text().splitlines()[1:]) if r[4].startswith("models/")}
PAIR = {"a": "photon", "g": "gluon", "q": "quark", "l": "lepton", "nu": "neutrino", "w": "W", "z": "Z", "h": "Higgs"}  # model-facts.py SM
SPIN = {1: "scalar", 2: "fermion", 3: "vector boson", 4: "spin-3/2 fermion", 5: "spin-2 boson"}
USE = {  # what a kind of new particle is used for, from its quantum numbers and the Standard Model fields it meets in one vertex
    "Z'-like": "s-channel neutral resonance: dilepton, dijet, mediator to a dark sector",
    "dark-photon-like": "light neutral vector (kinetic mixing, hidden-sector portal): dilepton resonance, displaced decays",
    "W'-like": "charged resonance: lepton plus missing energy, dijet",
    "leptoquark": "leptoquark pair or single production: lepton plus jet",
    "diquark": "diquark production: dijet",
    "coloron-like": "colour-octet vector resonance: dijet, top pairs",
    "sgluon-like": "pair production of colour-octet scalars",
    "vector-like quark": "heavy quark partners: pair or single production, decay to W, Z or Higgs plus quark",
    "heavy neutrino": "heavy neutral leptons: same-sign dileptons, displaced decays",
    "heavy charged lepton": "heavy charged leptons: multilepton final states",
    "charged scalar": "charged Higgs-like scalar: production and decay to fermions",
    "neutral scalar": "extra Higgs-like scalar resonance: production and decay to bosons or fermions",
    "spin-2 resonance": "graviton-like resonance: diboson, dilepton",
    "dark sector": "dark-sector production with a mediator: missing energy plus jets or bosons",
    "coloured mediator": "coloured mediator to a dark sector: jets plus missing energy",
}


def kind(p):
    """Words for one new particle, with the tags the index uses. From spin, colour, charge and the Standard Model fields in one vertex."""
    s, c, neutral, one = p["spin"], p["color"], abs(p["charge"]) < 1e-6, set(p["single"])
    tags = []
    if s == 3 and c == 1:
        tags.append("Z'-like" if neutral else "W'-like")
        if neutral and 0 < p["mass"] < 91 and {"l+l", "q+q"} <= one:  # kinetic mixing: it meets every charged fermion
            tags.append("dark-photon-like")
    if s == 3 and c == 8:
        tags.append("coloron-like")
    if s == 1 and c == 8:
        tags.append("sgluon-like")
    if s in (1, 3) and c in (3, 6) and one & {"l+q", "nu+q"}:  # scalar or vector
        tags.append("leptoquark")
    if s in (1, 3) and c in (3, 6) and "q+q" in one:
        tags.append("diquark")
    if s == 1 and c == 3 and not one and p["pairs"]:
        tags.append("coloured mediator")
    if s == 2 and c == 3 and one & {"q+w", "q+z", "q+h"}:
        tags.append("vector-like quark")
    if s == 2 and c == 1 and neutral and one & {"l+w", "nu+z", "nu+h"}:
        tags.append("heavy neutrino")
    if s == 2 and c == 1 and not neutral and one & {"l+z", "l+h", "nu+w", "a+l"}:
        tags.append("heavy charged lepton")
    if s == 1 and c == 1 and not neutral:
        tags.append("charged scalar")
    if s == 1 and c == 1 and neutral and one:
        tags.append("neutral scalar")
    if s == 5:
        tags.append("spin-2 resonance")
    if c == 1 and neutral and not one and p["pairs"] and s in (1, 2, 3):
        tags.append("dark sector")
    colour = {1: "", 3: "colour-triplet ", 6: "colour-sextet ", 8: "colour-octet "}.get(c, f"colour-{c} ")
    words = f"{'' if c != 1 or not neutral else 'neutral '}{'charged ' if c == 1 and not neutral else ''}{colour}{SPIN.get(s, 'spin ' + str(s))}"
    # The Standard Model pairs it meets in one vertex, in words a search uses: "an axion-like particle with photons" finds "photon photon".
    meets = "; meets " + ", ".join(sorted(" ".join(PAIR.get(x, x) for x in m.split("+")) for m in one)) if one else ""
    return f"{p['name']} ({words}{''.join(', ' + t for t in tags if t != words)}, {p['mass']:.4g} GeV{meets})", tags


def run(version, cmds, name, limit=1500, also=()):
    """One MadGraph session in a folder of its own, as a recorded run sees the installation, removed afterwards. Gives (its output, the number of events)."""
    w = WORK / "run" / re.sub(r"\W", "_", name)
    shutil.rmtree(w, ignore_errors=True)
    text = mgrun.session(MG[version][1], w, cmds, limit, also=also)
    lhe = glob.glob(f"{w}/P/Events/run_01/unweighted_events.lhe.gz")
    events = gzip.open(lhe[0], "rt", errors="replace").read().count("<event>") if lhe else 0
    shutil.rmtree(w, ignore_errors=True)
    return text, events


def candidates(f):
    """Processes to try, the likeliest first: for each of the three lightest new particles its single production, its production through a loop,
    its pair, its pair with a jet (6 at most), then Standard Model processes (4)."""
    out, by = [], {p["pdg"]: p for p in f["particles"]}
    name = lambda pdg: by[pdg]["name"] if pdg in by else by[-pdg]["anti"] if -pdg in by else None
    for x in [p for p in f["new"] if p["mass"] > 0][:3]:
        pair = f"{x['name']} {x['name'] if x['self'] else x['anti']}"
        neutral = abs(x["charge"]) < 1e-6
        if neutral and x["spin"] in (1, 3) and x["single"] and x["mass"] < 6000:
            out.append(f"p p > {x['name']}")
        if f["nlo"] and neutral and x["color"] == 1 and x["spin"] == 1 and x["mass"] < 6000:
            out.append(f"p p > {x['name']} [noborn=QCD]")  # a scalar that couples to gluons only through a loop
        if x["mass"] < (2500 if x["color"] != 1 else 3000):
            out.append(f"p p > {pair}")
            if neutral and x["color"] == 1:
                out.append(f"p p > {pair} j")
    sm = [(11, -11), (6, -6), (24, -24), (25, 1)]
    return out[:6] + [f"p p > {name(a)} {name(b)}" for a, b in sm if name(a) and name(b)]


TINY = 1 / 3000 / 1000  # pb: fewer than one event in 3000 fb-1


def small(xs):
    """A cross section ('value +- error', pb) too small to show anything: 100 events then prove only that the process runs."""
    return float(xs.split()[0]) < TINY


def test(versions, processes, mid, also=()):
    """The first process that gives 100 events, in the first version of MadGraph that does it. versions is [(version, import argument)].
    Gives (process, version, events, cross-section, the reasons of the failures)."""
    failed, fallback = [], None
    for version, argument in versions:
        for i, proc in enumerate(processes):
            text, n = run(version, [f"import model {argument}", f"generate {proc}", "output P", "launch", "set nevents 100", "set iseed 1",
                                                  "set systematics_program none", "done"],
                          f"{mid}-{version}-{i}", also=also)
            xs = re.findall(r"Cross-section :\s*([0-9.eE+-]+ \+- [0-9.eE+-]+) pb", text)
            if n >= 100 and xs and not small(xs[-1]):
                return proc, version, n, xs[-1], failed
            if n >= 100 and xs:  # kept only if no other process gives a measurable rate
                fallback = fallback or (proc, version, n, xs[-1])
                continue
            errors = re.findall(r"str : ([^\n]+)", text) or re.findall(r"((?:\w+Error|InvalidCmd|No diagrams|Permission)[^\n]*)", text)
            failed.append(f"{version} {proc}: " + ("no answer in time" if text == "TIMEOUT" else errors[-1].strip()[:110] if errors else
                                                    "zero cross-section" if "zero cross section" in text else f"{n} events"))
    return (*fallback, failed) if fallback else (None, None, 0, "", failed)


def paper(mid, folder, page, address):
    own = set()
    for f in folder.glob("*"):
        if f.is_file() and f.suffix in (".py", ".log", ".txt", ".md", "") and f.stat().st_size < 3e6:
            own |= set(re.findall(r"arXiv[: ]*([0-9]{4}\.[0-9]{4,5})", f.read_text(errors="replace")))
    if own:
        return "arXiv:" + ", ".join(sorted(own)[:4]) + " (named in the model's own files)"
    if page and page["arxiv"]:
        return "arXiv:" + ", ".join(page["arxiv"][:4]) + " (cited on the model's page; not every one describes this model)"
    return "no paper named in the files or on a page; source " + (address or "unknown")


def line(row):
    mid, archive, a, b, n, err = (row + [""] * 6)[:6]
    template = a == "template"
    folder = T / ("templates" if template else "models" if (T / "models" / mid).is_dir() else "broken") / mid
    address = ADDRESS.get(archive, "")
    m = re.search(r"/wiki/([^/]+)/", address)
    page = PAGES.get(m[1]) if m else None
    form = "{}" if template else a if a != "no" else b
    note = f" (import model {form.format('PATH')})" if form not in ("{}", "no") else ""
    loads = "template: fill it with fill-svj, then 3.7.0 and 2.9.27" if template else \
            "3.7.0 and 2.9.27" + note if "no" not in (a, b) else f"2.9.27 only{note} (3.7.0: {err.strip()[:100]})" if a == "no" and b != "no" else \
            "3.7.0 only" + note if b == "no" and a != "no" else "neither: " + err.strip()[:160]
    f, proc, result, facts, also, params = None, "", "", folder, (), ""
    if template:  # the folder holds $placeholders; MadGraph reads a copy filled at one point, in a folder it can write
        text = (folder / "parameters.py").read_text()
        names = sorted(set(re.findall(r"\$(\w+)", text)))
        readme = (folder / "README.md").read_text().splitlines()[0] if (folder / "README.md").is_file() else ""
        params = f"; template parameters {' '.join(names)} ({' '.join(n.replace('_', ' ') for n in names)}); {re.sub(r'[][()]|https?://[^ )]*', '', readme)}"
        facts = WORK / "filled" / mid
        also = (facts,)
        shutil.rmtree(facts, ignore_errors=True)
        subprocess.run([sys.executable, str(SRC / "recipes/models/fill-svj.py"), str(folder), str(facts), *[f"{k}={v}" for k, v in
                        dict(mediator_mass=2000, dark_quark_mass=50, dark_yukawa=0.5).items() if k in names]], check=True, capture_output=True)
        a = b = "{}"
    versions = [(v, form_of_v.format(facts)) for v, form_of_v in (("3.7.0", a), ("2.9.27", b)) if form_of_v != "no"]
    if versions:
        version, argument = versions[0]
        env = "madgraph-3.7" if version == "3.7.0" else "madgraph-2.9"
        out = mgrun.run([str(TOOLS / "bin/in-env"), env, "python", str(SRC / "recipes/models/model-facts.py"), str(MG[version][0]), argument],
                        WORK / "facts" / mid, 900, also=also)
        try:
            f = json.loads([l for l in out.splitlines() if l.startswith("FACTS ")][-1][6:])
        except Exception:
            result = "MadGraph could not read the particles: " + (out.strip().splitlines() or ["no answer"])[-1][:120]
        shutil.rmtree(WORK / "facts" / mid, ignore_errors=True)
    if f:
        procs = (["p p > xd xd~"] if "s_spin1" in mid else ["p p > gv11 gv11~"]) if template else candidates(f)
        proc, version, n_ev, xs, failed = test(versions, procs, mid, also)
        result = f"{n_ev} events, {xs} pb, MadGraph {version}" if proc else "none of the tried processes made 100 events: " + "; ".join(failed)
        if proc and not any(x[k] in proc.split() for x in f["new"] for k in ("name", "anti")):
            result += "; a Standard Model process: it shows that the model runs, not that its new couplings do"
        if proc and small(xs):
            result += "; fewer than one event in 3000 fb-1: it shows that the process runs, not that the model gives a measurable rate"
        proc = proc or "-"
    new = [kind(p) for p in f["new"]] if f else []
    desc = (page["title"] + ": " + page["desc"][:240] + ". " if page else "") + mid.replace("_", " ")
    if f:
        parts = "new particles: " + "; ".join(k for k, _ in new[:5]) + (f"; {len(new) - 5} more" if len(new) > 5 else "") if new else \
                "no new particle, the Standard Model with changed couplings, operators or scheme"
        desc += f"; {parts}; coupling orders {' '.join(f['orders'])}{params}"
    else:
        desc += params
    tags = sorted({t for _, ts in new for t in ts})
    use = [USE[t] for t in tags] or (["Standard Model processes with changed couplings, operators or scheme"] if f and not new else [])
    use += (["NLO in QCD (counterterms present)"] if f and f["nlo"] else ["leading order"] if f else [])
    use += [f"model page category {', '.join(page['cats'])}"] if page and page["cats"] else []
    return "\t".join(re.sub(r"\s+", " ", x).strip() for x in
                     (mid, loads, desc, paper(mid, folder, page, address), proc, result, "; ".join(use) or "unknown", address))


def main():
    shutil.rmtree(WORK, ignore_errors=True)
    rows = [l.split("\t") for l in (T / "loads.tsv").read_text().splitlines()[1:]]
    with cf.ThreadPoolExecutor(JOBS) as pool:
        lines = list(pool.map(line, sorted(rows)))
    head = "id\tloads in\twhat it describes\tpaper\ttest process\ttest result\tgood for\tsource"
    (T / "INDEX.tsv").write_text("\n".join([head, *lines]) + "\n")
    shutil.rmtree(WORK, ignore_errors=True)
    ok = sum("events" in l.split("\t")[5] and "none" not in l.split("\t")[5] for l in lines)
    print(f"index: {len(lines)} models, {ok} with a test process that made 100 events")


main()

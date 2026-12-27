"""diagrammatica: the diagrams of a process, a dimensional estimate of each, and the FeynCalc script of the exact lowest-order result.
FeynGraph finds the diagrams; Diagrammatica (HEPTAPOD, arXiv:2603.26990, arXiv:2512.15867) turns them into its own form, estimates decay
widths and writes the scripts. Three things are done here: the couplings of the Standard Model are given with their factors, because
Diagrammatica's own values are for estimates only (its W coupling lacks 1/sqrt 2, its Yukawa coupling has sqrt 2 too much, its photon
couples to every fermion with e); the estimate of a cross section, which the paper describes and the code does not have; and the channel
and the sign of each diagram, without which the script silently takes the s channel and plus signs."""
import argparse, json, math, os, pathlib, re, shutil, subprocess, sys
import feyngraph
from tools.eda.feyncalc_codegen import SymbolicFeynCalcCodeGenerator
from tools.feyngraph.diagram_converter import DiagramConverter
from tools.feyngraph.model_mapping import get_particle_mass, nda_to_feyngraph_label
from tools.nda.nda_tool import EstimateDecayWidthNDATool
from tools.nda.symbolic_diagram import build_diagram_from_symbolic, parse_symbolic_diagram

E, G_W, SW2, V = 0.31345, 0.6517, 0.23122, 246.22  # at the Z mass, except V = (sqrt 2 G_F)^(-1/2) in GeV
GEV2_PB = 3.893794e8
INIT = 'If[StringQ[Environment["TOOLS"]], Get[Environment["TOOLS"] <> "/mathematica/init.m"]];\n'


def fermion(label):
    """Name, charge and weak isospin of the left-handed part of a fermion or antifermion; None for a boson."""
    name = re.sub(r"(_?bar|[+-])$", "", label)
    if name in ("u", "c", "t"): return name, 2 / 3, 0.5
    if name in ("d", "s", "b"): return name, -1 / 3, -0.5
    if name in ("e", "mu", "tau"): return name, -1.0, -0.5
    if name.startswith("nu"): return name, 0.0, 0.5
    return None


def coupling(labels, masses):
    """Type, coupling names and values of a vertex of the Standard Model. A vertex without fermions keeps Diagrammatica's own guess (None).
    No name has an underscore: in Mathematica that is a pattern."""
    fermions = [f for f in map(fermion, labels) if f]
    boson = next((x for x in labels if not fermion(x)), None)
    if len(labels) != 3 or len(fermions) != 2 or boson is None: return None
    name, charge, isospin = fermions[0]
    name = name.replace("_", "")
    if boson in ("W+", "W-"): return "chiral-3pt", {"gL": "gWL", "gR": "gWR"}, {"gWL": G_W / math.sqrt(2), "gWR": 0.0}
    if boson == "Z":
        g = G_W / math.sqrt(1 - SW2)
        return "chiral-3pt", {"gL": f"gL{name}", "gR": f"gR{name}"}, {f"gL{name}": g * (isospin - charge * SW2), f"gR{name}": -g * charge * SW2}
    if boson == "gamma": return "vector-3pt", f"eQ{name}", {f"eQ{name}": E * charge}
    if boson == "H": return "scalar-3pt", f"y{name}", {f"y{name}": masses.get(fermions[0][0], 0) / V}
    return None


def quark(p):
    return bool(re.fullmatch(r"[udscbt](bar|~)?", p["label"]))


def colour(spec):
    """Sum over the colours of the final state, average over those of the initial one, for lines of quarks that exchange nothing coloured."""
    into, out = sum(map(quark, spec["initial"])), sum(map(quark, spec["final"]))
    return 3.0 ** ((into + out) / 2 - into)


def describe(graph):
    """One diagram of FeynGraph as a specification: particles, vertices with the lines that meet there, couplings and their values."""
    d = DiagramConverter().convert(graph).to_dict()
    lines = {}
    for kind, group in (("in", graph.incoming()), ("out", graph.outgoing())):
        for i, leg in enumerate(group): lines.setdefault(leg.vertex().id(), []).append(f"{kind}:{i}")
    for i, p in enumerate(graph.propagators()):
        for v in p.vertices(): lines.setdefault(v.id(), []).append(f"prop:{i}")
    spec = {k: [{n: p.get(n) for n in ("label", "spin", "mass")} for p in d.get(k) or []] for k in ("initial", "final", "propagators")}
    for p, line in zip(sum(spec.values(), []), [*graph.incoming(), *graph.outgoing(), *graph.propagators()]):
        if p["spin"] is None: p["spin"] = abs(line.particle().spin()) / 2  # FeynGraph counts in halves, antifermions and ghosts negative
        if p["mass"] is None:
            try: p["mass"] = get_particle_mass(p["label"])
            except ValueError: pass  # a particle of a new model: its mass is left open
    masses = {fermion(p["label"])[0]: p["mass"] for p in sum(spec.values(), []) if fermion(p["label"])}
    vertices, values = [], {}
    for graph_vertex, vertex in zip(graph.vertices(), d["vertices"]):
        legs = lines[graph_vertex.id()]
        found = coupling([{"in": spec["initial"], "out": spec["final"], "prop": spec["propagators"]}[k][int(i)]["label"]
                          for k, i in (x.split(":") for x in legs)], masses)
        kind, name, value = found or (vertex["type"], vertex["coupling"], None)
        if value is None:
            value = {n: d["couplings"].get(n) for n in (name.values() if isinstance(name, dict) else [name])}
        vertices.append({"type": kind, "coupling": name, "legs": legs, **({} if found else {"guessed": True})})
        values.update(value)
    vertices.sort(key=lambda v: "in:0" not in v["legs"])  # the script takes the vertex of the first incoming particle first
    loops = len(spec["propagators"]) - len(vertices) + 1
    return {"topology": d["topology"], **spec, "vertices": vertices, "values": values, "color_factor": colour(spec), "loops": loops, "sign": graph.sign()}


def spin(p):
    return {"scalar": 0.0, "fermion": 0.5, "vector": 1.0}.get(p.get("spin"), p.get("spin"))


def channel(spec):
    """s, t or u of a tree diagram of 2 -> 2 with one line in between, or None."""
    if len(spec["propagators"]) != 1 or len(spec["vertices"]) != 2: return None
    first = set(spec["vertices"][0].get("legs", []))
    return next((c for c, pair in (("s", {"in:0", "in:1"}), ("t", {"in:0", "out:0"}), ("u", {"in:0", "out:1"})) if pair <= first), None)


def size(name, values):
    """A coupling as one number; of a left- and a right-handed one the root of the mean square."""
    parts = [values.get(n) for n in (name.values() if isinstance(name, dict) else [name])]
    return None if None in parts else math.sqrt(sum(x * x for x in parts) / len(parts))


def estimate(spec, energy, folder):
    """Width in GeV or cross section in pb from dimensional analysis, or the reason why there is none."""
    if spec["loops"]: return None, "loops are drawn, not estimated"
    unknown = [p["label"] for k in ("initial", "final", "propagators") for p in spec[k] if p.get("mass") is None or spin(p) is None]
    if unknown: return None, "no mass or spin known for " + ", ".join(sorted(set(unknown)))
    g = [size(v["coupling"], spec["values"]) for v in spec["vertices"]]
    if None in g: return None, "no value known for a coupling"
    if len(spec["initial"]) == 1:
        if spec["initial"][0]["mass"] <= sum(p["mass"] for p in spec["final"]): return None, "closed: the final state is heavier"
        diagram = {k: spec[k] for k in ("topology", "initial", "final", "color_factor")}
        diagram["vertices"] = [{"type": v["type"], "coupling": v["coupling"]} for v in spec["vertices"]]
        diagram["couplings"] = spec["values"]
        if spec["propagators"]: diagram["propagators"] = spec["propagators"]
        found = json.loads(EstimateDecayWidthNDATool(diagram=diagram, base_directory=str(folder), include_summary=False)._run())
        width = found.get("width_gev")
        return (width, None) if width is not None else (None, str(found.get("message") or found.get("error") or found.get("reason"))[:200])
    if len(spec["initial"]) != 2 or len(spec["final"]) != 2: return None, "a cross section is estimated for 2 -> 2 only"
    if energy <= sum(p["mass"] for p in spec["final"]): return None, "the collision energy is below the masses of the final state"
    # arXiv:2603.26990, appendix A: sigma ~ Phi_2 |M|^2 / 2s; every external particle carries half the energy.
    s, amplitude2 = energy ** 2, spec["color_factor"]
    for x in g: amplitude2 *= x * x
    for p in spec["initial"] + spec["final"]:
        amplitude2 *= {0.0: 1.0, 0.5: energy}.get(spin(p), 1 + s / 4 / p["mass"] ** 2 if p["mass"] else 1.0)
    for p in spec["initial"]:
        if not p["label"].startswith("nu"): amplitude2 /= 2 if spin(p) == 0.5 or (spin(p) and not p["mass"]) else 2 * spin(p) + 1
    # Four fermions and a vector boson between them: the sum over the spins is 16/3 in the s channel on average over the angle, and 32/3 in the t and u channel.
    vector = len(spec["propagators"]) == 1 and spin(spec["propagators"][0]) == 1 and all(spin(p) == 0.5 for p in spec["initial"] + spec["final"])
    if vector: amplitude2 *= 16 / 3 if channel(spec) == "s" else 32 / 3
    for p in spec["propagators"]:
        q2 = s if channel(spec) == "s" else -s / 2  # the momentum of a t or u channel at 90 degrees
        gap = abs(q2 - p["mass"] ** 2)
        if gap < 0.1 * s: return None, f"on the resonance {p['label']}: its width decides, not dimensions"
        if vector and q2 < 0 and p["mass"]: gap = p["mass"] * math.sqrt(p["mass"] ** 2 + s)  # there most of the rate lies at small angles
        amplitude2 *= (max(abs(q2), p["mass"] ** 2) if spin(p) == 0.5 else 1) / gap ** 2
    return amplitude2 / (8 * math.pi) / (2 * s) * GEV2_PB, None


def exact(specs, energy):
    """FeynCalc script of the sum of these diagrams, or the reason why there is none."""
    first = specs[0]; shape = len(first["initial"]), len(first["final"])
    if any(s["loops"] for s in specs): return None, "a diagram with a loop: MadGraph calculates one loop with a model made for it"
    if shape not in ((1, 2), (2, 2)): return None, "exact scripts exist for 1 -> 2 and 2 -> 2 only: use MadGraph or MadWidth"
    channels = [channel(s) for s in specs]
    if any(p["label"] == "g" for s in specs for p in s["initial"] + s["propagators"] + s["final"]):
        return None, "gluons, whose colour factors are not in it: use MadGraph"
    if len(set(channels)) > 1 and sum(map(quark, first["initial"] + first["final"])) == 4:
        return None, "quarks in several channels, whose interference has another colour factor: use MadGraph"
    if any(v.get("guessed") for s in specs for v in s["vertices"]): return None, "a vertex without a known coupling: give it in --spec"
    values = {k: v for s in specs for k, v in s["values"].items()}
    if shape == (2, 2): values["s"] = energy ** 2
    named = json.loads(json.dumps(specs))
    for s in named:  # a mass gets a name, so that the formula stays readable and the number can be put in at the end; massless bosons stay at 0
        for p in s["initial"] + s["final"] + s["propagators"]:
            if p.get("mass") is None or spin(p) is None: return None, "no mass or spin known for " + p["label"]
            if p["mass"] or spin(p) == 0.5:
                name = "M" + re.sub("[^A-Za-z0-9]", "", fermion(p["label"])[0] if fermion(p["label"]) else p["label"].rstrip("+-"))
                values[name], p["mass"] = p["mass"], name
    if None in values.values(): return None, "no value known for a coupling"
    built = [build_diagram_from_symbolic(parse_symbolic_diagram(s)) for s in named]
    maker = lambda c=None: SymbolicFeynCalcCodeGenerator(values=values, **({"channel": c} if c else {}))
    if shape == (1, 2): made = maker().generate(built[0])
    else:
        if None in channels: return None, "a diagram that is not the exchange of one particle"
        made = maker(channels[0]).generate(built[0], sqrt_s=energy) if len(specs) == 1 else \
            maker(channels[0]).generate_sum(list(zip(built, channels)), sqrt_s=energy, relative_signs=[s.get("sign", 1) * first.get("sign", 1) for s in specs])
    if not made.code: return None, "; ".join(made.warnings)
    code = made.code
    if shape == (1, 2):  # HEPTAPOD does this for 2 -> 2 only. FeynCalc refuses chiral vertices of D dimensions beside spinors of four
        code = code.replace("ampCC = ComplexConjugate[amp];", "amp = ChangeDimension[amp, 4];\nampCC = ComplexConjugate[amp];", 1)
    neutrinos = sum(p["label"].startswith("nu") for p in first["initial"])
    if neutrinos: code = re.sub(r"^nInit = (\d+);", lambda m: f"nInit = {int(m[1]) // 2 ** neutrinos};", code, flags=re.M)  # they have one helicity
    if len(specs) > 1:  # the script calls the mass in every propagator mProp0, also when the particles differ
        code = re.sub(r"^mProp0 = .*\n", "", code, flags=re.M)
        for i, s in enumerate(named, 1):
            code = re.sub(rf"^amp{i} = .*$", lambda m: m[0].replace("mProp0", str(s["propagators"][0]["mass"])), code, flags=re.M)
    warnings = list(made.warnings)
    if shape == (2, 2) and any(c != "s" and not s["propagators"][0]["mass"] for s, c in zip(named, channels)):
        warnings.append("a massless particle is exchanged at zero angle, so the total rate is infinite: the script gives dSigmaDt, to integrate between your own limits")
        code = code.split("(* Numeric evaluation")[0] + 'Print["No total rate: the exchange of a massless particle diverges at zero angle. Integrate dSigmaDt between your own limits."];\nPrint["STATUS: complete"];\n'
    return INIT + code, "; ".join(warnings)


def run(script):
    kernel = shutil.which("wolframscript")
    if not kernel: return "written, not run: there is no Mathematica kernel (wolframscript) here"
    out = subprocess.run([kernel, "-file", script.name], cwd=script.parent, capture_output=True, text=True, stdin=subprocess.DEVNULL)
    script.with_suffix(".log").write_text(out.stdout + out.stderr)
    return "\n    ".join(["run; its last lines (all in %s):" % script.with_suffix(".log").name] + out.stdout.strip().splitlines()[-8:])


def main():
    a = argparse.ArgumentParser(prog="diagrammatica", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("process", nargs="?", help='for example "Z > e+ e-" or "e+ e- > mu+ mu-"; antiparticles are bbar, nu_ebar, or b~, ve~')
    a.add_argument("--sqrt-s", type=float, metavar="GEV", help="energy of the collision in its rest frame; needed for two incoming particles")
    a.add_argument("--loops", type=int, default=0, metavar="N", help="exactly N loops (default 0)")
    a.add_argument("--model", metavar="FOLDER", help="a UFO model instead of the Standard Model: diagrams only, until you fill in the couplings")
    a.add_argument("--spec", metavar="FILE", nargs="+", help="instead of a process: diagrams as written here before, with your couplings and masses")
    a.add_argument("--most", type=int, default=50, metavar="N", help="treat only the first N diagrams (default 50)")
    a.add_argument("--out", type=pathlib.Path, default="diagrams", metavar="DIR", help="folder for the results (default diagrams)")
    a = a.parse_args()
    if bool(a.process) == bool(a.spec): sys.exit("give either a process or --spec")
    a.out.mkdir(parents=True, exist_ok=True)
    if a.spec: specs, total = [json.load(open(f)) for f in a.spec], len(a.spec)
    else:
        sides = [side.split() for side in re.split(r"\s*-?>\s+", a.process.strip())]
        if len(sides) != 2 or not all(sides): sys.exit('write the process as "Z > e+ e-"')
        def name(x):
            if a.model: return x
            try: return re.sub("^tau", "ta", nda_to_feyngraph_label(x))
            except ValueError: return x  # FeynGraph's own names, or it says what is wrong
        model = {"model": feyngraph.Model.from_ufo(a.model)} if a.model else {}
        try: found = list(feyngraph.generate_diagrams(*[[name(x) for x in side] for side in sides], a.loops, **model))
        except (SyntaxError, ValueError) as e: sys.exit(f"{e}. Names in this model: " + " ".join(p.name() for p in model.get("model", feyngraph.Model()).particles()))
        # At tree level the propagators here are those of the unitary gauge, which hold the Goldstone bosons already.
        if not a.loops: found = [d for d in found if not any(re.fullmatch(r"G[0+-]", p.particle().name()) for p in d.propagators())]
        total, specs = len(found), []
        for i, d in enumerate(found[:a.most], 1):
            specs.append(describe(d))
            d.draw_svg(str(a.out / f"diagram{i}.svg"))
    if not specs: sys.exit("no diagram: the model does not allow this process at this order")
    scattering = len(specs[0]["initial"]) > 1
    if scattering and not a.sqrt_s: sys.exit("two incoming particles: give the energy of the collision with --sqrt-s")
    unit = "pb" if scattering else "GeV"
    print(f"{total} diagram(s)" + (f", the first {len(specs)} treated" if total > len(specs) else ""))
    results = []
    for i, spec in enumerate(specs, 1):
        value, why = estimate(spec, a.sqrt_s, a.out)
        if not a.spec: (a.out / f"diagram{i}.json").write_text(json.dumps(spec, indent=1) + "\n")
        via = " ".join(p["label"] for p in spec["propagators"]) or "one vertex"
        kind = channel(spec) if scattering else None
        print(f"  {i}: {via}" + (f", {kind} channel" if kind else "") + ": " + (f"about {value:.2g} {unit}" if value is not None else f"no estimate ({why})"))
        results.append({"diagram": i, "between": via, "channel": kind, "estimate": value, "unit": unit, "why_not": why})
    print("  An estimate is good to a factor of two for a decay into two and for two fermions into two, else to ten or so. It says nothing about interference between the diagrams.")
    pole = [r["why_not"] for r in results if (r["why_not"] or "").startswith("on the resonance")]
    code, why = exact(specs, a.sqrt_s) if total == len(specs) and not pole else (None, pole[0] if pole else "not all diagrams were treated: raise --most")
    if code is None: print(f"  exact result: none ({why})")
    else:
        script = a.out / "exact.wl"; script.write_text(code)
        print(f"  exact lowest order, sum of the {len(specs)} diagram(s): {script}: {run(script)}" + (f"\n    {why}" if why else ""))
    (a.out / "estimates.json").write_text(json.dumps(results, indent=1) + "\n")


if __name__ == "__main__":
    main()

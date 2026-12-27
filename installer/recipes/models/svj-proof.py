"""The two dark-shower templates, filled and run. For each point: fill-svj, MadGraph computes the width of the mediator, and the width is compared
with the formula; then 100 events of a dark-sector process.
    svj-proof.py [--check] [--readonly]
Without --check: three points of each template. With --check: the first point of the s-channel template, and the index is looked at (the readiness check).
With --readonly the sessions run in a sandbox that cannot write outside their folder (for a run outside RAVEL's own sandbox).

The formulas (a vector mediator Y1 of mass M and a Dirac fermion of mass m, vector coupling g, r = m^2/M^2; and a coloured scalar of mass M that
decays to a quark and a dark fermion of mass m with Yukawa coupling y):
    Gamma(Y1 -> Xd Xd~) = g^2 M / (12 pi) (1 + 2 r) sqrt(1 - 4 r)         Gamma(Y1 -> d d~) = 3 g_d^2 M / (12 pi)  for a massless d
    Gamma(sd -> d gv~)  = y^2 M / (16 pi) (1 - r)^2                       for a massless d"""
import math, os, re, subprocess, sys, glob, gzip
from pathlib import Path

import mgrun

T = Path(os.environ["CONDA_PREFIX"]) if "CONDA_PREFIX" in os.environ else Path(__file__).resolve().parent
TOOLS = T.parent
CHECK, READONLY = "--check" in sys.argv, "--readonly" in sys.argv
POINTS = {  # mediator mass, dark quark mass (GeV), Yukawa coupling of the t-channel template
    "s": [(2000, 50, None)] if CHECK else [(1000, 10, None), (2000, 50, None), (3000, 100, None)],
    "t": [] if CHECK else [(1000, 10, 0.2), (2000, 50, 0.5), (3000, 100, 1.0)],
}
TEMPLATE = {"s": "DMsimp_SVJ_s_spin1", "t": "DMsimp_SVJ_t"}
PROCESS = {"s": "p p > xd xd~", "t": "p p > gv11 gv11~"}
WIDTH = {"s": (4900023, 5000521, -5000521), "t": (9000005, 1, -49001011)}  # the particle, and the two it decays to that are compared
MEDIATOR = {"s": "Y1", "t": "sd11"}


def expected(kind, M, m, y):
    r = m * m / M / M
    if kind == "s":  # gVXd = 1 in the template
        return M / (12 * math.pi) * (1 + 2 * r) * math.sqrt(1 - 4 * r)
    return y * y * M / (16 * math.pi) * (1 - r) ** 2


def point(kind, M, m, y, work):
    """(width from MadGraph, width from the formula, cross-section text, events) for one point."""
    tag = f"{kind}_{M}_{m}"
    folder = work / "model" / tag  # MadGraph reads "NAME-X/file" as the model NAME with the restriction X: no work folder is named after a model plus a dash
    args = [f"mediator_mass={M}", f"dark_quark_mass={m}"] + ([f"dark_yukawa={y}"] if y is not None else [])
    subprocess.run([sys.executable, str(T / "fill-svj.py"), str(T / "templates" / TEMPLATE[kind]), str(folder), *args], check=True, capture_output=True)
    text = mgrun.session(str(TOOLS / "bin/mg5_aMC"), work / "widths" / tag, [f"import model {folder}", f"compute_widths {MEDIATOR[kind]}"], 600, READONLY)
    assert (folder / "param_card.dat").is_file(), "MadGraph wrote no widths. Its output ends with:\n" + text[-1500:]
    pdg, a, b = WIDTH[kind]
    card = (folder / "param_card.dat").read_text()
    block = re.search(rf"DECAY +{pdg} +[0-9.eE+-]+.*?\n(.*?)\n#\n", card, re.S)[1]
    got = [float(l.split("#")[1]) for l in block.splitlines() if re.match(rf"\s*[0-9.eE+-]+\s+2\s+{a}\s+{b}\b", l)]
    assert got, f"MadGraph found no decay {pdg} -> {a} {b}"
    w = work / "events" / tag
    text = mgrun.session(str(TOOLS / "bin/mg5_aMC"), w, [f"import model {folder}", f"generate {PROCESS[kind]}", "output P", "launch", "set nevents 100",
                                                      "set iseed 1", "set systematics_program none", "done"], 1500, READONLY)
    xs = re.findall(r"Cross-section :\s*([0-9.eE+-]+) \+- ([0-9.eE+-]+) pb", text)
    lhe = glob.glob(f"{w}/P/Events/run_01/unweighted_events.lhe.gz")
    n = gzip.open(lhe[0], "rt").read().count("<event>") if lhe else 0
    return got[0], expected(kind, M, m, y), (float(xs[-1][0]), float(xs[-1][1])) if xs else None, n


def index_ok(xs):
    """The index is there. Its line for the s-channel template gives the cross-section that this run found (same point, process and seed), and so
    does its line for the first plain model that loads in both versions and was tested on p p > e- e+."""
    rows = [l.split("\t") for l in (T / "INDEX.tsv").read_text().splitlines()[1:]]
    assert len(rows) > 500, f"the index has {len(rows)} lines"
    assert all(len(r) == 8 for r in rows), "an index line has not 8 columns"
    plain = next(r for r in rows if r[1] == "3.7.0 and 2.9.27" and r[4] == "p p > e- e+" and "MadGraph 3.7.0" in r[5])
    text = mgrun.session(str(TOOLS / "bin/mg5_aMC"), Path.cwd() / "svj-work" / "plain",
                         [f"import model {T}/models/{plain[0]}", f"generate {plain[4]}", "output P", "launch", "set nevents 100", "set iseed 1",
                          "set systematics_program none", "done"], 1500, READONLY)
    now = re.findall(r"Cross-section :\s*([0-9.eE+-]+) \+- ([0-9.eE+-]+) pb", text)
    for row, found in ((next(r for r in rows if r[0] == TEMPLATE["s"]), xs), (plain, (float(now[-1][0]), float(now[-1][1])) if now else None)):
        old = re.match(r"100 events, ([0-9.eE+-]+) \+- ([0-9.eE+-]+) pb", row[5])
        assert old and found, f"{row[0]}: the index says {row[5]!r}, this run found {found}"
        assert abs(float(old[1]) - found[0]) < 5 * math.hypot(float(old[2]), found[1]), f"{row[0]}: index {old[1]} pb, now {found[0]} pb"
    return len(rows), sum(r[5].startswith("100 events") for r in rows), plain[0]


def main():
    work = Path.cwd() / "svj-work"
    bad, lines, first = [], [], None
    for kind in ("s", "t"):
        for M, m, y in POINTS[kind]:
            mad, formula, xs, n = point(kind, M, m, y, work)
            first = first or xs
            good = abs(mad / formula - 1) < 1e-3 and n == 100 and xs is not None
            bad += [] if good else [f"{kind} {M} {m}"]
            lines.append(f"{TEMPLATE[kind]} M={M} m={m}{'' if y is None else f' y={y}'}: width {mad:.6g} (formula {formula:.6g}), {n} events, "
                         f"{'' if xs is None else f'{xs[0]:.4g} +- {xs[1]:.2g} pb'}")
    print("\n".join(lines))
    if CHECK:
        lines_in_index, with_events, plain = index_ok(first)
        print(f"{lines_in_index} models in the index, {with_events} with a test process that made 100 events; "
              f"{plain} and the template reproduce the index; template point {lines[0].split(': ')[1]}")
    sys.exit(bool(bad))


main()

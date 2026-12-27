"""Proofs of EasyScan_HEP. Usage: check.py scan | sampler. Run in an empty folder.
scan: the example, a grid over m0 and m12 of SPheno. The row of the point SPS1a' must be what SPheno alone gives there, and its gluino the published
607.1 GeV within 2.5% (arXiv:hep-ph/0511344, Table 5).
sampler: a Gaussian likelihood of known mean and width, by each sampler. The width shows whether a chain follows the likelihood or a power of it."""
import csv, math, os, pathlib, re, shutil, subprocess, sys
HERE = pathlib.Path(__file__).resolve().parent
TOOLS = HERE.parent


def run(ini):
    p = subprocess.run(["easyscan", "--run", ini, "--overwrite", "replace"], capture_output=True, text=True)
    if p.returncode: sys.exit(p.stdout[-2000:]+p.stderr[-2000:])


def table(path):
    with open(path) as f:
        return [{k: float(v) for k, v in row.items()} for row in csv.DictReader(f)]


def scan():
    shutil.copy(HERE/"spheno.ini", "."); shutil.copy(TOOLS/"spectrum/test/sps1ap.in", "LesHouches.in"); shutil.copy("LesHouches.in", "alone.in")
    run("spheno.ini"); rows = table("grid/ScanResult.txt")
    subprocess.run(["SPheno", "alone.in", "alone.spc"], check=True, capture_output=True)
    alone = float(re.search(r"^\s+1000021\s+(\S+)", open("alone.spc").read(), re.M)[1])
    got = next(r["mglu"] for r in rows if (r["m0"], r["m12"]) == (70, 250))
    print(f"EasyScan_HEP 2.0: SPheno on a grid of m0 and m12, {len(rows)} points; gluino at SPS1a' {got:.1f}, SPheno alone {alone:.1f}, published 607.1 GeV")
    sys.exit(0 if len(rows) == 12 and abs(got-alone) < 1e-3 and abs(got/607.1-1) < 0.025 else 1)


def sampler():
    """x with 1.0 +- 0.5 and y with -1.0 +- 1.0, flat between -5 and 5: the evidence is 2 pi 0.5 1.0/100 with a likelihood of 1 at its top."""
    pathlib.Path("f.sh").write_text('#!/bin/bash\nread -r x y < in.dat; echo "$x $y" > out.dat\n'); os.chmod("f.sh", 0o755)
    pathlib.Path("in.dat").write_text("0 0\n")
    bad = []
    for method, points, file in (("MCMC", 800, "ScanResult.txt"), ("EMCEE", 4000, "EMCEEChain.txt"), ("DYNESTY", 200, "DynestySamples.txt")):
        pathlib.Path("s.ini").write_text(f"""[scan]
Result folder name: {method}
Scan method: {method}
Number of points: {points}
Random seed: 3
Input parameters: x, flat, -5, 5, 10, 0
                  y, flat, -5, 5, 10, 0
[program1]
Execute command: ./f.sh
Command path: ./
Input file: 1, in.dat
Input variable: x, 1, Position, 1, 1
                y, 1, Position, 1, 2
Output file: 1, out.dat
Output variable: u, 1, Position, 1, 1
                 v, 1, Position, 1, 2
[constraint]
Gaussian: u, 1, 0.5
          v, -1, 1
""")
        run("s.ini"); rows = table(f"{method}/{file}")
        if method == "EMCEE": rows = rows[len(rows)//8:]  # the walkers start at the first point and need some steps to spread
        last = rows[-1].get("log_evidence", 0)
        weight = [r["dwell"] if "dwell" in r else math.exp(r["log_weight"]-last) if "log_weight" in r else 1 for r in rows]
        for name, mean, width in (("x", 1, 0.5), ("y", -1, 1)):
            m = sum(w*r[name] for w, r in zip(weight, rows))/sum(weight)
            s = math.sqrt(sum(w*(r[name]-m)**2 for w, r in zip(weight, rows))/sum(weight))
            print(f"{method} {name}: {m:.2f} +- {s:.2f}, known {mean} +- {width}")
            if abs(m-mean) > 0.25*width or abs(s/width-1) > 0.15: bad.append(f"{method} {name}")
        if method == "DYNESTY":
            print(f"DYNESTY log evidence {last:.2f}, known {math.log(2*math.pi*0.5/100):.2f}")
            if abs(last-math.log(2*math.pi*0.5/100)) > 0.4: bad.append("DYNESTY evidence")
    sys.exit("; ".join(bad) if bad else 0)


{"scan": scan, "sampler": sampler}[sys.argv[1]]()

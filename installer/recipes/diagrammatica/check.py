"""One decay and one scattering against their textbook formulas. The exact width is compared too where a Mathematica kernel runs the script."""
import json, math, re, subprocess, sys

def run(process, out, *more):
    subprocess.run(["diagrammatica", process, "--out", out, *more], check=True, stdout=subprocess.DEVNULL)
    script = open(out + "/exact.wl").read()
    assert "<< FeynCalc`" in script and "STATUS: complete" in script and "ChangeDimension[amp" in script  # else FeynCalc refuses chiral vertices
    return [r["estimate"] for r in json.load(open(out + "/estimates.json"))]

alpha, sw2, gz2 = 0.31345 ** 2 / 4 / math.pi, 0.23122, 0.6517 ** 2 / (1 - 0.23122)  # the couplings that the command uses, at the Z mass
width = gz2 * ((sw2 - 0.5) ** 2 + sw2 ** 2) * 91.1876 / 24 / math.pi                # Z > e+ e-, massless electrons
photon = 4 * math.pi * alpha ** 2 / 3 / 30 ** 2 * 3.893794e8                        # e+ e- > mu+ mu- at 30 GeV through the photon, pb
z, mu, bhabha = run("Z > e+ e-", "z"), run("e+ e- > mu+ mu-", "mu", "--sqrt-s", "30"), run("e+ e- > e+ e-", "ee", "--sqrt-s", "30")
good = (len(z), len(mu), len(bhabha)) == (1, 2, 4) and "No total rate" in open("ee/exact.wl").read() and "No total rate" not in open("mu/exact.wl").read() and 0.5 < z[0] / width < 2 and 0.5 < mu[0] / photon < 2
try: log = open("z/exact.log").read()
except FileNotFoundError: exact = "script written, no kernel to run it"
else:
    found = re.search(r"NUMERICAL_RESULT\[width_GeV\]: *([0-9.]+)", log)
    exact = f"FeynCalc {found[1] if found else 'gave no width'}"
    good = good and found and abs(float(found[1]) / width - 1) < 0.001
print(f"Z>ee about {z[0]:.2g} GeV, textbook {width:.4f} ({exact}); ee>mumu {len(mu)} diagrams, photon about {mu[0]:.0f} pb, textbook {photon:.0f}; ee>ee {len(bhabha)}")
sys.exit(not good)

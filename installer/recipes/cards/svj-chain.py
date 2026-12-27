"""The chain of the dark-shower guide, from the template to the dark hadrons: fill the s-channel template, MadGraph makes 200 events of
p p > xd xd~, the codes are relabelled (5000521 becomes 4900101), Pythia reads them with pythia/dark-shower.cmnd. Run with the Python of pythia:
    in-env pythia python svj-chain.py
Known answers: without the relabelling no dark hadron is made; with it there are many per event, and of them the card's 0.3 decay invisibly (3 standard
errors, the decays of one event are not independent: the number is only found to be near)."""
import gzip, math, re, subprocess, sys
from pathlib import Path

import pythia8

T = Path(__file__).resolve().parent
TOOLS = T.parent
models = TOOLS / "models"
subprocess.run([str(TOOLS / "bin/fill-svj"), str(models / "templates/DMsimp_SVJ_s_spin1"), "model", "mediator_mass=2000", "dark_quark_mass=10"],
               check=True, capture_output=True)
Path("c.mg5").write_text(f"set automatic_html_opening False\nimport model {Path('model').resolve()}\ngenerate p p > xd xd~\noutput P\nlaunch\n"
                         "set nevents 200\nset iseed 1\nset systematics_program none\ndone\n")
run = subprocess.run([str(TOOLS / "bin/mg5_aMC"), "c.mg5"], capture_output=True, text=True)  # its exit status is 1 at the very end (a fault of its quit)
assert Path("P/Events/run_01/unweighted_events.lhe.gz").is_file(), "MadGraph made no events. Its output ends with:\n" + run.stdout[-1500:]
raw = gzip.open("P/Events/run_01/unweighted_events.lhe.gz", "rt").read()
inside = False
lines = []
for line in raw.splitlines(keepends=True):
    inside = line.startswith("<event>") or (inside and not line.startswith("</event>"))
    lines.append(re.sub(r"^(\s*)(-?)5000521\b", r"\g<1>\g<2>4900101", line) if inside and re.match(r"\s*-?\d+\s+-?\d+\s+\d+\s+\d+\s+\d+\s+\d+\s+[-+0-9.eE]", line) else line)
Path("raw.lhe").write_text(raw)
Path("relabelled.lhe").write_text("".join(lines))


def shower(events):
    p = pythia8.Pythia("", False)
    for s in ("Print:quiet = on", "Beams:frameType = 4", f"Beams:LHEF = {events}", "Random:setSeed = on", "Random:seed = 1"):
        p.readString(s)
    p.readFile(str(T / "pythia/dark-shower.cmnd"))
    assert p.init()
    n = mesons = invisible = 0
    while p.next():
        n += 1
        for q in p.event:
            if abs(q.id()) in (4900111, 4900113, 4900211, 4900213):
                mesons += 1
                invisible += any(abs(p.event[d].id()) in (51, 53) for d in q.daughterList())
    return n, mesons, invisible


n0, m0, _ = shower("raw.lhe")
n1, m1, inv = shower("relabelled.lhe")
share, sigma = inv / max(m1, 1), math.sqrt(0.3 * 0.7 / max(m1, 1))
ok = n0 == n1 == 200 and m0 == 0 and m1 > 5 * n1 and abs(share - 0.3) < 3 * sigma
print(f"{'' if ok else 'FAILED: '}MadGraph to Pythia: {n0} events without the relabelling make {m0} dark mesons, with it {m1 / n1:.1f} per event, "
      f"{share:.3f} of them decay invisibly (card 0.3, 3 sigma {3 * sigma:.3f})")
sys.exit(not ok)

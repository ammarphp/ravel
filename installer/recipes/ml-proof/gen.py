"""Make jets with Pythia 8: gen.py quark|gluon SEED EVENTS OUT.npz
Z(->nu nu) + one parton at 14 TeV, the recoiling parton is the label. The sample of a published test (arXiv:1810.05165, Table 3).
Writes the visible final-state particles of each event (px, py, pz, E) and the number of particles per event."""
import sys
import numpy as np
import pythia8

kind, seed, n, out = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
p = pythia8.Pythia("", False)
for s in ("Beams:eCM = 14000", "PhaseSpace:pTHatMin = 470", "PhaseSpace:pTHatMax = 580", "WeakZ0:gmZmode = 2",
          "WeakBosonAndParton:" + ("qg2gmZq" if kind == "quark" else "qqbar2gmZg") + " = on",
          "23:onMode = off", "23:onIfAny = 12 14 16", "Next:numberCount = 0", "Random:setSeed = on", f"Random:seed = {seed}"):
    p.readString(s)
p.init()
rows, counts = [], []
while len(counts) < n:
    if not p.next():
        continue
    flavours = [abs(e.id()) for e in p.process if e.status() == 23 and abs(e.id()) in (1, 2, 3, 21)]
    if kind == "quark" and (len(flavours) != 1 or flavours[0] == 21):
        continue  # the sample is u, d, s only
    vis = [(e.px(), e.py(), e.pz(), e.e()) for e in p.event if e.isFinal() and e.isVisible()]
    rows += vis
    counts.append(len(vis))
np.savez_compressed(out, p4=np.array(rows, dtype=np.float32), counts=np.array(counts))
print(kind, seed, n, "events,", len(rows), "particles")

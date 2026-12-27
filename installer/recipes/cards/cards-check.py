"""Readiness check of the cards: each is used for a small calculation whose answer is known. Run with the Python of the tool pythia.
    in-env pythia python cards-check.py [--old]
1. pythia/dark-shower.cmnd: Z' to dark quarks, shower. Of the dark mesons, the share that decays to invisible particles is the branching fraction of
   the card, 0.3 (3 standard errors), and none stays stable (the off-diagonal mesons stay stable if a card forgets them).
2. All ATLAS and CMS cards: events with one muon and one invisible particle, each of transverse momentum 100 GeV, back to back: neutralino, gravitino, sneutrinos, every code that
   invisible.py names, and a dark meson. The missing momentum is 100 GeV; for each code the median found must be within 5 percent, the true one within 0.1 percent, and no
   track is the particle's. The cards as Delphes ships them take most of these codes for hadrons, 52 and 55 for charged ones, and find a few GeV.
3. delphes/delphes_card_ATLAS_R04.tcl and delphes_card_CMS_R04.tcl: two pions 0.48 apart are two jets in nearly every event; in the standard cards,
   with radius 0.6 and 0.5, they are one. Isolated pions, so nothing else decides it.
4. dark-showers-tool: a card for a dark photon of c tau 10 cm; Pythia gives a mean proper decay time of 100 mm (3 standard errors).
5. The ATLAS and CMS cards: a K0S of 100 GeV that decays to two pions 2 m from the beam, behind the tracker, against a muon. The median missing momentum is below
   30 GeV. The cards as Delphes ships them lose the pions and find 100 GeV.
6. The cards with radius 0.4: jets of 50 to 200 GeV from QCD have the momentum of their true jets within 1.5 percent, and the softest jet in the centre has 20 to 20.5 GeV.
   As Delphes ships them the ATLAS jets are 5 percent too soft and the CMS jets 1.4 percent too hard, and the softest have 23.6 and 22.6 GeV: Delphes cuts before it sets the scale.
7. The ATLAS card, W decays with a missing momentum of 100 to 200 GeV: on average 0 to 3 percent too little, and each component 15.5 to 21 GeV wide. ATLAS has 1.3 to 1.7 percent and
   17 to 18.4 GeV (arXiv:1802.08168, figures 6 and 9), the card as shipped 8 percent too little.
With --old the card of 1 loses the off-diagonal mesons and the standard cards replace the others: the check must then fail."""
import math, random, re, statistics, subprocess, sys
from pathlib import Path

import pythia8

T = Path(__file__).resolve().parent
TOOLS = T.parent
OLD = "--old" in sys.argv
failed, results = [], []


def say(ok, text, short):
    print(("" if ok else "FAILED: ") + text)
    results.append(short)
    if not ok:
        failed.append(text)


def shower():
    card = (T / "pythia/dark-shower.cmnd").read_text()
    if OLD:  # the adverse example: only the diagonal mesons have their decays set
        card = "\n".join(l for l in card.splitlines() if not l.startswith(("4900211:", "4900213:")))
    p = pythia8.Pythia("", False)
    for s in ("Beams:eCM = 13000", "HiddenValley:ffbar2Zv = on", "4900023:m0 = 1000", "Print:quiet = on", "Random:setSeed = on", "Random:seed = 1"):
        p.readString(s)
    for line in card.splitlines():
        if line.strip() and not line.startswith("!"):
            p.readString(line)
    assert p.init()
    mesons, mine, invisible, left = (4900111, 4900113, 4900211, 4900213), 0, 0, 0
    for _ in range(600):
        if not p.next():
            continue
        for q in p.event:
            if abs(q.id()) in mesons:
                mine += 1
                invisible += any(abs(p.event[d].id()) in (51, 53) for d in q.daughterList())
                left += q.isFinal()
    share, sigma = invisible / mine, math.sqrt(0.3 * 0.7 / mine)
    say(abs(share - 0.3) < 3 * sigma and left == 0,
        f"dark-shower.cmnd: of {mine} dark mesons {share:.3f} decay to invisible particles (card 0.3, 3 sigma {3 * sigma:.3f}), {left} stay stable",
        f"dark mesons invisible {share:.3f} (0.3)")


def detector():
    random.seed(1)
    codes = [int(c) for c in re.findall(r"[0-9]+", re.search(r"CODES = \[(.*?)\]", (T / "invisible.py").read_text().replace("*range(51, 61)", ",".join(map(str, range(51, 61)))))[1])]
    codes += [1000022, 1000023, 1000025, 1000035, 1000045, 4900111, -1000012]
    event = lambda pid, ph, eta, m: f" {pid} 1 1 2 0 0 " + " ".join(f"{x:.8e}" for x in (
        100 * math.cos(ph), 100 * math.sin(ph), 100 * math.sinh(eta), math.sqrt(10000 * math.cosh(eta) ** 2 + m * m), m)) + " 0. 9."
    lines = ['<LesHouchesEvents version="1.0">', "<init>", " 2212 2212 6.5e3 6.5e3 0 0 0 0 3 1", " 1.0 0.0 1.0 1", "</init>"]
    for code in codes:
        for _ in range(40):
            phi = random.uniform(0, 2 * math.pi)
            lines += ["<event>", " 4 1 1.0 200. 0.0078 0.118", " 21 -1 0 0 0 0 0. 0. 100. 100. 0. 0. 9.", " 21 -1 0 0 0 0 0. 0. -100. 100. 0. 0. 9.",
                      event(13, phi, 0.5, 0.1056584), event(code, phi + math.pi, -0.5, 0.0), "</event>"]
    Path("gun.lhe").write_text("\n".join(lines + ["</LesHouchesEvents>"]) + "\n")
    env = str(TOOLS / "bin/in-env")
    reader = "import ROOT, sys; ROOT.gSystem.Load('libDelphes'); f = ROOT.TFile(sys.argv[1]); t = f.Get('Delphes')\n" \
             "for k in range(t.GetEntries()): t.GetEntry(k); print('EVENT', t.MissingET.At(0).MET, t.GenMissingET.At(0).MET, max([abs(x.PID) for x in t.Track if abs(x.PID) != 13] + [0]))"
    for detector in ("ATLAS", "CMS"):
        for kind, card in (("dark", f"{T}/delphes/delphes_card_{detector}_dark.tcl"), ("R04", f"{T}/delphes/delphes_card_{detector}_R04.tcl"), ("standard", f"{TOOLS}/detector/cards/delphes_card_{detector}.tcl")):
            if OLD:
                card = f"{TOOLS}/detector/cards/as_shipped/delphes_card_{detector}.tcl"
            Path(f"{detector}-{kind}.root").unlink(missing_ok=True)  # Delphes does not overwrite
            subprocess.run([env, "detector", "DelphesLHEF", card, f"{detector}-{kind}.root", "gun.lhe"], check=True, capture_output=True)
            out = subprocess.run([env, "detector", "python", "-c", reader, f"{detector}-{kind}.root"], check=True, capture_output=True, text=True).stdout
            rows = [[float(x) for x in line.split()[1:]] for line in out.splitlines() if line.startswith("EVENT")]
            found = {code: rows[40 * i:40 * i + 40] for i, code in enumerate(codes)}
            wrong = {code: round(statistics.median(x[0] for x in rs)) for code, rs in found.items()
                     if abs(statistics.median(x[0] for x in rs) - 100) > 5 or any(abs(x[1] - 100) > .1 or x[2] for x in rs)}
            say(not wrong and len(rows) == 40 * len(codes), f"{Path(card).name}: {len(codes) - len(wrong)} of {len(codes)} invisible codes leave 100 GeV of missing momentum and no track"
                + f"; not so, with the median found: {wrong}" * bool(wrong), f"{detector} {kind} invisible codes {len(codes) - len(wrong)}/{len(codes)}")


def radius():
    random.seed(2)
    four = lambda pid, ph, eta, m: f" {pid} 1 1 2 0 0 " + " ".join(f"{x:.8e}" for x in (
        100 * math.cos(ph), 100 * math.sin(ph), 100 * math.sinh(eta), math.sqrt(10000 * math.cosh(eta) ** 2 + m * m), m)) + " 0. 9."
    lines = ['<LesHouchesEvents version="1.0">', "<init>", " 2212 2212 6.5e3 6.5e3 0 0 0 0 3 1", " 1.0 0.0 1.0 1", "</init>"]
    for _ in range(300):
        phi = random.uniform(0, 2 * math.pi)
        lines += ["<event>", " 5 1 1.0 200. 0.0078 0.118", " 21 -1 0 0 0 0 0. 0. 150. 150. 0. 0. 9.", " 21 -1 0 0 0 0 0. 0. -150. 150. 0. 0. 9.",
                  four(211, phi, 0.76, 0.13957), four(-211, phi, 1.24, 0.13957), four(13, phi + math.pi, -0.5, 0.1056584), "</event>"]
    Path("pions.lhe").write_text("\n".join(lines + ["</LesHouchesEvents>"]) + "\n")
    env = str(TOOLS / "bin/in-env")
    reader = "import ROOT, sys; ROOT.gSystem.Load('libDelphes'); f = ROOT.TFile(sys.argv[1]); t = f.Get('Delphes'); n = 0\n" \
             "for k in range(t.GetEntries()): t.GetEntry(k); n += sum(j.PT > 50 and j.Eta > 0 for j in t.Jet) == 2\nprint('TWO', n / t.GetEntries())"
    for detector in ("ATLAS", "CMS"):
        found = {}
        for kind, card in (("R04", f"{T}/delphes/delphes_card_{detector}_R04.tcl"), ("standard", f"{TOOLS}/detector/cards/delphes_card_{detector}.tcl")):
            if OLD:
                card = f"{TOOLS}/detector/cards/delphes_card_{detector}.tcl"
            Path(f"{detector}-{kind}-jets.root").unlink(missing_ok=True)
            subprocess.run([env, "detector", "DelphesLHEF", card, f"{detector}-{kind}-jets.root", "pions.lhe"], check=True, capture_output=True)
            out = subprocess.run([env, "detector", "python", "-c", reader, f"{detector}-{kind}-jets.root"], check=True, capture_output=True, text=True).stdout
            found[kind] = float(re.search(r"TWO ([0-9.eE+-]+)", out)[1])
        say(found["R04"] > 0.7 and found["standard"] < 0.3, f"delphes_card_{detector}_R04.tcl: two pions 0.48 apart are two jets in {found['R04']:.0%} of the events, "
                                                             f"in the standard card in {found['standard']:.0%}", f"{detector} two jets {found['R04']:.0%} against {found['standard']:.0%}")


def far():
    random.seed(3)
    lines = ["HepMC::Version 3.02.06", "HepMC::Asciiv3-START_EVENT_LISTING"]
    for n in range(300):
        phi = random.uniform(0, 2 * math.pi)
        row = lambda k, up, pid, pt, ph, m, state: f"P {k} {up} {pid} {pt * math.cos(ph):.8e} {pt * math.sin(ph):.8e} 0. {math.hypot(pt, m):.8e} {m} {state}"
        lines += [f"E {n} 2 6", "U GEV MM", row(1, 0, 21, 0, 0, 0, 4), row(2, 0, 21, 0, 0, 0, 4), "V -1 0 [1,2]", row(3, -1, 13, 100, phi + math.pi, 0.1056584, 1),
                  row(4, -1, 310, 100, phi, 0.497611, 2), f"V -2 0 [4] @ {2000 * math.cos(phi):.6e} {2000 * math.sin(phi):.6e} 0. 2.000025e+03", row(5, -2, 211, 50, phi, 0.13957, 1), row(6, -2, -211, 50, phi, 0.13957, 1)]
    Path("far.hepmc").write_text("\n".join(lines + ["HepMC::Asciiv3-END_EVENT_LISTING"]) + "\n")
    env = str(TOOLS / "bin/in-env")
    reader = "import ROOT, sys; ROOT.gSystem.Load('libDelphes'); f = ROOT.TFile(sys.argv[1]); t = f.Get('Delphes'); m = []\n" \
             "for k in range(t.GetEntries()): t.GetEntry(k); m.append(t.MissingET.At(0).MET)\nm.sort(); print('MEDIAN', m[len(m) // 2])"
    for detector in ("ATLAS", "CMS"):
        found = {}
        for kind, folder in (("ours", "cards"), ("shipped", "cards/as_shipped")):
            card = f"{TOOLS}/detector/{'cards/as_shipped' if OLD else folder}/delphes_card_{detector}.tcl"
            Path(f"{detector}-{kind}-far.root").unlink(missing_ok=True)
            subprocess.run([env, "detector", "DelphesHepMC3", card, f"{detector}-{kind}-far.root", "far.hepmc"], check=True, capture_output=True)
            out = subprocess.run([env, "detector", "python", "-c", reader, f"{detector}-{kind}-far.root"], check=True, capture_output=True, text=True).stdout
            found[kind] = float(re.search(r"MEDIAN ([0-9.eE+-]+)", out)[1])
        say(found["ours"] < 30 and found["shipped"] > 90, f"delphes_card_{detector}.tcl: a K0S of 100 GeV that decays behind the tracker leaves {found['ours']:.1f} GeV of missing momentum, "
                                                         f"in the card as shipped {found['shipped']:.1f} GeV", f"{detector} K0S behind the tracker {found['ours']:.0f} GeV missing (as shipped {found['shipped']:.0f})")


def calibrated():
    env = str(TOOLS / "bin/in-env")
    jets = "Main:numberOfEvents = 2500\nHardQCD:all = on\nPhaseSpace:pTHatMin = 45.\n"
    decays = "Main:numberOfEvents = 3000\nWeakBosonAndParton:qqbar2Wg = on\nWeakBosonAndParton:qg2Wq = on\nPhaseSpace:pTHatMin = 90.\n24:onMode = off\n24:onIfAny = 11\n"
    start = "import ROOT, sys, math; ROOT.gSystem.Load('libDelphes'); f = ROOT.TFile(sys.argv[1]); t = f.Get('Delphes'); r, low = [], 99\n" \
            "away = lambda a, b: math.hypot(a.Eta - b.Eta, (a.Phi - b.Phi + math.pi) % (2 * math.pi) - math.pi)\nfor k in range(t.GetEntries()):\n    t.GetEntry(k)\n"
    response = start + "    true, seen = [*t.GenJet], [*t.Jet]\n    for g in true:\n        if 50 < g.PT < 200 and abs(g.Eta) < 2.4 and all(h is g or away(g, h) > 1 for h in true):\n" \
                       "            r += [j.PT / g.PT for j in sorted(seen, key=lambda j: away(j, g))[:1] if away(j, g) < .2]\n    low = min([low] + [j.PT for j in seen if abs(j.Eta) < 1.5])\nprint('MEAN', sum(r) / len(r), len(r), low)"
    missing = start + "    a, b = t.MissingET.At(0), t.GenMissingET.At(0)\n    if 100 < b.MET < 200: r.append((a.MET / b.MET - 1, (a.MET * math.cos(a.Phi) - b.MET * math.cos(b.Phi)) ** 2 + (a.MET * math.sin(a.Phi) - b.MET * math.sin(b.Phi)) ** 2))\n" \
                      "print('MEAN', sum(x for x, _ in r) / len(r), math.sqrt(sum(y for _, y in r) / len(r) / 2), len(r))"
    for detector, what, events, reader in (("ATLAS", "jets", jets, response), ("CMS", "jets", jets, response), ("ATLAS", "missing", decays, missing)):
        card = f"{TOOLS}/detector/cards/as_shipped/delphes_card_{detector}.tcl" if OLD else f"{T}/delphes/delphes_card_{detector}_R04.tcl"
        Path(f"{detector}-{what}.root").unlink(missing_ok=True)
        Path("run.cmnd").write_text(events + "Next:numberCount = 0\nBeams:eCM = 13000.\nRandom:setSeed = on\nRandom:seed = 5\n")
        subprocess.run([env, "detector", "DelphesPythia8", card, "run.cmnd", f"{detector}-{what}.root"], check=True, capture_output=True)
        out = subprocess.run([env, "detector", "python", "-c", reader, f"{detector}-{what}.root"], check=True, capture_output=True, text=True).stdout
        mean, *more = map(float, re.search(r"MEAN (.+)", out)[1].split())
        if what == "jets":
            say(abs(mean - 1) < 0.015 and 20 <= more[1] < 20.5, f"{Path(card).name}: jets of 50 to 200 GeV have {mean:.3f} of the momentum of their true jets ({more[0]:.0f} jets), the softest central one has {more[1]:.1f} GeV",
                f"{detector} jet scale {mean:.3f}, from {more[1]:.1f} GeV")
        else:
            say(-0.03 < mean < 0 and 15.5 < more[0] < 21, f"{Path(card).name}: missing momentum of 100 to 200 GeV is {mean:+.1%} off on average, each component {more[0]:.1f} GeV wide ({more[1]:.0f} events)",
                f"{detector} missing momentum {mean:+.1%}, {more[0]:.1f} GeV")


def tool():
    code = f"import sys; sys.path.insert(0, '{T}/dark-showers-tool'); import dark_shower; " \
           "dark_shower.dark_shower('darkphoton').pythia_card('dp.cmnd', 10.0, ctau=10.0, Nc=3, Nf=1, mH=125)"
    subprocess.run([str(TOOLS / "main/bin/python3"), "-c", code], check=True, capture_output=True)
    p = pythia8.Pythia("", False)
    p.readFile("dp.cmnd")
    for s in ("Print:quiet = on", "Random:setSeed = on", "Random:seed = 1"):
        p.readString(s)
    assert p.init()
    taus = [q.tau() for _ in range(400) if p.next() for q in p.event if q.id() == 999999 and not q.isFinal()]
    mean, sigma = statistics.mean(taus), 100 / math.sqrt(len(taus))
    say(abs(mean - 100) < 3 * sigma, f"dark-showers-tool: {len(taus)} dark photons, mean proper decay time {mean:.1f} mm (card 100, 3 sigma {3 * sigma:.1f})",
        f"dark photon proper decay time {mean:.0f} mm (100)")


shower()
detector()
radius()
far()
calibrated()
tool()
print("cards: " + "; ".join(results))
sys.exit(bool(failed))

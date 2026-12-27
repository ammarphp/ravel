"""check.py [--raw] : what the installer asks of detected.py, for ATLAS as shipped and for CMS with the numbers of a paper given by hand. 40,000 events with three true b jets, one light jet, one electron, three muons (one beside a jet, one from a tau), two photons (one with 3 GeV beside it, one with 10) and one tau, all of known momentum; the photons and the electron are also jets, as generated.
After detected.py the share that passes each working point must be the published one within 3 standard deviations. With --raw the untouched
objects are counted: every share is 1, and the check must fail."""
import array, math, os, random, subprocess, sys, tempfile
import ROOT
N = 40000; here = os.path.dirname(os.path.abspath(__file__)); tmp = tempfile.mkdtemp(); ALL = (1 << 27) - 1
f = ROOT.TFile(tmp + "/in.root", "recreate"); t = ROOT.TTree("ntuple", ""); V = {}
for k in ("el", "mu", "tau", "ph", "jet", "fatjet", "HSTruth"):
    for v in ("pt", "eta", "phi", "m", "id", "charge"):
        V[k + "_" + v] = ROOT.std.vector("int" if v in ("id", "charge") else "float")(); t.Branch(k + "_" + v, V[k + "_" + v])
met = [array.array("f", [x]) for x in (200., 0.)]; t.Branch("met_pt", met[0], "met_pt/F"); t.Branch("met_phi", met[1], "met_phi/F")
def put(k, *x):
    for v, y in zip(("pt", "eta", "phi", "m", "id", "charge"), x): V[k + "_" + v].push_back(y)
put("jet", 120., .5, 1., 10., ALL | 1 << 29, 0); put("jet", 50., -.5, 2., 5., ALL | 1 << 29, 0); put("jet", 120., 1., -2., 10., ALL | 1 << 27, 0); put("jet", 1900., -1.5, 2.5, 60., ALL | 1 << 29, 0)
put("jet", 113., .5, -1., 5., ALL | 1 << 27, 0); put("jet", 40., .5, 0., 1., ALL | 1 << 27, 0); put("jet", 120., -.5, 2.45, 5., ALL | 1 << 27, 0); put("el", 40., .5, 0., 0., ALL, 1); put("mu", 40., .5, 3., .1, ALL, 1); put("mu", 40., 1., -1.75, .1, ALL, 1); put("mu", 40., -1.5, -.5, .1, ALL, 1); put("HSTruth", 30., -1.5, -.48, 0., -2130706416, 0); put("HSTruth", 20., -1.5, -.49, 0., 16777230, 0); put("HSTruth", 100., 0., 1.5, 0., 17777255, 0); put("ph", 110., .5, -1., 0., 0x703, 0); put("ph", 110., -.5, 2.45, 0., 0x703, 0); put("tau", 100., -.5, .5, 1., ALL & ~(1 << 11), 1)
put("mu", 15., -.5, 3., .1, 0, 1); put("el", 15., -1., -3., 0., 0, 1)  # from hadrons, 2 and 9 GeV beside them
for _ in range(N): t.Fill()
with open(tmp + "/e.hepmc", "w") as o:  # and as particles, with two pions of 20 GeV that have 1 and 3 GeV beside them, and an electron of 7 GeV
    line = lambda c, p, eta, phi: f"P 1 0 {c} {p*math.cos(phi):.6g} {p*math.sin(phi):.6g} {p*math.sinh(eta):.6g} {p*math.cosh(eta):.6g} 0 1\n"
    one = "".join(line(*x) for x in ((-13, 15., -.5, 3.), (211, 2., -.5, 2.9), (-11, 15., -1., -3.), (211, 9., -1., -2.9), (211, 20., 0., 1.), (-211, 1., 0., 1.2), (-211, 20., 0., -1.), (211, 3., 0., -1.2), (11, 7., 1.5, 0.), (12, 50., 1.5, .1), (22, 110., .5, -1.), (211, 3.5, .5, -1.25), (22, 110., -.5, 2.45), (211, 10., -.5, 2.3)))
    o.write("HepMC::Version 3.02.06\nHepMC::Asciiv3-START_EVENT_LISTING\n"); [o.write(f"E {i} 0 10\nU GEV MM\n" + one) for i in range(N)]; o.write("HepMC::Asciiv3-END_EVENT_LISTING\n")
t.Write(); f.Close(); bad = 0
def count(out, hits):
    f = ROOT.TFile(out); t = f.Get("ntuple"); n = {}
    for e in range(N):
        t.GetEntry(e)
        for k, h in hits.items(): n[k] = n.get(k, 0) + h(t)
    return n
def check(want, hits, *options):
    global bad; out = tmp + "/in.root"
    if "--raw" not in sys.argv: out = tmp + "/out.root"; subprocess.check_call([sys.executable, here + "/detected.py", tmp + "/in.root", out, "--seed", "7", *options])
    n = count(out, hits)
    for k, w in want.items():
        p = n[k]/N; ok = abs(p - w) < 3*((w*(1 - w)/N)**.5 + .003); bad += not ok; print("%-28s %.4f  published %.4f  %s" % (k, p, w, "ok" if ok else "WRONG"))
sys.path.insert(0, here); from detected import M_BITS, MI_BITS, score
def light_in(t):  # two b jets of 80, 60, 40% and one light jet of 10, 1, 0.1%: is it among the best two? Exactly in 0.1650 of all events, spread evenly in 0.2213; by momentum always, with the tagged ones first by momentum in 0.644
    return sorted((score(e, 1 - random.random(), t), k) for k, e in enumerate(((.1, .01, .001), (.8, .6, .4), (.8, .6, .4))))[0][1] != 0
def wrong(t):  # a jet that passes a tight point and not a loose one, or lies in the order below a jet that passes fewer points
    J = [([getattr(t, "jet_" + k)[i] for k in ("85", "80", "77", "70", "60")], t.jet_score[i], t.jet_score2[i]) for i in range(4)] if "--raw" not in sys.argv else [([0, 1], 0, 0)]
    return any(sorted(h, reverse=True) != h or int(x) != int(y) for h, x, y in J) or any(sum(h) > sum(g) and x <= y for h, x, _ in J for g, y, _ in J)
bit = lambda k, i, b: lambda t: getattr(t, k + "_id")[i] >> b & 1
# published: 2211.16345 (figures 11a, 15a), ATL-PHYS-PUB-2021-003 (figure 7), 1907.05120 (table 4) with ATLAS-CONF-2018-006 (table 5), 1908.00005 (reconstruction .967 x tight .782), 2012.00578 (medium .975), ATL-PHYS-PUB-2015-045 (figure 3, .721) x ATL-PHYS-PUB-2019-033 (medium .75), ATL-PHYS-PUB-2016-014 (tight .97) x 1908.00005 (figure 26, .932).
# The muon from a tau: loose .989, and its impact parameter, an exponential of mean 87 um/1.777 GeV x (30 sin .02 + 20 sin .01) GeV smeared by its error, below 3 errors.
norm = lambda x: (1 + math.erf(x/2**.5))/2; error = math.sqrt(200 + 3.5**2*math.cosh(1.5)); q = error/(87/1.777*(30*math.sin(.02) + 20*math.sin(.01)))
below = lambda n: norm(n) - math.exp(q*q/2 - n*q)*norm(n - q)
# The muon 0.25 from a jet: identification .989 x isolation .969 as published, x .61 of our own calculation (detected.py)
check({"light jet among the best two": .1650, "the same, spread evenly": .2213, "tight without loose, or order wrong": 0., "b 77%, 120 GeV": .805, "b 70%, 120 GeV": .744, "b 70%, 50 GeV": .701, "b 77%, 1900 GeV": .261, "light 77%, 120 GeV": .0144/.016/110, "electron tight, 40 GeV": .967*.782, "tau medium, 100 GeV": .721*.75, "muon medium, 40 GeV": .975, "muon from a b hadron, loose": .989, "photon with 10 GeV beside it, tight": 0., "photon tight, 110 GeV, 3 GeV beside it": .97, "muon isolated beside a jet": .989*.969*.61, "muon from a tau at the beam": .989*(below(3) - below(-3))},
      {"light jet among the best two": lambda t: light_in(False), "the same, spread evenly": lambda t: light_in(True), "tight without loose, or order wrong": wrong, "b 77%, 120 GeV": bit("jet", 0, 5), "b 70%, 120 GeV": bit("jet", 0, 6), "b 70%, 50 GeV": bit("jet", 1, 6), "b 77%, 1900 GeV": bit("jet", 3, 5), "light 77%, 120 GeV": bit("jet", 2, 5), "tau medium, 100 GeV": bit("tau", 0, 1), "electron tight, 40 GeV": bit("el", 0, 3), "muon medium, 40 GeV": bit("mu", 0, 1), "muon isolated beside a jet": bit("mu", 1, 8), "muon from a tau at the beam": bit("mu", 2, 16),
       "photon tight, 110 GeV, 3 GeV beside it": lambda t: t.ph_id[0] >> 1 & t.ph_id[0] >> 10 & 1, "photon with 10 GeV beside it, tight": lambda t: t.ph_id[1] >> 1 & t.ph_id[1] >> 10 & 1,
       "muon from a b hadron, loose": lambda t: bit("mu", 3, M_BITS["loose"][0])(t) & bit("mu", 3, MI_BITS["loose"][0])(t)}, "--event", tmp + "/e.hepmc")
# CMS 1712.07158, table 6 at 120 GeV and, at 1900 GeV, .506 x the fall in 2205.01835 (figure 2), and 2012.06888, figures 27 for the photon, 4 and 26 for the electron, 1804.04528, table 6 and figure 8, for muons, the second at |eta| 1, 0.25 from a jet, in a cone that shrinks; then a point as a paper states it: 65%, 13%, 1.6% at 50 GeV
# In CMS's released events a photon with 3 to 4 GeV beside it keeps the loose point in .865 of the cases of a lone one (.85 where they are counted in its jet), one with 10 GeV in .57 or .50. The .89
# of figure 27 is an average and is divided by its mean .952 in quiet events. .945 have no pixel hits; the jet of a lone electron passes the jet identification in .77, that of the first photon in .985
jet_at = lambda phi: lambda t: any(abs(t.jet_phi[i] - phi) < .1 and abs(t.jet_eta[i] - .5) < .1 for i in range(len(t.jet_pt))); PH, PJ = .89/.952*.865, .89/.952*.85
pion = lambda phi: lambda t: any(t.track_isolated[i] and t.track_id[i] == 211 and abs(t.track_phi[i] - phi) < .1 for i in range(len(t.track_pt))) if "--raw" not in sys.argv else 1
check({"isolated pion": 1., "pion with 3 of 20 GeV beside it": 0., "electron track of 7 GeV": 1., "muon from a b hadron, loose": .99*.9977, "the same, tight isolation": .99*.9977, "electron from a b hadron, 9 GeV": 0., "CMS photon with 3 GeV beside it": PH, "the same, no pixel hits": PH*.945, "CMS photon with 10 GeV beside it": PH/.865*.57, "jet of the photon": .985, "jet of the lone electron": .77},
      {"isolated pion": pion(1.), "pion with 3 of 20 GeV beside it": pion(-1.), "electron track of 7 GeV": lambda t: "--raw" not in sys.argv and any(t.track_id[i] == 11 and t.track_isolated[i] for i in range(len(t.track_pt))), "muon from a b hadron, loose": lambda t: t.mu_id[3] & 1 and t.mu_id[3] >> 11 & 1, "the same, tight isolation": lambda t: t.mu_id[3] >> 8 & 1, "electron from a b hadron, 9 GeV": lambda t: t.el_id[1] >> 11 & 1 or "--raw" in sys.argv, "CMS photon with 3 GeV beside it": bit("ph", 0, 0), "the same, no pixel hits": bit("ph", 0, 1), "CMS photon with 10 GeV beside it": bit("ph", 1, 0), "jet of the photon": jet_at(-1.), "jet of the lone electron": jet_at(0.)},
      "--experiment", "CMS", "--event", tmp + "/e.hepmc")
raw = "--raw" in sys.argv; tag = lambda k, i: (lambda t: 1) if raw else lambda t: getattr(t, "jet_" + k)[i]
check({"CMS medium b, 120 GeV": .691, "CMS tight b, 120 GeV": 0.516, "CMS loose light, 120 GeV": 0.1079, "CMS medium b, 1900 GeV": .302, "CMS medium light, 120 GeV": .0107, "own point b, 50 GeV": .65, "CMS photon, 3 GeV of its jet": PJ, "CMS electron tight, 40 GeV": .965*0.7822, "CMS muon tight, 40 GeV": .99*.960*.978, "CMS muon beside a jet": .99*.9977*.9946*.87}, {"CMS medium b, 120 GeV": tag("M", 0), "CMS tight b, 120 GeV": tag("T", 0), "CMS loose light, 120 GeV": tag("L", 2), "CMS medium b, 1900 GeV": tag("M", 3), "CMS medium light, 120 GeV": tag("M", 2), "own point b, 50 GeV": tag("P", 1), "CMS photon, 3 GeV of its jet": bit("ph", 0, 0), "CMS electron tight, 40 GeV": bit("el", 0, 3), "CMS muon tight, 40 GeV": lambda t: t.mu_id[0] >> 2 & t.mu_id[0] >> 13 & 1, "CMS muon beside a jet": lambda t: t.mu_id[1] & t.mu_id[1] >> 9 & 1},
      "--experiment", "CMS", "--btag", "P=.65,.13,.016@50")
from detected import Step
old = Step(dl1=True); hard = lambda t: "77" in old([(1900., -1.5, 2.5, "b")])[0][0].passes
check({"b 77%, 1900 GeV, DL1": .126, "the same for MV2c20": .126, "the same in a program of its own": .126}, {"b 77%, 1900 GeV, DL1": bit("jet", 3, 5), "the same for MV2c20": bit("jet", 3, 2), "the same in a program of its own": hard}, "--dl1")
step = Step("CMS"); mine = lambda t: step([(120., .5, 1., "b"), (50., -.5, 2., "b"), (120., 1., -2., "light"), (40., .5, 0., "light")], [(40., .5, 0., 11), (15., -.5, 3., -13, True), (110., .5, -1., 22)], [(40., .5, 0., 11), (110., .5, -1., 22), (3.5, .5, -1.25, 211), (15., -.5, 3., -13), (2., -.5, 2.9, 211), (20., 0., 1., 211)])
check({"own program, medium b, 120 GeV": .691, "own program, electron tight, 40 GeV": .965*.7822, "own program, muon from a b hadron": .99*.9977, "own program, two tracks": 1., "own program, photon with 3 GeV": PH, "own program, lone electron's jet": .77, "gravitino in the missing momentum": 1.},
      {"own program, medium b, 120 GeV": lambda t: raw or "M" in mine(t)[0][0].passes, "own program, electron tight, 40 GeV": lambda t: raw or any(l.id == 11 and "tight" in l.passes for l in mine(t)[1]),
       "own program, muon from a b hadron": lambda t: raw or any(l.id == -13 and {"loose", "iso_mini"} <= l.passes for l in mine(t)[1]), "own program, two tracks": lambda t: raw or [x.id for x in mine(t)[2] if x.isolated] == [11, 13, 211], "own program, photon with 3 GeV": lambda t: raw or any(l.id == 22 for l in mine(t)[1]), "own program, lone electron's jet": lambda t: raw or any(j.pt == 40. for j in mine(t)[0]),
       "gravitino in the missing momentum": lambda t: abs(t.met_pt - math.hypot(200 + 100*math.cos(1.5), 100*math.sin(1.5))) < .1}, "--only", "photon")
print("PASS" if not bad else "FAIL"); sys.exit(bool(bad))

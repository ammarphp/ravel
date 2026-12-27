"""detected IN OUT [--experiment ATLAS|CMS] [--btag NAME=b,c,light[,tau][@PT]] [--electron E] [--muon E] [--photon E] [--jets loose|tight] [--dl1] [--event e.hepmc] [--only btag,lepton,photon,jet] [--seed N]
Give generated objects the published efficiencies and resolutions of the experiment, before any selection runs on them.
    slimMaker --input-files e.hepmc -o slim.root; detected slim.root det.root --event e.hepmc
OUT keeps the form of IN, so SimpleAnalysis reads it, and so does any selection of your own, with its jets still in falling pT as slimMaker wrote them; its jets have lost the neutrinos, for ATLAS also the muons, that slimMaker clusters into them; jet_NAME is 1 for a jet tagged at that working point.
jet_score orders the jets by tag: wherever a paper takes the most b-like jets, the highest score or the leading tagged jet by score, take the highest jet_score, also among untagged
jets. Never fill up by momentum, and never draw tags again. Its whole part is the number of working points passed and rests on the published rates. A few points do not give the measured
distribution: the order of two jets that pass the same points is an interpolation. In jet_score the rates of two flavours are powers of each other between two points: the main shape,
because it returns a published point best when one leaves that out and predicts it from its neighbours. jet_score2 spreads each flavour evenly. Same jets, same tags: run your selection
with both, and give the change of the yield as the uncertainty of this order.
The paper at hand sets the level of a working point, the published curve of the experiment its shape against pT. NAME=b,c,light are the
efficiencies in simulated ttbar events; with @PT they hold at that jet pT in GeV. Fractions such as 1/110 are allowed.
Without --btag: ATLAS 85, 80, 77, 70, 60 (percent), CMS L, M, T of DeepCSV. For ATLAS a NAME among these also sets the words of the routine.
--event, the file that slimMaker read, gives what needs the particles around: isolated tracks, and leptons from b and c hadrons.
Isolated tracks are objects of their own (track_pt, _eta, _phi, _charge). Wherever a paper or its cut table has a veto on isolated tracks, on further leptons or on taus by their track,
its selection needs this list: without it a signal with W or Z bosons keeps 3 to 5% too many events, one with jets alone 1 to 2%. track_id is 11, 13 or 211 (hadron), track_around the
momentum of the other charged particles in the cone over its own, track_isolated 1 for the usual definition: CMS electrons and muons above 5 GeV below 0.2, hadrons above 10 GeV below
0.1, cone 0.3 (1704.07781, which also asks for a transverse mass with the missing momentum below 100 GeV); ATLAS above 10 GeV, no other track above 3 GeV within 0.4 (1407.0583, there of
the charge opposite to the lepton). Leave out the track of a lepton you have selected. Beside the steps for tracks in the cut tables of five signals of 1704.07781, which come from CMS's
fast simulation, hadron tracks cost 0.93 +- 0.05 of the printed share: no factor is needed.
Leptons from b and c hadrons get their words from the particles around them, and most fail. Without --event they have none, and a veto on further leptons does not see them.
--electron, --muon, --photon: identification and isolation far from jets together, in place of the tables: 0.8, or against pT .40@20,.45@25,.70@60, and with ;1.5:.30@20,.60@60 from
|eta| 1.5 on. The tables are the experiment's general ones. What a search publishes on its own leptons beats them: look in its text, its HEPData record and the maps CMS lists per search.
At the end stands which share of the generated leptons passes each word: lay it beside the sentence of the paper on its leptons, and ask your selection for the words it needs.
CMS in the words of SimpleAnalysis: EVeryLooseLH, ELooseLH, EMediumLH, ETightLH are its veto, loose, medium and tight points (95, 90, 80, 70%), MuLoose, MuMedium, MuTight its own.
EIsoFCLoose and EIsoFCTight, MuIsoFCLoose and MuIsoFCTightTrackOnly hold what a jet beside the lepton takes from the isolation in a fixed cone, EIsoBoosted and MuIsoBoosted in one that
shrinks with pT (mini-isolation, in most of its searches for new particles; where these also ask for more than about 0.8 of the pT of the jet around the lepton, take the loose word).
Photons: a published isolation is an average over photons with little beside them. The step takes what lies beside this one, from the particles around it (--event) or from the generated jet
that holds it, and lets it pass more or less often. Among jets one photon in five to ten is lost this way, at any momentum. CMS: ph_loose is identification with isolation, ph_pixel the
veto on hits in the pixel detector that searches with photons add (ask for both).
Every electron and photon is also a jet, until your selection removes the jets beside those it has selected. One that failed stays a jet, but not always: CMS drops jets without hadrons
(jet identification), and an electron or photon alone is often such a jet. The step drops these for CMS; their momentum stays in the missing momentum. --jets says which identification
the paper names: loose, as in 2015 and 2016, or tight, as from 2017 on.
Not in it: the trigger (multiply by the line "Trigger" of the search's printed cut table, if it follows the cuts on the leptons), jets or electrons wrongly taken for leptons, taus or photons, pile-up jets, tags of large jets.
b jets: ATLAS 2211.16345 (figure 11a), above 250 GeV ATL-PHYS-PUB-2021-003 (figure 7: DL1r, which MV2c10 in the whole data of 2015 to 2018 follows, 2211.08028; DL1, with --dl1,
loses more, and so did MV2 in the data of 2015 and 2016: take --dl1 there); other jets with a b tag 1907.05120 (table 4), light ones as measured in ATLAS-CONF-2018-006 (table 5), twice as often in data as in simulation, and c jets
flat up to 250 GeV, then in step with b jets (1910.08447). CMS 1712.07158 (table 2, and table 6 of appendix A: each point its own function), above 1 TeV
falling as in 2205.01835 (figure 2). Above 1 TeV two trainings of one tagger differ by a factor of two (DL1r at 2 TeV: 25% in that note, 10% in 1910.08447): set the paper's own number with @PT, or test your chain on a signal whose efficiency it prints.
Electrons: ATLAS 1908.00005 (figures 5, 23a), CMS 2012.06888 (figures 4, 26, section 7.3.1). Muons: ATLAS 2012.00578 (figures 11a, 19a), CMS 1804.04528 (table 6, figure 8).
Hadronic taus: ATLAS only, found with the right number of tracks ATL-PHYS-PUB-2015-045 (figure 3), identified ATL-PHYS-PUB-2019-033. Photons: ATLAS tight identification ATL-PHYS-
PUB-2016-014 (figure 6, as in Rivet), isolation 1908.00005 (figure 26), CMS loose 2012.06888 (figure 27). Jet energy: ATLAS the table SimpleAnalysis holds, CMS 17, 10, 5% at 30, 100,
1000 GeV. Jets of ATLAS inside |eta| 2.5 fail its cut against pile-up (JVT) in 8% below 60 GeV and in 3% from there to 120 GeV.
Every object is drawn once, and one draw serves all working points and the score.
A lepton or photon beside a jet loses isolation (own calculation, NEAR and C_NEAR below; photons in the next lines). What identification loses there is not in it. A lepton from a tau starts beside the beam:
it can fail the cut on the impact parameter (D0 below), ED0Sigma5 and MuD0Sigma3 in SimpleAnalysis, also with CMS (4 errors, where its search asks for it). Its neutrinos in
HSTruth, which slimMaker writes, show it.

A selection of your own reads OUT by names, no bits: el_ and mu_ with veto, loose, medium, tight (identification), iso_loose, iso_tight, iso_mini (CMS; ATLAS iso_gradient, iso_calo) and d0:
    e = uproot.open("det.root:ntuple").arrays()
    el = (e.el_pt > 10) & (e.el_veto == 1) & (e.el_iso_mini == 1)                               # a veto lepton
    two = ak.argsort(e.jet_score, ascending=False)[:, :2]; hardest = e.jet_pt[two]               # the two most b-like jets
    mt = np.sqrt(2*e.track_pt*e.met_pt*(1 - np.cos(e.track_phi - e.met_phi)))
    keep = ~ak.any(el, axis=1) & ~ak.any((e.track_isolated == 1) & (mt < 100), axis=1)
A program with a detector of its own (a Delphes card, a smearing) leaves leptons, photons and tags there without efficiency and makes one call an event, in any Python, without ROOT:
    import os, sys; sys.path.append(os.environ["TOOLS"] + "/detected"); from detected import Step, delphes
    step = Step("CMS")                                                       # or Step("CMS", btag=["M=.68,.12,.011"], muon=".40@20,.45@25,.70@60")
    for event in delphes("out.root"):                                        # or three lists of your own; help(Step) says of what
        jets, leptons, tracks = step(*event)
        two = sorted(jets, key=lambda j: -j.score)[:2]; b = [j for j in jets if "M" in j.passes and j.pt > 30]
        veto = any({"veto", "iso_mini"} <= l.passes and l.pt > 10 for l in leptons) or any(t.isolated for t in tracks)"""
import argparse, bisect, collections, glob, gzip, math, os, random, re, shutil, sys, types
from array import array

# b jets at the 77% point: up to 250 GeV the mean of MV2c10, DL1 and DL1r, which agree in ttbar events; from there DL1r and, in DL1_77, DL1. With the first,
# gluinos of 1.4 to 2.8 TeV that decay to b quarks have 0.90 to 1.14 times ATLAS's efficiency (2211.08028, MV2c10, regions Gbb-M and Gbb-C at eleven masses).
BTAG_PT = [30, 40, 60, 85, 110, 140, 175, 210, 250, 400, 500, 600, 700, 800, 900, 1000, 1100, 1250, 1400, 1550, 1750, 2000, 2250, 2500, 2750]
BTAG_77 = [.667, .731, .772, .790, .801, .805, .806, .799, .794, .717, .667, .621, .578, .538, .499, .465, .434, .398, .359, .328, .295, .261, .233, .209, .189, .173]
DL1_77 = [.710, .640, .579, .517, .458, .406, .357, .315, .268, .222, .187, .155, .126, .103, .087, .075, .068]
# the older taggers at their 85% point fall more slowly: from the shares of heavy Z' that decay to b quarks with one and with two tags (1805.09299, figure 2)
MV2_85 = [.775, .695, .630, .585, .540, .495, .460, .420, .385, .345, .315, .285, .265, .250, .240, .235, .230]
# light jets of ATLAS at the 77% point against pT, measured, central and forward 60 to 40; 0.016 on average in ttbar events
LIGHT_PT = [60, 100, 200, 300, 500, 750, 1000]
LIGHT_77 = [.0166, .0154, .0144, .0176, .0198, .0184, .0336, .0518]
# CMS, DeepCSV, each working point: (upper end in GeV, coefficients of 1, pT, pT^2 ...). Two misprints of the table are mended, and now its pieces join: the last term of c at M has a
# minus sign, and the first piece of c at T reaches 165 GeV, not 65.
CMS_TAG = {
    "L": {"b": [(160, .4344, .02069, -4.429e-4, 5.137e-6, -3.406e-8, 1.285e-10, -2.559e-13, 2.084e-16), (300, .714, .002617, -1.656e-5, 4.767e-8, -6.431e-11, 3.287e-14), (1000, .872, -6.885e-5, 4.34e-8)],
          "c": [(300, .398, -1.82e-4, 2.53e-6, -6.796e-9, 8.66e-12, -4.42e-15), (1000, .35, 3.74e-4, -1.81e-7)],
          "light": [(150, .245, -.0054, 6.92e-5, -3.89e-7, 1.021e-9, -1.007e-12), (1000, .0558, 4.28e-4, -1e-7)]},
    "M": {"b": [(50, .194, .0211, -3.48e-4, 2.761e-6, -1.044e-8, 1.499e-11), (250, .557, .003417, -3.26e-5, 1.506e-7, -3.63e-10, 3.522e-13), (1000, .768, -5.5e-4, 2.876e-7)],
          "c": [(200, .136, -6.39e-4, 6.188e-6, -2.26e-8, 3.61e-11, -2.09e-14), (1000, .103, 1.4e-4, -1.15e-7)],
          "light": [(225, .019, -3.1e-4, 3.39e-6, -1.47e-8, 2.92e-11, -2.12e-14), (1000, .00328, 5.7e-5, 4.7e-9)]},
    "T": {"b": [(50, -.033, .0225, -3.5e-4, 2.586e-6, -9.096e-9, 1.212e-11), (160, .169, .013, -1.9e-4, 1.373e-6, -4.923e-9, 6.87e-12), (1000, .62, -8.3e-4, 4.3078e-7)],
          "c": [(165, .0234, -8.417e-5, 1.24e-6, -5.5e-9, 9.96e-12, -6.32e-15), (1000, .0218, 2.46e-5, -2.021e-8)],
          "light": [(150, .00284, -8.63e-5, 1.38e-6, -9.69e-9, 3.19e-11, -3.97e-14), (1000, .00063, 4.51e-6, 2.83e-9)]}}
# working point: efficiency for b, c, light, tau in ttbar events, bits in the jet's word (MV2c20/DL1, MV2c10, DL1r, online)
POINTS = {"ATLAS": {"85": (.85, 1/2.7, 1/25, 1/6.1), "80": (.80, 1/3.8, 1/60, 1/10), "77": (.77, 1/4.9, 1/110, 1/15), "70": (.70, 1/8.9, 1/300, 1/36), "60": (.60, 1/23, 1/1200, 1/140)},
          "CMS": {"L": (.84, .41, .11), "M": (.68, .12, .011), "T": (.50, .024, .001)}}
BITS = {"85": [0, 4, 20], "80": [1], "77": [2, 5, 21], "70": [3, 6, 22], "60": [7, 23, 24, 25]}
# SimpleAnalysis has DL1 words in bits 0 to 3 as well, one point lower; none of its routines asks for them, and yours should ask for DL1r's
E_PT = [4.5, 7, 10, 15, 20, 25, 30, 35, 40, 45, 50, 60, 80]
E_RECO = ([3, 4, 5, 6, 7, 8, 10, 15, 20], [0, .20, .55, .75, .85, .895, .925, .95, .967, .975])
E_ID = {"loose": [.976, .929, .883, .830, .865, .884, .902, .920, .930, .937, .939, .944, .949], "medium": [.791, .798, .816, .752, .795, .828, .848, .869, .882, .888, .898, .916, .932],
        "tight": [.583, .609, .671, .652, .684, .717, .747, .768, .782, .795, .816, .854, .885]}
EI_PT = E_PT + [150]
E_ISO = {"loose": [.741, .826, .906, .952, .973, .984, .990, .994, .997, .998, .998, .998, .999, .999], "gradient": [.800, .881, .927, .880, .889, .896, .908, .920, .929, .941, .960, .979, .983, .994],
         "tight": [.459, .541, .618, .698, .770, .822, .863, .896, .925, .941, .953, .970, .986, .992], "calo": [.982, .975, .970, .968, .967, .965, .965, .967, .970, .970, .967, .962, .951, .920]}
M_PT = [3, 3.5, 4, 5, 6, 7, 8, 9, 10, 12, 14, 16, 18]
M_ID = {"loose": [.871, .931, .972, .989, .992, .989, .988, .988, .988, .987, .987, .987, .989], "medium": [.453, .613, .808, .939, .962, .971, .972, .972, .973, .973, .972, .971, .975],
        "tight": [0, 0, .669, .814, .855, .878, .892, .904, .914, .919, .920, .927, .940]}
MI_PT = [3, 4, 5, 6, 7, 8, 9, 10, 15, 20, 30, 40, 55, 70, 90]
M_ISO = {"loose": [.655, .726, .765, .789, .821, .851, .878, .920, .956, .981, .993, .997, .997, .997, .998], "tight": [.568, .634, .667, .690, .702, .718, .731, .759, .793, .843, .919, .969, .992, .997, .996]}
# Beside a jet a lepton loses its isolation: the share that keeps it, against the distance to the nearest jet above 20 GeV, over that of a lepton far from jets. Own calculation from
# generated particles (charged ones above 1 GeV, no pile-up), the same to about 0.1 for top quarks from top squarks of 600 and 1100 GeV and from gluinos of 2200 and 2400 GeV;
# gradient taken as tight. A jet closer than 0.1 does not count: beside a lone lepton it is a photon of its own.
NEAR = [.1, .2, .3, .4, .5]
BESIDE = {"loose": [.17, .76, .97, 1., 1.], "tight": [.10, .61, .90, .98, 1.], "gradient": [.10, .61, .90, .98, 1.], "calo": [.03, .37, .76, .91, 1.]}
# The impact parameter of a lepton from a tau: flight of the tau (87 um) times its momentum across the lepton over its mass, which its neutrinos give. It is measured
# to 10 um and 140 um GeV/pT (ATLAS's design, CDS 1956718) from a beam 10 um wide; an electron passes below 5 errors, a muon below 3, with CMS each below 4 (as in 1711.00752).
D0 = {"ATLAS": {"el": 5, "mu": 3}, "CMS": {"el": 4, "mu": 4}}
# CMS. Electrons: finding them (2012.06888, figure 4; between barrel and endcap less), then identification with the isolation it holds, far from jets: the veto point as measured in four
# ranges of |eta| (figure 26). The other points lie lower in the odds p/(1-p) by a constant: loose as measured (figure 34, within 0.02), medium and tight so that decays of the Z above
# 20 GeV give 0.965 times the 80 and 70% of section 7.3.1, as the measured points do for their 95 and 90%. Above 100 GeV the two last points of the figure are taken together (they
# scatter by 1%), and the constants shrink by 16% up to 200 GeV: in events that CMS released, the tight point gains 4% there and is flat above.
CE_PT, CE_ETA = [5, 20, 35, 50, 100, 200], [.8, 1.5, 2.]
CE_RECO = ([.95, .96, .965, .97, .98, .98], [.80, .81, .85, .92, .93, .93])
CE_VETO = ([.783, .887, .956, .963, .968, .968], [.802, .873, .946, .956, .975, .975], [.875, .905, .950, .958, .961, .961], [.793, .859, .923, .935, .955, .955])
CE_ODDS = {"veto": 0, "loose": .63, "medium": 1.29, "tight": 1.80}
# Muons: identification inside and outside |eta| 0.9 (1804.04528, table 6); isolation below 0.15 in a cone of 0.4 (figure 8, below 20 GeV continued with its slope), a little lower inside
# 0.9 and higher outside; below 0.25: higher in the odds by the measured 1.13 (table 6)
CM_ID = {"loose": (.9975, .9977), "medium": (.9825, .9855), "tight": (.960, .9746)}
CM_PT = [3.5, 10, 15, 20, 25, 30, 40, 50, 60, 80, 120]
CM_ISO = [.71, .79, .85, .886, .917, .954, .981, .989, .991, .993, .996]
# Beside a jet, as for ATLAS: own calculation for top squarks of 750 and 1050 GeV and gluinos of 1500 GeV with top quarks. Electrons in a cone of 0.3, muons of 0.4 ("mini": 10 GeV/pT, 0.05 to 0.2)
C_NEAR = [.1, .2, .3, .4, .5, .6, .7]
MINI = [.67, .87, .97, 1., 1., 1., 1.]
C_BESIDE = {"el": {"loose": [.06, .06, .56, .90, .97, 1., 1.], "tight": [.02, .02, .32, .73, .88, .94, .97], "mini": MINI}, "mu": {"loose": [.07, .07, .10, .69, .94, .99, 1.], "tight": [.03, .03, .05, .56, .90, .98, 1.], "mini": MINI}}
CE_BITS = {"veto": [0], "loose": [1, 4], "medium": [2], "tight": [3]}
CEI_BITS = {"loose": [11, 12, 14, 22], "tight": [8, 10, 13, 15, 18, 19, 20, 21, 23], "mini": [9]}
CMI_BITS = {"loose": [11, 12, 14, 25, 26, 30], "tight": [8, 10, 13, 15, 21, 22, 23, 24, 27, 28, 29], "mini": [9]}
E_BITS = {"loose": [0, 1, 4], "medium": [2], "tight": [3]}
EI_BITS = {"loose": [11, 12, 14, 22], "gradient": [8, 9, 13], "tight": [10, 15, 18, 19, 21, 23], "calo": [20]}
M_BITS = {"loose": [0, 3], "medium": [1], "tight": [2, 4]}
MI_BITS = {"loose": [11, 12, 14, 25, 26, 30], "tight": [8, 9, 10, 13, 15, 21, 22, 23, 24, 27, 28, 29]}
WORDS = {"ATLAS": {"el": (E_BITS, EI_BITS), "mu": (M_BITS, MI_BITS)}, "CMS": {"el": (CE_BITS, CEI_BITS), "mu": (M_BITS, CMI_BITS)}}
T_PT = [20, 40, 60, 80, 120, 160, 220, 280, 380]  # taus of ATLAS found with the right number of tracks; the working points hold for these
T_RECO = {"one": [.705, .716, .721, .721, .719, .714, .707, .697, .686], "three": [.643, .695, .718, .723, .718, .704, .671, .623, .548]}
TAU = {"one": {.85: [0, 3, 4], .75: [1, 5], .60: [2, 6]}, "three": {.75: [0, 3, 4], .60: [1, 5], .45: [2, 6]}}
# photons, ATLAS: tight identification in |eta| up to 0.6, 1.37, (1.52: gap), 1.81, 2.37; the loose one is taken as full. Isolation: two unconverted for one converted photon
P_PT = [10, 15, 20, 25, 30, 35, 40, 45, 50, 60, 80, 100, 125, 150, 175, 250]
P_ID = [(.6, [.55, .70, .85, .89, .93, .95, .96, .96, .97, .97, .98, .97, .97, .97, .97, .97]), (1.37, [.47, .66, .79, .86, .89, .94, .96, .97, .97, .98, .97, .98, .98, .98, .98, .98]), (1.52, [0.]*16),
        (1.81, [.54, .71, .84, .88, .92, .93, .94, .95, .96, .96, .96, .96, .96, .96, .96, .96]), (2.37, [.61, .74, .83, .88, .91, .94, .95, .96, .97, .98, .98, .98, .98, .98, .98, .98])]
PI_PT = [10, 15, 20, 25, 30, 35, 40, 45, 50, 60, 80]
P_ISO = {"loose": [.637, .707, .770, .820, .868, .895, .915, .933, .943, .943, .990], "tight": [.742, .750, .773, .813, .817, .848, .857, .845, .858, .847, .928], "calo": [.817, .828, .838, .852, .862, .875, .883, .873, .885, .872, .932]}
PI_BITS = {"loose": [8], "tight": [9], "calo": [10]}
# What ATLAS allows beside a photon: cone, share of the photon's own momentum and GeV (1908.00005).
P_CUT = {"loose": (.2, .065, 0), "tight": (.4, .022, 2.45), "calo": (.4, .022, 2.45)}
# photons, CMS loose with its isolation: barrel, endcap from |eta| 1.57
PC_PT = [20, 35, 50, 100, 200]
P_CMS = ([.82, .89, .885, .89, .88], [.73, .865, .90, .93, .93])
SOFT = 10.  # GeV per axis, CMS
# ATLAS measures what is not in a lepton, photon or jet by tracks alone, above 0.5 GeV and within |eta| 2.5 (arXiv:1802.08168). In generated slepton pairs
# whose recoil makes no jet these carry 0.36 of it, with 7 GeV per axis around that. Searches without jets cut on just this rest, some at 5 GeV.
TRACKS = (.36, 7.)


def at(edges, values, x):  # values[0] for the first edge onwards; below it the first value
    return values[min(max(bisect.bisect_right(edges, x) - 1, 0), len(values) - 1)]


def poly(pieces, pt):
    pt = min(max(pt, 20.), 1000.); c = next(p for p in pieces if pt <= p[0])[1:]
    return sum(k*pt**i for i, k in enumerate(c))


def hard(pt): return min(1, math.exp((1000 - pt)/1750))  # CMS above 1 TeV, where the polynomials end


def shape(experiment, b, dl1):
    """flavour -> (average in ttbar events, value at pT); of CMS the published working point nearest to the efficiency b"""
    if experiment == "ATLAS":
        high = DL1_77 if b < .81 else [p/(p + (1 - p)*(.85/.15)/(.77/.23)) for p in MV2_85]  # as at the 77% point, from where the level moves
        rate = BTAG_77[:-len(high)] + high if dl1 else BTAG_77; at_pt = lambda pt: rate[bisect.bisect_right(BTAG_PT, pt)]
        return {"b": (.77, at_pt), "c": (.2, lambda pt: .2*min(1, at_pt(max(pt, 60))/.77)),  # c jets flat, above 250 GeV in step with b jets
                "light": (.016, lambda pt: LIGHT_77[bisect.bisect_right(LIGHT_PT, pt)])}
    name = min(POINTS["CMS"], key=lambda n: abs(POINTS["CMS"][n][0] - b))
    return {k: (mean, lambda pt, k=k: poly(CMS_TAG[name][k], pt)*(1 if k == "light" else hard(pt))) for k, mean in zip(("b", "c", "light"), POINTS["CMS"][name])}


def tagger(experiment, given, dl1=None):
    """name -> function(flavour, pT): the level of the paper on the published shape, moved in the odds p/(1-p)"""
    if experiment == "ATLAS" and dl1 is None:
        print("b tags: ATLAS's DL1r, right also for MV2c10 in the data of 2015 to 2018. For 2015 and 2016 alone (up to 36/fb), or a paper that names DL1 without r, take --dl1, in Step dl1=True: it keeps 0.7 of these b jets at 1 TeV and half at 1.5 TeV.", file=sys.stderr)
    logit = lambda p: math.log(p/(1 - p)); out = {}; points = {k: (v, None) for k, v in POINTS[experiment].items()}
    for g in given:
        name, v = g.split("=", 1); v, _, pt = v.partition("@"); v = [float(x.split("/")[0])/float((x + "/1").split("/")[1]) for x in v.split(",")]
        assert 3 <= len(v) <= 4 and all(0 < x < 1 for x in v), "--btag needs NAME=b,c,light with numbers between 0 and 1"
        points[name] = (v, float(pt) if pt else None)
    for name, (v, pt) in points.items():
        level = dict(zip(("b", "c", "light", "tau"), list(v) + [math.sqrt(v[1]*v[2])])); f, known = {}, shape(experiment, v[0], dl1)  # no number for tau: between c and light
        for k, p in level.items():
            mean, curve = known.get(k, (p, lambda x, p=p: p))
            f[k] = lambda x, c=curve, s=logit(p) - logit(curve(pt) if pt else mean): 1/(1 + math.exp(-s)*(1 - c(x))/c(x))
        out[name] = lambda k, x, f=f: f[k](x)
    return out


def names(experiment, kind):
    """name -> bit in the word of an object: identifications, isolations (iso_...), and d0 for the cut on the impact parameter"""
    if kind == "ph": return {"loose": 0, "pixel": 1} if experiment == "CMS" else {"tight": 1, **{"iso_" + k: b[0] for k, b in PI_BITS.items()}}
    idt, iso = WORDS[experiment][kind]
    return {**{k: b[0] for k, b in idt.items()}, **{"iso_" + k: b[0] for k, b in iso.items()}, "d0": 16}


def ranked(tag, own):
    """the working points that order the jets: those of the paper, and all others that are looser or tighter than each of them for b and light jets alike"""
    return [k for k in tag if k in own or all((tag[k]("b", 60.) - tag[x]("b", 60.))*(tag[k]("light", 60.) - tag[x]("light", 60.)) > 0 for x in own)]


def tags(tag, order, kind, pt, eta, u):
    """working point -> passed or not, and both scores, of one jet for its random number u"""
    chance = {k: g(kind, pt) if abs(eta) < 2.5 else 0. for k, g in tag.items()}
    return {k: u < x for k, x in chance.items()}, *(score([chance[k] for k in order], u, even) if abs(eta) < 2.5 else -1. for even in (False, True))


def score(chances, u, even=False):
    """the place of a jet among the working points that it passes with these chances, when the number u decides on all of them: t points passed, and inside this class an interpolation,
    the place of u between e_t and e_t+1 on a logarithmic scale, above the tightest point with the step before it as unit; with even on a linear one, (e_t - u)/(e_t - e_t+1)"""
    e = [1., *sorted(chances, reverse=True), 0.]; t = sum(u < x for x in e[1:])
    if even: return t + (e[t] - u)/(e[t] - e[t + 1])
    v = math.log(e[t]/u)
    return t + (v/math.log(e[t]/e[t + 1]) if e[t + 1] else v/(v + (t and math.log(e[t - 1]/e[t]) or 1.)))


def jet_resolution():
    tools = os.path.dirname(os.path.dirname(os.path.realpath(shutil.which("simpleAnalysis") or __file__)))
    f = os.environ.get("JER_TABLE") or glob.glob(tools + "/simpleanalysis/image/opt/**/objres/JERMC16EMTopo.h", recursive=True)[0]
    v = [float(x) for x in re.findall(r"-?\d+\.?\d*(?:e-?\d+)?", re.sub(r"//.*", "", open(f).read().split("{", 1)[1]))]
    nx, ny = int(v[0]), int(v[1]); xs, ys, z = v[2:3 + nx], v[3 + nx:4 + nx + ny], v[4 + nx + ny:]
    assert len(z) == nx*ny, "the resolution table was not read"
    return lambda pt, eta: z[min(bisect.bisect_right(xs, max(pt, 17.)) - 1, nx - 1) + nx*min(bisect.bisect_right(ys, abs(eta)) - 1, ny - 1)]


def bits(keep, table, u):  # clear the bits of every working point this object fails
    for eff, bb in table:
        if u >= eff:
            for b in bb: keep &= ~(1 << b)
    return keep


CHARGED, NEUTRAL = {11, 13, 211, 321, 2212, 3112, 3222, 3312, 3334}, {22, 130, 310, 2112, 3122, 3322}  # the stable particles that a detector sees


def signed(x):
    x &= 0xffffffff
    return x - (1 << 32) if x >> 31 else x


def stated(text):
    """0.8, or .40@20,.45@25,.70@60, or that;1.5:.30@20,.60@60 from |eta| 1.5 on: the efficiency a paper states at these pT, straight between them against log(pT), constant outside"""
    parts = []
    for x in text.split(";"):
        eta, _, v = x.rpartition(":"); v = sorted((float(y.split("@")[1]) if "@" in y else 1., float(y.split("@")[0])) for y in v.split(",")); parts.append((float(eta or 0), v))
        assert all(0 <= e <= 1 for _, e in v), "an efficiency lies between 0 and 1"
    def f(p, h):
        v = [w for eta, w in sorted(parts) if eta <= h][-1]; i = bisect.bisect_right([q for q, _ in v], p)
        if i == 0 or i == len(v): return v[max(i - 1, 0)][1]
        (a, x), (b, y) = v[i - 1], v[i]; return x + (y - x)*math.log(p/a)/math.log(b/a)
    return f


def odds(p, shift): return 1/(1 + math.exp(-shift)*(1 - p)/p)


def lepton(experiment, kind, p, h, d):
    """chance to be found; (efficiency, bits) of every identification; (efficiency far from jets, share that is left at the distance d from the nearest jet, bits) of every isolation"""
    if experiment == "ATLAS" and kind == "el":
        return E_RECO[1][bisect.bisect_right(E_RECO[0], p)], [(at(E_PT, E_ID[k], p), E_BITS[k]) for k in E_ID], [(at(EI_PT, E_ISO[k], p), at(NEAR, BESIDE[k], d), EI_BITS[k]) for k in E_ISO]
    if experiment == "ATLAS":  # 0.6: the gap of the muon chambers
        return 1. if h > .1 else .6, [(at(M_PT, M_ID[k], p), M_BITS[k]) for k in M_ID], [(at(MI_PT, M_ISO[k], p), at(NEAR, BESIDE[k], d), MI_BITS[k]) for k in M_ISO]
    if h > (2.5 if kind == "el" else 2.4) or p < (5 if kind == "el" else 3.5): return 0., [], []
    near = {k: at(C_NEAR, C_BESIDE[kind][k], d) for k in C_BESIDE[kind]}
    if kind == "el":
        veto, rise = at(CE_PT, CE_VETO[bisect.bisect_right(CE_ETA, h)], p), 1 - .16*min(max(p/100 - 1, 0), 1)
        return at(CE_PT, CE_RECO[1.44 < h < 1.57], p), [(odds(veto, -v*rise), CE_BITS[k]) for k, v in CE_ODDS.items()], [(1., near[k], CEI_BITS[k]) for k in near]
    far = odds(at(CM_PT, CM_ISO, p), .15 if h > .9 else -.15); far = {"tight": far, "loose": odds(far, 1.13), "mini": odds(far, 1.13)}
    return .99, [(v[h > .9], M_BITS[k]) for k, v in CM_ID.items()], [(far[k], near[k], CMI_BITS[k]) for k in near]


def generated(name):
    """event after event of a HepMC file (2 or 3 in ASCII, also .gz): (pT, eta, phi, code) of the visible stable particles above 0.3 GeV inside |eta| 3"""
    shift, unit, P = 0, 1., None
    for l in gzip.open(name, "rt") if name.endswith(".gz") else open(name):
        if l.startswith("P "):
            f = l.split(None, 10)
            if f[8 + shift] != "1" or abs(int(f[2 + shift])) not in CHARGED | NEUTRAL: continue
            x, y, z = (float(v)*unit for v in f[3 + shift:6 + shift]); pt = math.hypot(x, y)
            if pt > .3 and abs(z) < 10.02*pt: P.append((pt, math.asinh(z/pt), math.atan2(y, x), int(f[2 + shift])))
        elif l.startswith("E "):
            if P is not None: yield P
            P = []
        elif l.startswith("U "): unit = 1e-3 if "MEV" in l else 1.
        elif l.startswith("HepMC::Asciiv3-START"): shift = 1
    if P is not None: yield P


Track = collections.namedtuple("Track", "pt eta phi charge id around isolated")
Jet = collections.namedtuple("Jet", "pt eta phi flavour passes score score2")
Lepton = collections.namedtuple("Lepton", "pt eta phi id passes")


def distance(a, b): return math.hypot(a[1] - b[1], math.remainder(a[2] - b[2], 2*math.pi))


def tracks(P, experiment):
    """charged particles above 5 GeV with less than half of their momentum around them: (pT, eta, phi, charge, 11 | 13 | 211, share around them, isolated by the usual definition)"""
    Q, cone = [x for x in P if abs(x[3]) in CHARGED], .4 if experiment == "ATLAS" else .3
    for x in Q:
        if x[0] < 5 or abs(x[1]) > 2.5: continue
        code = abs(x[3]) if abs(x[3]) in (11, 13) else 211
        near = [y[0] for y in Q if y is not x and abs(y[1] - x[1]) < cone and distance(x, y) < cone]
        if sum(near) > .5*x[0]: continue
        usual = x[0] > 10 and max(near, default=0) < 3 if experiment == "ATLAS" else x[0] > 10 and sum(near) < .1*x[0] if code == 211 else sum(near) < .2*x[0]
        yield Track(x[0], x[1], x[2], (-1 if x[3] > 0 else 1)*(1 if abs(x[3]) in (11, 13, 3112, 3312, 3334) else -1), code, sum(near)/x[0], int(usual))


UNSEEN = {1000012, 1000014, 1000016, 1000023, 1000025, 1000035, 1000039, 1000045, 2000012, 2000014, 2000016}  # sneutrinos, heavier neutralinos, the gravitino


def isolated(experiment, kind, p, eta, phi, P):
    """names of the isolations that a lepton from a b or c hadron passes, from the particles around it (cuts of the usual working points; no pile-up)"""
    own, me = {"el": 11, "mu": 13}[kind], (p, eta, phi)
    R = [(d, x[0], abs(x[3]) in CHARGED) for x in P for d in (distance(me, x),) if d < .4 and not (d < .05 and abs(x[3]) == own) and not (d < .1 and x[3] == 22)]  # its own photons are in its momentum
    all_in, charged = lambda c: sum(q for d, q, _ in R if d < c)/p, lambda c: sum(q for d, q, k in R if k and d < c and q > 1)/p
    if experiment == "CMS":
        full, mini = all_in(.3 if kind == "el" else .4), all_in(min(max(10/p, .05), .2)); cuts = (.175, .06, .1) if kind == "el" else (.25, .15, .2)
        return {k for k, ok in (("loose", full < cuts[0]), ("tight", full < cuts[1]), ("mini", mini < cuts[2])) if ok}
    calo, track = all_in(.2), charged(min(10/p, .2 if kind == "el" else .3)); tight = track < .06 and (kind == "mu" or calo < .06)
    return {k for k, ok in (("loose", track < .15 and calo < (.2 if kind == "el" else .3)), ("tight", tight), ("gradient", tight), ("calo", calo*p < 3.5)) if ok}


def leptons(t, r, kind, experiment, flat, seen, P=None):
    pt, ids = getattr(t, kind + "_pt"), getattr(t, kind + "_id"); eta, phi = getattr(t, kind + "_eta"), getattr(t, kind + "_phi")
    points = [{k: b[0] for k, b in v.items()} for v in (WORDS[experiment][kind])]
    nu = [(w & 0xffffff, t.HSTruth_pt[j], t.HSTruth_eta[j], t.HSTruth_phi[j]) for j, w in enumerate(getattr(t, "HSTruth_id", ())) if w & 0xffffff in (12, 14, 16)]
    for i in range(len(pt)):
        p, w, h = pt[i], ids[i], abs(eta[i])
        true, hadron = w != 0, w == 0 and P is not None  # leptons from b and c hadrons come without words
        d = min((x for x in (math.hypot(t.jet_eta[j] - eta[i], math.remainder(t.jet_phi[j] - phi[i], 2*math.pi)) for j in range(len(t.jet_pt)) if t.jet_pt[j] > 20) if x > .1), default=9.)
        reco, idt, ist = lepton(experiment, kind, p, h, d)
        if hadron:  # it starts about 0.3 mm beside the beam
            error, clean = math.sqrt(200 + (140/p)**2*math.cosh(eta[i])), isolated(experiment, kind, p, eta[i], phi[i], P); W = WORDS[experiment][kind]
            w = (1 << 31) - 1 & ~sum(1 << b for b in {b for k in W[1].keys() - clean for b in W[1][k]}); w &= ~((abs(r.Gaus(r.Exp(300), error)) > D0[experiment][kind]*error) << 16); ist = []
        if flat: reco, idt, ist = 1., [(flat(p, h), b) for _, b in idt], [(1., near, b) for _, near, b in ist]
        w = 0 if r.Rndm() >= reco else bits(bits(w, idt, r.Rndm()), [(far*near, b) for far, near, b in ist], r.Rndm())
        if not any(w >> b & 1 for _, bb in idt for b in bb): w = 0
        tau = [n for n in nu if 2*p*n[1]*(math.cosh(n[2] - eta[i]) - math.cos(n[3] - phi[i])) < 1.777**2]  # with the lepton lighter than a tau: from its decay
        if w and any(n[0] == 16 for n in tau):
            error = math.sqrt(200 + (140/p)**2*math.cosh(eta[i]))
            if abs(r.Gaus(r.Exp(87/1.777)*sum(n[1]*math.sin(n[3] - phi[i]) for n in tau), error)) > D0[experiment][kind]*error: w &= ~(1 << 16)
        if true and p > 20 and h < 2.4:  # for the table that is printed at the end
            for a, x in {"found": 31, **points[0]}.items():
                for b, y in {"alone": 31, **points[1]}.items(): seen[kind, a, b] = seen.get((kind, a, b), 0) + (w != 0 and (x == 31 or w >> x & 1) and (y == 31 or w >> y & 1))
            seen[kind] = seen.get(kind, 0) + 1
        if w == 0: pt[i] = 0.01  # not found at all
        ids[i] = signed(w)
    if kind == "el" and experiment == "ATLAS":
        for i in range(len(t.tau_pt)):
            w = t.tau_id[i]; n = "three" if w >> 11 & 1 else "one"
            if r.Rndm() < at(T_PT, T_RECO[n], t.tau_pt[i]): t.tau_id[i] = signed(bits(w, list(TAU[n].items()), r.Rndm()))
            else: t.tau_id[i], t.tau_pt[i] = 0, 0.01  # not found: it stays a jet


# What lies beside a photon or an electron, and what it does to them at CMS: momentum of the other visible particles within 0.4, counted in simulated events that CMS released (2016; photons of
# squarks and charginos from 100 GeV on, electrons of the Z from 30 GeV on). P_BESIDE: GeV beside a photon, share that keeps the loose point over that of a lone one (the same at every momentum
# and in both samples), first for those particles, then for the momentum that the generated jet around the photon has beyond it. P_PIXEL: share without pixel hits, barrel and endcap.
# JET_ID: the same momentum over that of the electron or photon, share whose jet passes the jet identification.
P_BESIDE, P_PIXEL = ([0, 1, 2, 3, 4, 6, 8, 12, 20, 40], [1., .985, .94, .865, .765, .66, .57, .50, .37, .24], [1., .985, .935, .85, .73, .61, .50, .38, .24, .19]), (.945, .74)
JET_ID = {"loose": {22: ([0, .005, .01, .02, 1], [.80, .89, .965, .985, 1.]), 11: ([0, .005, 1], [.77, .94, 1.])},
          "tight": {22: ([0, .005, .1, 1], [.42, .22, .80, 1.]), 11: ([0, .005, .1, 1], [.74, .86, .95, 1.])}}
# Mean share that these cuts and P_BESIDE leave of electrons of the Z in own events (above 80 GeV with a hard jet beside the Z): the published numbers above hold for such events and are divided by it.
Q_PT = [10, 20, 30, 40, 60, 80, 150]
P_QUIET = {"loose": [.89, .94, .96, .985, .99, .99, .985], "tight": [.85, .86, .875, .915, .91, .925, .92], "CMS": [.95, .955, .957, .967, .955, .952, .93]}


def beside(me, P, jets=()):
    """GeV of the other visible particles within 0.4 and within 0.2 of a photon or an electron (pT, eta, phi, 22 or 11). Without particles: what the generated jet that holds it has beyond it, a
    quarter of it within 0.2. Jets are built with the photon among the particles: what lies within 0.4 of it is in its own jet, and a jet beside that one has lost it"""
    if P is None: b = max([j[0] - me[0] for j in jets if distance(me, j) < .3] + [0.]); return b, .25*b
    near = [(d, x[0]) for x in P if abs(x[1] - me[1]) < .4 for d in (distance(me, x),) if d < .4 and not (d < (.02 if me[3] == 22 else .1) and x[3] == 22 or d < .05 and abs(x[3]) == 11 == me[3])]
    return sum(x for d, x in near), sum(x for d, x in near if d < .2)


def calm(word, p, b, by):
    """what a photon with b beside it keeps of a published isolation; by: 1 if b was counted in particles, 2 in jets"""
    if word == "CMS": return at(P_BESIDE[0], P_BESIDE[by], b[0])/at(Q_PT, P_QUIET[word], p)
    cone, share, more = P_CUT[word]
    return (b[cone < .3] < share*p + more)/at(Q_PT, P_QUIET["loose" if cone < .3 else "tight"], p)


def no_jet(objects, rest, jets, r, how):
    """places of the jets that hold one of these electrons or photons and fail the jet identification of CMS"""
    out = set()
    for me, b in zip(objects, rest):
        d, i = min(((distance(me, j), i) for i, j in enumerate(jets)), default=(9., 0))
        if d < .3 and r.Rndm() >= at(*JET_ID[how][me[3]], b[0]/me[0]): out.add(i)
    return out


def photons(t, r, experiment, flat, rest, by):
    for i in range(len(t.ph_pt)):
        p, w, h = t.ph_pt[i], t.ph_id[i], abs(t.ph_eta[i])
        if flat or experiment == "CMS":
            if r.Rndm() >= calm("CMS" if experiment == "CMS" else "tight", p, rest[i], by)*(flat(p, h) if flat else (0. if h > 2.5 or 1.44 < h < 1.57 else at(PC_PT, P_CMS[h > 1.5], p))): w = 0
            elif not flat: w = bits(w, [(P_PIXEL[h > 1.5], [1])], r.Rndm())
        else:
            tight = next((at(P_PT, v, p) for e, v in P_ID if h < e), 0.)
            w = 0 if tight == 0 else bits(bits(w, [(tight, [1])], r.Rndm()), [(calm(k, p, rest[i], by)*at(PI_PT, P_ISO[k], p), PI_BITS[k]) for k in P_ISO], r.Rndm())
        if w == 0: t.ph_pt[i] = 0.01
        t.ph_id[i] = signed(w)


class Dice(random.Random):
    """the throws of ROOT's generator that are used here"""
    Rndm, Gaus = random.Random.random, random.Random.gauss
    def Exp(self, mean): return self.expovariate(1/mean)


class Step:
    """The same for a program of your own: jets, leptons, tracks = step(jets, leptons, particles), once an event. It takes every object as your detector gives it before any efficiency:
    jets (pT, eta, phi, "b" | "c" | "tau" | "light"), leptons and photons (pT, eta, phi, code, True if from a b or c hadron), particles (pT, eta, phi, code): all stable ones.
    It returns each jet with the set of working points it passes and both scores (for CMS without those that are an electron or photon alone and no jet for the experiment), each lepton and photon that is found with the set of names it passes, and the list of tracks.
    dl1=True, like --dl1: b tags of ATLAS in the data of 2015 and 2016 alone, or of a paper that names DL1 without r."""
    def __init__(self, experiment="ATLAS", btag=(), electron=None, muon=None, photon=None, seed=1, dl1=None, jets="loose"):
        self.experiment, self.tag, self.dice = experiment, tagger(experiment, btag, dl1), Dice(seed); self.jets = jets; self.order = ranked(self.tag, [x.split("=")[0] for x in btag])
        self.kinds = {11: ("el", electron and stated(electron)), 13: ("mu", muon and stated(muon)), 22: ("ph", photon and stated(photon))}

    def __call__(self, jets, leptons_=(), particles=()):
        nu = [x for x in particles if abs(x[3]) in (12, 14, 16)]; P = [x for x in particles if abs(x[3]) in CHARGED | NEUTRAL and x[0] > .3] or None; found = []
        t = types.SimpleNamespace(tau_pt=[], tau_id=[], HSTruth_id=[abs(x[3]) for x in nu], **{f"{k}_{v}": [x[i] for x in L] for k, L in (("jet", jets), ("HSTruth", nu)) for i, v in enumerate(("pt", "eta", "phi"))})
        lone = [(*x[:3], abs(x[3])) for x in leptons_ if abs(x[3]) in (11, 22)]; rest = [beside(x, P, jets) for x in lone]; lost = no_jet(lone, rest, jets, self.dice, self.jets) if self.experiment == "CMS" else ()
        for code, (kind, flat) in self.kinds.items():
            mine = [x for x in leptons_ if abs(x[3]) == code]; word = [0 if any(x[4:]) else (1 << 31) - 1 for x in mine]
            for v, x in (("id", word), *((v, [x[k] for x in mine]) for k, v in enumerate(("pt", "eta", "phi")))): setattr(t, f"{kind}_{v}", x)
            photons(t, self.dice, self.experiment, flat, [b for x, b in zip(lone, rest) if x[3] == 22], 2 if P is None else 1) if kind == "ph" else leptons(t, self.dice, kind, self.experiment, flat, {}, P)
            found += [Lepton(*x[:4], {k for k, b in names(self.experiment, kind).items() if w >> b & 1}) for x, w in zip(mine, word) if w]
        jets = [x for i, x in enumerate(jets) if i not in lost]; hits = [tags(self.tag, self.order, x[3], x[0], x[1], self.dice.Rndm()) for x in jets]
        return [Jet(*x[:4], {k for k in hit if hit[k]}, *both) for x, (hit, *both) in zip(jets, hits)], found, list(tracks(P or [], self.experiment))


def delphes(name):
    """the events of a Delphes file as Step takes them, whatever the card does to leptons and tags: its jets with their flavour (with "add Branch JetEnergyScale/jets Jet Jet" in the card before it
    removes overlaps, which is then yours), and from its true particles the leptons (electrons with the photons within 0.1) and photons that do not come from light hadrons, and all stable ones"""
    import uproot
    part, jet = ["Particle." + v for v in ("PT", "Eta", "Phi", "PID", "Status", "M1")], ["Jet." + v for v in ("PT", "Eta", "Phi", "Flavor")]
    for a in uproot.open(name)["Delphes"].iterate(part + jet, step_size=200, library="np"):
        for e in range(len(a["Jet.PT"])):
            P = list(zip(*(a[k][e].tolist() for k in part))); found = []
            for x in P:
                if x[4] != 1 or x[0] < 3 or abs(x[3]) not in (11, 13, 22): continue
                m, heavy = x[5], None  # the last hadron on the way back to the beam decides
                while m >= 0 and P[m][5] >= 0:
                    c = abs(P[m][3]); heavy = (c//1000%10 or c//100%10) in (4, 5) if 100 < c < 10**6 else heavy; m = P[m][5]
                if heavy or heavy is None: found.append((*x[:4], bool(heavy)))
            own = lambda x: x[0] + sum(y[0] for y in found if y[3] == 22 and distance(x, y) < .1) if abs(x[3]) == 11 else x[0]
            yield ([(*x[:3], {5: "b", 4: "c", 15: "tau"}.get(abs(x[3]), "light")) for x in zip(*(a[k][e].tolist() for k in jet))],
                   [(own(x), *x[1:]) for x in found if x[3] != 22 or x[0] > 10 and not any(abs(y[3]) == 11 and distance(x, y) < .1 for y in found)], [x[:4] for x in P if x[4] == 1])


def unmeasured(t, atlas):
    """slimMaker clusters the neutrinos and muons of hadron and tau decays into its jets. Jets are calibrated to true jets without them: ATLAS "exclude muons, neutrinos, and particles
    from pile-up interactions" (arXiv:2007.02645), CMS builds them from stable particles "excluding neutrinos" (arXiv:1607.03663). Take them out of the jets again."""
    prompt = lambda m: 1000000 <= abs(m) < 9000000 or 23 <= abs(m) < 100 or abs(m) == 6  # leptons from these mothers slimMaker keeps out of its jets
    gone = [(t.HSTruth_pt[j], t.HSTruth_eta[j], t.HSTruth_phi[j]) for j, (w, m) in enumerate(zip(getattr(t, "HSTruth_id", ()), getattr(t, "HSTruth_motherID", ())))
            if w & 0xffffff in (12, 14, 16) and w >> 24 & 63 == 1 and not prompt(m)]
    if atlas: gone += [(p, e, f) for p, e, f, m in zip(t.mu_pt, t.mu_eta, t.mu_phi, getattr(t, "mu_motherID", ())) if not prompt(m)]  # a file without mothers says nothing of them
    jets, lost = list(zip(t.jet_eta, t.jet_phi)), {}
    for p, eta, phi in gone:
        d, i = min(((math.hypot(e - eta, math.remainder(f - phi, 2*math.pi)), i) for i, (e, f) in enumerate(jets)), default=(9., 0))
        if d < .4: lost[i] = [a + b for a, b in zip(lost.get(i, (0.,)*4), (p*math.cos(phi), p*math.sin(phi), p*math.sinh(eta), p*math.cosh(eta)))]
    for i, (dx, dy, dz, de) in lost.items():
        p, eta, phi, m = t.jet_pt[i], t.jet_eta[i], t.jet_phi[i], t.jet_m[i]
        x, y, z = p*math.cos(phi), p*math.sin(phi), p*math.sinh(eta); energy = math.sqrt(x*x + y*y + z*z + m*m) - de
        if x*(x - dx) + y*(y - dy) <= 0: t.jet_pt[i], t.jet_m[i] = 1e-3, 0.; continue  # the jet was little else
        x, y, z = x - dx, y - dy, z - dz; pt = math.hypot(x, y)
        t.jet_pt[i], t.jet_eta[i], t.jet_phi[i], t.jet_m[i] = pt, math.asinh(z/pt), math.atan2(y, x), math.sqrt(max(0., energy*energy - x*x - y*y - z*z))


def main():
    import ROOT
    a = argparse.ArgumentParser(prog="detected", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); a.add_argument("input"); a.add_argument("output"); a.add_argument("--experiment", choices=("ATLAS", "CMS"), default="ATLAS")
    a.add_argument("--btag", action="append", default=[]); a.add_argument("--electron", type=stated); a.add_argument("--muon", type=stated); a.add_argument("--photon", type=stated)
    a.add_argument("--only", default="btag,lepton,photon,jet"); a.add_argument("--seed", type=int, default=1); a.add_argument("--dl1", action="store_true"); a.add_argument("--jets", choices=tuple(JET_ID), default="loose")
    a.add_argument("--event"); a = a.parse_args()
    tag, atlas = tagger(a.experiment, a.btag, a.dl1 or None), a.experiment == "ATLAS"
    res = jet_resolution() if atlas else lambda pt, eta: math.sqrt(.8/max(pt, 10.) + .045**2)
    f = ROOT.TFile(a.input); t = f.Get("ntuple"); r = ROOT.TRandom3(a.seed); o = ROOT.TFile(a.output, "recreate"); n = t.CloneTree(0)
    mp, mf = array("f", [0.]), array("f", [0.]); n.SetBranchAddress("met_pt", mp); n.SetBranchAddress("met_phi", mf)
    new = {k: ROOT.std.vector("int")() for k in tag}; seen = {}
    for k, v in new.items(): n.Branch("jet_" + k, v)
    place, second, order, truth = ROOT.std.vector("float")(), ROOT.std.vector("float")(), ranked(tag, [x.split("=")[0] for x in a.btag]), {k: lambda kind, pt: float(kind == "b") for k in tag}; n.Branch("jet_score", place); n.Branch("jet_score2", second)
    named = {(kind, k): (b, ROOT.std.vector("int")()) for kind in ("el", "mu", "ph") for k, b in names(a.experiment, kind).items()}
    for (kind, k), (b, v) in named.items(): n.Branch(f"{kind}_{k}", v)
    unseen, lost, held = set(), set(), [b.GetName() for b in t.GetListOfBranches() if b.GetName().startswith("jet_")]
    events, P, some = generated(a.event) if a.event else None, None, {11: 0, 13: 0, 211: 0}; T = {k: ROOT.std.vector(v)() for k, v in dict(pt="float", eta="float", phi="float", charge="int", id="int", around="float", isolated="int").items()}
    for k, v in T.items() if events else (): n.Branch("track_" + k, v)
    for e in range(t.GetEntries()):
        t.GetEntry(e)
        if events:
            if (P := next(events, None)) is None: sys.exit(f"{a.event} has fewer events than {a.input}: name the file that slimMaker read")
            found = list(tracks(P, a.experiment))  # an event can be without any visible particle
            for k, v in zip(T, zip(*found) if found else [()]*len(T)):
                T[k].clear()
                for q in v: T[k].push_back(q)
            for k in some: some[k] += any(q[4] == k and q[6] for q in found)
        ordered = list(t.jet_pt) == sorted(t.jet_pt, reverse=True)  # as slimMaker writes them
        if "jet" in a.only: unmeasured(t, atlas)
        J = list(zip(t.jet_pt, t.jet_eta, t.jet_phi)); lone = [(*x, code) for kind, code in (("ph", 22), ("el", 11)) for x in zip(*(getattr(t, f"{kind}_{v}") for v in ("pt", "eta", "phi")))]
        rest = [beside(x, P, J) for x in lone]  # photons first, and before the jets get their resolution
        for i in sorted(no_jet(lone, rest, J, r, a.jets), reverse=True) if "jet" in a.only and not atlas else ():
            for v in (getattr(t, k) for k in held): v.erase(v.begin() + i)
        x, y = t.met_pt*math.cos(t.met_phi), t.met_pt*math.sin(t.met_phi)
        for j, w in enumerate(getattr(t, "HSTruth_id", ())):  # slimMaker counts neutrinos and 1000022 only
            c = w & 0xffffff if w >> 24 & 63 == 1 else 0
            if c > 1000000 and c != 1000022: (unseen if c in UNSEEN else lost).add(c)
            if c in UNSEEN:
                x += t.HSTruth_pt[j]*math.cos(t.HSTruth_phi[j]); y += t.HSTruth_pt[j]*math.sin(t.HSTruth_phi[j])
        if atlas and "jet" in a.only:
            near = lambda e, f, E, F, d: math.hypot(e - E, math.remainder(f - F, 2*math.pi)) < d
            L = [(q, e, f, k) for k in ("ph", "el", "mu") for q, e, f in zip(*(getattr(t, f"{k}_{v}") for v in ("pt", "eta", "phi"))) if q > 10]
            J = [j for j in J if j[0] > 20 and not any(k != "mu" and q > j[0]/2 and near(e, f, *j[1:], .2) for q, e, f, k in L)]
            hard = [(q, f) for q, _, f in J] + [(q, f) for q, e, f, k in L if k == "mu" or not any(near(e, f, *j[1:], .4) for j in J)]
            x, y = (z - (1 - TRACKS[0])*(z + sum(q*g(f) for q, f in hard)) for z, g in ((x, math.cos), (y, math.sin)))
        for v in (place, second, *new.values()): v.clear()
        for i in range(len(t.jet_pt)):
            p, eta, w = t.jet_pt[i], t.jet_eta[i], t.jet_id[i]
            kind = "b" if w >> 29 & 1 else "c" if w >> 28 & 1 else "tau" if w >> 30 & 1 else "light"; u = r.Rndm()
            hit, *both = tags(tag if "btag" in a.only else truth, order, kind, p, eta, u); place.push_back(both[0]); second.push_back(both[1])
            for k in tag: new[k].push_back(int(hit[k]))
            if "btag" in a.only and atlas:
                for bb in BITS.values():
                    for b in bb: w &= ~(1 << b)
                for k in BITS:
                    for b in BITS[k]: w |= hit[k] << b
            if "jet" in a.only:
                s = max(0.01, r.Gaus(1, res(p, eta))) if p > 10 else 1.
                x -= (s - 1)*p*math.cos(t.jet_phi[i]); y -= (s - 1)*p*math.sin(t.jet_phi[i])
                t.jet_pt[i] = p*s; t.jet_m[i] = t.jet_m[i]*s
                if atlas and p < 120 and abs(eta) < 2.5 and r.Rndm() > (.92 if p < 60 else .97):  # the cut against pile-up, medium
                    for b in (10, 12, 14, 16, 17, 18): w &= ~(1 << b)
            t.jet_id[i] = signed(w)
        if "jet" in a.only: x += r.Gaus(0, TRACKS[1] if atlas else SOFT); y += r.Gaus(0, TRACKS[1] if atlas else SOFT)
        if "lepton" in a.only: leptons(t, r, "el", a.experiment, a.electron, seen, P); leptons(t, r, "mu", a.experiment, a.muon, seen, P)
        if "photon" in a.only: photons(t, r, a.experiment, a.photon, rest, 2 if P is None else 1)
        for (kind, _), (b, v) in named.items():
            v.clear()
            for w in getattr(t, kind + "_id"): v.push_back(w >> b & 1)
        mp[0], mf[0] = math.hypot(x, y), math.atan2(y, x)
        by = sorted(range(len(t.jet_pt)), key=lambda i: -t.jet_pt[i]) if ordered else []  # the step changed their pT: each jet moves with all that is its own
        for v in [getattr(t, k) for k in held] + [place, second, *new.values()] if by else ():
            for i, q in enumerate([v[j] for j in by]): v[i] = q
        n.Fill()
    n.Write(); o.Close()
    if unseen: print("SimpleAnalysis does not count these stable particles as invisible; they are in the missing momentum now:", *sorted(unseen))
    if lost: print("Stable, new and not counted as missing momentum:", *sorted(lost), "- rename what is invisible to 1000022 in the event file.")
    if events:
        if next(events, None) is not None: sys.exit(f"{a.event} has more events than {a.input}: name the file that slimMaker read")
        print("events with an isolated electron, muon, hadron track: " + ", ".join(f"{v/max(e + 1, 1):.3f}" for v in some.values()))
    for kind, name in (("el", "electrons"), ("mu", "muons")):  # what the selection will see: beside the sentence of the paper on its leptons
        if seen.get(kind):
            rows, columns = [["found", *x] if i == 0 else ["alone", *x] for i, x in enumerate(WORDS[a.experiment][kind])]
            print(f"{seen[kind]} {name} above 20 GeV, share that passes the identification (line) and the isolation (column)\n" + " "*8 + "".join(f"{c:>9}" for c in columns))
            for x in rows: print(f"{x:8}" + "".join(f"{seen[kind, x, c]/seen[kind]:9.2f}" for c in columns))


if __name__ == "__main__":
    main()

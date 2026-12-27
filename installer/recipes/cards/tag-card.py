"""Which jet of a Delphes card is a b jet, and how often it is tagged: as published. detected.py holds the rates and names the papers.
    in-env detector python $TOOLS/cards/tag-card.py ATLAS|CMS CARD POINT [--dl1]      changes CARD in place; POINT as in detected: 77, M or NAME=b,c,light[@PT];
    --dl1 for ATLAS data of 2015 and 2016 alone, or a paper that names DL1 without r
Delphes ships cards that rest on studies of Run 1 and of 2015. They lose too many hard b jets: at 750 GeV they tag 36% (ATLAS) and 42% (CMS), where the
experiments publish 54 and 52%, and they tag light jets outside the tracker too; here none above |eta| 2.5.
A jet takes the flavour of a quark (CMS: also of a tau) within a distance, 0.5 in the cards as shipped. The published rates are per jet that holds a b hadron, so the
distance must neither lose one nor give it to the neighbour. Here it is 0.1 less than the jet radius (0.3 for 0.4, which is ATLAS's own definition), and the card takes it
from its own ParameterR, so it follows when you change the radius. Counted in own top pairs, stops and gluinos: 0 to 1.5% of the jets with a b hadron get no label, 3 to 6
in a hundred have a label without one, and 2 to 7% too many events have two tags. With 0.5 for jets of radius 0.4 these are 4 to 26% too many; with 0.3 for jets of 0.5 and
0.6 up to 5 and 11% of the true ones are lost."""
import os, re, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))) + "/detected")
from detected import BTAG_PT, LIGHT_PT, tagger

experiment, card, point = [x for x in sys.argv[1:] if x != "--dl1"]
rate = tagger(experiment, [point] if "=" in point else [], "--dl1" in sys.argv)[point.split("=")[0]]
edges = [0, 25] + sorted({50, *BTAG_PT, *LIGHT_PT}) + [3250, 4000, 5000, 6000]
text = open(card).read()
if not 0 < text.find("module FastJetFinder FastJetFinder {") < text.find("module JetFlavorAssociation "): sys.exit(f"tag-card: {card} makes no jets before it gives them a flavour; the card has another layout")
text = re.sub(r"(?m)^(module (?:JetFlavorAssociation|TauTagging) \w+ \{[^{}]*set DeltaR) .*", r"\1 [expr {$::FastJetFinder::ParameterR - 0.1}]", text)
head, start, rest = text.partition("module BTagging BTagging {")
for code, kind in ((0, "light"), (4, "c"), (5, "b")):
    steps = " + ".join("(pt >= %g && pt < %g)*%.4g" % (a, b, rate(kind, (a + b)/2)) for a, b in zip(edges, edges[1:-1] + [1e6]))
    rest, n = re.subn(r"(?m)^ *add EfficiencyFormula \{%d\}.*" % code, lambda m: "  add EfficiencyFormula {%d} {(abs(eta) < 2.5)*(%s)}" % (code, steps), rest, count=1)
    if n != 1: sys.exit(f"tag-card: no formula for code {code} after 'module BTagging' in {card}; the card has another layout")
rest = re.sub(r"(?m)^ *# (based on|tag rates of) .*", f"  # tag rates of {experiment}, {point}: `detected -h` names the papers", rest, count=1)
open(card, "w").write(head + start + rest)

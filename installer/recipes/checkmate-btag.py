"""checkmate-btag.py DETECTED_FOLDER : CheckMATE's tag rates at 13 TeV become the published ones that detected holds (run in CheckMATE's own folder). An ATLAS routine for the data of
2015 and 2016 alone gets the older tagger, like `detected --dl1`: its efficiency carries a minus sign on the way to the handler."""
import re, sys
sys.path.insert(0, sys.argv[1]); from detected import BTAG_PT, LIGHT_PT, POINTS, tagger
edges = [0, 25] + sorted({50, *BTAG_PT, *LIGHT_PT}) + [3250, 4000, 5000, 6000]; row = lambda v: "{" + ", ".join(x if isinstance(x, str) else f"{x:.4g}" for x in v) + "}"
for experiment in "ATLAS", "CMS":
    p = f"tools/fritz/src/analysishandler/AnalysisHandler{experiment}_13TeV.cc"; s = open(p).read(); points = sorted((v[0], n) for n, v in POINTS[experiment].items())
    table = ",\n  ".join(row([row([row(rate[n](k, (a + b)/2) for a, b in zip(edges, edges[1:])) for k in ("b", "c", "light")]) for _, n in points]) for rate in (tagger(experiment, [], old) for old in (False, True)))
    s, k = re.subn(r"(?m)^(#include .*\n)(?!(.*\n)*#include)", lambda m: m[0] + f"""
// tag rates of {experiment} against pT for the working point nearest to eff: kind 0 = b, 1 = c, 2 = light jets; eff below 0 is the older tagger; `detected -h` names the papers
static double published(int kind, double pt, double eta, double eff) {{
  static const int L = {len(points)}, N = {len(edges) - 1};
  static const double level[L] = {row(v for v, _ in points)}, edge[N] = {row(edges[:-1])}, rate[2][L][3][N] = {{
  {table}}};
  const int old = eff < 0;
  int l = 0, b = 0;
  eff = fabs(eff);
  while (l + 1 < L && fabs(level[l + 1] - eff) < fabs(level[l] - eff)) ++l;
  while (b + 1 < N && pt >= edge[b + 1]) ++b;
  return fabs(eta) < 2.5 ? rate[old][l][kind][b] : 0.;
}}
""", s, count=1); assert k == 1, "includes"
    for kind, name in enumerate((r"::bSigEff", r"(?:::bBkgCJetEff|\bbBkg_c_eff)", r"(?:::bBkgLJetEff|\bbBkg_l_eff)")):
        s, k = re.subn(name + r"\(\s*double pt,\s*double eta,\s*double (eff|wp)\s*\)\s*\{\n", lambda m: m[0] + f"    if ({m[1]} < 0.999) return published({kind}, pt, eta, {m[1]});\n", s); assert k == 1, (experiment, name, k)
    open(p, "w").write(s); print(p, "changed;", len(edges) - 1, "steps", points)
p = "tools/python/detectorsettings.py"; s = open(p).read(); o = 'deff = {"eff": eff}'; assert s.count(o) == 1
s = s.replace(o, """old = handler.endswith("atlas13tev") and float(analysis_params["lumi"]) < 40
            deff = {"eff": "-"*old + str(eff)}"""); open(p, "w").write(s)

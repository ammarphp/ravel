# Where measured object performance is published

## Scope

Use to find an efficiency, fake rate, scale or turn-on curve for an object, by experiment and data period. What to do with a curve is in `calibration.md`, `trigger.md` and `detector.md`.

## Actions

Take the curve of the algorithm, working point, jet type and data period that the analysis used. Two algorithms can share a period: the reference list of the analysis decides. Search HEPData and the auxiliary material of the analysis first, then the papers below. Numbers are arXiv numbers; `papers add` reads them. Notes are on the experiment's own pages.

One quoted efficiency is an average over a reference sample (b-tagging: top-quark pairs; leptons: Z decays). For much harder or softer objects use the published curve of that working point, and check that the curve in your detector card belongs to that working point and reaches their momentum: of b jets of 1 TeV the cards that Delphes ships tag 27% (ATLAS) and 33% (CMS), where the experiments publish 45 and 50%.

| Object | ATLAS | CMS |
|---|---|---|
| b and c jets | MV2, DL1: 1907.05120 (2015–17), c and light mistag notes ATLAS-CONF-2018-001, -006; DL1r: c mistag 2109.10627, light 2301.06319 (Run 2), design 2211.16345 (simulation only), up to 3 TeV ATL-PHYS-PUB-2021-003 (figure 7, simulation only); GN2: 2505.19689 | CSVv2, DeepCSV: 1712.07158 (2016); DeepCSV, DeepJet for c: 2111.03027 (2017); DeepJet up to 8 TeV 2205.01835 (figure 2); ParticleNet: 2412.05863 (Run 3, proceedings) |
| boosted W, Z, H, top | W, top 1808.07858; H 1906.11005; scale 1807.09477 (all 2015–16) | 2004.08262 |
| electrons, photons | 1902.04655 (2015–16), 1908.00005 (2015–17), 2308.13362 (Run 2) | 1502.02701, 1502.02702 (8 TeV), 2012.06888 (Run 2) |
| muons | 1603.05598 (2015), 2012.00578 (Run 2), momentum scale 2212.07338 | 1804.04528 (2015–16), high momentum 1912.03516 |
| hadronic taus | 1412.7086 (8 TeV), notes ATLAS-CONF-2017-029 (2015), ATL-PHYS-PUB-2019-033 (network, simulation only), ATL-PHYS-PUB-2022-044 (Run 3, simulation only) | 1510.07488 (8 TeV), 1809.02816 (2016), 2201.08458 (Run 2) |
| jet scale and resolution | 2007.02645, 2303.17312 | 1607.03663 (8 TeV), 2301.02175 (Run 2, proceedings); pile-up 2003.00503 |
| missing momentum | 1802.08168 (2015), 2402.05858 (Run 2) | 1903.06078 (2016) |
| trigger | 1611.09661 (2015), 2401.06630 (2022); e/γ 1909.00761; muon 2004.13447; missing momentum 2005.09554; b jets 2106.03584, 2501.11420 | 1609.02366 (Run 1), level one 2006.10165, high level 2410.17038, muon 2102.04790 (Run 2) |
| displaced tracks, vertices | 2304.12867, ATL-PHYS-PUB-2019-013 | 1405.6569 (7 TeV tracking) |

LHCb: detector 1412.6352, Run 2 trigger 1812.10790, particle identification 1803.00824, b and c jets 1504.07670, 2112.08435. Newer curves appear first as public notes on the experiments' own result pages.

## Expected evidence

Name the paper, figure or table, working point, period and sample for each curve, and state the difference to the analysis. If object definition, sample or period differ and no comparison is possible, the curve supplies an uncertainty, not the value.

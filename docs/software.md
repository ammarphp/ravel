# Physics software

The installer fetches each program from its owner's address with a fixed version and checksum. The set is the smallest one that holds it.

| Program | Use | Set |
|---|---|---|
| MadGraph5_aMC@NLO 3.7.0 and 2.9.27 | matrix elements and events at leading and next-to-leading order, loop-induced processes | core |
| Collier, Ninja, OneLOop | one-loop libraries for MadGraph | core |
| Pythia 8.312 | parton shower, hadronisation, hidden-valley showers | core |
| HepMC3, LHAPDF 6.5.6 | event records, parton densities | core |
| Public model library | 565 UFO models, each loaded in MadGraph and tested with 100 events | core |
| Rivet 4.1.5, YODA | published measurements as routines on generated events | core |
| Contur 3.1.5 | a model tested against measured distributions | core |
| pyhf, iminuit, cabinetry, emcee, spey | likelihood fits, published likelihoods, sampling | core |
| flavio 2.8.0, smelli 2.4.3 | flavour observables, global likelihood | core |
| FORM 4.3.1 | symbolic algebra | core |
| uproot, awkward, vector, pylhe, pyhepmc, particle | event files and particle data in Python | core |
| Snakemake, hepdata-cli, cernopendata-client | workflows, published tables, open data | core |
| Rucio clients, pyAMI, XRootD, voms-clients | data on the grid, with your own grid proxy ([how](install.md#data-on-the-grid)) | default |
| Tectonic, Poppler | typesetting the paper, reading PDF papers | core |
| PDF sets | 61 sets for LHAPDF, among them sets with photons and leptons | default |
| Herwig 7.3.0 | a second parton shower | default |
| Delphes 3.5.1, ROOT 6.40, FastJet 3.5.2, RooUnfold 3.1.0 | fast detector simulation, ROOT files, jets, unfolding | default |
| Shower and detector cards | dark-shower Pythia cards, Delphes cards with invisible new particles | default |
| MadAnalysis 5 1.11.1 | public analysis database for searches | default |
| AgentRivet 0.2.0 | drafts a routine for a published measurement that has none | default |
| SimpleAnalysis | public ATLAS search code | default |
| SModelS 3.2.1 | a model point against simplified-model results | default |
| Combine | the CMS statistics tool and data cards | default |
| mapyde 0.5.0 | from a model point to a limit in one settings file | default |
| SPheno 4.0.8, SOFTSUSY 4.1.22, FeynHiggs 2.19.0 | mass spectra and decays | default |
| FlexibleSUSY 2.9.0 | spectra and Higgs decays beyond the MSSM: nine models, among them the NMSSM and two Higgs doublets | default |
| EasyScan_HEP 2.0, dynesty 3.2.0 | any program run over its parameters by grid, random points or a sampler | default |
| MadDM 3.2.13 | relic density, direct and indirect detection | default |
| HiggsTools 1.4, SMEFiT 4.0 | Higgs searches and measurements, SMEFT fits | default |
| SFitter 0.8 with the procedures of SFitterAgents | many measurements fitted together, profiled and marginalised | default |
| pySecDec 1.6.6, FeynGraph | loop integrals, Feynman diagrams | default |
| Diagrammatica (HEPTAPOD 3.20.0) | an estimate for each diagram of a process, and the FeynCalc script of the exact lowest-order result, which runs where a Mathematica kernel answers | default |
| FeynRules, SARAH, FeynArts, FeynCalc, where a Mathematica kernel answers on the machine | models from their Lagrangian, running couplings, diagrams and algebra; every calculation also has a route without them | default |
| PyTorch, PyTorch Geometric, scikit-learn, XGBoost, LightGBM, ONNX Runtime, EnergyFlow | training and running classifiers, on a GPU where one is found | default |
| CheckMATE 2 | published searches with their own detector simulation | full |
| HackAnalysis 2.4 | searches for long-lived particles, soft leptons and monojets | full |
| Long-lived particle recasting codes | public codes of long-lived particle searches | full |
| RestFrames 1.0.2 | recursive-jigsaw variables | full |
| micrOMEGAs 7.1.1 | relic density and direct detection, after you accept its licence | full |

## Citing the programs

Cite the programs your study used. The report of each study names them.

| Program | Reference |
|---|---|
| MadGraph5_aMC@NLO | JHEP 07 (2014) 079, arXiv:1405.0301 |
| UFO | Comput. Phys. Commun. 183 (2012) 1201, arXiv:1108.2040 |
| Collier | Comput. Phys. Commun. 212 (2017) 220, arXiv:1604.06792 |
| Ninja | Comput. Phys. Commun. 185 (2014) 2771, arXiv:1403.1229 |
| OneLOop | Comput. Phys. Commun. 182 (2011) 2427, arXiv:1007.4716 |
| Pythia 8.3 | SciPost Phys. Codeb. 8 (2022), arXiv:2203.11601 |
| Herwig 7 | Eur. Phys. J. C 76 (2016) 196, arXiv:1512.01178; Eur. Phys. J. C 84 (2024) 1053, arXiv:2312.05175 |
| HepMC3 | Comput. Phys. Commun. 260 (2021) 107310, arXiv:1912.08005 |
| LHAPDF 6 | Eur. Phys. J. C 75 (2015) 132, arXiv:1412.7420 |
| Rivet 4 | SciPost Phys. Codeb. 36 (2024), arXiv:2404.15984 |
| Contur | JHEP 03 (2017) 078, arXiv:1606.05296; SciPost Phys. Core 4 (2021) 013, arXiv:2102.04377 |
| AgentRivet | https://gitlab.com/hepcedar/AgentRivet |
| Delphes 3 | JHEP 02 (2014) 057, arXiv:1307.6346 |
| ROOT | Nucl. Instrum. Meth. A 389 (1997) 81 |
| FastJet | Eur. Phys. J. C 72 (2012) 1896, arXiv:1111.6097 |
| RooUnfold | arXiv:1105.1160 |
| MadAnalysis 5 | Comput. Phys. Commun. 184 (2013) 222, arXiv:1206.1599; Eur. Phys. J. C 75 (2015) 56, arXiv:1407.3278 |
| SimpleAnalysis | ATL-PHYS-PUB-2022-017, doi:10.17181/CERN.R6S3.0QKV |
| CheckMATE 2 | Comput. Phys. Commun. 221 (2017) 383, arXiv:1611.09856 |
| HackAnalysis 2 | arXiv:2406.10042 |
| Long-lived particle recasting codes | J. Phys. G 47 (2020) 090501, arXiv:1903.04497 |
| SModelS | Eur. Phys. J. C 74 (2014) 2868, arXiv:1312.4175; JHEP 11 (2024) 074, arXiv:2409.12942 |
| pyhf | J. Open Source Softw. 6 (2021) 2823, doi:10.21105/joss.02823 |
| Combine | Comput. Softw. Big Sci. 8 (2024) 19, arXiv:2404.06614 |
| spey | SciPost Phys. 16 (2024) 032, arXiv:2307.06996 |
| SFitter, SFitterAgents | Eur. Phys. J. C 54 (2008) 617, arXiv:0709.3985; arXiv:2607.22813 |
| mapyde | doi:10.5281/zenodo.7420122 |
| iminuit | doi:10.5281/zenodo.3949207 |
| cabinetry | doi:10.5281/zenodo.4742752 |
| emcee | Publ. Astron. Soc. Pac. 125 (2013) 306, arXiv:1202.3665 |
| uproot | doi:10.5281/zenodo.4340632 |
| Awkward Array | doi:10.5281/zenodo.4341376 |
| mplhep | doi:10.5281/zenodo.3766157 |
| HEPData | J. Phys. Conf. Ser. 898 (2017) 102006, arXiv:1704.05473 |
| Review of Particle Physics | Int. J. Mod. Phys. A 41 (2026) 2630011, doi:10.1142/s0217751x26300115 |
| Dark-shower cards | Phys. Rev. D 103 (2021) 115013, arXiv:2103.01238 |
| SPheno | Comput. Phys. Commun. 153 (2003) 275, arXiv:hep-ph/0301101; 183 (2012) 2458, arXiv:1104.1573 |
| SOFTSUSY | Comput. Phys. Commun. 143 (2002) 305, arXiv:hep-ph/0104145 |
| FeynHiggs | Comput. Phys. Commun. 124 (2000) 76, arXiv:hep-ph/9812320 |
| FlexibleSUSY 2 | Comput. Phys. Commun. 190 (2015) 139, arXiv:1406.2319; 230 (2018) 145, arXiv:1710.03760; decays: 283 (2023) 108584, arXiv:2106.05038 |
| EasyScan_HEP | Comput. Phys. Commun. 296 (2024) 109027, arXiv:2304.03636 |
| dynesty | Mon. Not. R. Astron. Soc. 493 (2020) 3132, arXiv:1904.02180 |
| MadDM 3 | Phys. Dark Univ. 24 (2019) 100249, arXiv:1804.00044 |
| micrOMEGAs 6 | Comput. Phys. Commun. 299 (2024) 109133, arXiv:2312.14894 |
| HiggsTools | Comput. Phys. Commun. 291 (2023) 108803, arXiv:2210.09332 |
| SMEFiT | Eur. Phys. J. C 83 (2023) 393, arXiv:2302.06660; JHEP 11 (2021) 089, arXiv:2105.00006 |
| flavio | arXiv:1810.08132 |
| smelli | Eur. Phys. J. C 79 (2019) 509, arXiv:1810.07698 |
| FeynRules 2 | Comput. Phys. Commun. 185 (2014) 2250, arXiv:1310.1921 |
| SARAH 4 | Comput. Phys. Commun. 185 (2014) 1773, arXiv:1309.7223 |
| FeynArts 3 | Comput. Phys. Commun. 140 (2001) 418, arXiv:hep-ph/0012260 |
| FeynCalc 10 | Comput. Phys. Commun. 306 (2025) 109357, arXiv:2312.14089 |
| FORM | arXiv:math-ph/0010025; Comput. Phys. Commun. 184 (2013) 1453, arXiv:1203.6543 |
| pySecDec | Comput. Phys. Commun. 222 (2018) 313, arXiv:1703.09692 |
| FeynGraph | PoS LL2026 (2026) 070, doi:10.22323/1.521.0070 |
| Diagrammatica, HEPTAPOD | arXiv:2603.26990; arXiv:2512.15867 |
| RestFrames | Phys. Rev. D 96 (2017) 112007, arXiv:1705.10733 |
| PyTorch | arXiv:1912.01703 |
| PyTorch Geometric | arXiv:1903.02428 |
| scikit-learn | J. Mach. Learn. Res. 12 (2011) 2825, arXiv:1201.0490 |
| XGBoost | arXiv:1603.02754 |
| LightGBM | Adv. Neural Inf. Process. Syst. 30 (2017) |
| EnergyFlow | JHEP 04 (2018) 013, arXiv:1712.07124 |
| NumPy | Nature 585 (2020) 357, doi:10.1038/s41586-020-2649-2 |
| Matplotlib | Comput. Sci. Eng. 9 (2007) 90, doi:10.1109/MCSE.2007.55 |
| Snakemake | F1000Research 10 (2021) 33, doi:10.12688/f1000research.29032.2 |
| Rucio | Comput. Softw. Big Sci. 3 (2019) 11, arXiv:1902.09857 |
| pyAMI, ATLAS Metadata Interface | J. Phys. Conf. Ser. 898 (2017) 062001 |
| XRootD | https://xrootd.org |
| VOMS | Lect. Notes Comput. Sci. 2970 (2004) 33 |
| cernopendata-client | https://github.com/cernopendata/cernopendata-client |
| YODA 2 | SciPost Phys. Codeb. 45 (2025), arXiv:2312.15070 |
| pylhe | doi:10.5281/zenodo.1217031 |
| pyhepmc | doi:10.5281/zenodo.7013447 |
| particle | doi:10.5281/zenodo.2552429 |
| vector | doi:10.5281/zenodo.5942082 |
| ONNX Runtime | https://onnxruntime.ai |
| Tectonic | https://tectonic-typesetting.github.io |
| Poppler | https://poppler.freedesktop.org |

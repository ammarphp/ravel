# First weights for trainings with few jets

`particlenet/` (368,326 parameters) and `lite/` (27,494) hold networks of `nets.py` that have seen 1.5 million ordinary jets. With fewer than 50,000 training
jets of a class `fit.py train --method particlenet` or `lite` goes on from them by itself and says so; with a graphics card it trains one network from scratch beside it.

1. **Which jets.** 1,494,333 in six classes: gluon 258,780, light quark 242,431, bottom quark 280,141, boson of 40 to 250 GeV to two light quarks 329,785 or to
   two bottom quarks 153,173, top quark 230,023. Nothing else, and no jets of anybody else.
2. **Generator.** Pythia 8.312 with its own settings, protons at 13.6 TeV, no pile-up; anti-kt with radius 0.4 to 1.0, 200 to 2,200 GeV; half of the jets as
   generated, half after a simple detector. Seeds 1 to 384.
3. **Training.** Recipe of arXiv:1902.08570, 20 rounds, the same momentum spectrum in every class; about 40 and 10 minutes on half an NVIDIA B200 card. Charge
   and kind of each particle are inputs, and stay unknown for half of the jets: the weights serve tables with and without these columns.
4. **What was gained.** Background rejection at 30% signal efficiency (at 50%) on test jets, mean and spread of three draws of the training jets. Top jets against
   quark and gluon jets, 550 to 650 GeV, momenta only, from another generator setting and detector than the first weights:

| Jets of each class | Trees on 38 quantities | `particlenet` from scratch | `lite` | `particlenet` | trees and `lite` | trees and `particlenet` |
|---|---|---|---|---|---|---|
| 1,000 | 472 ± 103 (142) | 158 ± 50 (60) | 472 ± 25 (148) | 590 ± 31 (180) | 708 ± 64 (200) | 818 ± 67 (225) |
| 3,000 | 745 ± 38 (188) | 355 ± 11 (117) | 546 ± 50 (168) | 726 ± 24 (220) | 881 ± 82 (233) | 982 ± 26 (258) |
| 10,000 | 834 ± 51 (212) | 609 ± 23 (193) | 674 ± 21 (199) | 841 ± 64 (239) | 990 ± 25 (258) | 1096 ± 34 (278) |

   With 30,000 jets of each class `particlenet` reached 1061 ± 78 (285) from these weights, 893 ± 59 (241) from scratch and the trees 950 ± 16 (237); with 150,000 the
   weights gave nothing more.

5. **A kind of jet that is not among the six,** momenta and kinds of the particles: with 1,000, 3,000 and 10,000 jets of each class `particlenet` rejected 1.3, 1.3 and 1.5 times as
   much as the trees at 30% signal efficiency, `lite` 1.1, 1.0 and 1.0, trees and `particlenet` together 1.9, 2.2 and 2.1, trees and `lite` 1.8, 1.5 and 1.4.
6. **Where it gave little.** Quark against gluon jets with 1,000, 3,000 and 6,700 of each class, area under the curve: trees 0.880, 0.887, 0.888; `particlenet` 0.890, 0.895, 0.897;
   trees and `particlenet` together 0.893, 0.898, 0.900.
7. **What it needs.** The network with its own settings and the momenta in GeV. Columns of particles that it has not seen (`--extra`) start without influence.
8. **Make them again,** or with a kind of jet of your own: `in-env ml-gpu python first.py make FOLDER`. `first.py -h` says how long it takes and how to add a kind.

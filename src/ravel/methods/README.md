# Method guides

Find your question on the left and read the guide on the right. Your assignment
says which guides to read first. Open any other when your work comes to its
subject, or ask for it by name. A guide helps you judge; it does not decide for you.

## Plan and sources

| Question | Guide |
|------|------------------------|
| What do papers, data tables and public code say, and how do I search them? | `literature.md` |
| What may be looked at before a human approves? | `blinding.md` |
| Where does each mass, coupling and constant come from, and which scheme? | `constants.md` |
| How do I check my result against a published one, step by step, without tuning? | `reference.md` |
| How do I use released collision data: luminosity, certified runs, weights? | `opendata.md` |
| How do I read a Rucio container, AMI values or XCache with a grid proxy? | `griddata.md` |

## Theory and samples

| Question | Guide |
|------|------------------------|
| Which model file do I use, and does it produce the intended process? | `lagrangian.md` |
| What must a sample contain: process, decays, width, extra jets and their matching scales, parton distributions? | `generation.md` |
| What goes wrong without an error when I run a generator, shower or detector program? | `toolchain.md` |
| How many events do I need, which settings must two calculations share, and at which stage does a sample go wrong? | `eventgeneration.md` |
| How do generated events become expected events or efficiencies: rate, signed weights, overlaps, ratios and their errors? | `normalization.md` |
| What is the predicted rate and its uncertainty: order, scales, parton densities, K-factors, an amplitude or loop from its diagrams? | `prediction.md` |
| Do electroweak inputs or parton distributions limit the result? | `precision.md` |
| Is the signal wide, does it interfere with the background, is its lowest order a loop, can the decay happen at all? | `interference.md` |

## Detector

| Question | Guide |
|------|------------------------|
| What does the detector see, miss or count twice? | `detector.md` |
| How do I build and test a map from truth to reconstructed objects? | `response.md` |
| How do I apply or measure efficiencies, energy corrections and scale factors? | `calibration.md` |
| Which events were kept online, and how do I measure and apply that efficiency? | `trigger.md` |
| Where is the measured performance of an object published, by experiment and year? | `performance.md` |

## Selection and backgrounds

| Question | Guide |
|------|------------------------|
| How do I write down objects, overlap removal, ranking and cuts? | `selection.md` |
| How do I estimate a background from data (control regions, four regions, fake factors)? | `backgrounds.md` |
| How do I train a tagger or classifier, and what is it worth? | `tagger.md` |
| How do I search without a signal model, with a selection learned from the data? | `anomaly.md` |
| Can a learned or interpolated model stand in for a calculation? | `surrogates.md` |

## Statistics

| Question | Guide |
|------|------------------------|
| How do I set a limit or quote a significance (CLs, toys, injection, closure, look-elsewhere)? | `search.md` |
| Is there a peak on a smooth spectrum, and can the background function fake one? | `resonance.md` |
| Which systematic uncertainties are there, how large, and how are they correlated? | `systematics.md` |
| Is the likelihood implemented and minimized correctly? | `fitdiagnostics.md` |
| Can this fit or chi2 be trusted (pulls, impacts, goodness of fit, expected band, nuisances, finite MC)? | `inference.md` |
| Does the claim survive other assumptions (stress tests, conditional constraints)? | `robustness.md` |
| How do I combine results with correlations? | `combination.md` |
| How do I scan a model's parameters and draw an exclusion contour? | `scans.md` |

## Result and figures

| Question | Guide |
|------|------------------------|
| Do LHC data exclude a model? Which searches can test it, what can be done with each, and which may be combined? | `recast.md` |
| How do I run a published search on my events, reproduce its cutflow, and get from yields or a supplied likelihood to its limit? | `recastrun.md` |
| How do I use or write a particle-level analysis? | `rivet.md` |
| How do I get a cross section from counted events: fiducial, total, differential, a ratio? | `measurement.md` |
| How do I correct a spectrum to particle level (closure, stress tests, covariance)? | `unfolding.md` |
| How do I get a parameter from counted yields (independent closure, calibration, working point)? | `extraction.md` |
| Which second tool can check this number? | `crosscheck.md` |
| How do I draw a figure, and one that matches a published one? | `plots.md` |
| What does a good figure of each common kind look like, with its code? | `gallery.md` |
| How do I draw several published limits on one axis or plane, or project them? | `summaryplot.md` |
| How do I state, round and trace a final result? | `reporting.md` |
| How do I deliver a program that others run again, as one tested archive or one requested file? | `package.md` |

## Special subjects

| Question | Guide |
|------|------------------------|
| A hidden sector: dark showers, dark hadrons and glueballs, visible or not, prompt or displaced, from a heavy mediator or a Higgs boson | `darkshowers.md` |
| Dark matter with a mediator, direct detection, the relic density | `darkmatter.md` |
| Particles that decay away from the collision point | `longlived.md` |
| Limits on operators of an effective field theory | `eft.md` |
| Higgs boson rates, signal strengths and coupling modifiers | `higgs.md` |
| Flavour observables: rare decays, mixing, CKM elements | `flavour.md` |

## Limits

- Numbers such as a 2σ pull, one impact above 80%, a spurious signal of one fifth to
  one half or 500 bootstrap replicas are common practice, not laws. Fix the criteria
  before you see data. A reviewer judges against those criteria and names weak ones.
- Following a guide does not prove a result right, and neither does a program that
  runs without error. With every approximation say which conclusion it can support.

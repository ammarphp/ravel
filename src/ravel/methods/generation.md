# Event generation

Provenance: adapted from JFC https://github.com/jfc-mit/jfc/blob/9eecb0e/src/methodology/01-principles.md and
https://github.com/jfc-mit/jfc/blob/9eecb0e/src/methodology/02-inputs.md.
Production, decay, width and merging rules are RAVEL additions.

## Scope

Use when deciding what a generated sample physically contains. Turning it
into expected events goes to `normalization.md`. Choosing simulation over
supplied results goes to `recast.md`.

## Definitions

- **Production state**: initial states, subprocesses, flavour scheme and
  whether interference with background is included.
- **Forced decay**: decays restricted to chosen channels. The sample then
  represents cross section × branching ratio.
- **Width treatment**: on-shell factorization, valid only for a narrow width
  and negligible interference in the observable, or full off-shell
  generation.
- **Matching or merging**: combining matrix-element multiplicities with the
  shower. It has two scales: the generation cut between partons (MadGraph
  `xqcut`) and the shower's matching scale, where jets are compared with
  partons (Pythia `JetMatching:qCut`; `Merging:TMS` in CKKW-L merging).
  "Matching scale" can name either, so say which. The veto removes
  events, so the cross section after it belongs with the events that survive
  (`normalization.md`).
- **Generator filter**: a truth cut applied during generation.

## Actions

- **Planner**: before generating, state which of the above the observable
  needs. Take masses, widths and couplings from cited sources, never memory.
  For new physics, compute widths consistently with the couplings.
- **Producer**: record versions, process definition, parameter card, parton
  distributions, scales, shower tune, matching settings, decays, filters, seeds
  and stored variation weights. Record which particles the shower left stable
  (`detector.md`).
- Before leaving interference out, or using a narrow width, follow
  `interference.md`.
- Keep spin correlations when the observable uses decay angles.
- **A number the authors simulated** (their expected yield, efficiency or cutflow): first do
  what they did. Take the generator, the order, the number of extra partons, how they are
  joined to the shower and at what scale, who decays each particle, the tune and the detector
  simulation from their text. Experiments often let the
  shower decay the particles of a simplified model evenly in all directions, or by phase
  space (arXiv:1908.04722), so a better decay model moves you away from their number. Show
  its effect beside the result. For a claim about nature it is the other way round.
- Recoil and hard-radiation observables, missing momentum from recoil among
  them, need the extra jet in the matrix element, with matching, not only the
  shower.
- Cuts on leptons before the shower lose events that its recoil brings back into the
  selection (cuts at |η| < 3 before a selection at 2.7 cost 1 to 9%; up to 10% in
  arXiv:2412.06504, section III.2). Leave them out, or measure the loss.
- **Join the extra jets as the authors did, scheme and scale.** For heavy coloured pairs whose
  decay jets are soft, the scheme changes the answer. Measured for gluino and squark pairs of
  about 1 TeV with a mass gap near 200 GeV, in regions of 2 to 6 jets: with MLM most regions
  held 1.3 to 4 times the published acceptance times efficiency and one 6 times (for the
  gluinos at two matching scales a factor of 2 apart); with CKKW-L at a quarter of the mass most
  held 0.8 to 1.3 times. With a mass gap above 1 TeV the schemes agreed for gluinos; squarks of
  1.4 TeV over a neutralino of 200 GeV still held 1.3 to 1.9 times with MLM and 1.0 to 1.2 with
  CKKW-L. Simulation sections of such searches say that the CKKW-L scale "was set to a quarter of the mass". Colourless pairs
  have other choices (a quarter of the slepton mass in one search, 15 GeV for compressed
  higgsinos in another), so read the number in the text; do not assume it.
- **For CKKW-L**, MadGraph runs with `ickkw = 0`, `xqcut = 0`, `ktdurham` at the merging scale
  and `dparameter = 0.4`, once for each number of extra partons (one run holding 0, 1 and 2 gave
  a one-parton rate 2.9 times below that of a run of its own). Pythia takes
  `Merging:doKTMerging = on`, `Merging:ktType = 1`, `Merging:TMS`, `Merging:Dparameter = 0.4`,
  `Merging:nJetMax`, `Merging:Process`, and for new particles that decay
  `Merging:mayRemoveDecayProducts = on`; without it every event was rejected ("fails merging
  scale cut"). The events carry merging weights: a part's acceptance is its passing weight over
  all its weight, and the parts add as rate after merging times acceptance.
- **The highest number of extra partons is the one in the sample** (`JetMatching:nJetMax`,
  `Merging:nJetMax`). One more, and the top class is vetoed like a lower one: a one-parton
  sample read with `nJetMax = 2` lost 29% of the pairs above 200 GeV of transverse momentum and
  55% of those above 600 GeV.
- MLM matching settings depend on what starts the shower. When MadGraph runs
  Pythia, an unset `qCut` becomes 1.5 × `xqcut` (a smaller one is logged as an
  error), jets are found at any rapidity with radius 1.0, and the highest
  multiplicity keeps extra jets. A Pythia program of your own starts from
  Pythia's defaults: `qCut` 10 GeV, jets only within |η| < 2.5 with radius 0.7,
  and every event vetoed until `JetMatching:nJetMax` is set.
  `JetMatching:setMad` is meant to copy `xqcut` from the event file header, but
  Pythia 8.312 misses the run card inside MadGraph's CDATA block: it prints
  `No xqcut` and copies nothing. So set the whole matching block in the program
  and record it as the shower printed it. Vary both scales together.
  A check of your own must count the partons that the program counts: gluons and quarks up to
  `JetMatching:nQmatch`. One that counted heavy quarks too marked 6 to 12% of good events.
- **Joining to Herwig** goes through its own start file `LHE-MGMerging.in`, in the folder that
  `in-env herwig herwig-config --datadir` prints. It needs a MadGraph sample with `ickkw = 1`.
  **Run `lhe-order EVENTS.lhe.gz 8` first.** It puts the events with the most partons last, in
  as many files as you want to run side by side, and prints the entries for the start file.
  Once Herwig 7.3.0 has met an event with the highest number of partons, it hardly removes
  those with fewer any more. Z → ee with 0, 1 and 2 jets and `xqcut` 20 GeV, in MadGraph's own
  order, gave 2.04, 1.82, 1.61 and 1.53 nb at joining scales of 20, 30, 50 and 80 GeV, and twice
  Pythia's rate for a Z of 40 to 100 GeV. Ordered, it gave 1.55, 1.56, 1.55 and 1.52 nb, and
  Pythia's spectrum to within 20% at 50 GeV and 30% at 30 GeV. Pythia gave 1.42 and 1.47 nb at
  30 and 50 GeV, and the rate without extra jets is 1.43 nb. A joined rate that falls as the
  scale rises shows such a fault in any shower: always run two scales. Samples at
  next-to-leading order (`LHE-FxFx.in`) do not depend on the order.
- **Do not count a heavy particle twice.** A process with extra jets already holds the heavy
  particle that decays to one of them: `p p > x x~ j` holds a single mediator that decays to
  x and the jet, `p p > x x~ j j` holds pairs of them. In a test with a mediator of 1 TeV and a
  jet above 100 GeV the first gave 0.107 pb, single production alone 0.085 pb, and 0.024 pb were
  left with the mediator kept off its mass (`$ NAME` in MadGraph, which acts within `bwcutoff`
  widths). Either generate everything in one go with matching and add nothing, or keep
  the parts apart with `$` and add them. Find out which of the two a published sample did. At
  next-to-leading order the subtraction needs a plugin of its own (arXiv:2504.10597). NAME is
  what `display particles` prints: MadGraph renames a particle whose code it knows.
- A process that starts from a lepton or photon inside the proton needs a
  parton distribution set that has it: the `Flavors` line of the set's `.info`
  file lists the photon (22) and the leptons it holds.
- The shower acts only on particle codes it knows. A new strong force needs the
  event file relabelled first (`darkshowers.md`).
- Look for a model in the installed library first (`lagrangian.md`).
- Judge statistics by uncertainty in the selected phase space, not event
  count (`eventgeneration.md`). Failures without an error message are listed
  in `toolchain.md`.

## Decline or stop when

- Interference or another contribution the observable sees is omitted
  without a stated limitation. Simulate one point with it and give its size.
- A physics parameter has no source. State it as a choice and show the result for
  another value.

## Adverse examples

- Couplings change but the width stays at its default: wrong lineshape and
  inconsistent branching ratios.
- A decay forced in the generator is decayed again by the shower.
- The jet-rate spectrum jumps at the matching scale.
- One calculation reads a stated matching scale as `xqcut`, another as `qCut`,
  or one keeps Pythia's defaults where the other has MadGraph's. Their matched
  rates differ far beyond their errors, and each still closes its own
  normalization.

## Expected evidence and downstream effect

The configuration record and truth distributions of the observable.
Falsifying contrast: the observable's shift under matching-scale variations
(both scales at their stated ratio) and width variations, and under the
renormalization and factorization scales as `prediction.md` varies them: at
leading order these can move a jet rate or a hard tail as much as the extra jets
do. Independent check:
the generator's width and cross section against an independent reference. A
failure changes generation, not normalization. Variation weights go to
`normalization.md`, then `inference.md`.

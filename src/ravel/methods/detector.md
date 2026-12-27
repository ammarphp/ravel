# Detector, trigger and object response

Provenance: adapted from JFC https://github.com/jfc-mit/jfc/blob/9eecb0e/src/methodology/09-multichannel.md and
https://github.com/jfc-mit/jfc/blob/9eecb0e/src/methodology/02-inputs.md.
The response categories and LHC object rules are RAVEL additions.

## Scope

Use when a result depends on how particles become objects, trigger decisions
or missing transverse momentum, under any detector model. Selection logic
goes to `selection.md`, tool runs to `recastrun.md`.

## Definitions

Label every response term:
- **Measured calibration**: derived from data, with its validity range and
  uncertainty.
- **Model assumption**: a generic card or efficiency without data support.
  Its error is unknown, not zero.
- **Legitimate proxy**: another quantity with an argued physical link, valid
  only inside a stated domain.
- **Lack of calibration**: no measurement covers this region; neighbouring
  calibrations may bound it. **Unknown response**: the behaviour itself is
  uncharacterised; nothing bounds it, so state it as a limitation.
- **Conditionality**: what an efficiency assumes already happened
  (acceptance, reconstruction, identification).

## Actions

- **Take what is published as it stands.** For leptons, photons, b tags and isolated tracks
  `detected` holds the published efficiencies of ATLAS and CMS: as a command on generated
  events, and as one call an event in a program of your own, on a Delphes file too (five
  lines on the software page). Write no formula for them. From a Delphes file the call takes
  the true leptons, whatever the card did to them. Lists of your own hold these objects
  before any efficiency, or a loss counts twice. Where the card itself has to tag b jets,
  `$TOOLS/cards/tag-card.py` writes the point of a paper into your copy.
- **Producer**: tabulate each object: definition, efficiency and its
  condition, scale, resolution, fake rate, label and source. Hold every setting
  of the card or recasting code against the paper: jet algorithm and radius (Run 2
  and 3 use 0.4, for ATLAS arXiv:2007.02645, and its searches in SimpleAnalysis select
  these jets; the standard Delphes cards have 0.6 for ATLAS and 0.5 for CMS, those in
  `$TOOLS/cards/delphes` and in mapyde here 0.4), energy correction, the distance within which a jet takes
  the flavour of a quark (0.1 less than the radius: more gives it to the neighbour too, less loses it),
  a tagger's working point with its efficiency and fake rates against momentum,
  identification, isolation, thresholds, and each efficiency against momentum. A
  code called validated was validated for its own signal: check it too. List every
  difference. Such numbers are their author's defaults: the nominal takes the
  experiment's value, from the paper or the performance paper it cites, and the
  default is the variation.
- An older ATLAS card of your own, from Delphes or mapyde, has two faults that hide each
  other: its jets have radius 0.6 and so hold more, and they are 5 to 11% too soft. Take
  the radius, the `ScaleFormula` and the flavour distance together from `delphes_card_ATLAS_R04.tcl`. Of chargino
  pairs (400 and 100 GeV) 40% had no jet above 20 GeV with such a card, 33% with the scale
  alone repaired, 38% with both.
- Isolation of leptons and photons by cone, threshold and summed objects, as the
  experiment defines them. The loss grows with the area of the cone and with the
  activity of the event: measure it on your own events.
- Photons within 0.05 of an electron are its own: a part of its deposit that Delphes
  writes apart, and what it radiated. They belong to its momentum. A card with
  `LeptonDressing`, as in `$TOOLS/cards/delphes`, has added them already; with any other
  add them, or one electron in seven of 300 GeV lacks more than 30%. They do not belong
  in its isolation sum: with them 6 to 22% of the electrons above 50 GeV fail 12% in a
  cone of 0.3 with nothing near them, without them 1 to 3%. And take the electrons before
  the step that keeps each object once: it puts photons first and drops the electron.
- `python3 -m ravel.checks events OUT.root --card CARD` finds invisible particles that left
  energy and objects that no branch holds; `uproot` reads the file in plain python3.
- Then measure on your own events, before the first yield: jet momentum over true-jet
  momentum, and reconstructed over true missing momentum in bins of the true one.
  Correct what is off and check it against the true value again. State the correction as
  one rule for both calculations: a factor as a function of momentum, for every jet,
  before the first cut. On a steep tail 3% in scale is 10 to 20% in yield, and a jet veto
  or a jet count feels it at its threshold.
  In RAVEL's own cards (`$TOOLS/cards/delphes`, `$TOOLS/detector/cards`) jets and missing
  momentum are calibrated already. From 30 to 1000 GeV a jet has on average the momentum
  of its true jet, within 1% for QCD jets of |eta| < 2.5 and 2.5% for one flavour alone: of
  jets as hard as these, quark jets come out above and gluon jets below, as in the
  experiments. So correct only what your own events show beyond that, in these cards or in
  another: a card of a user, of another program, in `as_shipped` or of an older study still
  has its fault. In the cards of older studies CMS jets of 30 GeV are 5% too hard, and the
  missing momentum of ATLAS is 4 to 6% too low. As Delphes ships its ATLAS card, jets of 50
  to 200 GeV are 5% too soft and the missing momentum is 8% too low.
  Compare with the true jets that the experiment calibrates to. They hold no neutrinos, and
  at ATLAS no muons either: the `GenJet` of these cards is built that way for each. So a b
  jet of the ATLAS card lacks the muon that lies in it, as at ATLAS; in the CMS card it is
  part of the jet. An ATLAS search that rebuilds a mass from b jets may add the muon back
  and scale for the neutrino. Its paper says whether, and with which factor: do the same.
  The muon stands in `Track` (code 13, within 0.4 of the jet). It moves the mass window: of
  Higgs bosons with a muon above 5 GeV in a b jet, three in ten, 48% lie in 100 to 140 GeV
  without it and 69% with it, of all 67 and 73%.
  Match each true jet to its reconstructed one, however soft that came out: with only the
  reconstructed jets above 25 GeV, a true jet of 25 to 30 GeV looks 7% too hard and is not.
  The files of these cards hold the jets above 20 GeV, cut behind the scale. (Delphes's own
  cards cut before it: an ATLAS file has no central jet below 24 GeV.) For this sample lower
  both thresholds to 5 GeV, `JetPTMin` and the one in `JetThreshold`, or true jets of 20 to
  25 GeV look 7 to 8% too hard, a correction made from that is too strong at the lowest
  momenta, and a jet veto then passes too many events. The factor is the mean over the true
  jets that have a partner. The others are lost: report their share beside the factor.
  Counted as a ratio of zero they pull it down, the correction lifts soft jets over the cut,
  and a veto passes too few events.
- For each object list reconstruction, identification, isolation and trigger,
  and where each enters. Each enters once: a given efficiency of a lepton replaces all
  that the card has for it, the one on its track too. Check it on the true leptons
  inside the acceptance, not only on those that the simulation found: the share that
  comes out is the given efficiency. A change that never reached the card shows only
  there. Chain efficiencies only when each is conditional on the previous step.
- An efficiency "to reconstruct, identify and isolate", a map or a single number,
  already holds the isolation of quiet events. The central value then applies the
  analysis's own isolation in the simulation, which finds the loss near jets, and
  divides the efficiency by the isolation efficiency the same simulation gives in
  the process where it was measured. If the source names none, that is Z → ll, where
  experiments measure it, or your own signal if its events are as quiet. Applying both
  undivided is a known error, not a choice, and a variation beside it does not
  repair it. Compare the lepton row of a published cutflow.
- Triggers: use a measured turn-on, or place offline thresholds where the
  measured efficiency is stable, and still multiply by it (`trigger.md`).
- Missing momentum: count every invisible particle, including stable new
  ones. A detector card gives energy to every stable particle it does not
  name. RAVEL's ATLAS and CMS cards (`$TOOLS/cards/delphes` and
  `$TOOLS/detector/cards`) leave out neutralinos, sneutrinos, the gravitino, the
  codes 51 to 60 of dark matter and the other neutral particles of the installed
  models, in the true missing momentum and the true jets too. For any other code, and in
  any other card (of another program, of a user, or in the folder `as_shipped`):
  `python3 $TOOLS/cards/invisible.py COPY.tcl CODE ...`. It writes a zero
  row into each calorimeter (`add EnergyFraction {code} {0.0}`), code and negative code
  under `NeutrinoFilter`, and keeps the particle from the tracker, since the particle
  table of Delphes gives some codes a charge, as 52. A particle whose code this table
  does not hold, such as 4900111, never reaches the detector: right for an invisible
  one, wrong for a charged one. Programs differ in what they count as invisible. All of
  SimpleAnalysis, CheckMATE, MadAnalysis, HackAnalysis and the stock Delphes cards do so
  with 1000022: give every invisible particle that code in the record before they read
  it. Compare the mean missing momentum with the generator's own.
- False missing momentum matters to a search that cuts on small missing momentum or on its
  significance. In W decays with more than 100 GeV of it the ATLAS card has the published
  width within 5%; below that it is 10% too narrow, in top pairs 10 to 17%. Z decays to
  muons without a jet are too wide, 10 GeV in each component for ATLAS's 8.5: 9 in 1000
  have more than 40 GeV. With jets they are too narrow: of all Z decays to muons 17 in 1000
  have more than 40 GeV and 2 more than 60, at ATLAS 34 and 5 in 2015 (arXiv:1802.08168,
  figure 1), with the pile-up that the card lacks. Take this background from the paper or
  from data, not from the card.
- Shower and detector model must agree on which particles are stable. K0S, Λ and
  the other hadrons with cτ above 10 mm stay whole in the shower (the settings:
  `toolchain.md`). Not for data that count their decay products, as the charged
  multiplicities in e+e- do, and not if you reconstruct these hadrons without a full
  detector simulation. If the study has its own long-lived particle that must still
  decay, name the hadrons instead: `310:mayDecay = off`, likewise 3122, 3112, 3222,
  3312, 3322 and 3334.
- Pile-up: the ordinary experiment cards have none. The `_PileUp` cards need a
  file of minimum-bias events that you make, and assume 50 collisions; set the
  number of the data. Use them when isolation, vetoes or missing momentum
  decide. A published resolution already holds pile-up: do not add both.
- Curves and papers are listed in `performance.md`. Corrections go to
  `calibration.md`, turn-ons and prescales to `trigger.md`, decays away from the
  collision point to `longlived.md`.
- Find out what each stored collection has already had removed, isolated or
  merged. Build event sums from a list that still holds every object the
  definition counts. Photon and electron deposits must not reappear as jets.

## Decline or stop when

- Response outside its calibrated range is reported as calibrated. Cut to that range,
  or give the extrapolation its own uncertainty.
- An unlabelled assumption drives the result. Name it, and give the result under its
  alternative.

## Adverse examples

- A generic tagging efficiency is used beyond its measured momentum range.
- Two calculations read the same efficiency from one table and differ where the table ends:
  one takes the last value, the other zero. State what holds outside.
- An identification efficiency that includes reconstruction is multiplied by
  reconstruction efficiency again.
- An efficiency that includes isolation is multiplied by the simulation's isolation
  cut: the loss in quiet events is counted twice. Dropping the cut instead hides the
  loss near jets.
- Missing momentum keeps only neutrinos and drops a stable invisible particle.

## Expected evidence and downstream effect

The object table and one falsifying contrast: swap each assumed response for
a plausible alternative. A shift beyond the result's uncertainty marks a
leading systematic. Independent check: reproduce a published efficiency or
resolution curve with the same chain. Assumed terms enter `inference.md` as
uncertainties or narrow the claim. A failed reproduction fixes the response,
not the fit.

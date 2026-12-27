# Size of a sample, settings two calculations share, and attributing discrepancies

A tool named here may not be installed. The software page says what is.

## Scope

Use when choosing how many events to make, or when a mismatch between
simulation and a reference must be attributed to the model, the matrix
element, the shower or the detector. What a sample contains stays in
`generation.md`. Model validity goes to `lagrangian.md`.

## Inputs

Event records after the hard process, after the shower and after detector
simulation. Each stage's configuration, the matching settings, and the
detector card with its validation source.

## Actions

- From the pilot, work out how many events will pass each bin. For a tail, generate
  above a cut well below the selection and show that the answer does not depend on
  it: extra jets carry events across, and a slice from 450 GeV for a selection from 700 GeV
  once lost a fifth of the yield. Count events after matching and with their weights, not generated ones or
  entries in the file. Generate until every requested number and bin has the statistical
  error the request's part allows, and a compared number a third of its tolerance:
  `python3 -m ravel.checks signal FILE --error 0.03` gives the events for each. If the time
  allows fewer, say how large the
  error stays. With signed weights the precision follows the effective count
  (Σw)²/Σw²: N events with a fraction f of equal negative weights count as
  N(1 − 2f)².
- **First a small sample through the whole chain.** Before a production of hours take one
  hard point with a few thousand events to the last number, and compare its rate, its
  acceptance and one shape with something known. That costs half an hour, and a wrong rate
  shows before everything else rests on it. `python3 -m ravel.checks` compares the rate with
  published tables and looks through a Delphes file. `$TOOLS/cards/INDEX.tsv` lists tested
  cards, and `pyhepmc` and `uproot` read and write event files in plain python3.
- When the request fixes the number of events, keep it. Before generating, work
  out each compared number's expected passing count and error. A more precise
  extra sample, such as a slice, goes beside the requested result and is
  labelled.
- Two correct, independent results differ by about the root of their summed
  squared errors. A tolerance of one such spread disputes a third of correct
  pairs, so allow about two. A precise result that agrees with a much less
  precise one is only loosely confirmed. This holds for independent samples. Numbers from
  the same events, or from samples that share hard events or a slice, move together: take the
  error of their difference from the events themselves, and do not count their agreement as
  a second measurement. Where the counts cannot decide,
  compare what does not depend on them: the denominator table, the matched
  cross section against the matching scale, an independent estimate of the rate.
- A choice the request leaves open that changes the compared number goes in the
  repeat protocol, stated as physics each author implements their own way: the
  parton distribution set, the flavour scheme, the particles in missing
  momentum and, for matched samples, both scales, the matching's jet radius and
  rapidity range, and whether the highest multiplicity keeps extra jets
  (`generation.md`). Give each value its reason. Another value is a variation
  with its own comparison. A calculation closes on its own numbers for any of
  these choices, so also compare the settings each shower printed.
- Repeated showers of one event file are not new events. The error never falls
  below that of the hard events: take it from the spread between them. Split
  training and test samples by hard event.
- Pythia's numbered tunes: `Tune:pp = 14` is Monash, the default, 18 is CUETP8M1 of CMS,
  21 is A14 of ATLAS. CP5, which CMS uses since 2017, has no number: set its values and its
  parton distributions from its paper (arXiv:1903.12179).
- Keep stage outputs separable. Where MaPyDe or a similar wrapper drives
  MadGraph, Pythia and Delphes, confirm each stage's recorded configuration
  rather than assuming defaults.
- Compare at the earliest stage where the mismatch appears.
- Vary one stage at a time: swap the shower or its tune, with the hard process
  fixed (events matched at next order are made anew for the other shower); vary the matching scale; swap the detector card.

## Consult

This guide suffices to localize the stage. Consult a generator or detector
specialist when the stage is known but the cause is not, such as tune versus
matching.

## Decline or stop when

Only detector-level outputs exist: matching, weights and the rate cannot be checked.
Generate again from the cards, or say that the sample is unchecked.

## Adverse example

Jet multiplicity is low. A detector cause predicts agreement at particle
level. A shower cause predicts change under the shower swap, mostly in soft
or collinear regions. A matrix-element cause predicts a hard-tail deficit
that responds to added multiplicities or the matching scale.

## Evidence and downstream effect

Stage-by-stage comparisons and the variation table. The remedy goes to the
responsible stage only: the model (`lagrangian.md`), generation settings
(`generation.md`) or detector treatment (`detector.md`).

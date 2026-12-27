# Combination and correlations

A tool named here may not be installed. The software page says what is.

## Scope

Use when separately published or fitted results are combined and their
correlations must be established. Fitting and reporting one joint
likelihood follows `inference.md`. This guide covers the correlation
evidence that likelihood, or an average, needs.

## Inputs

Each result's value and uncertainty broken down by source. Shared events,
samples and calibrations. Each input's nuisance definitions. Published
covariances or full likelihoods from HEPData, such as pyhf JSON.

## Actions

- Build correlations source by source, never from one global coefficient.
- Map nuisances between inputs by physical origin, not by name.
- Compare BLUE with a likelihood combination where both are possible.
- Scan each uncertain correlation over its plausible range.
- Test for overlap first: run both selections on one signal and one background
  sample and count the shared events. Shared control regions count as overlap.
- When inputs overlap and no joint model exists, keep the one with the better
  expected result. Do not average them.
- When inputs conflict, show each one's pull from the combination and the chi2 for
  the number of inputs minus one. Look for a different definition first. Never drop
  an input because it disagrees. Scaling the errors is a convention; say so.
- Over a plane, combine point by point with one signal normalisation, only where
  every input is valid. The outer edge of two limits is not a combination
  (`summaryplot.md`). The expected limit should not get worse than the best input;
  the observed one may.
- A global fit of couplings or Wilson coefficients to many measurements is a task
  for SFitter: `sfitter run CARD.yaml`. Its data card holds values, errors by
  source, correlations and the prediction per parameter point. Cards of published
  Higgs and top measurements come with it, so a new measurement joins an existing
  fit. `$TOOLS/sfitter/agents` holds the procedures of its agents: start with
  `skills/sf-reinterpret/SKILL.md`. What they send to agents of their own, do
  yourself or ask a specialist. Read section 3 of `skills/sf-fit/SKILL.md` before
  you quote an interval: its scale is not that of Wilks. A full fit needs a
  graphics card.

## Consult

A calculation suffices for two results with known correlations. Consult a
specialist, ideally from the input analyses, when event overlap, shared
calibrations or differently defined nuisances decide the correlations.

## Decline or stop when

Inputs share events and the overlap cannot be estimated: the combined error comes
out too small. Give the most precise input alone, with the others beside it.

## Adverse example

The combined uncertainty is far below the best input although the inputs
share a dominant systematic. Wrongly treating that source as uncorrelated
predicts the gain vanishes when it is set fully correlated. Genuine
complementarity predicts the gain survives. Negative weights instead signal
a large correlation that must be well known.

## Evidence and downstream effect

The per-source correlation table, the weights, the scans, and each input's
result beside the combination. Instability sends the combination to a stated
conservative correlation or a joint fit in `inference.md`.

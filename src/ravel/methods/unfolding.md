# Unfolding to particle level

Provenance: adapted from JFC https://github.com/jfc-mit/jfc/blob/9eecb0e/src/conventions/unfolding.md, with the
tautology and covariance checks from https://github.com/jfc-mit/jfc/blob/9eecb0e/src/methodology/06-review.md and https://github.com/jfc-mit/jfc/blob/9eecb0e/src/methodology/03-phases.md.

## Scope

Use when a detector-level distribution is corrected to a particle-level result.
This applies to any correction method: matrix inversion, iterative, bin-by-bin
or learned. Hand back to the planner when the result is a limit (`search.md`)
or a parameter computed from counts (`extraction.md`). The response model
itself is in `response.md`.

## Definitions

- **Particle-level definition**: which particles, what phase space, how
  radiation is treated and the lifetime cut. It defines what the measurement
  means. Fix it in the study plan and keep it fixed.
- **Closure**: unfold statistically independent simulation and recover its
  truth. For a bin-by-bin method, derive the factors on one half and apply
  them to the other half.
- **Fake** (here): a selected event with no partner in the particle-level
  region, not a falsely identified lepton. **Miss**: a particle-level event that
  is not selected.
- **Stress test**: reweight the simulated truth, unfold it and recover the
  reweighted shape. Use graded strengths such as 5, 10, 20 and 50%.
- **Model dependence**: how much the result changes when a different
  simulation builds the correction.
- **Covariance**: statistical, systematic and total matrices. Each must be
  positive semi-definite.

## Actions

- **Planner**: compare permitted treatments of a similar observable where
  available, noting their method, response matching, validation and dominant
  systematics. Justify any departure from them. Name an alternative correction
  method to use as a cross-check.
- **Producer**: compare data with simulation for every input variable before
  building the correction. Normalize after the correction and efficiency
  steps, not before. Build the covariance in a way that matches the method:
  event-level bootstrap (500 or more replicas, Poisson(1) multipliers for
  independent Poisson counts) for bin-by-bin, Poisson toys
  for iterative unfolding. Analytic propagation is acceptable only for a
  simple bin-by-bin method, with its missing correlations stated. Compute the
  covariance from all the data. One scaled up from a part of them is an
  approximation: say so.
- **Bins** follow resolution, event count and the features of the spectrum. Try them
  on a small sample: if under about half of the events stay in their bin, look at the
  matching rule and the widths before you give up the observable. If central bins have
  to be left out, suspect the binning or the method.
- If the observable sums kinds of object (charged, neutral), compare each kind with
  simulation. Opposite faults cancel in the sum.
- **Prediction**: compare with a generator that did not build the correction. At
  particle level it needs no detector simulation, so it is cheap.
- **Fakes and misses**: remove fakes as a fraction of the selected events,
  before unfolding. Put misses back through the efficiency, after it.
- Unfold one bin beyond each end of the reported range as well. Otherwise
  events that cross the edge keep the simulated shape.
- **Regularization** (iterations, τ, singular values): fix its strength on
  simulation. For each strength show bias, error and coverage for several true
  shapes. Too strong keeps the simulated shape with small errors. Too weak
  makes neighbouring bins swing against each other.
- **chi2**: use the full covariance. Also report the diagonal-only value.
  Inspect rank, scaling and constrained null modes. For a normalized spectrum
  project out the exact sum constraint, or drop one bin with its row and
  column. Both give the same chi2 if the covariance gives the sum no error, so
  test that first (`measurement.md`). Report the retained rank.
- **Systematics**: propagate each one through the chain. If a source shifts
  every bin by the same fraction, check that its value was propagated and not
  simply assigned. A flat luminosity variation can be physical. Determine
  common origins before merging nuisance sources.

## Decline or stop when

- The particle-level definition changes mid-analysis. The old response no longer
  belongs to it: make it again.
- The only closure is on the sample the correction came from, where it passes by
  construction. Use an independent or reweighted one.
- A failed check would be recorded as a limitation without any documented
  attempt to fix it. Try, then give its size.

## Adverse examples

- Corrected data compared with the simulation that produced the correction
  gives chi2/ndf below 0.1. That is really a data/simulation check presented
  as validation.
- Dropping a particle category is quoted as a detector systematic. It defines
  a different observable. Keep it as a cross-check with its own chain and
  covariance.
- Response matching for an observable with a variable number of objects per
  event pairs the 1st reconstructed object with the 1st generated one and
  degrades the response.
- A diagonal chi2 gives p = 1.000 everywhere because correlations were
  dropped.

## Expected evidence and downstream effect

- The particle-level definition, cited reference treatments and the
  data/simulation input survey.
- Closure and graded stress results with their p-values, and the model
  dependence.
- Machine-readable covariance matrices, one for each source and the total, their
  eigenvalue minimum, the condition number and a correlation heatmap. Name the bins
  that a later fit should leave out, and why.
- Agreement between the primary and alternative methods, with full-covariance
  chi2.

A failed closure or stress test blocks the frozen 10% stage (`blinding.md`).
The covariance feeds the comparisons and combinations in `inference.md`.
Reviewers check that comparisons are independent and that the covariance
treatment is stated wherever a chi2 is quoted.

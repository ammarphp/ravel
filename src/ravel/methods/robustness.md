# Making an inference robust

Injection, closure, pulls, impacts, goodness of fit and toys are defined in
`search.md`, `inference.md` and `fitdiagnostics.md`.

## Scope

Use after the likelihood passes `fitdiagnostics.md` and before the evidence
goes to a human (`blinding.md`). It asks whether the claim survives plausible
departures from the model's assumptions. It does not ask whether the fit
converged.

## Definitions

- **Power of a check**: the smallest departure the check would detect at
  its statistics. A check that could not fail carries no evidence.
- **Conditional result**: a result with some quantity held fixed (a
  nuisance, a background shape, a data-driven choice) rather than profiled
  or varied.
- **Paired variation**: nominal and varied predictions built from the same
  events, so their statistical fluctuations are correlated.

## Actions

How a source is found, sized and correlated is in `systematics.md`.

- **Signal and closure**: beyond `search.md` injection, inject a signal
  whose shape differs plausibly from the fitted template. Fit
  background-only pseudo-data generated from alternative background models
  with the signal-plus-background model. Signal fitted where none was
  injected shows the background model can absorb or fake signal.
- **Power**: state, next to every passed closure, validation or goodness-of-
  fit check, the departure it could have detected. Compare it with the
  departure that would change the claim. If the check is weaker, it is not
  validation, whatever its p-value.
- **Sparse tails**: find the bins or regions that drive the result. Check
  their effective template sample size, weight spread and negative-weight
  yields, and use toys there. Repeat the result without each driving bin.
  Merge bins only by a rule fixed before seeing signal-region data.
- **Conditional fit**: list everything held fixed, including choices made
  after seeing data (binning, functional form, region edges). Quote the
  result with those quantities profiled or varied, or show their impact.
  An error with a nuisance fixed at its best fit is a part of the uncertainty
  (`reporting.md`). Quoted as the total it is too small.
- **Paired errors and covariance**: estimate a variation's shift from the
  paired difference, not from two independent uncertainties. Statistical
  noise in up and down templates can pose as a shape systematic. Test it
  with an independent split, or a bootstrap that gives each event one
  multiplier in both templates (`normalization.md`). Shared events,
  normalizations and unfolding correlate bins. Use the full covariance
  (`inference.md`).
- **Systematic model**: a two-point comparison (generator A against B) does
  not define a Gaussian 1σ. State how it was turned into a nuisance. Vary
  the interpolation and constraint shape, and the correlation scheme across
  channels or periods (fully, partly, not correlated). Report the shift.

## Decline or stop when

- A passed check is cited without its power. Say how large an effect it would have
  missed.
- The claim depends on one sparse bin, one fixed choice or one correlation
  scheme, and this is not stated. Give the result without it as well.

## Adverse examples

- A validation region "closes", but its statistical uncertainty is larger
  than the expected signal. It would close even if mismodelled by a full
  signal's worth.
- An up-variation template from a small sample fluctuates bin by bin. It is
  symmetrized and becomes a leading constrained nuisance.
- An expected limit computed with nuisances fixed at post-fit values is
  quoted as pre-fit sensitivity.

## Expected evidence and downstream effect

A robustness table: assumption, alternative tested, shift in the result
relative to its uncertainty, the power of the check, and what the claim
becomes. The planner fixes beforehand which shifts count. Many small shifts
in one direction matter together. Shifts that count enter `inference.md` as
uncertainties or narrow the claim. A shift from the response model returns
to `response.md`. The table is part of the evidence for `blinding.md`.

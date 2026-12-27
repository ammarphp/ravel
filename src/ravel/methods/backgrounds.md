# Background estimates

## Scope

Use when a background is taken from data or checked in data. The order of
looking is in `search.md`, smooth fits under a peak in `resonance.md`.

## Definitions

- **Control region**: rich in one background, shares no event with the signal
  region, and sets that background's rate.
- **Validation region**: tests the step from control to signal region. It lies
  between the two, or holds signal-free data with the full selection. It is not
  used in the fit.
- **Transfer factor**: yield in the signal region over yield in the control
  region, for one process. It comes from simulation, or from data with the
  signal switched off.
- **Fake factor**: for false objects, the number that pass the final definition
  over the number that pass a loose one and fail the final one.

## Actions

- **Planner**: for each main background name the method, the assumption it
  rests on, and the test that could show the assumption false.
- Change as few cuts as possible between control and signal region. Each cut
  that differs is an extrapolation and needs its own uncertainty.
- Estimate = (control data - other processes) x transfer factor. Vary numerator
  and denominator together; only then do shared errors cancel. If less than half
  of an error is shared, the ratio is worse than simulation alone. Then, and when
  regions contain each other's background, fit the regions together.
- Fix the validation regions before looking. Let them step towards the signal
  region. Never scale a background to repair a failed validation region.
- Four regions, A = B x C / D, needs the two cuts to be independent for this
  background. No linear correlation is not enough, and a mixture of two
  processes fails even when the cuts are independent within each, unless both
  pass one of the cuts equally often.
- Test it by moving the cuts inside B, C and D. Look for a trend towards A, not
  at one ratio. If the disagreement grows towards A, its size at the edge is
  too small as an uncertainty for A.
- Fake factors: use the same loose definition where they are measured and where
  they are used. Subtract real leptons or photons in both places. Bin in
  momentum and angle. Compare the origin of the fakes in both places (heavy
  quarks, light jets, conversions); that difference is the main uncertainty.
  With two candidate objects, events where both fail enter with a minus sign;
  without it an event with two false objects counts twice.
- Signal in a control region is counted as background. Evaluate it at every
  signal point and give the signal to every region of the likelihood. Let r be
  the control region's signal × transfer factor over the signal in the bins that
  decide. If this region alone sets a background of many events and r is well
  below one, ignoring the signal there makes the limit too strong by 1/(1 − r),
  even when S/B looks small. In other cases the size differs and the sign can
  flip, so fit it, do not estimate it.

## Decline or stop when

- A validation region fails and the cause is not found: the step into the signal
  region is unproven. Use another estimate. Without one, carry the full difference
  as an uncertainty and claim no excess.
- Independence fails: the estimate is off by the correlation. Use another pair of
  cuts, or correct it from simulation and test that in data.
- A published background is reused and r is large at a signal point. Say that
  this point cannot be judged with that background.

## Expected evidence and downstream effect

For each region: data, every process, purity, and S/B for each signal point.
The closure ratios with errors, in order of distance from the signal region.
The extrapolation uncertainty and its origin go to `systematics.md`.

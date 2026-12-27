# Extraction from counted yields

Provenance: adapted from JFC https://github.com/jfc-mit/jfc/blob/9eecb0e/src/conventions/extraction.md, with the
calibration-independence tiers from https://github.com/jfc-mit/jfc/blob/9eecb0e/src/methodology/06-review.md §6.8.

## Scope

Use when a formula turns counts of tagged and untagged events, with
efficiencies from simulation, into a physical parameter, as in double-tag or
hemisphere counting. Hand back to the planner if a binned shape is fitted
(`search.md` or `inference.md`) or a spectrum is corrected
(`unfolding.md`). Luminosity and other rate inputs are in
`normalization.md`.

## Definitions

- **Independent closure**: run the full extraction on simulation that is
  statistically independent of the sample that produced the efficiencies,
  then compare with that simulation's truth.
- **Self-consistent extraction**: one sample supplies both the efficiencies
  and the yields, so the input value must come back. It tests the formula and
  is no closure.
- **Calibration independence**:
  - *Independent*: a control sample or auxiliary observable with no
    dependence on the result.
  - *Weakly dependent*: an anti-signal region or sideband. Quantify the
    residual dependence.
  - *Circular*: the result is assumed to derive the correction, as in back
    substitution. This is allowed only as a diagnostic or to set a
    systematic range.
- **Correlation factor**: how far the tag in one hemisphere (or object) is
  from independent of the tag in the other.

## Actions

- **Planner**: choose pure counting or a likelihood. Use a likelihood when
  several parameters are extracted, when nuisance parameters must be
  profiled or when the inputs are strongly correlated. Before data, fix the
  efficiency binning (about 100 or more simulated events per bin), the seeds
  and the pass criteria.
- **Producer**: compute the expected result on pseudo-data counts generated from
  simulation truth, never on real data. Propagate uncertainties analytically only if
  toys confirm it for the dominant inputs. Calibrate simulated efficiencies with
  data scale factors from an independent source (`calibration.md`). If that is not
  possible, use the simulation value with a systematic that covers the range the
  data imply.
- **Closes on simulation, off in data**: suspect a simulated efficiency first. Solve
  for the shift each input would need and ask if the detector could do that. This is
  a diagnosis, not a correction: measure the suspect in an independent sample. The
  causes found should add up to the whole difference.
- **Sensitivity table**: for each simulated input, give |dR/dp| × σ_p, the
  result's sensitivity times the input uncertainty. Flag any input above 5
  times the data statistical error.
- **Working-point scan**: scan the result and its goodness of fit over at
  least twice the optimized range. Do not choose the point with the smallest
  error if its goodness of fit is poor. If the point changes later, evaluate the
  uncertainties again there and say so. Results at two points share most of their
  events: their difference is no independent test.
- **Subperiods**: extract the result per data-taking period and report
  chi2/ndf across periods.

## Decline or stop when

- The expected stage would use real-data counts. Use simulated ones.
- The only closure available is self-consistent and cannot show a bias. Split the
  simulation with a recorded seed, or test on another generator.
- The central correction is circular: it was found by assuming the result. Take it
  from an independent sample, or give the result as a function of it.

## Adverse examples

- The closure pull vanishes exactly whatever the working point. Both sides
  of the test came from one sample.
- The 10% check compares only the final value, which correlated systematics
  hide. Tag rates and self-calibrated parameters are the informative
  quantities.
- Non-signal flavour fractions are fixed to simulation with no uncertainty.
- A selection classifier inflates hemisphere correlation and the correlation
  factor drifts far from 1.
- A systematic scanned on simulation is more than twice its spread on data
  and is still kept as "conservative". Inflation hides resolving power.
- A shared systematic is combined in quadrature across observables instead
  of as fully correlated.

## Expected evidence and downstream effect

- Independent-closure pull, below 2σ, with the derivation and validation
  samples named.
- The sensitivity table, the working-point scan with goodness of fit, and
  per-period chi2/ndf.
- The independence tier of each calibration, plus the uncalibrated result,
  the calibrated result and the difference between them.

An independent-closure failure or an unstable working point blocks the
staged unblinding (`blinding.md`). Correlated combinations follow
`inference.md`. Reviewers check that the samples were independent and that
no circular calibration became the central value.

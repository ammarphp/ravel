# Search and limit setting

Provenance: adapted from JFC https://github.com/jfc-mit/jfc/blob/9eecb0e/src/conventions/search.md, with gate rules from
https://github.com/jfc-mit/jfc/blob/9eecb0e/src/methodology/04-blinding.md and https://github.com/jfc-mit/jfc/blob/9eecb0e/src/methodology/06-review.md.

## Scope

Use when the study asks how large a new signal can still be (a limit on its
rate, branching ratio or coupling), or how far the data depart from background
alone (a significance). Counting experiments, shape fits and bump hunts all
belong here. Hand back to the planner when a spectrum is corrected
(`unfolding.md`) or a parameter is computed from yields (`extraction.md`).
Recasts are in `recast.md` and `recastrun.md`, detector response in `detector.md` and rates in
`normalization.md`.

## Definitions

- **mu**: signal strength, a multiplier on the nominal signal prediction.
- **CLs**: the ratio of CL_s+b to CL_b. Exclude at 95% when it is below 0.05.
  Using CL_s+b alone can exclude signals the analysis cannot see when the
  background fluctuates down. CLs reduces this risk.
- **Limit statistic**: one-sided profile likelihood ratio with mu >= 0. A
  best-fit mu above the tested value adds no evidence against it.
- **Discovery statistic q0**: set to zero when best-fit mu < 0. Only excesses
  count as evidence.
- **Asimov data**: bin contents equal to their expected values, with no
  fluctuation. Under regularity assumptions it approximates median sensitivity.
- **Local vs global significance**: a local value holds for one fixed signal
  position. The global value also counts every other position that was tried.
- **Visible cross section**: the upper limit on the signal events of one
  region, divided by the luminosity. It limits rate × acceptance × efficiency.
- **Limit or interval**: the upper end of a two-sided 95% interval is not a 95%
  upper limit. Say which you quote and choose before you see the data. A choice
  made afterwards covers the truth less often than stated.

## Actions

- **Planner**: before any signal-region (SR) data is seen, fix the
  statistic, confidence level, hypotheses, the control, validation and signal
  regions (CR, VR, SR) and the pass criteria. Optimize the selection on
  expected sensitivity only.
- **Producer**: build the model in an existing engine (for example pyhf). Run
  `ravel.likelihood.careful()` before pyhf fits anything: its default minimizer
  can stand still and report success. Give
  expected limits with ±1σ and ±2σ bands. Test the asymptotic approximation
  against toys at relevant points, especially for sparse data, weak
  identification or parameter boundaries. No minimum bin count guarantees
  validity.
- **Scan bracket**: the tested mu must run from CLs above 0.05 to below it,
  with several steps between, for the observed limit and every band. A program
  may return the end of the scan, a point on a coarse first step or infinity, with no
  warning. `ravel.likelihood.upper_limit` takes the CLs of any program, tests the
  value that it returns, and gives none where the fits fail; `crossing` beside it gives the mass
  where the limit passes 1 and draws no line through a failed point, `fit` the best fit of
  a workspace with its pulls. In a scan of your own no quoted limit may equal an end. Halve
  the step to check.
- Signal in a control region is judged at every signal point (`backgrounds.md`).
- **Injection and recovery**: add a known signal of 0, 1, 2 and 5 times the
  expected strength to pseudo-data and fit it. Build the pseudo-data from
  samples that are statistically independent of the fit templates. Report
  injected vs fitted mu with uncertainties. Compare absolute bias with fitted
  uncertainty and check coverage. Relative bias is undefined at zero.
- **Closure**: extrapolate the background from the CRs to predict VR yields,
  then compare with data. Predeclare a closure criterion, accounting for low
  counts, shared inputs and fitted parameters. Choose VRs that probe the
  extrapolation while protecting the signal region. Check how stable the
  transfer factor is across key variables. Reproduce the CR-only fit with the
  SR observations absent. Vary a plausible transfer while holding the CR fixed.
  A fit that reproduces its own inputs and an injection generated from those
  same templates can both succeed with a biased transfer.
- **Look-elsewhere**: if the signal location is scanned, report local and
  global significance, using toys or an upcrossing estimate. If the location
  was fixed in advance, state that and why.

## Decline or stop when

- Cuts, binning or the choice of statistic are tuned on observed SR data: the p-value no
  longer holds. Return to the frozen choice, or call the result exploratory.
- VR closure fails. Fix the background model. Do not absorb the failure
  into a loose nuisance parameter. If the cause is not found, `backgrounds.md` says
  what may still be claimed.
- A final low-count result relies on asymptotics with no toy comparison. Run toys for
  every number you quote.

## Adverse examples

- An expected limit is stronger than the background allows because CL_s+b
  was used.
- A 3σ local excess from a wide scan is reported without its global
  significance, which may be below 2σ.
- Recovery is exact at every injection point because the pseudo-data are the
  fit templates. That checks algebra, not the method.
- Closure passes in a VR far from the SR, so the extrapolation is untested.

## Expected evidence and downstream effect

- An injection table: injected mu, fitted mu with error, and the source of
  the pseudo-data.
- Closure chi2/ndf and p-value for each VR, and where each VR sits relative
  to the CRs and the SR.
- Expected limit with bands, the method used (asymptotic, or toys with their
  count) and the toy check where counts are low.
- Local and global significance, or the written fixed-location statement.

Passing injection and closure tests is what lets the analysis request the
frozen 10% stage (`blinding.md`). Pulls, impacts and goodness of fit go to
`inference.md`. A closure failure sends the work back to the background
model, not to the fit. Reviewers check that the pseudo-data were independent,
that criteria were fixed before data and that every claim cites a number.

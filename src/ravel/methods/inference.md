# Fit diagnostics, uncertainties and combinations

Provenance: adapted from JFC https://github.com/jfc-mit/jfc/blob/9eecb0e/src/conventions/search.md,
https://github.com/jfc-mit/jfc/blob/9eecb0e/src/methodology/06-review.md, https://github.com/jfc-mit/jfc/blob/9eecb0e/src/methodology/09-multichannel.md,
https://github.com/jfc-mit/jfc/blob/9eecb0e/src/methodology/03-phases.md and https://github.com/jfc-mit/jfc/blob/9eecb0e/src/methodology/appendix-plotting.md.

## Scope

Use for any likelihood fit or chi2 comparison that `search.md`,
`extraction.md` or `unfolding.md` produces. It decides whether the
statistical model can be trusted. It does not decide whether the physics is
right.

## Definitions

- **Pull**: (post-fit − pre-fit) / pre-fit width of a nuisance parameter.
  **Constraint**: post-fit width / pre-fit width.
- **Impact**: the shift in the parameter of interest when one nuisance is
  fixed one post-fit σ above or below its best value and the rest are refitted.
- **Goodness of fit (GoF)**: chi2/ndf in each region, and one p-value from
  toys for the fit as a whole.
- **Nuisance completeness**: every required source is either implemented or
  excluded with a reason.
- **Finite MC**: statistical uncertainty in the templates, from Barlow-Beeston
  or per-bin terms. One shared per-bin term treats its samples as one total;
  give separately generated samples that the fit scales differently their own.

## Actions

How a source is found, sized and correlated is in `systematics.md`.

- **Pulls and constraints**: most pulls should lie within ±1. Investigate any
  pull above 2σ and any strong constraint. Check statistical fluctuations,
  degeneracy, valid new information and possible modelling failures.
- **Impacts**: rank them. The leading impacts should be the sources expected
  to dominate. A minor source ranked high, or one source above 80% of the
  total, needs investigation.
- **GoF**: report chi2/ndf in every region and the toy p-value. Calibrate the
  statistic under the fitted model and investigate tension in the affected
  regions.
- **Completeness table**: one row per source, with columns for the method
  file, each reference analysis, this analysis and the status. When pruning,
  quantify combined lost sensitivity with the actual correlations.
- **Implementation audit**: trace each intended shift to its affected inputs
  and check the direction, region migrations and legitimate cancellations.
- **Covariance**: a joint Gaussian comparison uses the full residual
  covariance including shared terms. Check deterministic constraints first.
  Work in independent coordinates and state the effective rank. A violation
  of an exact identity is a discrepancy even if a pseudoinverse hides it.
  Marginal estimates alone need no goodness-of-fit claim.
- **Combinations**: build one model for all channels. Model overlaps explicitly
  or use disjoint samples. Correlate only the physically common components with
  justified coefficients. Treating them as independent can shrink the error by
  up to √N. Report each channel's result alongside the combination.
- **Parameter from a spectrum**: fit all bins with their covariance. A mean or a
  total uses less of the data and serves as a cross-check. A bias of known direction,
  such as a missing order, is cured by a better method, not by a larger error.
- **Many independent comparisons** with Gaussian errors: about 32% lie beyond 1σ, 5%
  beyond 2σ. Bins with a few events follow Poisson probabilities instead. Far fewer:
  errors too large, or correlations ignored. Far more: errors too small, or a real
  difference. Pulls of nuisance parameters are narrower by nature.
- **Poor fit**: ask what the points with most chi2 share: energy, period, detector
  state. A smooth trend of data over prediction hints at a missing efficiency. Do not
  go back to an earlier input because it fitted better.
- **Expected band**: say which Asimov data it uses. pyhf and `ravel.likelihood`
  fit the nuisances to the observed data at POI = 0 and set the auxiliary data
  to those values; nominal pre-fit nuisances are another common choice, and the
  medians can differ visibly. The observed asymptotic CLs depends on that set
  too. To compute the band without the engine, take q_A = qtilde at the tested
  POI on it: the band is (1 − Φ(√q_A − z)) / Φ(z) for z = −2 … 2, ascending
  (arXiv:1007.1727).
- **Plots for diagnosis**: derived quantities (ratios, normalized spectra,
  efficiencies) need explicitly propagated error bars. Plotting tools default
  to √content, which is wrong for them. Use binomial intervals only for
  applicable counts. Account for weighted, signed or shared data. Inspect
  correlated residuals.

## Decline or stop when

- Lowering an uncertainty would make validation fail, or raising one is what
  makes every validation pass. It was then sized by its effect. Size it from its
  source and report the tension.
- A pull, GoF failure or dominant impact would be explained away without a
  check. Make the check, or report it as open.

## Adverse examples

- Every pull is below 0.5σ because the uncertainties are inflated. Ask
  whether a ±20% deviation could be seen at 2σ.
- chi2 is exactly zero, or results per subset agree to five decimal places.
  Check for an Asimov input, leakage, an unused data path, or parallel jobs that
  share one random seed.
- Two systematics give identical per-bin shifts. Investigate degeneracy or
  double counting.
- Simulation sits about 20% off the data across the whole range, which
  points to a normalization bug, not a systematic.
- A control template omits its prescale. The fit describes the data, passes
  injection, agrees with a second engine on the same file and moves mu from 0.3
  to 1.4. Only yields rebuilt from luminosity, cross section, efficiency and
  prescale show it.
- A signal with the background's shape leaves that background's nuisance
  unconstrained by the data, and its impact approaches the whole error on mu.
- Curves expected to differ lie on top of each other. Check for a plotting
  bug or a circular comparison.

## Expected evidence and downstream effect

- For a fitted search, tables of pulls, constraints and impacts, GoF for each
  region with its calibration, the completeness table, correlations and
  figures of each systematic's impact. Apply these diagnostics to the
  quantities the model actually defines.
- Each claim cites its number and the file that holds it. "Looks fine" is not
  evidence.

Attach a concern to the affected claim and request a discriminating check. A
passed software check is evidence for review, not scientific acceptance.

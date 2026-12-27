# Likelihood implementation diagnostics

Provenance: adapted from JFC https://github.com/jfc-mit/jfc/blob/9eecb0e/src/methodology/03-phases.md: the parameter at its bound. All other rules are RAVEL additions.

A tool named here may not be installed. The software page says what is.

## Scope

Use when a likelihood built in pyhf, Combine or SFitter must be shown to be
implemented and minimized correctly. What to report, such as pulls, impacts
and goodness of fit, stays in `inference.md`. Combining results goes to
`combination.md`.

## Inputs

The workspace or datacard with its version, the tool and minimizer
settings, and parameter bounds. For SFitter, whether theory uncertainties
are flat or Gaussian.

## Actions

- Fit an Asimov dataset and recover the injected parameters: `ravel.likelihood.fit` does it
  for a pyhf workspace and lists pulls, parameters at a bound and, if asked, impacts.
- Restart from several initial values and compare the minima: one-sided variations
  give a likelihood several valleys. Two calculators may
  share the minimizer of `ravel.likelihood.careful()`, so the second checks the
  minimum on its own: fits from other starting values, with `careful()` called again
  before each, because a fit goes on from the lowest one before it, and a scan of -2lnL
  with the strength held at values around the best one, none of which may lie below it.
- Scan the profile likelihood of the parameter of interest and leading
  nuisances instead of relying on the Hessian error alone.
- Where one model fits in two tools, compare best fits and scans.
- Use toys where asymptotic formulae are doubtful: few events, a parameter
  boundary or a non-parabolic scan. Run toys in parallel.
- See whether a fitted parameter stopped at a bound. If the bound is only technical,
  widen it and fit again. At a physical bound the error from the curvature is wrong:
  take the interval from the scan or from toys.
- Read the minimizer's own flag after every fit, also inside a scan or toys. Treat an
  unconverged, non-finite or out-of-bounds fit as failed, count the failures and
  report them.

## Consult

This guide suffices for these checks. Consult a statistics specialist when
tools disagree, scans are multimodal, or flat theory uncertainties dominate.

## Decline or stop when

The minimizer reports failure or an inaccurate covariance: its value and errors mean
nothing. Quote the interval from a scan of the likelihood, once the minimum is found
from several starting points.

## Adverse example

The best fit lies far from expectation. A local minimum predicts different
results from other starting points. Genuine tension predicts one stable
minimum and a goodness-of-fit deficit in the affected regions.

## Evidence and downstream effect

Asimov recovery, the start-point table, the scans and any cross-tool
comparison. Failures lead to reparametrization, removal of degenerate
nuisances or toys. Then `inference.md` reads the corrected fit.

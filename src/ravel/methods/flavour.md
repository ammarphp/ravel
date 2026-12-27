# Flavour physics

A tool named here may not be installed. The software page says what is.

## Scope

Use when a result predicts or constrains flavour observables: rare decays,
meson mixing, CKM elements or lepton-universality ratios. Collider template
fits stay in `inference.md`. Parameters from counted yields stay in
`extraction.md`.

## Inputs

The Wilson-coefficient basis, normalization and the scale they hold at, preferably
exchanged as WCxf. Form factors and decay constants with their source and
correlations. CKM inputs, and whether they were fitted assuming the Standard
Model. Experimental averages, for example HFLAV, with correlations.

## Actions

- Compute with flavio. The second route is a published prediction at the same
  inputs. smelli fits with flavio's numbers and is no second code. Importing it
  also sets the running of coefficients to leading logarithms for the session.
  EOS and SuperIso are not installed. Explain differences by inputs, not by code.
- Shared measurements: one measurement can sit in several averages and fits.
  List the inputs of each average and use every measurement once.
- Do not take CKM inputs from the observables being tested.
- Prefer ratios where hadronic inputs cancel, and state what does not cancel.

## Consult

A calculation suffices for a tree-level ratio with known inputs. This guide
suffices for basis and input bookkeeping. Consult a flavour specialist for
non-local hadronic effects, lattice input choices or scheme conversions.

## Decline or stop when

The coefficient basis or scale is unstated: size and sign are then open. Give the
observable itself, or fix the basis from a value the source quotes.

## Adverse example

A shift in B → K*μμ angular observables is read as new physics. Unmodelled
charm-loop effects predict a fitted coefficient that changes with q²,
growing towards the charmonium resonances. A short-distance shift predicts
the same coefficient in every q² bin.

## Evidence and downstream effect

An input table with sources, the comparison with the second route, and the coefficient
fitted per q² bin. A bin dependence beyond uncertainties sends the hadronic
model back for an added nuisance or a restricted q² range before
interpretation.

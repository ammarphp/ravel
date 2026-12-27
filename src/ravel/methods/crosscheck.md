# Checking a result with a second tool

## Scope

Use before a calculated number carries a conclusion. The software page says
what is installed and how it starts.

## Actions

- **List what both routes share** first: card, model file, width, parton
  densities, scale, matrix element, cuts at generation, points of the integration,
  efficiencies, data. Agreement says nothing about a shared part. Break the one you doubt
  most. Two seeds of one card share all of it: neutralinos of 1 GeV made by the exchange of
  squarks of 2 TeV came out 5 to 9% low above a pair mass of 1 TeV in all five runs without a
  lower limit on that mass (`toolchain.md`). So compare the energetic end too, with a run
  that starts there.
- **Cheapest route first**: a formula, a limiting case, a count by hand. Then:
  - Width: partial-width formulas; SPheno against SOFTSUSY for supersymmetry.
  - Rate: branching fraction times parton luminosity for a narrow state below a
    sixth of the collision energy (`darkmatter.md`); Pythia's own process; Herwig; a
    working group's table for higher orders.
  - Shower: Pythia and Herwig on the same hard events of lowest order. Events matched at
    next order hold the subtraction of one shower: make them anew for the other.
  - Spectrum: SPheno and SOFTSUSY with one input scale and top mass; FlexibleSUSY for
    the NMSSM and two Higgs doublets. For the light Higgs of the MSSM all three use the same
    two-loop terms.
  - Model file: MadGraph `check gauge`, `check lorentz` and `check permutation`,
    charge sums in SymPy, one width by hand.
  - Size of a rate: the estimate of Diagrammatica, for errors of powers of ten only.
  - Amplitude: FORM, SymPy, or MadGraph standalone at one phase-space point.
  - Loop integral: LoopTools or Collier against pySecDec at a few points.
  - Efficiency: your code against SimpleAnalysis, MadAnalysis 5 or CheckMATE on
    the same events, and the published cut flow.
  - Limit: pyhf, Combine, pseudo-experiments at small counts, one-bin formula.
    An independent fit writes its own Poisson and constraint terms, from yields
    rebuilt from raw inputs: a second engine reading the same workspace shares
    every normalization in it. Compare best fit, −2 ln L, errors, conditional
    fit, qtilde, observed CLs and each entry of the expected band.
  - Fit: rebuild it from the published values and their correlations.
  - Reinterpretation: the recast against SModelS or Contur.
- **Not independent**: smelli and flavio, MadDM and MadGraph, Contur and Rivet, two
  versions of one program, pyhf and Combine in their default asymptotic mode.
- **A published gap between two programs** holds for the versions and tunes its authors ran.
  If yours differs, or before you quote theirs for your versions, read the release notes and
  tune papers of both for what has changed since, and name the versions on both sides.
  Herwig's default, for one, has been tuned with gluon jets since 7.1 (arXiv:1708.01491).
- **Align** first what the number means (mass window, time average, before or after
  photon radiation), then input constants, units, masses, coupling orders,
  densities, scales, cuts, symmetry factors and confidence level. Then change one at
  a time.
- **Tolerance before the comparison**: both statistical errors and the known
  difference in accuracy. Compare at two distant points. A constant ratio is a
  convention or an input; a varying one is physics or a bug.
- **Mathematica** only where the software page lists a kernel, and in the
  session unless that page says recorded runs work too. It confirms. The
  licence-free route is the one of record.

## Decline or stop when

- The routes disagree: one is wrong. Do not average or pick. Find the simplest
  failing case. Until then give both numbers and call neither checked.
- Every route shares the doubtful input. Report the result as unchecked.

## Adverse example

- Two generator versions agreed to 0.3%. Both read a default width and were
  wrong by more than a factor of five. The narrow-width formula showed it.

## Expected evidence and downstream effect

Both numbers, shared inputs, tolerance, verdict, and what has no second route.

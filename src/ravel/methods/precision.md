# Electroweak and PDF precision

A tool named here may not be installed. The software page says what is.

## Scope

Use when electroweak inputs or parton distributions matter at the level of
the result's uncertainty: the W mass, the effective mixing angle, high-mass
tails or PDF-sensitive cross sections. Generator setup stays in
`generation.md`, nuisance reporting in `inference.md`.

## Inputs

The electroweak input scheme, such as α(mZ) or Gμ, consistent across
samples. The PDF set, its LHAPDF member type (Hessian or replicas), its αs
treatment and the data its fit already contains. The correction orders.

## Actions

- The formula for each type of parton density set is in `prediction.md`, the
  choice of electroweak inputs in `constants.md`.
- Vary αs with the PDF where the set provides it.
- Compare two PDF families or a combined set such as PDF4LHC, keeping their
  spread.
- Profile the parton densities on the measurement: each eigenvector is a nuisance
  parameter of your own likelihood. A set built with an enlarged tolerance then
  gives the new data too much weight and shrinks the errors too far; say so.
  xFitter, Gfitter and HEPfit are not installed. SFitter and SMEFiT, where the
  software page lists them, fit couplings and operator coefficients.

## Consult

Calculate scheme conversions and error formulas. Consult a PDF or
electroweak specialist when a PDF fit already includes the data, sets
disagree beyond their bands, or missing higher orders may dominate.

## Decline or stop when

The PDF fit contains the data being interpreted: it may have absorbed the effect. Use a
set without them. If there is none, say so and show the result with two other sets.

## Adverse example

A high-mass excess. A PDF effect predicts correlated shifts in processes
with the same parton luminosity that shrink after profiling. A contact
interaction predicts growth with energy confined to the operator's channels.

## Evidence and downstream effect

The scheme record, the PDF-family comparison, and profiled versus unprofiled
results with shifted eigenvectors. A tension becomes a PDF nuisance in
`inference.md` or a set excluding the data, not a new-physics claim.

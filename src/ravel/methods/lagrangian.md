# Model to simulated process

A tool named here may not be installed. The software page says what is.

## Scope

Use when a Lagrangian, through FeynRules or a supplied UFO, must be shown to
produce the intended process. What a valid sample contains goes to
`generation.md`. Reinterpretation goes to `recast.md`.

## Inputs

The Lagrangian and its source, field and coupling conventions, the parameter
card and any restriction, the UFO version, whether it carries NLO
counterterms, and the generator that reads it.

## Actions

- Start from the model library. The software page gives its place. Search its
  index by particle, model name or paper. Each line gives a test process, how
  to load the model in each generator version, and for a template the command
  that fills it. Make 100 events of the test process, and compare the masses
  and widths in the event file with your card.
- With a Mathematica kernel (the software page gives the first line of the
  program): FeynRules checks of hermiticity, kinetic terms and mass
  diagonalization, `CheckHermiticity[L]`, `CheckKineticTermNormalisation[L]`,
  `CheckDiagonalMassTerms[L]`, before `WriteUFO`. A line "not conserved in
  vertex" in its output is an error. Without one: start from a ready model,
  run MadGraph `check gauge`, `check lorentz` and `check permutation`, and add
  up the charges at each new vertex in SymPy.
- `check gauge` compares unitary and Feynman gauge with every width set to zero, so
  unstable particles do not spoil it. A model without Goldstone couplings of its new
  particles fails every electroweak diagram and is still right in unitary gauge: then
  the QCD part (`QED=0`) must pass.
- Compare generator widths and a simple 2→2 cross section with an analytic or
  independently computed value. `diagrammatica` lists the diagrams, estimates the size of
  each and writes the FeynCalc script of the exact result, but not with gluons,
  on a resonance or for more than two outgoing particles. There, and without a kernel,
  take the formula by hand or in SymPy.
- Where possible read the same model with MadGraph and Herwig (`in-env herwig ufo2herwig`).
  Both inherit a wrong Lagrangian. See `crosscheck.md`.
- For an effective theory, state the operator basis, normalization and
  whether squared terms are kept (`eft.md`).

## Consult

Calculate when an analytic width or limit exists. This guide suffices for
convention bookkeeping. Ask a model-building specialist when gauge
cancellations, mixing or counterterms decide the answer.

## Decline or stop when

A coupling convention cannot be traced to its source. Fix it from one published width
or rate. If there is none, give results as rates, not as couplings.

## Adverse example

A rate is off. A convention mismatch, such as a factor of 2 or a sign,
predicts a constant ratio or a flipped interference term at every mass
point. A genuine model effect varies with mass and energy.

## Evidence and downstream effect

Check outputs, width and cross-section comparisons, and the interference
sign against an analytic limit. A failure returns to the model file and a
re-exported UFO, not to generation settings. A pass hands over to
`generation.md`.

# Effective field theory limits

## Scope

Use when collision data constrain coefficients of higher-dimension operators.
Hadron decays go to `flavour.md`, signs of interference to `interference.md`.

## Actions

- **Frame**: basis, sign and coupling factors in each operator, flavour
  assumption, input scheme, and scale of the coefficient. Two papers may share
  a symbol and differ in all of these. Convert before comparing.
- **Quote C/Λ² in TeV⁻².** A model file has its own Λ in the card. Check one
  coefficient against a formula or a published rate.
- **Know what is on**: print the card and set every other coefficient to zero.
  Operators also move widths, propagators and inputs. Many files leave part of
  that out by default. List what is included.
- **Separate the terms**: σ = σ_SM + C·σ_lin + C²·σ_quad, plus cross terms. `NP=1
  NP^2==1` is the linear term in MadGraph for one operator vertex; an exchanged
  particle needs other orders (`interference.md`). Or run `NP=1` at +C and −C: half
  the difference is linear. Do both and compare. Published yields at two scales also
  give both terms. Set one scale choice by hand: the default depends on the
  diagrams.
- **Give two limits**, linear and linear plus quadratic. If the linear term lowers
  the yield and only an excess counts, no linear limit exists: say so. The square is
  of order 1/Λ⁴, like the missing dimension-eight terms. If the two differ much, the
  limit depends on the truncation. No recipe for that uncertainty is agreed.
- **Energy reach**: name the bins that set the limit. Repeat it with data and
  prediction both cut at several energies and plot limit against cut. Cutting
  the prediction alone is another test, and its meaning is disputed.
- **Validity**: a coupling g puts new particles near g·√(Λ²/C). That must lie
  above the energies used. Quote a weak and a strong coupling.
- **Reweighting** is right only where the original sample has events. A
  standard sample has few in the tail. Generate with the operator on, or in
  slices of energy, and give the effective number of events per bin.
- **Interval**: scan the whole range, since the allowed values can lie in two pieces.
  Where the square dominates, the threshold 3.84 covers too much: use toys.
- One operator at a time is not a fit with the others free. Give both, with
  the covariance or likelihood.

## Decline or stop when

- The limit uses energies above the mass it points to at the coupling you claim. Claim
  only larger couplings, or use an explicit model.
- The source's normalization cannot be traced: a factor of 4π or a sign is open. Fix
  it from a rate the source quotes, or give a limit on the rate.

## Adverse examples

- A contact operator: the linear rate was negative in every bin above 400 GeV.
- 5000 standard events, reweighted, were worth 300. One or two lay above 1.5
  TeV, where the operator dominates.

## Expected evidence and downstream effect

Conventions, the terms per bin, both limits, limit against energy cut, operators
left out. The fit goes to `inference.md`.

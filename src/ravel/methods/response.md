# Choosing and testing a detector response model

Response labels (measured calibration, model assumption, proxy, lack of
calibration, unknown response) are defined in `detector.md` and not repeated.

## Scope

Use when choosing, building or validating the map from truth to
reconstructed objects: a fast or parametric simulation, efficiency maps,
smearing functions or transfer functions. Per-object bookkeeping stays in
`detector.md`, cuts in `selection.md`, tool runs in `recastrun.md`.

## Definitions

- **Joint efficiency**: the probability that all required objects are
  reconstructed and selected together. It equals the product of per-object
  efficiencies only if those are independent.
- **Denominator**: the truth definition an efficiency was measured against
  (dressed or bare lepton, jet constituents, fiducial volume, prompt or
  non-prompt origin, truth missing momentum). With signed weights both sums
  are signed, over the same events (`normalization.md`).
- **Closure**: the response model reproduces a reference that was not used
  to tune it, in the observables and phase space the result uses.

## Actions

- **Planner**: before choosing a model, list the observables, regions and
  topologies the result depends on, and for each response term the reference
  that could calibrate it there. A term without such a reference is an
  assumption, however familiar the card.
- **Joint efficiency**: test factorization where objects can interact:
  close-by or merged decay products, shared isolation cones, a trigger on an
  object combination, a shared vertex, displaced objects. Compare the joint
  efficiency with the product of marginals, binned in the separation variable.
- **Truth and reco**: use the same truth definition as the calibration's
  denominator. A mismatch double counts or drops acceptance.
- **Record identity**. For a paired truth and detector sample, check
  identifiers carried across the shower or unique physical fingerprints before
  joining. A fresh entry number can conceal a shuffle. Compare the joint counts
  after a deliberate permutation. Report ambiguities, losses and duplication. A
  matched marginal yield cannot establish the migration map.
- **Matching**: state the matching rule (variable, radius, uniqueness). Show
  that efficiencies and fake rates are stable when it changes. For displaced
  or merged objects, angular matching alone can mislabel objects.
- **Nuisance effects**: state which effects the model omits: pileup,
  non-Gaussian resolution tails, coverage gaps, dead regions, period-dependent
  conditions. Argue for each whether the result's region is sensitive to it.
  Missing-momentum tails are usually driven by mismeasurement, not neutrinos.
- **Closure**: compare with an independent reference in the result's own
  observables, including tails and correlations. Agreement on the tuning
  inputs is circular.

## Decline or stop when

- A single factor on the yield is proposed to close a shape or migration
  mismatch. It cannot move events between bins. Change the response itself.
- Factorization is assumed for interacting objects without a test. Measure the joint
  efficiency in full simulation or data, or show the result with it shifted.
- The only validation reuses the tuning inputs. Hold some back. If you cannot, call it
  a fit, not a validation.

## Adverse examples

- **One factor for a migration.** The fast model's resolution is too narrow. A
  factor on the yield, matched in a control region far from a threshold, is
  applied in a signal region at a threshold. Migrations go both ways, so total
  yields can agree while the populations on either side of the threshold
  differ. Signal near the threshold and background far from it need different
  corrections, which no single factor provides. A factor on the yield corrects
  a rate. It cannot correct a migration.
- Per-object efficiencies measured for isolated leptons are multiplied for a
  boosted pair whose leptons sit inside each other's isolation cones.

## Expected evidence and downstream effect

- A table per response term: label, reference and the domain it covers,
  denominator, matching rule.
- Factorization and matching-variation results where objects interact.
- Closure against an independent reference in the result's observables.
- Data that would turn an assumption into a calibration: a measurement in
  the result's domain (for example tag-and-probe or a published curve with
  uncertainties). Until then, keep the label "assumption".

A failed closure returns the work to the response model, not to a fit
nuisance. The remaining assumptions enter `robustness.md` as alternative
models and `inference.md` as uncertainties, or they narrow the claim.

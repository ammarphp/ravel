# Dark matter with a mediator

## Scope

Use when a collider result is read as a statement on dark matter. The mediator
as a peak goes to `resonance.md`, limit planes to `scans.md`.

## Actions

- **State the model in full**: spin and type of each coupling (vector, axial,
  scalar, pseudoscalar), Dirac or Majorana, both masses, all couplings, flavours.
- **Standard couplings** for comparisons: spin 1 with g_q = 0.25, g_DM = 1, no
  leptons; spin 0 with g_q = g_DM = 1, g_q times Yukawa. Dilepton searches use
  other sets. Read the values from the search.
- **Minimal width**: the sum over dark matter and every open quark and lepton.
  Set `DECAY <mediator> Auto`, read the number back, compare with the formula,
  redo it at every mass and coupling.
- **Scaling** at fixed masses: for M above 2 m_DM the rate goes as g_q² ×
  branching fraction to the final state searched, which contains the width. For M
  below it by more than the width it goes as g_q²·g_DM².
- Integrate over the parton densities, or simulate, within 5% of M = 2 m_DM, with
  a width above a few percent of M, or with M above a sixth of the collision
  energy. There pairs far below the peak take over: at 4 TeV in 13 TeV collisions
  a width of 1% adds a third to the total rate, and one of 10% makes it three
  times larger.
- **Peak searches**: the limit weakens as the width grows, at 5 TeV by a factor of
  nine from 1% to 10%. Use the limit published for the new width, and find out
  which width the published signal had. Compare the rate that the limit is given for:
  mostly the one near the peak, in the window that the search fits. If the paper limits
  the whole rate, its acceptance holds the share in the window already: count it once.
  The rate far below the peak is real, but a
  smooth background fit absorbs it: never count it as signal.
- **Spin 0** is made by gluons through a quark loop. Keep the full loop: a contact
  vertex fails once the recoil exceeds the quark mass.
- **Whole model**: overlay dijet, top-pair and dilepton limits at the same
  couplings.
- **Direct detection**: vector and scalar are spin-independent, axial is
  spin-dependent, pseudoscalar gives no useful limit. Use one confidence level:
  direct detection quotes 90%, colliders mostly 95%. One dark matter mass can
  meet the collider contour twice. Translate both branches.
- **Indirect detection** limits for Majorana particles weaken by two for Dirac.
- **Relic line**: where this model alone gives the observed density. Include
  annihilation into mediator pairs. A point with less than that density is allowed: the
  particle is then a part of the dark matter. One with more is excluded if the universe
  cooled in the standard way: say that the verdict rests on this. MadDM
  calculates it from the model folder, with the rates for direct and indirect
  detection. micrOMEGAs is the second program.

## Decline or stop when

- An axial mediator is lighter than about 0.8 g_DM·m_DM (unitarity breaks), or
  the width nears the mass. Claim nothing there, and mark the region as one
  without a prediction.
- A contact operator is used at momenta near its scale. Use the mediator.

## Adverse examples

- The card kept an old width. The rate was five times too high.
- From g_q = 0.25 to 0.1 a rate was scaled by g_q², 0.16. On shell it is 0.28 for
  dark matter pairs and 0.05 for dijets.

## Expected evidence and downstream effect

Partial widths and branching fractions per point, the narrow-width rate beside
the generator, and the plane with couplings, level and relic line named.

# Higgs boson rates and couplings

## Scope

Use for a signal strength, a coupling modifier or a Higgs yield. Operator
coefficients go to `eft.md`.

## Actions

- **One mass** in every rate, branching fraction and sample: the source's. Near
  125 GeV the ZZ and WW fractions rise by about 1% per 0.1 GeV. Take
  four-lepton fractions from the table: ZZ times two Z fractions is 9% low for
  four leptons of one flavour.
- **Reference rates** come from the tables of the LHC Higgs working group at
  that mass and energy, by process. Note the edition. A lowest-order generator
  gives gluon fusion too small by two to four. Its momentum and jet shapes are
  wrong as well: they need extra jets (`generation.md`) and a binned correction
  (`prediction.md`).
- **Signal strength** is observed over expected for a named production and
  decay. Data fix only the product. One for production alone assumes standard
  branching fractions. Name the theory uncertainties it contains and any
  bound at zero: a bounded value cannot enter a Gaussian fit.
- **Modifiers** multiply amplitudes: the rate goes as κ_i²·κ_f²/κ_H², with
  κ_H² = Σ B_f·κ_f². Each one moves every channel: κ_b = 1.1 alone lowers all
  the others by 11%.
- **Width assumption**: no new decays; or a free new fraction with |κ_V| ≤ 1; or
  only ratios. Without one the modifiers and the width cannot be told apart.
  Off-peak bounds assume couplings that do not change with energy.
- **Interference**: some rates are polynomials in the modifiers, not one κ²: single
  top with a Higgs boson, gluons to ZH, and κ_g and κ_γ when built from top,
  bottom and W. With the sign of the top coupling flipped the first rises more
  than tenfold. They give the relative sign, so show both signs. Say whether κ_g
  and κ_γ are free or built.
- A region for one production mode holds others. Fit them with correlations.
- **Ready programs**: SFitter fits couplings to a card of published measurements with
  their correlations. HiggsTools holds an extra or changed scalar against the searches
  and the measured rates. FlexibleSUSY gives it the masses and decays of two Higgs
  doublets or the NMSSM from their parameters.

## Decline or stop when

- The state is not single and narrow. If only the kinematics differ, use published
  fiducial or template cross sections instead of a signal strength.

## Adverse examples

- A signal strength near three had a lowest-order rate below it.
- All κ = 1.1 was given the rate 1.46. With the width it is 1.21.

## Expected evidence and downstream effect

Mass, energy, rates and edition; strengths per mode with correlation; modifiers
with the width and loop assumptions in the caption.

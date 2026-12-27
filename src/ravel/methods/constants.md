# Constants and input parameters

Provenance: adapted from JFC https://github.com/jfc-mit/jfc/blob/9eecb0e/src/methodology/02-inputs.md: the formula test. All other rules are RAVEL additions.

## Scope

Use when a calculation or simulation takes a mass, width, coupling or unit.

## Actions

- Record for each number its value, error, unit, scheme, scale, and the table
  and edition it was read from. Memory is not a source. To reproduce a
  publication use its values.
- A quark mass has a scheme: use the one in which the formula was computed.
  Generators want the pole mass for kinematics. A Yukawa coupling wants the
  running mass at the scale of the process; a pole mass there more than doubles
  the rate of a Higgs boson to b quarks. A B decay rate goes as the fifth power
  of the mass: the pole mass in a formula for another scheme shifts |Vcb| by 12%.
- Published W and Z masses assume a width that runs with energy. A generator with
  a fixed width needs masses 27 and 34 MeV lower. It matters for peaks and
  masses, not for rates (`precision.md`).
- Electroweak sector: of alpha, the Fermi constant, the W mass and the Z mass only three
  are free. Choose three and derive the rest, the weak mixing angle too. Rates with a
  W or a Z take the Fermi constant as one of them. The width of the Z into one lepton
  pair shows why: 83.98 MeV measured, 83.9 from the Fermi constant and both masses, 80.9
  from alpha at zero energy and both masses, which makes the rate at the peak 7% too
  small. For lowest-order asymmetries near the Z the measured effective angle must be one
  of the three: with the derived one the forward-backward asymmetry of leptons comes out
  twice too large. Measured values for all of them shift rates by several percent. Alpha
  at zero energy is for real photons. At the Z it is 1/129.
- Take the strong coupling, its running and its number of flavours from the
  parton density set. Without one, run the world average with the number of
  flavours active at your scale. Recompute a width when a mass or coupling it depends on
  changes.
- Test a formula with derived constants on the published inputs first: the published
  result must come back. A miss of a percent points to a wrong order, scheme or input.
- Read the values back from the output of the finished run (its event file, for a
  generator), not from the card you edited. Generators recompute derived parameters:
  an edited W mass can return to its old value, and an edited alpha can move the W
  mass.

## Decline or stop when

- A scheme that matters is unknown. Give the result in both.
- A value read back is not the intended one. Correct the card and run again.

## Expected evidence and downstream effect

A table: name, value read back, scheme, source. Check: change one input and see
the result move as expected. Consumers: `prediction.md`, `generation.md`.

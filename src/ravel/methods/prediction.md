# Predicted rates and their uncertainty

## Scope

Use when a rate, shape or acceptance comes from a calculation. Event
normalization is in `normalization.md`, couplings and masses in `constants.md`,
Higgs boson rates in `higgs.md`. If densities or electroweak inputs limit the
result, see `precision.md`.

## Actions

- **Planner**: state for each process the order in the strong and electroweak
  coupling, the parton density set, the flavour scheme, the central scale and
  the phase space in which the number was computed.
- Choose the central scale from the hard process before seeing the answer. Over
  a wide range use one that follows the event. Show one other sensible choice.
- Vary renormalization and factorization scale by two, each alone and both
  together, leaving out the two opposite extremes. The envelope of the seven is
  a convention, not a standard deviation.
- The band is too small when a new initial state opens at the next order, or
  when terms cancel by accident. If the next order is known, show both bands.
- For a jet bin or a jet veto at fixed order, do not vary the exclusive rate
  directly: its band can shrink to almost nothing. Vary the rates with at least
  N and at least N+1 jets independently and propagate the difference. The added
  error cancels when neighbouring bins are summed. For a veto far below the hard
  scale use a resummed rate.
- Correct a parton-level rate for hadronization, multiple interactions,
  electroweak effects and a nuclear target, or name what is left out.
- Parton densities: the set fixes the rule and the confidence level, never
  habit. LHAPDF's `set.uncertainty(values, 68.27)` applies both. By hand, for
  eigenvector pairs: from each pair take the largest upward shift, or zero if
  both go down, and sum these in quadrature; do the same for the downward
  shifts. Symmetric eigenvectors: the shifts from member 0, summed in
  quadrature. Replicas: the standard deviation over members 1 to N. A set at 90%
  is 1.645 times too wide for one standard deviation.
- Strong coupling: half the difference between the members made with the higher and
  lower value, coupling changed in the matrix element too. The members of different
  sets stand for different errors (0.001 or 0.0015): rescale to the one you adopt.
  Add it to the parton density error in quadrature. They are not extra replicas.
- A K-factor holds only for the phase space, scale and densities in which both
  its orders were computed. Beyond a kinematic edge of the lowest order it can
  be several times larger. Use a binned one, or simulate at the higher order. A
  signal, its background and their interference never share one
  (`interference.md`).
- **An amplitude or a loop from its diagrams**: list the diagrams with FeynGraph and
  account for each, Goldstone bosons and ghosts included. Do the traces and tensor
  algebra in FORM or SymPy in d dimensions and take four dimensions last. Evaluate
  the integrals in closed form, with LoopTools or Collier, and with pySecDec at
  points on both sides of every threshold. The number counts when the ultraviolet poles
  cancel after renormalisation and the infrared ones together with the real emission
  (for incoming quarks and gluons also with the counterterms of their densities),
  the Ward identities hold, a second gauge agrees, and the known limits come
  out: in H → γγ the form factors go to 4/3 for a heavy fermion and to −7 for a heavy W.
  At lowest order the choice of masses and of α moves the result far more than the
  numerical error. Quote it.
- Flavour scheme: massive b quarks go with four-flavour densities, massless b
  quarks in the proton with five-flavour ones. Never add the two rates. Match
  them, or use one and show the other.

## Decline or stop when

- The only K-factor comes from another phase space. Calculate the higher order
  for this one. If that is out of reach, use the lower order and quote the size
  of that correction as an uncertainty.
- The densities are used outside the range of their data or grid and no second
  set is tried. Try one and quote the spread. Outside the grid itself give no number.

## Expected evidence and downstream effect

The seven values, the density and coupling errors with the rule used, and the
same for the acceptance. Consumers: `normalization.md`, `systematics.md`.

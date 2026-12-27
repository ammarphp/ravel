# Wide or interfering signals

## Scope

Use before writing a signal as rate times branching fraction or as a peak.
Operator expansions are in `eft.md`, peak fits in `resonance.md`.

## When the simple form holds

All of this, at every signal point: the width is a few percent of the mass at
most and below the resolution; the decay products are light and the mass is
well below the collision energy; no other process links the same initial and
final state with a similar amplitude. A small width alone is not enough.

## Actions

- **Planner**: write the prediction as S + I + B. Compute I in the mass window
  of the analysis, after detector resolution, before deciding to leave it out.
- The phase between the signal and background amplitudes sets the shape. With no
  phase, I changes sign at the mass: a peak and a dip, and I almost cancels in the
  total. A loop or a second resonance adds a phase: I then crosses zero away from
  the mass, only a dip may be left, and the total rate changes. A limit from the
  rate or from a peak template is wrong in both cases.
- Say which width stands in the propagator of a wide state: a constant one, or one that
  grows with s (`running` in `signal-weights`). Beside the peak the signal differs by up
  to 10% between them at a width of 10% of the mass, and by a factor of 1.5 at 40%.
  Give a wide state's result with both.
- Recompute the width whenever a coupling or mass changes. With all couplings
  times g, the peak area goes as g^2 if the width follows and as g^4 if it is
  left fixed.
- At fixed width, S scales with the signal strength and I with its square root
  and the sign of the production coupling times the decay coupling. If one coupling
  does both, its sign never shows. Make S, I and B separately and build each
  point from them. A new width needs new samples, or new weights (below).
  `ravel.likelihood.measured` makes the limit from a measured spectrum with it: it
  takes the whole prediction of each bin at each strength.
- Select I by coupling orders at the squared level. Count the new vertices as the
  model does: in MadGraph `NP^2==1` for one new vertex, `NP^2==2` for an exchanged
  new particle, which has two. Do not delete diagrams to isolate a term: the rest
  may violate gauge invariance.
- Name the highest order of every coupling. Without them MadGraph keeps only the
  diagrams of the lowest total weight: `p p > e+ e-` with a new exchanged particle
  gave the exchange alone, 0.048 in place of 0.166 pb with `NP=2 QED=2`. Look at the
  diagrams before you run.
- I has negative weights. Keep the sign in every histogram, sum and training,
  and take errors from the sum of squared weights.
- Do not multiply S, B and I by one K-factor. Correct S and B each with its
  own. For I there is often none: the geometric mean of the two is an estimate
  and needs a larger uncertainty.
- Check that the decay exists. Two photons: never spin 1. The same
  rule stops a colour-singlet spin 1 from going to two gluons. Massive bosons
  are not covered: spin 1 can go to ZZ.
- For hadronic resonances that overlap, fit a size and a phase for each. The phase
  pulls the mass: show the fit with the mass free and with it fixed.

## When the lowest order is a loop

Two gluons make a heavy scalar, or two photons, Z, W or Higgs bosons, through quark loops.

- **Amplitude**: in it belongs all that leads from the same gluons to your final state:
  the loop without a new particle (the continuum), the new state, and the light Higgs
  boson, also far above its mass. Helicities decide what interferes, not names. In a
  mass spectrum a pseudoscalar has no interference with a scalar, but it has some with
  the continuum. If the new couplings together break CP, it shows in angles only. Spin 1
  comes from quarks and meets their continuum. Keep the quark's mass in the loop: a
  constant coupling to gluons has the wrong size and no phase above twice that mass.
- **One sample for all points**: `signal-weights` gives each event its weights for S, I
  and B at any mass, width and sign, also without loops, but not for a loop signal
  beside a background without a loop. The sample may come from a quicker process with
  the same particles. It has to reach every mass and angle: read
  the effective number of events that the program prints.
- **Higher orders** about double such rates, and the sample holds none. S, B and I need a
  factor each, as a function of mass: from the paper of the measurement, else from a
  published calculation, for I as above. Vary them.
- **Closure** before any limit: the known processes through the same chain, bin by bin
  against the prediction in that paper, with photon radiation from leptons as it says.
- **Limit**: the few events of the last bins follow no bell curve. Simulate outcomes with
  Poisson counts, for both signs. Draw beside it the largest strength that the width
  allows, Γ/(2√(w₁w₂)), with w₁ and w₂ the partial widths of all channels that the
  production and the decay coupling open, at strength 1: above it nothing is excluded.

## Decline or stop when

- A published limit on a narrow peak is applied to a wide or interfering
  signal. Recast the spectrum instead.
- S + I + B is negative in a bin beyond its error: a term is missing or has the wrong
  order or weight. Compare with a sample of all amplitudes at once.

## Expected evidence and downstream effect

The spectrum of S, I, B and their sum, before and after resolution. The width
at each point. The result without I. Independent check: one point simulated
with all amplitudes at once. Consumers: `recast.md`, `scans.md`.

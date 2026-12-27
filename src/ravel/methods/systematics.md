# Systematic uncertainties

Provenance: adapted from JFC https://github.com/jfc-mit/jfc/blob/9eecb0e/src/conventions/search.md, https://github.com/jfc-mit/jfc/blob/9eecb0e/src/conventions/extraction.md
and https://github.com/jfc-mit/jfc/blob/9eecb0e/src/methodology/03-phases.md: forgotten sources, sizes, range of simulation, the level of a variation. All other rules are RAVEL additions.

## Scope

Use when a result carries any error beyond counting. Pulls and impacts go to
`inference.md`, stress tests to `robustness.md`, scales and parton densities to
`prediction.md`, calibrations to `calibration.md`.

## Definitions

- **Source**: one thing that is not known exactly. **Effect**: what that source
  does to one yield or bin. One source usually has many effects.
- **Two-point source**: two models and nothing measured between them.

## Actions

- **Events that move**. When a variation changes which events pass, the yield
  changes by the signed sum entering minus the signed sum leaving, plus the
  weight change of the events that stay. A negative weight leaving raises the
  total; adding up the weights of all changed events loses the direction.
- **Planner**: write the source list before evaluating any. Go through every
  measured or assumed input: object scales, resolutions and efficiencies,
  luminosity, background rates and shapes, signal model, simulation size. Give
  each source its size, where the size comes from, and what it touches. Estimate the
  sizes by hand before anything runs, and calculate the largest first. If the answer
  is a small difference, or one small difference over another, carry a known
  variation of the inputs through it. If it moves the answer by more than the answer
  itself, plan that variation or promise only a range. A source that was not
  evaluated stands in the headline sentence, with its estimated size.
- **Often forgotten**: signal shape and acceptance in another generator; string
  against cluster hadronization, heavy-quark mass and fragmentation, which move jets
  and tagging; the assumed mix of flavours or processes; the correlation of two
  efficiencies you multiply; at lepton colliders beam energy and initial radiation.
- Size a source from a measurement: the calibration, a side sample, a control
  region. A round number without an origin is an assumption. Call it one, and
  show the result with twice that number.
- **Compare sizes** with published analyses that use the same method. A source
  several times larger than theirs is more often a fault of its evaluation (noise,
  double counting) than physics. If an independent test moves the result by twice
  the assigned size or more, take the larger or explain it.
- An efficiency simulated for one period, detector state or momentum range needs an
  extra error when it is used for another.
- Correct a known shift first, in the central value. A variation beside a central value
  that is known to be off does not repair it. Only the error of the correction remains as
  an uncertainty.
- Propagate, do not assign. Shift the input by one standard deviation, rerun
  everything after it, selection and ranking included, and read the new result.
  If the yield above a cut falls as the cut to the power −n, a scale error d
  moves it by about n times d: 2% becomes 8 to 30% for hard jets.
- Vary a source where it acts: shower and decays on the generated particles, response
  on the reconstructed objects. Then make everything after it again. A mixture of both
  levels gives a shift that nobody can interpret.
- Use the same events on both sides. If separate samples are unavoidable, give
  the shift its statistical error. Noise in a varied template looks to the fit
  like knowledge, and the fit then constrains the source without reason.
- One source moves all processes, bins, regions and channels it touches
  together, with the signs found. Never add its bins in quadrature. Treat two
  sources as independent only if their measurements are. Split a source that is
  measured anew in each period into a shared and a separate part.
- Keep up and down separate. If both push the same way, say so. For large rate
  uncertainties use a form that cannot make a yield negative.
- The difference of two models is not one standard deviation, and the truth can
  lie outside it. One parameter between them is fixed by the bins with most
  events, and the fit then claims to know the bin that matters as well. In a
  fit, let that bin move freely, quote the result under each model, and look
  for a third. If one total is needed, use the full difference and say so.
- Prune last, by effect on the final result, with a rule set beforehand. Add up
  what was dropped, linearly where the sources share a cause.
- A cross-check that passes adds no uncertainty. One that fails is a fault to
  find, not a number to add. For a validation region whose fault is not found see
  `backgrounds.md`.
- Prove that each variation ran: the shifted quantity moved by the amount
  asked, and events crossed the cuts. A zero shift, or an up equal to the down,
  is a failed variation until the input is shown to have changed. With event weights
  after jet matching look first whether each stands beside its own event (`toolchain.md`).

## Decline or stop when

- A leading source has no defensible size. Give the result conditional on it.
- The fit shrinks a theory or two-point source far below its input size, and you
  cannot name the data that measure it. Decouple it between regions or bins, and
  quote the larger error.
- The noise of a leading shift is as large as the shift. Simulate more events.

## Expected evidence and downstream effect

A table: source, size and origin, effect per process and region, correlation,
kept or pruned. For a spectrum also a figure with the relative size of each source
in each bin. Consumers: `inference.md`, `combination.md`, `reporting.md`.

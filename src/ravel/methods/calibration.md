# Applying calibrations and scale factors

## Scope

Use when object energies are corrected, simulation is weighted to match data, or
an efficiency is measured. A physical parameter from tagged counts goes to
`extraction.md`, choosing a detector model to `response.md`, the size of a
variation to `systematics.md`.

## Definitions

- **Smearing** widens the simulated resolution. **Scale factor (SF)**:
  efficiency in data divided by efficiency in one given simulation. It is a
  weight on simulated events, never on data.

## Actions

- List every correction: object, working point, data year, the simulation it
  was derived with, its range, data or simulation, its source.
- Find out which corrections the input file already holds. Apply each once.
- Keep the order of derivation. For jets: pile-up, response from simulation,
  remaining difference on data only, smearing of simulation. Then missing
  momentum, cuts, and scale factors at the final momentum.
- Give missing momentum the opposite of every momentum change, for the objects
  its recipe names. The recoil has a correction of its own, from Z decays.
- If data are k times as wide as simulation, multiply each simulated object's
  distance from its true value by k. For k above 1 you may instead smear by
  √(k² − 1) times the simulated resolution. Below 1, smearing cannot do it.
- **An object that fails also carries a weight.** When a cut counts or vetoes
  tagged objects, weight each passing object by SF and each failing one by (1 −
  SF·ε)/(1 − ε). Take ε from your own simulated sample. Take SF and ε by true
  origin (flavour, real or false object) and momentum. Multiply over all objects
  tested, not only those kept. Near ε = 1 the failing weight can turn negative:
  merge bins.
- **Measure an efficiency** on pairs from a known peak (tag and probe). One
  object passes a strict test and the trigger. The other is asked only whether it
  passes. Fit the peak apart for passing and failing probes: background counted
  as failing probes turned a true 0.80 into 0.63 in a test. Do it in bins of
  momentum and angle, in data and simulation alike.
- A factor belongs to its simulation. For another shower multiply by the ratio of
  the simulated efficiencies, where the provider gives it. To a fast detector it
  does not carry over. If your detector model already uses efficiencies
  measured in data, apply no scale factor.
- Outside the measured range follow the provider's rule, often the edge value
  with a larger uncertainty. Count those events.
- For a variation, rerun the chain from the shifted momentum through the cuts.
- Compare before and after in a sample with a known answer, such as a mass
  peak. Before any tag cut, tagging weights must average to one.

## Decline or stop when

- You cannot tell whether a correction is already in the file: it is applied twice or
  not at all. Look at a known peak with and without it. If that does not settle it,
  give both results.

## Adverse examples

- Only tagged jets are weighted. Two-tag events come out right, and a
  background that passes a tag veto is off by several percent, more at high ε.

## Expected evidence and downstream effect

The correction table, control plots, mean weight, and yield after each step. A
mean tagging weight away from one before the tag cut, or a displaced peak,
returns the work to the chain. Lepton identification weights may differ from one.

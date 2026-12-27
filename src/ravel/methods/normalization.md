# Sample normalization and weights

Provenance: adapted from JFC https://github.com/jfc-mit/jfc/blob/9eecb0e/src/methodology/02-inputs.md.
LHC weight and phase-space rules are RAVEL additions. The event
formula is the one under Definitions, and `ravel.evidence` computes it.

## Scope

Use when generated events become expected events, or a fraction of them is
taken: an efficiency, acceptance or cutflow share. Sample content goes to
`generation.md`, detector response to `detector.md`, released collision data to
`opendata.md`. A cross section from counted events is in `measurement.md`.

## Definitions

- **Cross-section support**: the process, production state, perturbative
  order and generator cuts a quoted cross section applies to, and which
  flavours, chiralities and charges it sums and which it leaves out.
- **Normalization**: luminosity × cross section × filter efficiency ×
  branching ratio of forced decays not already in that cross section ÷
  signed weight sum of the events that this product describes, with units
  stated. With a filter efficiency in it, that is the sum after the filter.
- **Shared phase space**: inclusive and sliced or filtered samples that
  contain the same events.

## Actions

- **Planner**: list each sample, its cross section with the source or the
  calculation it comes from, the cross section's support and the factors the
  generation already includes. Where a table is published for the process, hold your
  own rate against it at one point: `python3 -m ravel.checks rate` reads any table.
- If no source gives the rate at the order asked for, calculate it at the best
  order the installed tools reach, for the same support. Use it with its scale
  and density uncertainty and name the order that is missing. The lowest order
  is not the cautious choice: it often lies tens of percent low.
- To reproduce a published number, use the order, parton distribution sets
  and averaging rule that publication used, from the paper it cites. Give the
  best current rate beside it. A working group's page shows its newest
  calculation: use the one of the paper's year, from the paper's citation or the
  page's archive.
- Which rate a search used can be measured where its text leaves it open (how many
  states, which order): on its observed exclusion line the excluded rate equals the
  rate it used. `python3 -m ravel.checks rate TABLE --at MASS --limits MAP --line LINE`
  reads it from the published map and line.
- Where a K-factor may be used is in `prediction.md`.
- **Producer**: apply each factor exactly once. Use branching ratios computed
  at the width used. Take filter efficiency from the same generator
  configuration.
- Pair each cross section with the events it describes, and never mix the
  two. After matching or merging (an MLM veto, for example), divide the
  cross section after the veto by the signed weight sum of the events that
  survive it. Divide the cross section before matching by the signed sum over
  all generated events. Keep negative weights.
- Check the pairing: halve and double the matching scale, the generation cut
  and the shower's scale together (`generation.md`). The normalized yield may
  shift within its modelling uncertainty, but it must not follow the matching
  efficiency, the signed weight sum after the veto over that before it.
- A decay forced in the matrix element (a MadGraph decay chain or MadSpin) is
  already in the generator's cross section. One forced in the shower's decay
  table is not. Apply its branching ratio once: the forced rate divided by
  the inclusive rate must equal that branching ratio.
- Partition shared phase space by a disjoint truth variable, or weight the
  overlap explicitly.
- Combine processes after per-process normalization. Correlate shared
  normalization terms. Group rows from one generated event.
- For each event weight, find its table and say whether it changes the total
  rate. Sum the weights before any cut. A weight meant to correct a shape must
  leave the total rate unchanged: divide by its mean over the whole population
  the cross section describes, before any cut and over all slices together,
  unless its source says it also changes the rate, as the ratio of two calculated
  orders does. If the source is silent, divide, and give the result without the
  division beside it. Take the variable of the weight as its source defines it: the
  momentum of a boson or of the produced pair, or a count of radiated jets, which
  leaves out what comes from the decay.
- Map each variation weight index from the sample's own record. After jet matching
  first show that a weight stands beside its own event (`toolchain.md`). State whether
  it changes rate, shape or both. Recompute its own numerator and denominator
  sums. A unit-area shape divides by its own integral over all declared bins,
  flow bins included; a partial region need not sum to one. A shape at fixed
  production rate keeps that rate's population, so the acceptance may move.
- With a cross section the yield is K S / D: K expected parent events, D the
  parent's signed sum, S the selected one. A factor on selected events (a scale
  factor, a trigger efficiency) goes with the selection and leaves D alone (in
  `ravel.evidence.spectrum`: `responses`, not `weights`). A constant c there
  scales the yield by c; if D is rescaled too, the effect cancels.
- Make each variation's yield, ratio and shift from one estimate. In every table
  and file delivered, Y_var = ratio × Y_nom and shift = Y_var − Y_nom on the
  same events. A ratio measured on a subset is a transfer estimate when used on
  a larger sample: name both populations and test the transfer.

## Fractions, ratios and their errors

- **Efficiency or acceptance**: the signed weight sum that passes over the
  signed sum of the same population before the cut. For independent events its
  variance to first order is ((1 − ε)² Σ_pass w² + ε² Σ_fail w²) / (Σ w)², not
  a binomial on entries. Near cancellation of the weights, study its stability.
- **Ratio** X/Y = R where neither contains the other (a transfer factor, a
  migration correction): [Var X + R² Var Y − 2 R Cov(X,Y)] / Y². Events shared
  by both give the covariance.
- **Check an error by resampling**. Poisson(1) multipliers on the events give a
  sum Σ z the variance Σ z². Drawing N events with replacement fixes their
  number and gives Σ z² − (Σ z)²/N. Compare with what your formula assumes. An
  event gets one multiplier in every cut, variation, numerator and denominator.
  Draw independent samples separately and recompute ratios in each replica.
  Replicas give the spread of a result, not a shift that the small sample itself
  puts into it. Suspect one if their mean moves away from your result.

## Decline or stop when

- Support and generated phase space differ with no documented correction. Cut the
  result to what was generated, or generate the rest.
- A variation weight's meaning is unknown. Leave the weight out and say so.
- Nobody can say where a cross section comes from. Take one with a source, or
  calculate it.

## Adverse examples

- A branching ratio appears in both the cross section and a forced decay.
- The cross section after the matching veto is divided by all generated
  events. The yield then changes with the matching efficiency when the
  matching scale changes.
- Inclusive and high-HT samples are added. The truth spectrum steps at the
  slice edge.
- Entries are counted instead of signed weights summed.
- With weights ±1, 20% of entries pass a recoil cut; 30% of those and 15% of
  all are negative. The efficiency is 0.2 × 0.4 / 0.7 = 0.114. Counting entries
  gives 0.20, and the binomial error on entries is about two thirds of the true
  one.
- Two identical selections are resampled with separate multipliers. Their zero
  difference acquires a spread it does not have.
- Picobarns are mixed with inverse femtobarns without the factor 1000.

## Expected evidence and downstream effect

A per-sample table: cross section with source and support, every factor with
units, signed and absolute weight sums, matching efficiency where used,
effective sample size. Falsifying contrast: a step in the stitched truth
spectrum at a slice edge. Independent check: the total against an independent
published or computed rate. A mismatch returns the sample to normalization or
generation, not to a fitted nuisance. Uncertainties go to `inference.md`.

## Stratified generation

For each disjoint truth slice name the inclusive parent and physical fraction.
Use its own generated signed weight sum. With a parent rate, multiply by that
fraction once. With an already filtered rate, use it directly. For each slice
record the expected yield **before selection** and reconcile their sum to
independent production evidence. A sample with no accepted events differs from
a slice never generated. Report uncovered fractions without extrapolating.

In a science Python environment use `ravel.evidence.stratified` for independent
slices. For a paired variation keep both values and their difference in each
event's response row. Keep the row of every event that fails the selection,
with zero response. A run that failed is not such a row: its events leave the
weight sum too (`toolchain.md`). An independent check must derive the sums and
variance separately. Shared events, a fitted fraction, or a common systematic
need their correlations propagated outside this calculation.

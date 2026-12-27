# Summary plots of limits

## Scope

The published limits on a model on one axis or plane, and beside them the study's own from
a recast. The plot ranks what is known, shows what is not, and says how an existing search
could reach that. Drawing curves together sets no new limit; a joint limit follows
`combination.md`.

## Survey table first

One row per search found: source, data, final state, model, what is limited,
confidence level, observed and expected, where the numbers are, and **used** or
**left out** with the reason. Search by final state and by model, include earlier
and other experiments, and say when the survey ended (`literature.md`).

## Actions

- **Planner**: fix one model and one definition for the whole plot. Write them down:
  couplings, dark matter mass and local density, branching fractions, width,
  confidence level. One paper can give a rate at 95% and a coupling at 90%.
- The same symbol can mean different things. A quark coupling limit with decays to
  dark matter open is weaker than the same limit with quarks only (`darkmatter.md`).
  Normalisations of a coupling differ by fixed factors. Read the width formula in
  each paper.
- Say what each curve limits: cross section, times branching fraction, times
  acceptance, signal strength, or ratio to a known process. Convert only with that
  paper's own acceptance. If it gives none, compute the model inside its cuts.
- **Producer**: use the data tables, not the picture. Check units, observed against
  expected, and blanks stored as zero or
  as an absurdly small number. Digitize only without a table, and mark that
  curve.
- Check each curve before drawing it with others: a mass or coupling limit
  quoted in its text must follow from the table (`ravel.likelihood.crossing` reads it off).
- Recalculate the theory curve of each paper from its printed couplings, number of
  states and width before you use its mass limit. If a constant factor or a trend
  remains, use the limit on the rate and drop the mass limit. Then draw one theory
  curve, yours, over all the limits.
- To redraw in other parameters, write the map and its assumptions (same width
  regime, same production), and test it where a paper gives both forms. Move points
  by the map; never shift a whole curve by eye. Drop points where the map fails.
- Draw each curve only over its published range. Do not join two searches, or bridge
  a gap with a line. Shade the gaps and name why they are open: trigger, low mass,
  compressed, or never studied.
- A search that needs a flight path excludes a closed region. Draw its upper edge
  too: above it the particle decays too early.
- The outer edge of several limits is an envelope, not a combination. Its coverage
  is not 95%, and taking the best observed curve at each point favours downward
  fluctuations. For a ranking use expected limits.
- Projections: the expected limit on a **rate** falls as 1/√L while background
  statistics dominate, and as 1/L with no background. In between, compute it from
  the background expected at that mass. A **coupling** moves only as the square root
  of that, or as the fourth root if the rate goes as its fourth power: ten times the
  data gain a factor of 1.8, not 3.2. Compute the limit beyond the last published
  mass, do not extend the curve. Systematic errors do not shrink by themselves. Give
  one projection with them fixed and one with stated reductions. Never scale an
  observed limit, change the energy without new cross sections, or assume that
  trigger thresholds stay. Draw it dashed.

- **Limits of your own**: put your own signal events through the routines of the searches
  that decide (first section of `recast.md`), and draw your own observed and expected
  limits at 95% confidence beside the published ones. A request for a plot or a summary
  asks for this too. Only one that says that published results are enough does without.
- **Where the plot is open**: name the search that comes closest to each gap and what
  stops it there. Then extend it, unless the person says that published results are
  enough: step 7 in the first section of `recast.md`, with your own signal events
  and its routine or cuts. Draw the result dashed and labelled "this study".

## Decline or stop when

- Two results differ in definition and no published numbers connect them. Use two
  panels, not one.

## Adverse examples

- Two limits on one coupling differ by a half only because one model has an extra
  decay. The plot credits the better experiment.
- A table headed GeV holds TeV values and the curve lands at the edge of the axis.
- A white area reads as allowed. Nobody has searched there.

## Expected evidence and downstream effect

The survey table, the map with its test, each source's citation in the legend with
luminosity and energy or exposure, and the gaps with the search that would close each
and how far it would reach. Figures follow `plots.md`.

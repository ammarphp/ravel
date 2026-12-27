# Scans and exclusion contours

## Scope

Limits or fits repeated over model parameters and drawn as a contour. One point's
limit follows `search.md`.

## Definitions

- **Status**: each planned point is done, failed, out of validity or not run.
- **Strength limit**: excluded cross section over predicted cross section, the upper
  limit on mu in `search.md`. The boundary of an exclusion is where it equals one.
- **Fit contour**: where −2ΔlnL above the best point is 2.30 (68%) or 5.99 (95%)
  for two parameters, or the value found with toys (`fitdiagnostics.md`). A level
  of 1.00 gives the error on one parameter and is far too small for two.

## Actions

- **Planner**: run one point to the end and time it. Fix the grid from that cost and
  from the expected boundary: sparse far away, dense across it and near thresholds,
  compressed spectra and changes of the best region. Keep points for refinement.
- **Several masses or scales**: say which you vary and what stays fixed: a mass, a
  difference or a ratio. One at a time shows which of them matters, all together
  shows the reach for the whole spectrum. Mark where a channel opens or shuts: there
  the model changes, not only a mass.
- **Name every parameter in which two points of a line differ**, in the table and on the
  figure. A line called "mass" along which a second scale moves too shows the effect of
  both, and somebody will compare it with a line along which only one moves.
- **Many cheap points**: where a program such as SPheno, FlexibleSUSY or micrOMEGAs
  answers in seconds, EasyScan runs it over the parameters by grid, at random or with
  a sampler. It leaves failed points out of its table. On a grid put them back by
  comparing with the points asked for. Elsewhere let your command write down each point
  where it fails: a sampler also leaves out points that it only rejects. Points that need
  events stay separate runs.
- Separate what needs events from what does not. On a plane of mass and coupling,
  simulate along the mass: while the width stays well below the resolution the
  coupling alters only the rate. Beyond that, use limits for that width. With
  interference, scan the coupling to its largest value: an exclusion can have
  gaps.
- At fixed width and kinematics, a rate quadratic in n couplings needs
  (n+1)(n+2)/2 runs, one more to test it.
- A rate with parts that go as the coupling to the powers 0, 2 and 4 (pairs from the
  strong force, single production, exchange, and their interference) needs each
  part made once, at one mass and one width. Add the yields after the cuts, not the
  rates: each part has its own efficiency. This stops where the width grows with the
  coupling to the resolution or above a few percent of the mass, where a decay
  fraction changes, or where the coupling is no longer perturbative.
- Write down the region of validity before running: width over mass, perturbative
  coupling, effective theory scale, reach of any efficiency map.
- **Producer**: keep a table with every planned point, its status, events passing,
  expected and observed limit. A failed point stays blank, never zero.
- Interpolate a smooth quantity, the logarithm of the strength limit or of the
  cross section limit, and take the crossing from it: `ravel.likelihood.crossing` does so
  and leaves a gap where a fit failed. Never interpolate a yes or
  no, nor the points of a contour by straight lines: near the tip of a published exclusion
  these read 190 GeV where the interpolated limit gave 202 to 207. Interpolate signal
  prediction and limit apart if their grids differ.
- **A rule that throws out points needs its false-alarm rate first.** "More than three
  median deviations from the five neighbours" sounds strict and marks 26% of perfectly good
  points, 15% if the deviation is scaled to a standard deviation (200,000 points with normal
  scatter). Try every such rule on points that are known to be good. The same holds for a row
  of checks: of ten right comparisons at two standard deviations each, at least one fails in
  37% of cases.
- **A failed check marks its point.** Keep the events, say what the failure touches, and go
  on with the points that it does not touch. Leave out beforehand, by a stated rule, only
  points that mean nothing: a closed decay, a force that forms no jets, a width as large as
  the mass.
- Draw the points. Leave cells that touch a failed or invalid point open, unless
  that point is rerun. Never extend a contour past the outermost points.
- Show the expected line with its one sigma band, the observed line, and the
  observed line with the signal cross section moved by its theory error. The two
  bands differ in meaning, so never add them. If the published limits come without a
  theory band, take it from the error of your own rate.
- To extend a published limit to a parameter it did not scan, simulate the published
  point with the same chain. Quote the published limit times your limit at the new
  point over your limit at the published one. Shared errors cancel. This is not tuning:
  nothing is adjusted. Test it by predicting one published point from another, and
  take the miss as the error.
- To carry a limit into other parameters of the model, go through its masses. For each
  point of the new plane let a spectrum program give masses, mixings, lifetimes and
  decays (SPheno, SOFTSUSY and FeynHiggs for supersymmetry), compute the rate, and
  compare it with the limit at those masses and lifetimes. The limit holds only where production
  and decays are those it assumed: shade the rest. Several masses move together, so
  a whole plane can lie on a narrow strip of the published one. Check one point whose
  exclusion you can read off the published figure.
- Choose the region or combination at each point by expected limit alone. A jump in
  the line where the choice changes is real; say where it is.
- Test the grid: leave out a point near the line and compare prediction with result.

## Decline or stop when

- Failed points leave the boundary without a done point on each side. Give the
  limits as a table.
- A limit sits at the edge of the scanned strength range. Widen that range first.

## Adverse examples

- A failed point is dropped, the triangles close over it, and the line moves by
  several hundred GeV with no sign on the plot.
- A failed point stored as zero limit makes an excluded island or a bulge. Rerun an
  island of one point with more events and a new seed before believing it.

## Expected evidence and downstream effect

A count of points on the plot or beside it (planned, done, failed, out of validity),
the table, and the shift found by the leave-one-out test. Figures follow `plots.md`;
several results on one plane follow `summaryplot.md`.

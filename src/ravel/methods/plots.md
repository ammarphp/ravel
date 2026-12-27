# Figures as evidence

Provenance: adapted from JFC https://github.com/jfc-mit/jfc/blob/9eecb0e/src/methodology/appendix-plotting.md and https://github.com/jfc-mit/jfc/blob/9eecb0e/src/methodology/06-review.md.
Scan, contour and layout rules are RAVEL additions.

## Scope

Use for any figure cited as evidence. Fit-diagnostic content stays in
`inference.md`. This file covers how a figure represents its numbers.

## Definitions

- **Derived quantity**: any value other than a plain event count, such as a
  normalized spectrum, ratio, efficiency or weighted yield.
- **Contour integrity**: every drawn contour segment lies between points with
  the status "done" (`scans.md`).

## Actions

- **Tools**: `from ravel import figures` gives the journal style, a layout
  check, mass planes and `save`, which writes PDF, PNG and a JSON file with
  the caption and the numbers drawn. `gallery.md` has one good figure of each
  common kind. Start from it. `figures.plane` draws a limit in a mass plane,
  `figures.region` the area that passes a scan.
- **A published figure**: open the picture before you reproduce it. Draw yours
  one-to-one with it, panel by panel: same bins, ranges, units, scale and type
  of limit, observed or expected. Put the published points on your axes in
  another colour, label them "published" and ours "this study", and draw the
  ratio below. If the step's outputs name `histograms.root` or `events.root`,
  write the histograms drawn or the selected events there.
- **Its numbers**: take values and errors from the data tables
  (`literature.md`). A table may use another unit than the figure, and an error
  written with % is relative. Leave out points given as `nan`. In the data
  service's ROOT file the errors of the main histogram are not the measured
  ones. Read a curve that has no table from the vector PDF in the paper's
  source, not by eye: `https://arxiv.org/e-print/<arXiv number>` is the source,
  `pdftocairo -svg` gives the points of each line, and the axis ticks give the
  scale. Test the reading on a curve that has a table.
- **Style**: draw in the style of the experiment whose figure you compare
  with. After `figures.style()` call `mplhep.style.use("ATLAS")`, or `"CMS"`,
  `"ALICE"`, `"LHCb2"`.
- **Layout**: a physicist reads the figure in print, sometimes in grey. Draw it at the
  size it is printed: 3.4 inches wide for one column, 7 for a page, and at most 7 high. What
  needs type below 6 points there is two figures or a table: six panels are many, and a
  map with a number in every cell is a table.
  Vary line style as well as colour. With more than about six curves use two panels. Use a logarithmic axis when the data
  span more than about a factor of 30. Beside a published figure take its axes, ranges
  and scale. Compare two spectra with a ratio
  panel. Draw bins at their true width. Put no title, run name, experiment
  logo or caveat in the picture.
- **Caption**: say what each curve, point and band is and where it comes from,
  what to look at and what it means. Caveats belong here.
- **Completeness**: never remove or shorten a requested curve to tidy the
  layout. Move the legend, widen the range or use two panels.
- **Units**: label axes with physical units matching the values. State the
  normalization: luminosity, unit area, per bin width or per bin. Varying bin widths
  can create peaks in a falling spectrum of counts. To infer a density,
  divide both content and error by width. Report an open overflow as a
  separate count. For unit area, say whether flows enter the denominator.
- **Edge bins**: if only the first or last bin disagrees with a published
  histogram, first test whether the published bin also holds everything
  beyond the axis. Compute it both ways and say which one matches, before
  you offer a physical cause.
- **Uncertainties**: pass explicit errors for derived quantities; default
  √content is wrong for them. Weighted counts use the sum of squared
  weights. Binomial intervals fit only unweighted pass and total counts.
- **Covariance**: retain the covariance in the numerical record. For changes
  on the same events include both cross terms. Check marginal bar heights
  against that matrix and identify conditional MC errors. Showing marginal
  estimates alone requires no extra panel or fit. For a correlation plot,
  use a heatmap from −1 to 1. For a claim of joint agreement use the
  appropriate residuals and full covariance as described in `inference.md`.
- **Ratios**: state numerator, denominator, which uncertainty the band shows
  and whether shared terms cancel.
- **Scans**: show grid points. Mark failed, invalid and missing points distinctly.
  Never interpolate or close a contour across them. State the interpolation
  method.
- **Inspection**: open the delivered PNG and look at it. Read a few values off
  the axes and compare them with the table, including units and powers of
  ten. Investigate curves that should differ but look identical.
- **Signs that the numbers are wrong**: an efficiency outside 0 to 1, a ratio off one
  by the same amount everywhere, data and model further apart after the fit than before,
  an empty bin where many events are expected. Find the cause first.

## Decline or stop when

- A figure was not rendered and inspected. Do not cite it. Give the table.

## Adverse examples

- An efficiency near one carries an error bar near one.
- A smooth exclusion contour closes over failed fits, claiming exclusion that
  was never computed.
- A ratio band has constant width in every bin.
- Inverse femtobarns are labelled as inverse picobarns.

## Expected evidence and downstream effect

Per figure: PDF, PNG, caption and the numbers drawn. Falsifying contrast: the
contour replotted with failed points shown. Independent check: plotted values read
back from the data file match the result table. A display defect blocks the figure's
claim until fixed. A data defect returns to the step that produced it.

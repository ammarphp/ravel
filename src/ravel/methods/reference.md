# Comparing with a published result

## Scope

Use when a result is checked against a published one, with `recastrun.md` for the
selection and `inference.md` for the statistical model.

## Actions

- **Planner**: declare the targets before running: which published numbers, at
  which model points, with which error, and what difference counts as
  agreement. Name the points used to settle what the paper leaves open. Keep
  others aside for the end.
- Use the latest version and the errata, and check a data table against the
  paper: a wrong power, unit or bin width shows in the sum over the bins.
- Before you use a table of limits, check that the bands are nested and in the right
  order, that the limit changes smoothly along each axis, and that no two points share
  identical numbers. Set a point aside if it fails, say so, and do not calibrate on it.
- Compare like with like: expected with expected, same model point, order of the
  rate, luminosity, level (detector, particle, before or after photon radiation) and
  confidence level. A number read from a figure carries a reading error.
- First close the published numbers on themselves: the top row of the cutflow
  against rate times luminosity, events over efficiency and exposure against the
  rate, the bins against the total. If they do not close, find out what the sample
  contains before you compare anything else: a decay, a filter, an earlier cut.
  Write that definition down. Apply the event definition that explains it. Never
  apply the ratio as a factor. Report the numbers under both definitions.
- Follow the chain in order: rate, sample, each cut, yield per region,
  background, limit. Settle the first step that differs by more than its error
  before you go on. Compare cuts as ratios of consecutive rows, and give every
  step its error. Two steps wrong in opposite directions can agree at the
  end, and fail at the next model point.
- **Independent sources** differ in data, and preferably in method and authors. A
  review that quotes a paper, a world average that contains it and a simulation tuned
  to it all share its information. Say which claim each source supports, and name
  circular chains.
- Isolate a step by feeding it the published input. Run the limit code on the
  published yields first.
- Judge a difference by its own error. Results that share events or inputs
  should differ by less than their errors in quadrature. For a subset of the
  same data only the statistical variances subtract.
- Read the errors of the published table you compare with. Work out how far a
  perfect prediction would lie from it by those errors alone, and report your
  distance beside that number. A difference inside it is not a finding. If the
  table gives no errors, say so.
- Investigate in both directions: a difference larger than its error, an
  agreement much better than the errors allow, and an end result that agrees
  while a step does not. Check both alike.
- For a difference, list possible causes with the size, sign and pattern each
  would give. Test the cheapest first, then recompute what is left. Accept a
  change only if it is right in itself and acts as predicted.
- Do not tune. No factor, cut, smearing or scale is chosen because it brings
  the result closer. List every change made after the first comparison, and
  freeze the method before the points kept aside.

## A published figure or table to reproduce

Take it apart before you plan. Its data table, caption and the text around it say what
goes into it.

- **Axes**: the variable, its unit, linear or logarithmic, the range.
- **Each curve and band**: observed or expected, the confidence level, one or two standard
  deviations and of what: the data's fluctuation, or the theory error of the rate.
- **The points behind them.** All masses, couplings or bins of the data table belong to it, also
  those at its edge: a contour is closed and has its lower edge only if they are there. A
  contour is interpolated between the points: in which variable, and in its logarithm or not?
- **The model**: which particles, chiralities and flavours are summed, the masses and branching
  fractions held fixed, widths, the order and the table of the rate, energy and luminosity.
- **The fit**: regions, likelihood and its version, uncertainties on the signal, asymptotic
  formulae or toys.
- **Results of others** drawn in it, such as earlier limits, with the place they come from.

At the end compare item by item: the same axes and range, and for each curve its distance
along the whole of it. Say for each item that is missing why.

## Decline or stop when

- The published definition cannot be recovered. Compare at the last step that
  both sides share, and say so.
- The known causes are tested. Report what is left, with its size.

## Expected evidence and downstream effect

The targets with their date, the chain with ratios and errors, the causes
tested, and the points kept aside. Consumers: `recastrun.md`, `reporting.md`.

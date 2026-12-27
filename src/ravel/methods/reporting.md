# Stating a result

Provenance: adapted from JFC https://github.com/jfc-mit/jfc/blob/9eecb0e/src/methodology/03-phases.md, https://github.com/jfc-mit/jfc/blob/9eecb0e/src/methodology/05-artifacts.md,
https://github.com/jfc-mit/jfc/blob/9eecb0e/src/methodology/12-downscoping.md and https://github.com/jfc-mit/jfc/blob/9eecb0e/src/methodology/analysis-note.md: limitations, what limits a result, approaches given up. All other rules are RAVEL additions.

## Scope

Use for every number, interval, limit or significance that leaves the study.
Figures go to `plots.md`, the limit itself to `search.md`, comparison with a
published value to `reference.md`.

## Actions

- **Answer first**: the opening paragraph answers the question in the asker's words,
  with the number. Whoever stops there has the result. Then one table or figure, the
  method, the uncertainties and the limits. A check gets a sentence if it changes how far
  the number can be trusted. All others stay in the data files. Nobody outside knows the
  study's steps, gates, roles, folders or variable names. If the answer covers less
  than was asked, that first paragraph names what is left out, with its best known
  number and the direction in which it would move the answer.
- **Explain a difference** between two results for one quantity, ours or published:
  which definition, selection, data set or statistics is behind it, and how much of it
  that explains. If the cause is not known, say so.
- **Say the whole thing**: quantity, region, energy and mass; value, unit,
  uncertainties, confidence level; data and luminosity. Define the winner of a
  comparison where you announce it: which particles, threshold, axis or reference.
  If two rivals differ in one of these, compare them with the same one too.
  The same in a scan: an effect belongs to one parameter only if the compared points
  share all others. If they do not, the table shows what else differs.
- **Split the uncertainty**: statistical is the fit's error with every externally
  constrained nuisance parameter held at its best value. What only the data fix,
  such as a background rate from a sideband, stays free. Systematic is √(total² −
  statistical²). Give luminosity, theory and external inputs apart, with the values
  of the inputs, so that a reader can update them.
- Impacts of single sources do not add in quadrature to the total when the fit
  correlates them. Say so, or quote groups: fix a group, refit, subtract.
- Keep asymmetric errors asymmetric, and combine them through likelihoods.
- **Round once, at the end.** Means, differences and ratios come from unrounded
  values and correlated errors. A common rule: if the first three digits of the
  uncertainty are 100–354 keep two digits, 355–949 one, 950–999 round up to 1000 and
  keep two. End the value and each part of the error at the decimal place of the
  total. Files keep full precision.
- **Limit**: on what (rate, rate × branching ratio, or also × acceptance ×
  efficiency), observed and expected with bands, the method, one- or two-sided, the
  model assumed. If a rule weakened the limit after a downward fluctuation, show the
  raw curve too. "Excluded" holds for that model and those couplings only.
- **Significance**: local, and global with the range if one was scanned, observed
  and expected. A p-value is the chance of such data if the background is right, not
  the chance that the background is right.
- **Agreement**: chi2, degrees of freedom and p-value with the full covariance,
  and how large a difference the test could have seen.
- **Trace**: every number in text, table, caption and figure comes from a file
  of the final run. After a rerun, search for the old values. Sentences are traced
  too: the program that has the numbers decides "they agree" or "the largest is".
  When a reviewer withdraws a number or a sentence, make the file again. Report,
  paper and decision give the same headline.
- **Rerun**: readers run the program again. Write a fixed seed into it for each
  program it calls (a Delphes card without `set RandomSeed 1` draws a new one
  every time), and fixed numbers of events and draws: a program that asks the
  clock how many it can make gives other results on every machine. Name every
  file it needs as an input and use no path of your own session. Another
  processor still gives other events: write each uncertainty.
- Put each assumption, each thing not done and each change made after seeing the
  data beside the number it affects. Give every choice the sources leave open in
  one table, with the result under each reading.
- **A limitation is what stays after an attempt.** First try the cheapest thing that
  could remove it: a second generator at particle level, a control sample, the table
  in the cited paper. Then say what you tried, why it failed and how far the answer
  could move. What nobody tried is a gap. Call it one.
- **Was it measured?** If the uncertainty covers every value that theory and earlier
  results allow, or a step on the way gave an impossible number beyond its error (a
  negative width, an efficiency above one), these data alone do not determine the
  quantity. Say so, and why. Give the value and its uncertainty all the same: a weaker
  independent measurement still counts in a combination.
- **What limits it**: say whether the event count or one source dominates the
  uncertainty, and what would reduce it: more data, a calibration, another simulation.
  Where the request leaves comparisons open, set the uncertainty beside that of the
  best published result. If yours is several times larger because of the method, try
  the better method first.
- **An approach given up** after it was built and tested gets a sentence with the
  number that decided, and its figure if there is one.

## Decline or stop when

- A number has no file behind it, or two places give it differently: one is wrong.
  Compute it again from the file, or leave it out and say so.

## Adverse examples

- A report opens with "Gates passed, status: see ready flag" and lists forty checks. The
  answer to the question stands on its third page.
- Two values, 1.449 and 1.351, are rounded to 1.4 and reported as equal.

## Expected evidence and downstream effect

One table of final results: file, entry, full precision, rounded form. A
reviewer recomputes one split and one ratio. A mismatch holds the report.

# Running and checking a recast

Provenance: adapted from JFC https://github.com/jfc-mit/jfc/blob/9eecb0e/src/methodology/02-inputs.md and
https://github.com/jfc-mit/jfc/blob/9eecb0e/src/methodology/01-principles.md.
A tool named here may not be installed. The software page says what is.

## Scope

Use when a step runs a published search on events, checks it against the paper or turns its
yields into a limit. Which search, which signal and what may be combined: `recast.md`.
Setting a limit in general goes to `search.md`, the trust in a fit to `inference.md`.

## Definitions

- **Supplied results**: published yields, backgrounds, covariances,
  efficiency maps or likelihoods.
- **Native run**: a tool executed with its own analysis code, configuration
  and version, producing its own output.
- **Custom cuts**: a re-implementation. It is a new analysis until it
  reproduces a published cutflow.
- **Fast or full simulation**: how the experiment made its signal events, "not said" if the
  paper is silent. Its cut table then holds the efficiencies of that simulation, its yields
  those of the data.

## Against the paper, cut by cut

- **Producer**: prefer a validated native analysis to custom cuts. Record the
  exact command, tool version, analysis identifier, detector card, inputs
  and the unedited native output. Never present an unrun tool's expected
  output as obtained. When a rougher route stands in for a step that failed or
  that the simulation cannot do, say so in the first lines of the report and
  beside its number in result.json. "Validated" is the author's word: compare public code with the
  paper cut by cut, and list the differences, before you prefer it. Take each cut
  from the table or text that defines it, not from the abstract or a caption, with
  every condition it holds: both ends of a window, each object it applies to, and
  the "if" of a conditional cut.
- First divide the top row of the published cutflow by rate times luminosity.
  Without a cutflow, close the published numbers as `reference.md` says. If the
  ratio is not one, find out what the sample contains before you compare
  anything else. Write that definition down and apply it to the events. Never
  apply the ratio as a factor. Report the numbers under both definitions. If the
  ratio changes from one signal point to the next, the first row already holds a
  filter or a veto: take the efficiency as the final yield over the rate in which the
  limit is quoted, and use the rows only as ratios.
- Then compare step by step, as ratios of consecutive rows: a total can agree
  while two steps are wrong in opposite directions. Write the table from the
  published side: one line for every published row and for every cut the text
  names, of the same production process, with its counterpart in the code. A line
  without one is a cut that the code leaves out. Apply it to your events, or give
  its factor beside the limit. A cut that only the code has gets a line too. Find out what each percentage is
  a share of: categories at the end are often shares of the final selection. A repeat
  makes the same table: the first row where the two part names a cut or a weight that
  one of them read differently.
- **Lay the routine's cuts beside the paper's table of regions, one by one, before you
  explain an excess with the detector.** A public routine can ask for one jet fewer than
  the paper in a single region: that alone gave 1.5 times too many events. Then make the
  cut yourself on the variables that the routine writes out, and leave its own count of
  that region aside.
- **A difference that stays once its step is known** is mostly detector loss. Public
  code on generated events gives the acceptance. The paper's efficiency is still
  missing: near one for jets alone, about one half with b jets or soft leptons. Run
  published benchmarks of the same topology through your own chain and scale every
  region of the new signal by published over own yield. Their leptons and jets must be
  as hard as those of the new signal: a factor from hard leptons says nothing about soft
  ones near a threshold. Take two or more where they
  exist, because the collaboration's own sample carries a statistical error too. Do it
  in each region that enters the limit. What the factor misses on another benchmark is
  its uncertainty: expect 15 to 25%. Give the limit with and without it. Where the
  tested model is itself published, its acceptance times efficiency gives the limit,
  and your own events show how well the chain stands in for models that are not.
- **Look at the factors before you scale with them.** On perfect objects, published
  over own yield normally lies below one and differs by less than a factor of two
  between well-measured regions of one signal. The exceptions are regions that events
  enter because something was missed or mistaken: fewer b tags or leptons than the
  signal has, tags of charm or light jets, missing momentum from mismeasured jets.
  There perfect objects give too little or nothing: apply the efficiencies first
  (`detected`), and do not scale. Any other factor clearly above one, or a larger
  jump, points to an error in your selection or in the normalization (branching
  fractions, filters), and scaling would hide it. Find it in the cutflow first.
- **No benchmark of the same topology, or a second route:** give the generated objects
  the published efficiencies before any selection runs on them. This holds for every
  experiment and every routine. The paper at hand names the working point and its
  level, for simulated top pairs as a whole; the performance paper of the experiment
  gives the shape against momentum. Never carry a number quoted at one low momentum to
  high momentum. The command `detected` does it for ATLAS and CMS:
  `slimMaker --input-files e.hepmc -o slim.root`, then `detected slim.root det.root`,
  with `--experiment CMS` or `--btag NAME=b,c,light` as the paper says. For ATLAS, NAME
  is one of 85, 80, 77, 70 and 60. **Data of 2015 and 2016 alone (up to 36/fb), or a paper
  that names DL1 without r**: `--dl1` (`Step(dl1=True)`), or 1.4 times too many b jets of
  1 TeV pass. MV2c10 in the data of 2015 to 2018 is right without it.
  SimpleAnalysis reads the result. Add `--event e.hepmc` wherever the paper vetoes isolated
  tracks or a further lepton. **A program of your own writes no efficiency for leptons,
  photons, tags or tracks**: it makes one call an event, `Step` of `detected`, on what your
  own detector step gives, a Delphes file too. The software page has the five lines. One
  random number per jet decides all its working points and its `jet_score`, the order by tag
  (`selection.md`). Into a Delphes card
  `tag-card.py` writes the tags in the same way (software page), never a flat number. In
  Rivet, CheckMATE or HackAnalysis put the same numbers into the smearing functions. The
  trigger, false leptons and photons, and any cut the routine leaves out are not in it:
  put in what is published of them. Never leave out the trigger where
  leptons fire it: even at high momentum it costs 5 to 15% of lepton pairs and 15 to 30%
  of single muons (`trigger.md`). For what is left and nothing published tests, assume 30% on the yield, 45%
  in regions sorted by the number of b jets, and 20% for each hard photon, and call it
  an assumption.
- Multiply your own acceptance by a published efficiency only in a region where it
  reproduces the published acceptance.
- "Validated" code, the experiment's own public routine included, can be looser than the
  paper. Compare with the text its efficiencies for b jets and leptons, the
  identification and isolation it asks for, and the distance within which it drops a
  lepton beside a jet. The published efficiency holds the difference, and no detector
  program can know it. It counts most where fast top quarks give the leptons: a third of
  them lies within 0.4 of a jet. Where the code keeps what the paper drops, count these
  leptons out. The published cut table shows whether their events then belong to the
  regions without a lepton or to none; show it beside your own, before and after.
- A search that asks for exactly two leptons often counts loose ones too: its cut table
  then has a row for two leptons before the row for signal leptons. A third from a b or c
  hadron then costs 3 to 5% of the events with two top quarks and 1% of others; multiply
  by that. If only isolated ones above 20 GeV count, it is below 1%. A routine sees such a
  lepton only if `detected` had `--event`: then do not multiply.
- Leptons from taus start beside the beam, and a cut on the impact parameter loses many of
  them: with ATLAS's usual cuts, between 20 and 80 GeV, 3 to 5 muons in ten and 1 to 3
  electrons in ten. That is 3 to 6% of the pairs from W bosons, and about half of a signal
  whose two leptons both come from taus. `detected` does this, for CMS with its usual cut at
  four errors. In a selection of your own, ask for the word it sets.
- Read one known point of a supplied efficiency map first. Check what its axes
  mean, their units and their edges against the published one. If that stays open,
  say so and give the spread.
- A truth-level analysis (`rivet.md`) needs a stated detector treatment: none for
  unfolded measurements, published efficiencies, or a parametric detector
  (`detector.md`).
- A generic Delphes card is a model assumption until checked against
  published performance. Its formulas are not what it delivers: isolation and
  the order of its overlap removal (the first list of `UniqueObjectFinder`
  keeps a shared deposit) lose more. Measure each object's efficiency on your
  own events, reconstructed and matched to its true particle over the true
  ones in acceptance, against momentum, beside the paper's curve. Enter each
  efficiency once, the trigger's too: a card efficiency that already holds
  identification is not multiplied by the paper's.
- Carry the original limitations forward: validity range, signal-shape
  assumptions, unreproducible regions, published caveats.
- When a step differs from the publication, follow `reference.md`.

## What the programs do without telling you

- **Every program has its own list of invisible codes**: SimpleAnalysis, Rivet, CheckMATE,
  the detector card, single recast codes. If your model has a new stable particle, send a few
  hundred events with known missing momentum through each program that you use, and compare.
  In one public routine new stable particles counted as visible, and no event passed.
- **SimpleAnalysis on HepMC** reads HepMC2 text (IO_GenEvent) only. Given HepMC3
  it ends normally having read nothing, with only a warning: write HepMC2 with
  pyhepmc. It skips events of zero weight and drops the last event of a file
  with no final newline (RAVEL's mapyde adds one). In the `All` row of its text
  output, acceptance and err are the sum of weights and of their squares; other
  rows are fractions of that sum, and their err is not the error of the fraction
  (`normalization.md`). Compare the `All` row and one preselection count with
  your own. It counts only neutrinos and the code 1000022 as invisible. `detected`
  puts gravitinos, sneutrinos and heavier neutralinos back. Any other code loses its
  missing momentum, and one outside the supersymmetric codes becomes a jet
  (`detector.md`): rename it first.
- The truth objects of SimpleAnalysis come from the event record. A lepton whose mother is not a
  W, Z, Higgs, top or new particle has no identification or isolation and is
  also clustered into the jets, where overlap removal can delete a prompt lepton
  beside it. So the record must keep the parents of the leptons. If you write it with
  pyhepmc's `from_hepevt`, hand over the daughters: it reads two mothers as a whole
  range of entries, and every third lepton then lost its W.
- **A routine in MadAnalysis can weight the events for you**: some multiply every weight by
  an efficiency of the paper, one of them by 0.95 before its first counter. The number of
  events in its files does not hold that factor, and a ratio to the first counter, as in
  MadAnalysis' own limit, cancels it. In Python, `from ravel.evidence import counters`:
  `counters("OUT/Output/SAF/sig", generated=SUM)` gives the sums of weights over all that was
  generated. Its first row shows such a factor: do not put it in again.
- **The rate of a HepMC sample in mapyde**: first find out what one event weight
  means. For one sample with a known cross section set `analysis.XSoverride`
  (pb): RAVEL's mapyde spreads XSoverride × kfactor (1 if unset) over the signed
  weight sum of all events read, so give it the whole generated sample, with
  branching fraction and filter efficiency in once. `sa2json --scale S` takes
  priority (`--scale 1` for weights already in pb). With neither, the scale is
  kfactor / [madgraph] nevents, right only if each weight is the full cross
  section.

## From the yields to the limit

- **The usual formula can be far off, also with a perfect likelihood.** CLs from the
  asymptotic formula and from simulated experiments part when the region that decides
  expects few events, or when many uncertainties can only raise its background. In one
  recast of ours with a published full likelihood the formula gave 343 GeV and experiments
  290 ± 20 GeV; at 300 GeV CLs was 0.018 and 0.064 ± 0.010. The collaboration's own signals
  in the same likelihood gave the formula's value too, so the signal was not the cause.
- So run simulated experiments at the mass where the formula puts the edge and at one point
  on the weaker side, whenever the best region expects fewer than about ten events or its
  background is known worse than its own counting error. 2,000 with and 2,000 without signal
  give CLs near 0.05 to about ±0.01. Compare with the paper by the method that the paper
  used, and give your own claim by the experiments if the two differ.
- pyhf looks for the limit only up to the bound of its signal strength, 10 unless you raise
  it: a weak point then seems to have no limit. pyhf 0.7.6 with numpy 2 stops in the expected
  band from simulated experiments: take the quantiles from the test statistics yourself.
- **How far the edge moves follows from the slope of the rate.** The edge itself, the mass at
  which the limit passes 1, comes from `ravel.likelihood.crossing`. If the rate halves in D and
  the limit on it is flat, a factor f moves the edge by D log₂ f. For a pair of weak fermions
  at 13 TeV D is about 80 GeV at a mass of 500 GeV and 120 GeV at 1 TeV: there 5% is 8 GeV
  and a factor of 1.5 is 70 GeV. A small step in mass hides a large one in the rate, so give
  both, and set the tolerance on an edge by this rule: at 1 TeV one of 40 GeV lets a rate
  pass that is wrong by a quarter.
- Use the best published statistics, in this order: full likelihood, yields with
  a covariance, yields alone. Say which one.
- **Full likelihood**: first reproduce the paper's own limit or CLs at one point
  it quotes. Then put in the new signal in every region, control regions
  included, with its own errors. Run `ravel.likelihood.careful()` before pyhf
  fits it: on a large likelihood the default minimizer can stand still and
  report success, and the limit is then wrong without a warning.
- **Check the assembled likelihood before fitting.** Sum each signal channel a
  second time from the selected event weights and match by channel name: file
  and fitter may order channels differently. A weighted region branch marks
  membership by being nonzero, so keeping only positive values loses negative
  events. Find the reason for a negative net prediction; never clip it.
- **Signal errors.** mapyde's patch gives the signal a `normfactor` alone,
  without its simulation statistics. For a fixed scale c the yield is c Σw and
  its error |c| √Σw². Samples sharing one pyhf `staterror` name have their errors
  added in quadrature and are scaled together: give separately generated signal
  and background their own names, and check that at signal strength zero the
  background's constraint is unchanged. pyhf fixes a `staterror` whose nominal
  is not positive, so look at the fitted parameters. A signal that the patch
  leaves out of a control region is not thereby zero there.
- **Covariance or simplified likelihood**: it describes the background only, with
  Gaussian errors unless third moments are given, and it neglects signal errors.
  Check whether it is before or after the fit and whether it already holds the
  counting error. A background that was fitted to the signal bins too has absorbed part of
  any signal there: take the fit to the control regions alone if the paper gives it. Add the
  error of the simulated signal yourself, and to the signal: it grows with the signal strength.
  Added to the covariance of the background it stays when there is no signal, and the
  background changes from mass to mass. In one recast that made the observed limits 2 to 28% too strong. spey
  (`in-env checkmate python`) fits yields with a covariance and takes the error of the signal as
  `modifiers` of type `shape`. Its expected fits fail at single strengths: go through `upper_limit`.
- **Signal in the control regions** raises the background that they predict. With a full
  likelihood it goes into every region; with yields alone, say how much of it lies there.
- **All bins of the search enter its limit.** Where they come in blocks, channels or
  periods, join them as the paper does. The best block alone is another analysis, with
  part of the data, and its observed limit can lie 100 GeV away from the search's own.
- **Too few signal events make a limit from many bins too strong, not only
  uncertain.** The noise of every bin counts as sensitivity, all the more where a systematic
  error takes up the smooth signal and leaves its noise. Before a grid runs, and again on the
  final yields, run `python3 -m ravel.checks signal` on what enters the limit: yields, or a
  likelihood of pyhf with `--patch` for the signal. Choose the number of events, or slices where
  the limit comes from, by the number that it gives for a shift below 3%. Before you compare your
  limit with a published one, ask it about both signals: the published patch holds its statistical
  errors. Resampling shows the spread and never this
  shift, and a second calculation with as few events agrees on the wrong limit. If
  a routine puts each event into one data period at random, use every event in
  every period and scale by luminosity. Then run the check on each period by itself and
  go by the largest share, because all hold the same noise. Bins without a background
  it cannot judge: it names them with their share of the signal, and they stay in the fit.
- **Take the parton distributions and the order of the published signal.** If you
  cannot, compute the rate both ways at the lowest and the highest mass and give
  the ratio beside the limit. It changes with mass, so agreement at one mass says
  nothing about another.
- **Yields alone**: at each point use the one region with the best **expected**
  limit. Choosing by the observed limit claims too much. Never multiply regions
  whose correlation is unknown. If the paper also gives the error of the total, and both are
  from before any fit to these bins, compare it with the bin errors in quadrature: a larger
  total shows how strongly the bins move together. Use that correlation, and show the limit
  with none and with full.
- **Which fit gave the background?** If it included the signal region, its errors are
  already reduced by the data you test against, and your limit can come out too strong
  by as much as three. Use the prediction from the control regions alone if it is
  published. Otherwise `ravel.likelihood.refit` makes the paper's fit again, from the published
  spectrum with its control regions, the errors as they were before the fit, and the rates that
  float in it. Give it the published signal points beside yours, and show the ratio to their
  published expected limits, and the range from what you assumed, beside your result. If two
  ways to treat the errors are possible, use the one that gives the published expected limits
  back, show the other beside it, and call a point excluded only if both exclude it.
- **Published spectrum with a fitted background**: refit the function together with
  the signal (`curves` of the same program, with the paper's spurious signal as `mimic`).
  Holding the published curve fixed makes the limit too strong. Test at
  three published masses, expected limits first. A signal drawn in the
  figure, divided by its stated rate, is a template you can use before simulating.

## Decline or stop when

- Custom cuts cannot be checked against any cutflow, acceptance or yield. Report
  an approximation, not a recast.
- No event of the new signal passes. That says that this search does not test the model, not
  that the model survives a test. Look for another search.

## Adverse examples

- An efficiency map for one decay topology is applied to another.
- A search is recast with an unvalidated truth-level routine.
- Custom cuts match the total yield while steps disagree: compensating
  errors.

## Expected evidence and downstream effect

The run record and a step-by-step cutflow against published signal
points. Falsifying contrast: a point the recast fails to reproduce
within its stated uncertainty. Independent check: two paths agree, such as
native versus custom cuts, or supplied maps versus simulation. A diverging
step returns to `selection.md` or `detector.md`. Published backgrounds and
covariance go to `search.md`.

- A published simulated yield with a statistical error has an effective event
  count of (value/error)². Combine it with your own sample's count before you
  call a step a disagreement or a recast validated. If the error includes
  systematic terms, or the count is below about ten, the formula does not
  hold: say what precision the comparison really has.
- **Reach test** for a search: put your signal beside the published background
  and data and compute your limit on the signal rate at the point where the
  published exclusion ends; it should come out near the model rate. Compare like with like: the same
  masses, both of them where two are free, the same regions, signal rate and way to set the
  limit. One region against the published combination tests nothing. If one
  region dominates, a simple count agrees to about 40%, and a factor of two
  means an error in rate, acceptance or sample. If the search fits a shape or
  combines regions, the count can miss by a factor of two or more either way: weaker
  because it drops the shape, stronger if the background errors come from a fit to
  the signal region. Compare region by region, and always in rate, not in mass.

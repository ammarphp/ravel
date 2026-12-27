# Recast and reinterpretation

Provenance: adapted from JFC https://github.com/jfc-mit/jfc/blob/9eecb0e/src/methodology/02-inputs.md and
https://github.com/jfc-mit/jfc/blob/9eecb0e/src/methodology/01-principles.md.
A tool named here may not be installed. The software page says what is.

This guide is for choosing and planning. `recastrun.md` is for the work itself: running a
search on your events, checking it against the paper, and getting from yields to a limit.
A step that recasts names both.

## Scope

Use when a published analysis is applied to a new model or reproduced, with
Rivet, Delphes, SimpleAnalysis or custom cuts.

- **Planner**: `find-analysis` with the number of the paper lists the routines here,
  `public-NUMBER.md` the authors' own programs, tables and settings. Simulate the
  signal and run that code. Where the authors published only a part, such as one
  variable, your program follows that part and names its file and line. Name `detector.md`,
  `selection.md` and `toolchain.md` in the methods of every step that simulates events
  or applies cuts: their checks are not repeated here or in `recastrun.md`.
- Put every published row of the cutflow and every region into the repeat's fields, so
  that the second author's table is compared with the first row by row.
- A published efficiency map suits the second calculation, which then shares no events
  with the first, where its assumptions cover the model's topology and kinematics. It
  gives final yields and no rows of a cutflow, so compare only the regions. It does not
  take the place of your own events in the first.

## Which claim is at stake?

A yield or distribution is checked in its generated population, normalization,
detector response and selection. A limit from combined regions cannot by itself
validate one region's efficiency. The reach test in `recastrun.md` belongs to a
claim about search sensitivity.

## Do LHC data exclude a model, and how far?

Answer with a recast, also when nobody asks for one by name, and also when the person
wants a plot or a summary of the searches that are sensitive to a model: your own
signal events through the selection of a search, its published yields or likelihood,
and your own limits at 95% confidence (CLs), observed and expected. Published limits
are what the recast is checked against, and they stand beside it in the answer. They
are enough alone only when the person says so.

1. **Write down the signal**: every process that makes the new particles, every decay, and
   how many events of each there are over the whole range asked (next section). This says
   which final states matter, where the range can end at most, and what to simulate.
2. **Look for searches by final state**, not only by the model's name. Write down what
   the detector sees of this model: jets, leptons, photons, b-jets, missing momentum and
   where it points, masses, decay lengths. Run `find-analysis` with these words, and
   with the numbers of the papers you know. A search made for another model with the
   same final state counts. So does a measurement: `contur` tests most of Rivet's at
   once, and its list names them. List every table of a search's HEPData record, the
   additional ones too: they can hold limits on a model that title and abstract never
   name.
3. **Choose** the searches with the best expected reach over the range asked, with a routine or without one:
   `agentrivet` drafts a missing one. The
   published expected limits show it, or a few thousand events through every routine
   that fits. A routine fits if its search looks for a signal like yours. Compare before you
   run it: how the particles are made (a resonance, a pair, an exchange in the t-channel),
   the final state, the trigger, and the variable in which the signal stands out. If it
   selects something else, its limit says little about your model, however easily it
   runs. Then change a copy of the routine cut by cut (`rivet.md`), or write the
   selection of the search that fits yourself from its paper, and put a signal that the
   paper quotes through it first. Set a search aside by a number, not by a word: its limit, times the
   branching fraction that it assumed over yours, is a first limit on your model if the
   events look alike. A decay of 0.2% in a very sensitive search can still be the best.
   The section on kinds of search says what can be done with a search that has no
   routine. If the software page lists SModelS and it holds the topology, it tests one
   model point (masses, cross sections, branching ratios) against many searches in
   seconds and shows where the edge lies. "Not excluded" means there only that no
   published simplified result excludes it: read its list of untested topologies. Never
   use it in both calculations of one step.
4. **Recast.** First a signal point that the paper itself quotes: the chain has to give
   the published yield or limit there. Then your model over the whole range asked,
   with more points where the answer turns. If two masses are free, scan the plane in
   which the search draws its own limit (`scans.md`), coarsely at first, also when the
   question names a single point: a point alone does not show how close the edge is.
   If the software page lists mapyde, it runs the whole chain, from a model point to a
   limit, from one settings file.
5. **Set the published limits beside it.** Where a search limits rate times branching
   fraction for this decay, calculate your model's rate and compare over mass and
   coupling. Such a limit, and the contour drawn from it, belong to the signals of its
   paper: their rate, couplings, width, spin and shower. For a wide particle the shape of the
   accepted events changes too, so the rate alone does not carry the limit over. Its ratio to
   the rate of another model is a result of yours: a table or figure shows it apart, under
   its own name, and never as that experiment's exclusion. Where the model is the paper's own,
   show at one tested mass two limits on the rate side by side, with the same likelihood and
   the same signal rate: from your own events, and from the published efficiency. A
   search enters in this way alone only when none of its regions can be recast: a tagger
   or a trained selection in one of them says nothing about the others. Say for each
   part of the range which result excludes it, and whether recast and published limit
   agree where both exist.
6. **Show it** in two figures. The published histogram of the region that decides, with
   its data and background from the search's tables and your signal on top, in the
   same bins, range and scale. And the limit over the plane or the mass: your contour,
   observed and expected, with the published one on the same axes, drawn like the
   paper's own figure. Name the paper and the figure in both captions.
7. **Where no search reaches, extend one.** A range that the published results leave
   open does not end the answer. Take the search that comes closest and run your own
   events there through its routine or its cuts, with the one change that reaches the
   range: a lower threshold, a new bin, a jet for the signal to recoil against. The
   published background holds for the published selection only. For the events that your
   change lets in, simulate it, and check and scale the simulation where a prediction
   exists. If the search publishes a limit on another signal at that mass, put that
   signal through your calculation first: the ratio to its published limit corrects
   yours if both signals fill the bins alike, with objects of the same kind and
   momentum. If not, it shows how far off you can be. Where the published signal has
   other masses, take the point whose visible particle has the same energy in the rest
   frame of its parent, (M² - m²)/2M beside one invisible particle, (M² + w² - m²)/2M if
   the visible one weighs w, and not the one with the same mass or mass difference. On the
   published grids for squarks and for charginos that decay to a W, with the parent up to
   1.6 times heavier or lighter, half of such points had the wanted acceptance within 5 to
   10% and nine in ten within 17 to 27%. With the same mass difference half were off by 15
   to 60%, and some by a factor of 2. Sleptons below 350 GeV under a hard cut on MT2 follow
   neither rule: nine in ten within a factor of about 1.5.
   Say where the limit would lie, and mark it as this study's estimate, apart from the
   published limits.

One search without public code is no reason to leave the recast out. Another search may
have the same final state, and your own cuts will do where a published cutflow,
acceptance or yield can check them. "No recast" stands only after steps 2 and 3, with
the reason for each search considered.

For a limit that is only read from a paper, the cutflow, the reach test, signal
injection and toys fall away. The check of your rate stays. Injection and toys belong
where you fit.

## From the model to the signal

- **All processes.** One line for each way to make a new particle: pairs, two different
  members of a multiplet, one alone through its new coupling, exchange, a resonance. Members
  of a weak multiplet are made mostly in unlike pairs, a charged one with a neutral one.
  Give each its rate over the range and the power of the coupling that it follows.
- **All decays.** One line for each decay with its branching fraction over the range, and the
  mass where a channel opens. Two decays with B and 1−B give three final states, B²,
  2B(1−B) and (1−B)². Follow each to leptons, b-jets, photons and missing momentum. Say
  which lines you leave out, and how many events they would add.
- **Count before you simulate**: rate × luminosity × branching fractions, for each final
  state, over the range. A search without any background needs three expected events after
  all its cuts to exclude (e⁻³ = 5%), every real one needs more. Where fewer than three are
  left before any cut, nothing excludes, and no simulation is needed to say so. With an
  acceptance of a few percent to a third, the count shows where the edge can lie.
- **Same colour, weak charge and spin, same rate.** Published rates then serve a particle of
  another name, as long as nothing else makes it:

| New particle | Take the rate of |
|---|---|
| scalar with the colour of a quark | one top squark, all others too heavy |
| fermion with the colour of a quark | a heavy quark, from a program for top pairs at that mass: 5 to 10 times the scalar's (arXiv:1607.02050) |
| fermion with the colour of a gluon | a gluino, squarks too heavy; twice that if it differs from its antiparticle |
| charged scalar without weak isospin | a right-handed slepton |
| weak doublet of heavy leptons | higgsinos of equal mass, all pairs together |
| weak triplet of heavy leptons | winos |

- Selection efficiencies carry over less far than rates. A scalar and a fermion that decay
  alike agree within 5% where the mass difference is large and within 10 to 15% where it is
  small, at most 5% in the mass limit (arXiv:1607.02050). Another decay needs its own events.
- **Several processes in one region.** Each has its own efficiency, and they can differ by
  more than ten. A total rate that agrees with the paper at one mass says nothing about the
  parts. Compare every process by itself. If the paper gives only the total, compare how it
  falls with mass: exchange falls like M⁻⁴ at high mass, pairs of heavy particles much faster.
  And find out whether the published sample was made process by process or all at once with
  extra jets, which already holds the heavy particles that are made and decay (`generation.md`).
- **An excluded range has two ends.** At low mass the particles are soft and fail triggers,
  and the published lines often begin above the true edge. Look there for older data at lower
  energy, for searches with one radiated jet and for LEP, which reaches charged particles up to
  about 100 GeV. Low masses need the larger samples, because few events pass. Give the lower
  end the same care as the upper one, or say that it is open.

## What can be done with each kind of search

| The search | What you can do |
|---|---|
| counts events, and a routine is on the software page | run it |
| counts events, without a routine | The recast is yours to make. `agentrivet NUMBER FOLDER` drafts the routine with the losses of the detector and holds it against the authors' own cut table, before any limit (`rivet.md`). The second calculation selects by itself: the paper's cuts on your own events with its efficiency tables or maps. Then a CLs fit to its data and background in every bin. A published cutflow, acceptance, yield or limit for any signal checks both. A missing routine is no reason to stop at the published limit, nor to take a weaker search that has one |
| cuts on a trained network or on boosted trees | First see whether the same paper also gives regions with plain cuts, with data and background in bins and efficiencies made for recasts. Then recast those as in the row above: they reach less far, so the published limit stands beside them. Next look on HEPData and in SimpleAnalysis for the network itself. Use it only when the published distribution of its score or a cutflow comes out for a benchmark. If one input is the score of a tagger, expect trouble: for one such search every public version missed the published cutflow and score (arXiv:2312.14575). Without the file: an efficiency table or stand-in network of the search, the published limit of the nearest signal (step 5), or simpler cuts of your own, named as such |
| learns from the data itself | no recast: the training would have to be done again with data. Its published limits only |
| fits a smooth curve to a mass spectrum | Compare rate × acceptance with the published limit on a peak of any origin. Apply the acceptance cuts to your events, keep masses from 0.8 to 1.2 of the peak, take the mean of what is left and the next larger width in the table, σ = 0.4 M/5 for a narrow signal (arXiv:1407.1376). Read whether that table is made for particle level: then do not smear (arXiv:1703.09127), else smear first. Or fit the curve again with your signal (below) |
| selects displaced or delayed objects | its published efficiency against decay position and momentum, or the programs that hold it (`longlived.md`) |
| is a measurement of a cross section | One measurement by itself: its Rivet routine, the covariance of its data and `ravel.likelihood.measured`, with the interference and a correction factor for each part of the rate. Many at once: `contur`. Where no Standard Model prediction enters, it takes the data as background: that is an expected limit, a real exclusion only where the confidence is high (arXiv:2102.04377). Ask it to use predictions where it has them |
| gives simplified limits or efficiency maps only | SModelS or a product of rate, branching fraction and efficiency, where the topology is the same |

## Which searches may be combined

- Regions of one search as the paper combines them. Two searches of one experiment only if
  no event can be in both, by their cuts or by count: send the same signal events through
  both and combine where the shared part stays below 1% (arXiv:2209.00025). Otherwise take
  the one with the better expected limit at that point. ATLAS and CMS have separate data:
  their likelihoods multiply, with the error of the signal rate in common. Choose the
  combination by expected limits, before you look at the observed ones.
- **Never call the outer edge of many observed limits a 95% limit.** Each search excludes a
  true model in up to 5% of cases, ten independent ones together in up to 40%. Draw the
  lines side by side, and give the claim from the one with the best expected limit or from a
  combination.

## What goes wrong most often

Of twelve recasts of ours with own events, each compared with the published result at the
end, seven agreed and five came out too strong. Check these causes on one point, before the
main production. The table or `recastrun.md` says what to do.

| Cause | What it did |
|---|---|
| too few signal events for a limit from many bins | the limit on a mass near 2 TeV came out 280 to 470 GeV too high |
| the routine's efficiency for b-jets was not the paper's (85 and 77%) | the limit on the rate 36% too strong |
| a slice generated from 450 GeV for a selection from 700 GeV | a fifth of the events missing above the cut: extra jets move events across. Show that the yield does not change with a lower slice |
| signal errors left out where the spectrum is compressed | limits 16 to 21% too strong |
| the usual formula where experiments were needed | 343 instead of 290 GeV |
| a straight line drawn between published points near the tip of an exclusion | 19 GeV too low. Interpolate the logarithm of the limit (`scans.md`) |
| the paper's veto was missing in the public routine | seen only in the comparison cut by cut |
| the public routine asked for 9 jets, the paper for 10 | 1.5 times too many events in that region |
| the trigger was left out | 1.05 to 1.2 times too many events with two leptons |
| a selection that is stated for one object was applied to another | the two calculations differed by two |

## Before you lean on a published table

Tables on HEPData and in papers hold errors: swapped columns, one signal with the event
numbers of its neighbour. Before a table decides anything, look whether

- the expected lines stand in order at every mass: −2σ, −1σ, median, +1σ, +2σ;
- every column runs smoothly in mass, and a point off the curve is not its neighbour's value;
- the published limit on the rate times luminosity times efficiency, the number of events that
  the search excludes, is smooth and not below three;
- figure, table and text give the same number.

Do not repair an entry silently. Name it, say what shows that it is wrong, and give the
answer with and without it.

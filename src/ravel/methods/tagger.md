# Training and using a tagger

**Four programs are installed for this. Start from them and do not write your own.** They lie
in `$TOOLS/ml/proof` and hold published networks with the training recipes of their papers.
Run them as they are, call their functions, or copy one and change what your study needs.

| Step | Command | What it gives |
|---|---|---|
| Jets | `in-env ml python $TOOLS/ml/proof/table.py make plan.json jets.h5` | one table from Delphes, HepMC or public files: particles, some 45 quantities of each jet, label by decay products, weights, training, validation and test by hard event. It names leaks |
| Cut | `in-env ml python $TOOLS/ml/proof/judge.py jets.h5` | the best selection on one and on two quantities for every signal: the rival |
| Train | `in-env ml-gpu python $TOOLS/ml/proof/fit.py train jets.h5 --method trees,particlenet -o models` | the time first, then saved models in `models/METHOD/start-N`: `trees`, `pfn`, `lite`, `particlenet`, `transformer`, `lorentz`. Without a card `--method trees,lite` |
| Enough? | `in-env ml-gpu python $TOOLS/ml/proof/curve.py jets.h5 --methods trees,pfn --wish 500000 -o curve` | what more jets would bring |
| Worth | `in-env ml-gpu python $TOOLS/ml/proof/judge.py jets.h5 --models models --second other.h5` | each model, and trees and network together, against the cuts, for every signal alone, with paired errors; which is best on validation jets; the gain of the expected limit (`--events`); the change with another shower |
| Apply | `in-env ml python $TOOLS/ml/proof/fit.py score models/trees/start-1,models/lite/start-1 recorded.h5 -o scores.h5` | for every jet, also of recorded events, the mean score of one or several models, larger for signal (log-odds, of either sign); `event % 10**10` is the event's place in its file |

`-h` prints the form of `plan.json`, every option and the fields of the result files. Without a
graphics card use `in-env ml` throughout. Train and judge `trees` first, a network meanwhile. The
first four steps take less than an hour for 100,000 jets, so do them in one recorded run, before
anything larger is planned.
Recorded events go through the same `table.py` with a plan of their own. The programs do not make
events, search for the best settings or compute the limit.

- **The environment** is `in-env ml python`, on a graphics card `in-env ml-gpu python`: PyTorch,
  PyTorch Geometric, scikit-learn, XGBoost, LightGBM, ONNX, uproot.
- **Clustering and substructure of your own**: `import fastjet` (clustering, soft drop, Lund
  declusterings, energy correlators) and `import energyflow` (energy flow polynomials, distances
  between events) work there.
- **Saving and loading**: `fit.py` puts weights, inputs, scaling and samples of each model into one
  folder; `fit.score(folder, rows)` loads it in any later program and gives the same scores.

**The program of the recorded run stays short**: it calls the four one after the other and copies
the numbers from `judged.json`; nothing in there needs computing again. A plain Python starts it,
which has none of these packages, so it calls them as in the table, by
`subprocess.run(["in-env", "ml", "python", os.environ["TOOLS"] + "/ml/proof/table.py", ...], check=True)`.
To call `table.read`, `fit.train`, `fit.score` or `judge.cuts` instead, let it start itself again:

    if "IN_ML" not in os.environ:
        os.environ["IN_ML"] = "1"; os.execvp("in-env", ["in-env", "ml", "python", *sys.argv])
    sys.path.insert(0, os.environ["TOOLS"] + "/ml/proof"); import table, fit, judge

Provenance: adapted from JFC https://github.com/jfc-mit/jfc/blob/9eecb0e/src/methodology/03-phases.md: the check of inputs in data. All other rules are RAVEL additions.

## Scope

A classifier trained on simulation, per jet or per event. Emulators and reweighting:
`surrogates.md`. Selections learned from data: `anomaly.md`.

## Definitions

- **Deciding number**: the change of the expected limit or uncertainty, all else equal. Area
  under the curve only helps while training.
- **Working point**: the cut on the score, or the edges of score bins fitted together, chosen
  by the deciding number on validation events, systematic errors included, before the test.
- **Rejection R**: one over the background efficiency there.
- **Leakage**: an input that knows the label by a route absent in data.
- **Quantities for trees**: take all that the table gives. On one jet, trees with masses,
  N-subjettiness and energy correlations alone had 0.6 of the rejection that they reached once
  the shares of charged particles, photons and neutral hadrons and the masses and angles of two,
  three and four subjets were added.

## Which training for how many events

| Events per class | Train | Measured: rejection of top jets at 30% efficiency |
|---|---|---|
| any | the best simple cut | the rival of all that follows |
| 1,000 to 10,000 | `trees` and `particlenet` from first weights, both together | with 3,000: 980 together, 740 and 730 alone; from scratch `lorentz` 600, `pfn` 370, `particlenet` 360 |
| 30,000 | `lorentz`, `particlenet` from first weights, `trees` | 1,200, 1,060 and 950; `particlenet` from scratch 890, `pfn` 680 |
| 150,000 | `particlenet`, `trees` | 1,100 and 1,060; `lite` 1,000, `pfn` 820 |
| 600,000 | `particlenet`, `transformer` | 1,700 and 1,500; `lite` 1,300, `trees` 1,150 |
| hundreds of thousands | a deep network on the momenta of whole events | with 63,000 level with trees (arXiv:2106.11959); with millions 4.9 against 3.6 standard deviations for one signal, 7.5 against 7.3 for another (arXiv:1402.4735) |

- **First weights**: with fewer than 50,000 jets of a class `particlenet` and `lite` go on by
  themselves from networks that have seen 1.5 million ordinary jets (`first/README.md` says which).
  **Then use trees and network together.** With 1,000 to 10,000 jets per class trees and
  `particlenet` rejected 1.3 to 1.7 times as much as trees alone on top jets, 1.9 to 2.2 times on a
  jet with four prongs, a kind that the first weights had never seen; trees and `lite`, for
  processors, 1.2 to 1.5 and 1.4 to 1.8 times.
- **What they gain on your jets** only a network from scratch beside them shows. On a graphics card
  `fit.py` trains it by itself, on processors with `--scratch yes`. Without it claim no such gain.
  `first.py` makes first weights again, also with a kind of jet of your own.
- **The plan names** how many events of each class and signal point train, and the source:
  this table, a paper or the pilot. Signal points share the number for one signal; five
  classifiers need it five times.
- **Enough?** `curve.py` trains on a quarter, half and all, with the same validation events.
  The loss falls as a power of the number (arXiv:2312.02264), so the curve forecasts. Stop when
  a doubling gains less than the error of the deciding number. A flat curve below the trees
  proves nothing.
- **Time the published network before you take a smaller one**: `fit.py train ... --time`.
  Training is the short part. Trees take a minute or two, `particlenet` on 300,000 jets ten
  minutes on a quarter of a current graphics card. On 8 processors, with 3,000 jets per class and
  from first weights, `lite` takes one minute and `particlenet` 18; with 10,000 and 25,000 jets
  `lite` takes ten.
- **Compare models with `judge.py`**, not by the rejections that two trainings print: with 3,000
  validation jets of signal these are uncertain by 20%. It uses the same jets for both, and it
  tries trees and network together.
- **Test events**: R known to 10% needs 100 R background events after the full selection, for
  each background and range quoted, and 10,000 signal events. If none of N passes, R is above
  N/3.

## Events, early and fast

- **Pilot**: the first few thousand events of each class pass the whole chain, table, cut and
  trees at once, while production goes on. They give events per hour, the share that survives
  selection and label, and the time of a training.
- **Many small files side by side**, each with its own seed: 28 processors made 880,000 events
  with `DelphesPythia8` in 8 minutes, and `table.py` turned them into 604,000 jets in 2. A
  million events take 1 to 7 processor hours for shower and fast detector, top pairs with up to
  two extra jets 2 more, with three 500 (arXiv:2102.00773), divided by the share that survives.
- **Cut first**: after cuts 10,000 events served a network better than a million without
  (arXiv:2602.09354). Generate training events above a threshold just below the selection,
  evenly in momentum and signal mass. Working point, test and limit use analysis events.
- Delete from a copy of the Delphes card the branches that nobody reads (`Tower`, `Track`,
  `GenJet`). `table.py` needs the three `EFlow` branches, `Event` and `MissingET`, and for
  signal `Particle`, for the label.

## Signals that nobody knows

- **Spread the training over everything that changes the jet**, many points with few events
  each: every mass, the ratios of masses, the share of invisible momentum. Tried with these
  programs on a jet with two unknown masses: trained at three heavy masses with one ratio of the
  two, every model fell behind the best cut at another ratio. Spread over 64 points of both
  masses with as many jets in all, a network with both as inputs did on spectra kept out like a
  training on that spectrum alone; without these inputs most of its lead was lost.
- **Parameters as inputs** (`--given mass,light`): one network equals those trained at each mass
  (arXiv:1601.07913). A network also carries them to masses between and beyond the trained ones,
  trees do not: between two training masses they act as at one of them. `fit.py` therefore gives
  trees each quantity divided by each parameter too. Background jets get
  values drawn like those of the signal, else the parameter gives the class away; in the analysis
  the value is the mass under test.
- **Without the parameter** (one mixture for all) give the ends their share: trees trained on
  events with one mass difference lost 13, 32 and 54% of the significance where it was 10, 20 and
  30 GeV larger (arXiv:2309.10197).
- **Keep out whole spectra** (`"kept_out": true`), not random jets: one between, one beyond each
  end, one with another ratio, one from another shower program. Points between are the easy ones.
- Give on each the cut, the common training and a training of its own (`--only NAME`);
  `judge.py` sets them side by side. If only the common one fails, that spectrum was missing; if
  both fail, it looks like background and no training helps.

## Error without a control sample

- Freeze the tagger and run it over samples with another shower program, its scale halved and
  doubled, other hadronisation and worse detector inputs (`judge.py --second`). The change of
  efficiency at the frozen cut is the error (arXiv:2407.20127): 10 to 50% for W and top jets
  (arXiv:2004.08262). Two tagged jets share it, so it adds linearly: 14% for one W or Z tag in
  data, 26% for two (arXiv:1906.08589).
- Compare the lead over the cut, not the rejection, which differs between programs by factors
  of 2 to 5. A network led trees by 1.5 in one and 1.1 in the other (arXiv:1612.01551).
- **Trees and a network together**, the mean of their scores (`fit.py score A,B`), often beat
  each on trained signals, not where the trees fail; `judge.py` tries it.
- Take three to five starts: differences below 10% in rejection are noise. Their spread is the
  error of the gain, not of the limit (arXiv:1909.03081).

## From the tagger to the limit

- ε_S and ε_B are the shares of signal and background **events** that the tag keeps after the
  full selection, B the background events before it, δ their relative error. The expected
  limit gains **G = ε_S S95(B, δ) / S95(ε_B B, δ′)**. For a count S95(b, δ) is about
  3 + 2√(b + δ²b²). `judge.py --events B --error δ` finds the cut with the largest G.
- G is near ε_S/√ε_B while counting errors rule, near ε_S/ε_B once δ²b exceeds 1, and never
  above ε_S S95(B, δ)/3. Without δ this ceiling is 2.8, 7.5 and 21 times ε_S for 10, 100 and
  1,000 events. With R above B, less than one event is left and more rejection gains at most
  1.4.
- **The background method sets δ′.** A smooth fit keeps it at the counting error, if the tag
  does not bend the spectrum. A map of mistag rates brings 10 to 60%. A tag that keeps half of
  the signal and 1% of 10,000 events gains 4.4 with a fit, and 1.8 if 30% stay uncertain.
- **Bins of the fit**, of a score or of an estimate: set the edges before, on simulation, so
  that the simulated background of each bin is known to 20% at worst (arXiv:1708.03299) and at
  least one background event is expected there (arXiv:2601.07756).
- First repeat the published expected limit without the tagger, then change only the
  efficiencies. Count events with two tags in simulation: tags are correlated
  (arXiv:1906.08589). Fit two tags beside exactly one.

## A tagger that does not exist yet

- Draw G over signal efficiency and rejection, one plane for each mass (arXiv:2306.17520), for
  counting errors alone, the published δ and 30%, and for one and two tagged jets. Set apart
  real background, such as true b jets: no tagger removes it.
- Mark the published tagger, and yours at each spectrum kept out. The plane shows what is
  needed, not what can be reached.
- **Count nothing twice**: what the selection used already (momentum, mass, angle to the
  missing momentum); jets as events; an old counting error beside the new fit's; a limit on
  rate times efficiency. The rival is the search's own event quantities.

## Samples, labels and inputs

- Split by hard event, however often showered, into training, validation and test before any
  look, both jets of an event together. Open the test sample once.
- **Every event trains and counts**: divide by event number into k parts, train k times with
  one part left out, and score each part by the training that never saw it (arXiv:1708.03299
  with two halves). Choose settings inside the training parts. The column `fold` of the table
  holds ten such parts.
- Label a jet, not the event: a signal sample also holds ordinary jets, often most of its
  leading ones. Label by what made it: a heavy hadron inside for flavour, all decay products
  for W, Z, H and top, the share of visible momentum for other new particles. Lying near is
  not enough: count how often the two disagree. Leave mixed jets out of training, and count
  them in the efficiency.
- One selection and one reconstruction for every class. Generation thresholds, default fill
  values, weights, file order and event numbers are classic leaks: suspect an input that
  carries nearly all the separation.
- A fast detector keeps, smeared, momentum, groomed mass, prong variables, momentum dispersion
  and angle to the missing momentum. Its usual cards give no measured impact parameters,
  vertices or shower shapes, and too many resolved tracks in a dense jet: do not train on
  those, nor on an input that mostly measures an unknown parameter, such as the number of
  constituents in jets with an invisible part.
- **Inputs in data**: before training compare each input with data in a region without signal.
  Tests on simulation never show a badly modelled input, yet it shifts the efficiency. Leave
  it out, reweight it, or measure the finished score's efficiency in a control region.
- Equal total weight for both classes and all signal points; mix the surviving backgrounds,
  since a network that saw one kind can misjudge another. Restore the physical weights, with
  both cross sections, before any yield or limit.
- Never feed the search variable or a close proxy such as raw momentum; a network can still
  rebuild it. Divide by it, match its spectrum between classes (`--same pt`), scale every jet
  to one momentum (`--unit 500`), flatten the threshold in bins of it, or penalise predicting
  it. Show the background's spectrum before and after the cut (`--shape`): a peak at the signal
  mass is no smooth background.
- **Widths of two estimates** compare only after dividing by the slope of the median against the
  truth (arXiv:2205.05084). For a single mass the slope comes from the same process and
  selection with the true mass moved to both sides.

## Training, saving and applying

- Train in a batch job, threads set to the processors granted, seed recorded. Stop on the
  validation loss. The programs save after every start; what a run wrote before its time limit
  can still be used.
- Save the model with input order, scaling, threshold, versions and sample list, as `.pt`,
  `.keras` or `.npz` (ONNX or HDF5 in a `.zip`). A recorded run that applies it gets it
  through "files" of your reply.
- **Check the saved model where it is applied**: the applying program's own loader reads raw
  validation rows by feature name (the training array hides a swapped column). Scores,
  selected events and weighted yields at the frozen working point must match the training run;
  equal areas under the curve can hide a moved one. `judge.py` compares the scores of 200 jets
  that `fit.py` noted. A second calculation gets the frozen model and raw events, not your
  scores: the plan names the file among its inputs.
- Compare event by event through a unique key: if event numbers restart, add sample and file,
  or run and luminosity block. Count duplicate and missing keys: shuffled scores keep the
  distribution and give a wrong acceptance. Scores of a second training never agree event by
  event: set the tolerance on the limit.
- Before quoting an absolute rejection test the model on the public benchmark sample of its
  field, downloaded in the session (`literature.md`); `table.py` reads files that hold jets.
- Show the efficiency at every mass or lifetime the result is quoted for, and the rejection in
  the selection's own mix of quark, gluon and top jets: one published against multijets fails
  for W or Z with jets. Errors follow `normalization.md`.

## Decline or stop when

- The background is too thin after the cut to show its shape. Loosen the cut or generate more.
- The inputs exist only at particle level. Give the separation with the spread between
  showers, no limit (`darkshowers.md`).
- The gain vanishes on the spectra kept out. Limit the claim to those trained.

## Expected evidence and downstream effect

The curve against the number of events, the loss when each input is shuffled, efficiency and
rejection for each signal, the background's spectrum, the expected limit with and without the
tagger. A reviewer asks where the number of events comes from, which input knows the label in
simulation only, what was held out, when the test sample was opened, and whether data agree.
Limits go to `search.md`.

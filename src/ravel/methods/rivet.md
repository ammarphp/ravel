# Particle-level Rivet analyses

A tool named here may not be installed. The software page says what is.

## Scope

Use when choosing or writing a Rivet analysis and checking it against its
publication. Applying it to a new model goes to `recast.md`, detector treatment
and cutflow reproduction to `recastrun.md`. Generator choices go to `generation.md`.

## Inputs

The paper's fiducial definition: final-state particles, lepton dressing,
isolation, prompt selection, jet algorithm and radius, units. HEPData
reference values. The analysis identifier, its status and the Rivet version.

## Actions

- Prefer an existing analysis with validated status. `rivet --list-analyses`
  with the INSPIRE number finds an installed one, `rivet --show-analysis <name>`
  gives its reference and status. Read its code against the paper rather than
  trusting its name.
- **A routine for a neighbouring signal**: an installed routine selects what its own
  paper looks for, and gives a number for any events. Where that is not your signal,
  its source `NAME.cc` lies in the folder that `rivet-config --datadir` prints. Copy
  it under a new name, change the cuts one by one after the paper of the search you
  need, each with its reason, and build it with `rivet-build`. First the unchanged
  copy has to give its published numbers, then the changed one those of a signal that
  the second paper quotes. A program of your own from the paper passes the same test.
- **A missing routine**: `agentrivet NUMBER FOLDER` drafts it with your own
  model, for a measurement or a search. Start it in the background and write
  down the paper's selection yourself meanwhile. The published numbers of a
  search are counts in the detector, so its routine loses what the detector
  loses, each loss with its source in `NAME_summary.json`. It then makes events
  of the authors' own signal and holds every row of their cut table against the
  routine. Read `NAME_result.txt` before anything else: a row marked `!` needs a
  cause in the paper, or the routine is not validated. A row marked `?` had too
  few events to tell: a limit that rests on it needs more of them first. The
  page ends with what the paper asks and the routine does not: say for each what
  it does to your own signal. Do this before any limit.
  The routine of a measurement you hold bin by bin against the paper's own
  prediction. Compiling and a clean review do not validate. Your program holds
  the routine's source and builds it, so that the recorded run needs no model.
  The second calculation selects in its own way and never takes this routine.
  Where the software page does not list the tool, take the same steps by hand
  with `rivet-build` and `RIVET_ANALYSIS_PATH`.
- **A draft that comes to you** is source code, unvalidated. Review every
  projection and cut. Match the accepted draft to its review and keep the
  unresolved points. Commit its predictions independently of a separate
  implementation using the same events. If they disagree, go back to the first
  mismatched definition and source, including any input to the build. Verify
  the change bin by bin.
- Generate as Rivet expects its final state: only particles with cτ below
  10 mm decay (Pythia: `ParticleDecays:limitTau0 = on`,
  `ParticleDecays:tau0Max = 10`). Otherwise the pions of K0S and Λ decays
  count as primary particles, and charged-particle densities and track counts
  come out several percent high with no error.
- `rivet-tables NAME EVENTS` shows which tables your events fill and which follow
  the rate. A table that the routine normalises by itself says nothing about a
  rate. Finished histograms are per unit of the axis.
- Pieces of one process: `rivet-merge -e`. Without `-e` it adds their rates, which
  is right only for different processes. Compare the total with your rate.
- Absolute spectra need `crossSection()/sumW()` in `finalize`; `normalize()`
  fixes the area and drops the rate. Say which one the paper shows.
- Contur adds a new signal to measured spectra. Unless a prediction is given it
  takes the data as the Standard Model: call that an expected limit. Interference
  counts only if your events hold it (`interference.md`). Area-normalized data need a fiducial rate.
  Where the new state improves the fit, it sets the observed exclusion to zero. That
  is no statement on its reach: give the expected one too, and for the measurement
  that decides calculate the limit with `ravel.likelihood.measured`.

## Consult

This guide suffices for status and units. Consult an analysis specialist,
ideally from the experiment, when the paper's definition is ambiguous or its
reference prediction cannot be reproduced.

## Decline or stop when

A new routine has no published prediction or other independent check.
Report it as unvalidated.

## Adverse example

Predictions miss the data. Generator mismodelling predicts a smooth shape
difference that moves under tune or shower variations. An analysis bug
predicts disagreement with the paper's own simulated prediction under its
stated setup, often a constant factor or a step at a cut.

## Evidence and downstream effect

Code-review notes, the comparison with the paper's simulated prediction and
per-bin ratios. A bug returns to the routine. A reproduced reference lets
`recastrun.md` use it.

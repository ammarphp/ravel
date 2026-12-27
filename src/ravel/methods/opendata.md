# Public collision data

Provenance: adapted from JFC https://github.com/jfc-mit/jfc/blob/9eecb0e/src/methodology/03-phases.md: the check for an earlier selection and the match of simulation and data. All other rules are RAVEL additions.

## Scope

Use when released collision events are counted, fitted or used for training.
Corrections go to `calibration.md`, triggers to `trigger.md`.

## Actions

- **Record**: note its number, processing version, period, trigger stream, and
  the simulation, certified-run list and luminosity tables it links to. Read
  the page of limitations. Teaching releases trade precision for simplicity.
- **Reading**: in a session a columnar file opens over plain http; the address
  `root://eospublic.cern.ch//eos/` is `http://opendata.cern.ch/eos/`. If `uproot`
  fails, pass `handler=uproot.source.http.HTTPSource`. The recorded run has no
  network. Name the file, or a skim with its program, address and checksum, in
  "files" of your reply.
- **Certified list**: apply it by run and luminosity section. Public files
  still hold uncertified sections.
- **Luminosity**: list the sections in your files, also those without a
  selected event, keep the certified ones, and add up their recorded luminosity
  from the table. Never divide the period's total by the number of files.
- **Trigger**: require the path by name. Small formats do not store prescales;
  take them from their table. One event can sit in two streams: drop repeats by
  run, section and event number. Never add two releases of one period.
- **Selected before release?** Compare the events per period or energy with rate ×
  acceptance × luminosity. A deficit points to missing files or to a cut made when they
  were written: whole final states may be absent, and a deficit that varies distorts a
  shape. Look at the values of each weight and flag column: not every weight is one.
- **Simulation**: weight by cross section × filter efficiency × K-factor ×
  luminosity / sum of generator weights. Take that sum over the whole published
  sample, not over the skim and not a count. It must belong to the events that
  rate describes: after the filter and the matching veto, if the rate is
  (`normalization.md`). Check what the quoted cross section already contains.
- **Does the simulation fit the data?** Compare its generator, tune, beam energy,
  period and detector conditions with those of the data. What it does not cover needs
  an uncertainty of its own (`systematics.md`). See which generated particles and
  matches it stores before you fix a definition or a training label.
- **Missing corrections**: go through pile-up, trigger, lepton and tagging
  efficiencies, jet scale, non-prompt background. Write for each: applied,
  measured here, or an uncertainty of stated size. A correction holds only for
  the object definition it was made for.
- **Standard candle first**: measure a known rate near your final state (Z to
  leptons, top pairs) with the same files, trigger and objects. Compare it with
  the published value in the same fiducial region. If there is none,
  repeat a published result of the release. Then ask your question.
- Plot the candle per unit of luminosity against run number. A step needs a known
  cause: detector, trigger, season. Jitter beyond the statistical error is an
  uncertainty.
- **Neutrino data**: live time and effective area take the place of luminosity and
  efficiency. Events with scrambled right ascension give the background.

## Decline or stop when

- The candle disagrees beyond the missing corrections: a rate from these files is wrong
  by as much. Do not scale it away. Only a comparison of shapes may float the
  normalization, and says so.
- The format lacks the input: small ones drop most tracks and calorimeter cells. Take
  the fuller format, or answer the part it can.

## Adverse example

- A clean Z peak, a cross section six times too small: an average luminosity per
  file.

## Expected evidence and downstream effect

Records, files, sections, luminosity with uncertainty, the table of corrections
and the candle. Its disagreement enters `systematics.md`.

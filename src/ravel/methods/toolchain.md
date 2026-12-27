# Known traps of the simulation tools

## Scope

Read this before the first simulation and when a number looks odd. Most of
these traps give no error. After every run count the events that came out and
compare with the number you asked for. What a sample should contain is in
`generation.md`. Start commands are on the software page.

## Matrix elements

- **Many small jobs take far longer than one large one**: each repeats the
  same integration. Integrate once on many cores, then make events in parallel
  from the gridpack with different seeds (`set gridpack True`, then
  `./run.sh <events> <seed>` in one copy per seed, with the generator's own
  Python first in `PATH`). Unpack it with `tar`: Python's `tarfile` needs minutes
  for its thousands of files and refuses its links. It pays for dozens of
  jobs, not for a few. After one minute, use the progress line to work out the
  total time. Run the shower on 100 events with a time limit first: a progress line
  that stops changing is a stall.
- **MadGraph runs one job at a time** although the script set `nb_core` before
  `launch`. Write `run_mode = 2` and `nb_core = N` into the process folder's
  `Cards/me5_configuration.txt`, N being the processors granted. The largest
  `Running:` number in the log is the number of cores in use.
- **Writing a process with many diagrams is slow**: the program draws each
  one. Use `output <folder> -nojpeg`.
- **A parameter card is refused, or a value comes back changed**: the model
  ties parameters together. The error names them. Set them all. "For model
  consistency, update" in the log means that your value was replaced. Read
  the masses back from the event file. To let tied values differ, import the
  model with all its parameters (`import model <name>-full`).
- **A subprocess vanishes from a matched run**: the log says that it "doesn't have
  available phase-space", and the run may go on without it. Compare the list of
  subprocesses that have a rate with the list generated. If one is missing that has a
  rate without matching, the sample is wrong. Do not use it.
- **A forced decay with default widths gives a meaningless rate**: it goes as one
  over the total width on the card. Either let the shower decay the particles, which
  drops their spin correlations (`generation.md`), or set every mass and width on
  the chain. Check that the rate with decays divided by the rate without equals the
  branching fraction.
- **A rate comes out too low, with a small error, and the hard events are missing**: when
  light particles are made only by the exchange of something heavy in the t channel (a
  mediator, a leptoquark), MadGraph samples the collision energy from the lowest value that
  the cuts allow and can miss a large part of the rate, most of all at high energy, where a
  search looks. **Set a lower limit on the mass of the pair in every such run**, below
  anything that the selection keeps: `set mmll 200` for leptons, for new particles
  `set mxx_min_pdg {CODE: 200}` with one entry each.
  Own test, dark matter through a mediator of 1, 2 and 4 TeV, MadGraph 2.9.27 and 3.7.0,
  three seeds each, against an integral: without a limit all 18 runs were 1 to 12% low, and
  up to 42% low above a pair mass of 1 TeV. Two of them quoted an error of 0.3% and were 5
  and 8% off. With the limit at 200 GeV all 18 were right within 2%. In another model three
  seeds without a limit gave 39, 71 and 79% of the right rate.
  Seeds that agree therefore prove nothing. Three tests do:
  a rate that **rises** when a cut is set proves the run without the cut wrong, because a cut
  can only remove; the events above a high pair mass must have the rate of a second run made
  with the limit there; and the integral itself is short. For a scalar mediator of mass M
  with coupling λ to one chirality, light quarks and one dark fermion, averaged over spins and
  colours, dσ/dt = λ⁴ t² / (192 π s² (t − M²)²).
  State the share of the rate that the limit removes. A code that is not in the process is
  ignored without a word: if the rate is the same in every digit, the limit did not act.
- **A coloured particle does not decay**: when MadGraph computes widths itself (`auto` in the
  parameter card, `compute_widths`), it sets every partial width below 0.1 GeV of a coloured
  particle to zero, because such a particle first forms a hadron. That happens with small mass
  differences and weak couplings, and the card looks right: a bottom squark of 500 GeV that
  decays to a neutralino of 450 GeV has 0.0057 GeV and got 0. Pythia then lost 24 events of 25,
  and the rest had no b jet from the decay. **The MadGraph installed here keeps these widths**
  and says so in the log (`It is kept, though …`). Another copy, or a card made with one, has
  zeros or lacks channels: search its log for `Set it to zero` and write width and channels by
  hand. `python3 -m ravel.checks events` names such a particle in Delphes' output. One that is
  meant to live long needs `RHadrons:allow = on` in Pythia.
- **The generator fails from a clean shell**: it needs its own Python and
  compiler. Start it through its wrapper. Without `PYTHIA8DATA` the shower ends
  in seconds with a rate of zero.
- **A loop process tries to download, or stops on one core**: the loop
  libraries belong to the installation. If they are missing, say so and do not
  let a run fetch them. If loop-induced events still stay on one core with
  `run_mode = 2`, try `set survey_splitting 4` in the launch script.

## Shower

- **K0S, Λ and the other hadrons that fly further than 10 mm** decay in flight unless
  the Pythia card holds `ParticleDecays:limitTau0 = on` and `ParticleDecays:tau0Max = 10`,
  as at ATLAS and CMS (exceptions: `detector.md`). Herwig:
  `set /Herwig/Decays/DecayHandler:MaxLifeTime 10*mm` and
  `set /Herwig/Decays/DecayHandler:LifeTimeOption Average`. RAVEL's own ATLAS and CMS
  cards take up what is born behind the tracker. Any other card drops it, those inside
  the recast programs too: jets come out 3% low, and false missing momentum above
  100 GeV is eight times as frequent in hard jet events.
- **Herwig takes the W of a top quark from the decay modes of the top.** Those of the W
  change nothing there, and no message says so: 400 top pairs came out the same, W for W.
  Select them with `do /Herwig/Particles/t:SelectDecayModes t->nu_e,e+,b;`. The rate it
  prints stays the one of all decays: multiply it by the branching fraction yourself.
- **The decays are not the ones you asked for**: after the shower, count the
  decays of each heavy particle in 1,000 events and compare with the table you
  meant. The header of an event file can override your settings.
  `SLHA:readFrom = 0` ignores it. A table with a width and no channels leaves
  the particle undecayed.
- **A W, Z, top or Higgs stays undecayed**: a parent with `isResonance = off` decays
  after the shower. A heavy boson or top among its products then stays in the event
  as it is, without a message, and its leptons, neutrinos and jets are missing.
  Leave the parent a resonance (a lifetime, `tau0`, does not need it off). Never switch
  off W, Z, top or Higgs themselves: their quarks then radiate too little, and 10 to 50%
  too many events pass cuts on the number or the mass of jets. If Pythia does not start
  ("resonance mass too small"), switch off only the massless stable particle it names.
  After the shower count W, Z, top and Higgs among the final particles: there must be
  none.
- **Jet matching is requested and does not run**: a program without the matching
  code accepts the settings and ignores them. Read the matching scale, the number of
  jets and the vetoed share per multiplicity back from the shower's own printout.
  With systematics on, vetoed events stay in the file with weight zero: count
  weights, not events. If nothing is vetoed and no weight is zero, matching is off.
- **After jet matching the weights belong to other events**: `DelphesPythia8` reads the
  event file a second time by itself, one entry for each event that Pythia hands over, and
  Pythia passes over a vetoed event without telling it. From the first veto on, `WeightLHEF`
  and `EventLHEF` stand beside a wrong event. The sums over all events stay nearly right, so
  every variation of scales or parton densities looks like 1.00 behind a cut on jets. Own
  test, Z with up to one jet, 26% vetoed: 0.1% of the events had their own weights. With two
  more lines in the Pythia card all of them had, at the same rate:
  `Check:abortIfVeto = on`, and `Main:timesAllowErrors` above the number of events in the
  file. A Pythia program of your own that writes HepMC, followed by `DelphesHepMC3`, keeps
  them together too (branch `Weight`, with the nominal weight in front of the variations).
- **The scale variation of a matched sample leaves out the extra jets**: `--mur` does not
  touch the coupling at the added partons, `--alps` does. MadGraph adds `--alps=0.5,1,2` to a
  matched run by itself, and `systematics_arguments` of your own take it away. For events with
  one added parton a factor of two was worth 1% with `--mur` and 13 to 19% with `--alps`.
  Write both, with `--together=mur,muf,alps` if they are to move as one.
- **The shower writes nothing, or too few events**: the card must set the
  number of events (`Main:numberOfEvents`).
- **Every event fails with "no open decay channel"**: the channel of a resonance was
  set by hand with mode 0. Pythia then computes the partial width itself and gets zero
  without a spectrum file. Write mode 101, as in `{mother}:oneChannel = 1 1.0 101 {daughter}
  {daughter}`: the stated fraction holds while the decay is open.
- **The shower never comes back**: `next()` loops without end when a particle with
  colour is kept from decaying (`mayDecay = off`, `isResonance = off`,
  `ProcessLevel:resonanceDecays = off`) while hadronisation is on. For such a test
  also set `HadronLevel:all = off`.
- **An event loop never ends**: a loop that counts only the events it keeps repeats
  for ever, without a word under `Print:quiet = on`, when `init()` failed or no event
  passes. Stop if `init()` returns false. Count every try, and stop with a message when
  nothing was kept after ten times the tries that one kept event should need: a thousand
  at 1%, a hundred thousand at 0.01%. With `PartonLevel:all = off` the particles are
  in `pythia.process`, and `pythia.event` is empty.

## Detector and scripts

- **The detector output is empty or short**: a named pipe gives no events, and
  a file cut short gives only its first part. Use files, in batches. Retry a
  failed batch once. If it stays lost, take it out of the events that pass and
  out of the weight sum alike, and report the lost share. Left in the
  denominator alone, it lowers the yield by that share.
- **Imports fail in a folder that worked before**: a script named like a
  Python module breaks every import beside it. Never name a script
  `select.py`, `random.py`, `json.py` and the like.

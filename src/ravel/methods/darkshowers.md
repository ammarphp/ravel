# Dark showers and other hidden sectors

A tool named here may not be installed. The software page says what is.

## Scope

New particles that feel a force of their own and reach ordinary matter only through a
weak link, the portal. This page covers a strong hidden force, whose quarks shower and
form dark hadrons, and says where the other kinds go. Samples follow `generation.md`,
detector steps `detector.md`, decays away from the collision point `longlived.md`, a
published search `recast.md`.

## First: which hidden sector is it?

The answer decides which program is right. Read the number of light dark quarks, the scale
Λ at which the force becomes strong, and the energy that the parent leaves.

| What the model says | What comes out | How to make it |
|---|---|---|
| dark quarks lighter than Λ, a force that grows slowly as in QCD, energy at least 30 Λ | jets of dark hadrons | the hidden-valley module of Pythia: the rest of this page |
| the same, with energy of a few Λ only | two to six dark hadrons, no jets | the same module, but the number of hadrons is then a guess of its string model: give two-body decays beside it |
| no dark quark lighter than Λ | a few dark glueballs, the lightest of 6 to 7 Λ | not Pythia, which has none. GlueShower (arXiv:2202.12899), or a decay into two glueballs where the energy allows no more. Over its eight settings the mean number and energy move by a factor of 3, the number of the lightest kind by 10 |
| a force that is strong at all energies | a cloud of many soft particles, even in all directions | not Pythia's shower, which makes jets. A thermal source: the parent decays at rest into mesons with Boltzmann energies. Vary the temperature over the mass |
| no strong force: a dark photon or scalar with a small coupling | one or two dark particles, or a narrow group of leptons | a decay in the matrix element (`longlived.md`). `HiddenValley:Ngauge = 1` radiates dark photons |

Count the dark hadrons in the first thousand events before anything else is run: the
number tells which row holds. Pythia 8.312, dark mesons of 0.6 Λ, three colours: 6 per
event at a parent mass of 20 Λ, 7 at 30 Λ, 9 at 50 Λ, 13 at 100 Λ and 21 at 300 Λ. A
Higgs boson gives 13 of 2 GeV, 8 of 5 GeV, 5 of 10 GeV, 3 of 20 GeV and exactly 2 of
30 GeV (Λ equal to the meson mass).

## How it is made decides the rate and the trigger

| Parent | Rate | What is easily forgotten |
|---|---|---|
| Higgs boson | its Standard Model rate times a branching fraction, the free number of the answer | The dark hadrons share 125 GeV: 9% of the events have a jet above 100 GeV and 1% an H_T above 450 GeV (gluon fusion, Pythia 8.312). A recast of a search for heavy parents kept about one event in 10,000 (arXiv:2408.13304). So make W or Z with a Higgs boson and vector boson fusion too: a lepton or two jets then carry the trigger |
| Z boson, or a light vector that mixes with it | the measured Z rate times a branching fraction | Precision measurements at the Z bound the mixing |
| heavy vector, s channel | from its couplings to quarks, with both widths | It decays to two jets and two leptons as well |
| heavy scalar through gluons | free, or from its coupling to gluons | It decays back to two gluons |
| coloured scalar that decays to a quark and a dark quark | pairs from QCD, whatever the coupling: the rate of one squark of the same mass times the number of dark colours (arXiv:1810.10069). Single production and exchange follow the coupling | Exchange needs a lower limit on the mass of the dark pair, or its hard events are missed (`toolchain.md`) |

- Any decay of the Higgs boson that no search sees is already limited to 12%
  (arXiv:2207.00092) and 16% (arXiv:2207.00043) by the measured rates, if its couplings to
  W and Z do not exceed their Standard Model values, and an invisible one to 10.7%
  (arXiv:2301.10731). A result on such decays starts from there: put it beside your own
  limit. The smaller of two observed limits is not a 95% limit (`recast.md`).
- List every process that makes the dark quarks and count the events of each before you
  simulate (`recast.md`). Each has its own efficiency: simulate the ones that matter and
  add yields after the cuts, never the rates.

## What fixes the signal

- Colours, flavours, confinement scale Λ, dark quark and meson masses, the share
  of vector mesons, lifetimes, decays and the invisible fraction r_inv. Papers often
  leave out colours, flavours, what the off-diagonal mesons do, and Λ. State each and vary
  the ones you had to choose.
- **r_inv has several definitions, and they differ.** Take unstable mesons that decay to a
  stable pair with probability B = 0.4, as in the card below. The invisible share of the
  energy is 0.4. The stable share of all dark hadrons is 2B/(1+2B) = 0.44 with the
  parents counted and 2B/(1+B) = 0.57 without them. The share of stable mesons is 0,
  because the pair is no meson. Find out which one a paper means, count it in your own
  sample, and compare two models or two papers only at the same invisible share of the
  energy: with the wrong definition even the sign of a difference can change.
- **Λ and the masses move together.** Scan their ratio: m_π/Λ = 5.5 √(m_q/Λ) and
  m_ρ/Λ = √(5.76 + 1.5 m_π²/Λ²), for m_π/Λ between 0.25 and 2 (arXiv:2203.09503). The m_q
  in it is the small current mass. **Pythia's `4900101:m0` is another mass, the
  constituent mass m_q + Λ** (same paper): it sets the energy that a new hadron costs.
  With the current mass in its place 20 to 25% of the dark hadrons are lost and the
  leading one is too hard (Pythia 8.312, parent of 1 TeV). Many papers of the experiments
  set half the meson mass, which comes within 2 to 7% of m_q + Λ. To reproduce a paper take
  its value.
- Decays follow the mass: above twice the pion mass a rho decays to dark pions, that is for
  m_π/Λ below 1.5.
- **A Λ above the available energy switches the dark shower off, and nothing warns you.** A
  parent of 1 TeV gave 17 to 19 mesons of 10 GeV for Λ of 10 to 30 GeV, 10 at 300 GeV, and
  the same 8.0 at 1 and at 3 TeV, where only the string breaks. If the number of dark
  hadrons does not move with Λ, there is no shower. Leave such points out of a scan.
- With two colours or one flavour Pythia lacks some dark hadrons (arXiv:2203.09503).
- The meson masses and Λ are several parameters (`scans.md`): say for each line or
  plane what stays fixed. Name every parameter in which two points differ. A line that is
  called "meson mass" while Λ moves with it says nothing about either.
- Heavier mesons are fewer. With two or three per event the invisible share varies
  from event to event, and missing momentum grows at the same r_inv: it follows the difference
  between the shares of the two jets, not their mean. Count the mesons at every mass. When
  you change a spectrum, compare how the two shares are distributed together, before and
  after the selection.

## The portal decides the decays

Work this out before any simulation: it says which objects the detector sees, how far
away, and which searches lose the signal by a veto.

| Portal | What decays | To what | Shortest natural cτ (arXiv:2103.01238) |
|---|---|---|---|
| gluons | pseudoscalar | light hadrons | 7 cm (M/500 GeV)⁴ (5 GeV/m)⁷ |
| photons | pseudoscalar | two photons | 0.1 cm (1 GeV/m)⁷ |
| a vector that mixes with photon and Z | vector meson | quarks and leptons, by charge squared: at 2 GeV 25% each to e and μ, at 10 GeV 15% each to e, μ and τ | 0.007 cm (1 GeV/m)⁵ if a Higgs boson makes the shower, 16 cm (1 GeV/m)⁵ (M/500 GeV)² if the vector itself does |
| Higgs boson | scalar or pseudoscalar | the heaviest quark or lepton open: at 2 GeV 70% kaons and 24% μ, at 10 GeV 55% τ, 31% c, 13% g and 0.2% μ | 3 cm (5 GeV/m)⁷ |
| Higgs boson, no light dark quark | lightest glueball | as a Higgs boson of its mass | 18 m (10 GeV/m)⁷ (f/750 GeV)⁴, f the scale of the hidden symmetry (arXiv:1501.05310) |
| light dark photons | pseudoscalar, to two of them | leptons and light quarks | prompt allowed above 10 MeV |
| coloured scalar, coupling κ | pion, helicity suppressed | the heaviest quark open | 8 cm κ⁻⁴ (2 GeV/f)² (0.1 GeV/m_q)² (2 GeV/m) (M/1 TeV)⁴, f its decay constant, m_q that quark's mass (arXiv:2203.09503) |

M is the mass of the mediator, m that of the dark hadron. These values are what a model
without fine tuning gives. A shorter lifetime needs a reason, a longer one does not.

**The portal also says which of the two mesons decays, and the other one may be stable.**
Then the invisible fraction follows from the share of vector mesons and is not a free
number. Pythia makes three quarters of the mesons vectors unless told otherwise: a portal
through which only the pseudoscalar decays leaves one quarter of them visible.

- **"Open" means open for hadrons.** b quarks need a dark hadron above 10.6 GeV, twice the
  B meson mass, and c quarks one above 3.7 GeV. Just below, Pythia still makes b quarks if
  the card says so and turns every pair into a single Υ or J/ψ: 1,000 of 1,000 decays at
  10.5 GeV. A dark hadron of 10 GeV gives no b jets.
- **Count what a veto does.** A veto on b jets, leptons or photons can remove most of a
  signal whose dark hadrons decay to them, and a search that asks for them can be the best
  one. Of Higgs bosons that decay to mesons of 10 GeV, 30% have two muons above 3 GeV if the
  portal is a vector and 0.8% if it is the Higgs boson. A tag efficiency for prompt b jets
  does not hold for b quarks from a displaced decay or for several in one jet.
- A formula for the lifetime holds with its inputs: decay constant, quark masses, which
  quarks couple, and at least two dark flavours if it is a formula for pions. State them,
  compare two values of the decay constant, or scan the lifetime as a free number and say
  so. Never assume that light mesons decay promptly.
- **cτ is not the distance flown.** Multiply it by p/m, and say which mean you take. Mesons
  of 10 GeV from a Higgs boson have a mean p/m of 7.8 over all directions but 2.2 across the
  beam, with medians of 4.1 and 1.7, because many fly along the beam (Pythia 8.312, 13 TeV).
- A decay to two gluons can compete with quarks. Add it or say why not.

## What the event looks like, and what carries the limit

The invisible fraction, the lifetime and the production decide it.

| Dark hadrons | Event | Variable |
|---|---|---|
| prompt, r_inv near 0 | two wide jets with many tracks | dijet mass (`resonance.md`) |
| prompt, r_inv between | missing momentum along one of the jets | transverse mass of the two jets and the missing momentum |
| prompt, r_inv near 1 | missing momentum against a radiated jet | missing momentum |
| t-channel, prompt | jets, large missing momentum, no peak | counts in the angle and momentum balance of the jets nearest to and farthest from it |
| displaced, heavy parent | jets with few prompt tracks | number of such jets, from impact parameters (`longlived.md`) |
| displaced, parent of 100 GeV or so | soft; one or two decays far from the beam | pairs of soft muons from one point, one displaced vertex, or a lepton of a W or Z beside them |
| decays beyond the detector | missing momentum only | the invisible searches |
| soft cloud | very many tracks, round | number of tracks and sphericity |

Searches differ by what decays and where. Look for each row before you call a range open
(`find-analysis`):

| cτ | Dark hadrons to | Kind of search, with examples |
|---|---|---|
| below 0.1 mm | quarks, photons, leptons | the usual searches for many jets, b jets, leptons or photons; resonances of lepton pairs |
| 0.1 mm to 1 m | muons | pairs of soft muons from one displaced point, taken by special triggers. For the Higgs boson down to a branching fraction of 10⁻⁴ (arXiv:2511.11888). LHCb is best from 1 mm to 1 cm (arXiv:2408.13304) |
| 1 mm to 1 m | quarks, heavy parent | emerging jets: arXiv:1810.10069, 2403.01556, 2505.02429, 2510.12347 |
| 1 mm to 1 m | quarks or τ, Higgs boson | displaced jets in the tracker: arXiv:2409.10806, whose HEPData record also holds limits on dark pions of 10 to 20 GeV that decay through the Higgs portal |
| 5 cm to 40 m | quarks | decays in the calorimeter, for which the software page names a recast, or one vertex in the muon system, 3 to 14 m from the beam: arXiv:2503.20445 excludes branching fractions of the Higgs boson above 1% for cτ from 5 cm to 40 m |
| above | nothing | invisible decays, missing momentum |
| any | soft cloud | arXiv:2403.05311 (many jets needed), 2604.05996 (beside a W or Z), 2605.20015 (muons) |
| prompt | top and bottom, from dark mesons of hundreds of GeV | arXiv:2405.20061 |

A search for **pairs** of long-lived particles from a Higgs boson carries over to a shower
only with care: with five decays per event each is softer, and one more vertex or one more
object can break an isolation or a veto. A search that needs one decay counts each dark
hadron: the chance of at least one is 1 − (1 − p)ⁿ, with p at the momenta of your sample.

- The usual cut that keeps missing momentum away from the jets can remove this
  signal. Count in your own signal sample how many events have it near a leading
  jet before you keep or invert the cut. Inverted, it lets mismeasured multijets
  pass as well, so the background comes from data.
- A cut on missing momentum alone can move the background's peak in transverse
  mass up. Compare it in your own background sample with a cut on missing momentum
  over transverse mass.
- A published search follows `recast.md` and `recastrun.md`, the limit `search.md`.

## Actions

- Take production from a matrix element; the shower only dresses dark quarks. An
  s-channel rate needs the widths to dark and visible quarks. With a t-channel
  mediator, exchange goes as coupling⁴ and single production as coupling², while
  pairs also come from QCD. Generate them apart, add them as in `scans.md`, and
  recompute widths at each point.
- A Higgs boson needs no matrix element: Pythia makes it and decays it to dark quarks. Its
  rate is lowest order: 13 pb for gluon fusion at 13 TeV where the best prediction is 49 pb
  (arXiv:1602.00695), so set the rate yourself. Its spectrum of momentum is the shower's
  own: where the trigger needs recoil, take a sample with matched jets.

```
HiggsSM:gg2H = on             ! or HiggsSM:ffbar2HW, ffbar2HZ, ff2Hff(t:WW) and ff2Hff(t:ZZ), each its own sample
25:onMode = off
25:addChannel = 1 1.0 102 4900101 -4900101   ! rate = production rate × the branching fraction you test
```

- Templates `DMsimp_SVJ_s_spin1` and `DMsimp_SVJ_t`: set masses, couplings and
  widths in the parameter card. The first has one dark quark state, so its dark
  coupling squared is the sum over colours and flavours. The second has two of each.
- Relabel the event file before the shower, or nothing showers. s-channel: 5000521
  becomes 4900101. t-channel: 49001011 to 49001014 become 4900101 with the
  **opposite** sign. The mediators 9000005 to 9000028, four per flavour in the
  order d s b u c t, become 4900001 to 4900006 by flavour (d u s c b t).
- Match extra jets (`generation.md`) when the selection needs recoil. Compare
  with the sample without them, and move the matching scale.
- Shower card, tested in Pythia 8.312. `XXX` is each of 111, 113, 211 and 213. The
  list `$TOOLS/cards/INDEX.tsv` names it as a file, with detector cards in which the
  dark particles are invisible and a maker of cards for the first five portals of the
  table above. **The maker's cards were written for an older Pythia: add
  `HiddenValley:setLambda = on` and the constituent mass to each**, or their Λ is ignored
  (a Higgs boson then gives 3.9 instead of 5.0 mesons of 10 GeV):

```
4900101:m0 = <m_q + Λ>    ! the constituent mass (above); every value in brackets as the paper states
4900XXX:m0 = <m_meson>
HiddenValley:Ngauge = <N_c>   ! DMsimp_SVJ_t counts 2 colours and 2 flavours
HiddenValley:nFlav = <N_f>
HiddenValley:FSR = on
HiddenValley:fragment = on
HiddenValley:alphaOrder = 1
HiddenValley:setLambda = on  ! without it, Lambda is silently ignored
HiddenValley:Lambda = <Λ>
HiddenValley:pTminFSR = <pT_min>   ! at least 1.1 Λ, or Pythia resets it (its manual)
HiddenValley:probVector = <share>  ! Pythia's default 0.75 counts spins; unequal masses favour 0.5 (arXiv:2203.09503)
51:m0 = 0                 ! same two lines for 53
51:isResonance = false
4900XXX:oneChannel = 1 <r_inv> 0 51 -51     ! 53 -53 for 113 and 213
4900XXX:addChannel = 1 <1 - r_inv> 91 1 -1  ! visible part, to be chosen
4900XXX:tau0 = <cτ in mm>                   ! only for a displaced decay
```

- Give codes 51, 53 and stable dark hadrons no energy in the detector card. The
  standard cards treat unknown codes as hadrons, and missing momentum collapses.
  Selection codes on generated events do the same: test one sample with known missing
  momentum in each of them (`recastrun.md`).
- Before any new point, reproduce a published one with the paper's own card, often
  attached to its HEPData record. Change only what the newer version needs. Compare
  every cut, the split between regions and the shape of the search variable. A total
  that agrees proves nothing: a sample with far fewer dark hadrons can match it and
  give a wrong limit. Compare the dark hadrons per event too.
- The mediator has other decays too. Set the published limits on each of them beside
  yours, at the same couplings and with the branching fraction that the dark decays
  leave. At the ends in r_inv and lifetime add the searches for fully visible dark
  jets, for recoil with missing momentum and for displaced decays. Say which gap is
  left.

## What to vary, and what the answer then means

No measurement fixes how a dark force forms hadrons. At one or two points of the plane
repeat the last yield with each of these and quote the spread, apart from the rate's:

| Vary | Between |
|---|---|
| share of vector mesons (`probVector`) | 0.5 and 0.75, with the decays of both kinds |
| the string of the hidden force (`HiddenValley:`) | `aLund` = 0.1 together with `bmqv2` = 2.0: the fewest, hardest hadrons (arXiv:2408.13304). `aLund` = 0.8 together with `bmqv2` = 0.4: many soft ones |
| Λ at fixed meson masses | half and twice |
| colours and flavours | the next value that the model allows |

The first line moves most where only one kind decays. For a Higgs boson and pseudoscalars of
10 GeV with cτ = 10 mm, 23% of the events have two decays between 4 and 300 mm from the beam at
0.75, and 61% at 0.5; the settings of the string give 21 to 26% (Pythia 8.312). A cut on
tracks or on substructure moves more than a count of objects. The limit
belongs to the model that was simulated: "Higgs decays to dark mesons of 10 GeV through the
Higgs portal", never "dark showers".

## Decline or stop when

- Events hold no dark hadrons, r_inv counted in them differs from what its
  definition predicts, their number does not move with Λ, or the log shows many
  failed hadronizations.
- The result rests on displaced decays, jet cleaning or fine substructure, which
  the fast detector does not model. Give it at particle level, or use the published
  efficiencies of a search (`longlived.md`). For
  a substructure tagger add the spread between shower programs (`tagger.md`). The
  claim is then how well such jets separate in this shower model, not a limit or
  an excluded region. This concerns your own tagger. A published limit stands for the
  models it was made for, and a projection for the efficiencies it states.

## Adverse examples

- A card from an older release runs without error with another shower.
- Off-diagonal mesons stay stable by default: the counted invisible fraction comes out
  far above the one requested.
- One model point is excluded and the report says dark showers are ruled out.
- A search for heavy parents is recast for a Higgs boson: nothing passes, and the report
  calls the range open. Nothing was tested there.

## Expected evidence and downstream effect

Counted r_inv, dark hadrons per event and the cutflow beside the published one.
The answer is a region in coupling, branching fraction and r_inv, or in branching fraction
and lifetime, at stated masses and Λ, with shower variations (`scans.md`).

# Object and event selection

Provenance: adapted from JFC https://github.com/jfc-mit/jfc/blob/9eecb0e/src/methodology/09-multichannel.md and https://github.com/jfc-mit/jfc/blob/9eecb0e/src/methodology/03-phases.md.
Overlap-removal, ranking, recoil and truth-level rules are RAVEL additions.

## Scope

Use for any object, event or region selection, at truth or reconstructed
level. Object response goes to `detector.md`, sample content to
`generation.md`.

## Definitions

- **Eligible candidate**: an object passing its own criteria after overlap
  removal.
- **Ranked candidate**: the k-th eligible object by an ordering variable.
  "Leading jet above X" ranks, then cuts; "any jet above X" does not. They
  differ when eligibility or ordering changes.
- **Overlap removal**: ordered rules deciding which object keeps a shared
  deposit. The order changes the result.
- **Veto**: rejection on an extra object, usually looser than the signal
  object.
- **Truth vs reconstructed**: generated particles defining fiducial phase
  space, versus detector objects.

## Actions

- **Planner**: write the selection as an ordered list: object definitions,
  overlap removal in order, eligibility, ranking, event cuts, vetoes,
  regions. For each variable, state whether it uses all, eligible or ranked
  objects.
- If the simulation lacks the variable the paper orders or selects by, draw
  it from published efficiencies, or run the two extreme orders. Say which
  was done. Momentum order is not a stand-in for it. Break ties as the paper does,
  or at random if it is silent.
  For a tagger's score use every published working point: each jet gets the
  tightest one it passes, by its true flavour. With one point alone a b jet that
  fails it ranks with the light jets. `detected` writes this order as `jet_score`.
  One random number per jet and event decides all points and the order, and nothing
  later draws again. Untagged jets have a score too: "fill up to three jets" takes the
  best of them, not the hardest. By momentum, with the tagged jets first, a region that
  cuts on such jets keeps up to 1.3 times its true yield. Inside one class, among jets
  that pass the same points, the order is an interpolation. `jet_score` takes the shape
  that best returns a published point one leaves out, `jet_score2` an even spread: run the
  selection with both and report by how much the yield changes.
- **A veto on isolated tracks or on a further lepton is a cut of its own**, with its own row
  in most cut tables: it costs 3 to 5% of the events with W or Z bosons and 1% of others.
  The generator has no such list. `detected --event` makes it, and `Step` for a program of
  your own, with the leptons from b and c hadrons that such a veto also sees (software
  page). Leave out the track of a lepton you have selected.
- A photon or an electron that fails its identification is still a jet, with its
  whole momentum: jets are built from all particles, in the experiments and in
  Delphes. The experiment's jet identification decides whether it counts. CMS's
  loose one asks for charged hadrons and for less than 99% of the energy from
  photons, so it drops a jet that is only a photon. ATLAS's loose cleaning aims at
  noise and keeps it. Delphes has neither. Settle it for each count and sum of jets,
  such as HT, and give the yield with these jets and without.
- A variable found by a fit or a minimisation over objects has rules the paper's
  sentence does not carry: which objects enter, how many, the constants, the value
  when too few exist. Take each from the analysis's public code or the cited
  definition before coding. For recursive jigsaw variables there is the RestFrames
  library, with the decay trees of the paper. For the stransverse mass there is
  `mT2(a, b, ptmiss, m)` in `Rivet/Tools/RivetMT2.hh`, and outside Rivet the header
  `$TOOLS/hackanalysis/include/lester_mt2_bisect.h`, which needs nothing else.
- Keep truth and reconstructed definitions separate. State how truth objects
  are built: lepton dressing, neutrinos, decay products.
- Make control regions disjoint from the signal region by construction.
  Confirm with event identifiers. Signal in a control region is judged at
  every signal point (`backgrounds.md`).
- **Look at each cut** in the distribution with all other cuts applied, within what
  `blinding.md` allows. Then move the cut a little: a result that jumps by more than
  the changed events allow points to bad modelling at the edge. Raw counts never rise
  along a cutflow. Sums of signed weights can.
- Recoil and radiation cuts depend on modelled extra emissions; send that
  sensitivity to `generation.md`.

## Which candidate is chosen

Choosing the leading object and then testing it differs from choosing the
first object that passes: an event whose first candidate fails and second
passes is lost in one and kept in the other. Say which object sets the event
cuts. With independent pass probabilities pᵢ in ranking order, candidate i is
the first to pass with probability pᵢ (1 − p₁)…(1 − pᵢ₋₁), and the rest of the
selection is evaluated for that candidate. Use the joint response where the
efficiencies are correlated. To measure a change of ranking, hold the
identification fixed, and the other way round; then give the joint change.

## Decline or stop when

- The source leaves the overlap order or ranking ambiguous. Settle it as
  `literature.md` says (step 7). Never choose silently.

## Adverse examples

- Jets ranked before lepton removal: the leading jet is an electron.
- A veto uses signal-quality leptons, so loosely identified leptons leak in.
- A cutflow agrees until the leading-object cut, then diverges: a ranking
  misreading.

## Expected evidence and downstream effect

A cutflow of signed weighted and raw counts per step, at both levels. Each
share in it is a ratio of signed sums (`normalization.md`).
Falsifying contrast: an alternative overlap order or ranking, and its shift
per step. Independent check: a published cutflow, and zero shared events
between disjoint regions. The first diverging step localizes the fix.
Consumers: `recastrun.md` and the result's own method file.

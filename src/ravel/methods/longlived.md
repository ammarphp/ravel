# Long-lived particles

## Scope

Use when a new particle decays away from the collision point, or a search
selects displaced, delayed or disappearing objects. Dark showers go to
`darkshowers.md`, trigger curves to `trigger.md`.

## Actions

- **Lifetime**: cτ = 1.97e-13 GeV mm / Γ for every new particle. It is
  displaced once βγcτ passes the resolution: for a light, fast particle cτ = 0.02 mm
  is enough. A zero or default width in the card is no lifetime.
- **Did it reach the events?** MadGraph writes no decay times unless
  `time_of_flight = 0`. Pythia then puts every decay at the beam. With
  `LesHouches:setLifetime = 2` it draws them from the width, or from `id:tau0`
  in mm with `id:tauCalc = off`. Test: flight distance over βγ averages to cτ.
- **Efficiencies come from the search**: HEPData and auxiliary tables against
  decay radius, momentum, mass or tracks. Apply them to the truth quantities
  and the fiducial volume they were made for.
- Keep the Standard Model hadrons undecayed by name (`detector.md`). A general
  lifetime limit in the shower also freezes your particle.
- **Delphes**: decays inside the tracker radius count as prompt, and a charged
  long-lived particle leaves no track. What is born outside the tracker vanishes in
  the cards as Delphes ships them. RAVEL's ATLAS and CMS cards give it to the
  calorimeter wherever it is born. So set `RadiusMax` and `HalfLengthMax` of
  `ParticlePropagator` in your copy to the calorimeter's outer face: 4.25 and 6.10 m
  for ATLAS, 2.95 and 5.70 m for CMS. The usual cards give no vertex, time,
  ionization or trigger: use them for jets and missing momentum.
- **Ready programs**: HackAnalysis and the public recasts of single searches (their
  commands begin with `llp-`) hold the efficiencies for displaced vertices, leptons and
  jets, disappearing tracks, heavy charged particles and emerging jets. Look there for
  the search before you write its cuts yourself.
- **Validate** on two published signal points of different mass or boost, over
  the whole range of cτ. One mass point does not carry over to the next.
- **Scan cτ**: with efficiencies on truth quantities and a neutral particle, draw
  new decay times for the same events. Otherwise weight from a to b by
  (a/b)·exp(t/a − t/b) per particle, t being its proper decay distance. This
  leaves about 2b/a of the sample's worth per particle when b is far below a, and
  nothing at b ≥ 2a. Divide by the weight sum before this factor, not after.
- **Far detector**: almost no event decays inside. Force the decay there and weight
  it by its probability, with decay length βγcτ.
- Prompt searches cover the short end, missing momentum the long end. How a
  prompt search loses small displacements is an assumption. Say so.

## Decline or stop when

- No efficiency and no signal point is published. Give the decay positions and
  the rate inside the fiducial volume, not a limit.
- The background is instrumental, so simulation does not hold it. Use the published
  counts.

## Adverse examples

- Acceptance is flat in cτ up to the tracker edge: tracks counted as prompt.
- Every cτ gives one yield: the decay times never reached the shower.

## Expected evidence and downstream effect

Decay positions against detector boundaries, acceptance beside the published
curve, and the limit against cτ, or against the coupling if it sets both rate and
lifetime, with the unvalidated range marked.

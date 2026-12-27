# Trigger

## Scope

Use when events were chosen online: every data analysis, and every recast of
one. Offline object efficiency goes to `detector.md`.

## Definitions

- **Turn-on**: efficiency against the offline variable. **Plateau**: where it
  is flat, often below one. **Prescale p**: only one event in p is kept.

## Actions

- List the triggers by data period: objects, thresholds, prescale, luminosity.
- Put the offline cut on the plateau of the measured curve. Online and offline
  quantities differ, so the plateau can start at twice the nominal threshold.
  Still multiply by the plateau value. If the physics lies lower, use the
  measured curve.
- **Same trigger** for the signal and its control sample, if possible: then only
  the difference between the two matters, not the efficiency itself.
- Rebuild the online quantity before you apply a curve to it: a missing-momentum
  trigger may ignore muons.
- **Measure** on events recorded for another reason: a trigger on an unrelated
  object, or a pair in which the other object fired. Events collected by the
  tested trigger give an efficiency of one by construction.
- Apply it by momentum, angle and period. An average holds only for its own spectrum.
- **Several objects**: work out the probability for the event. If any one may
  fire, it is 1 − Π(1 − ε). If two are needed, add the ways to assign them and
  count none twice. Both need objects that fire independently: a trigger on a
  pair (mass, common vertex) is checked as a whole, with other triggers. Do this
  for data and for simulation, then take the ratio (`calibration.md`).
- **Several triggers**: use their union and count each event once, or give each
  region of momentum its own trigger.
- **Prescale**: use the luminosity that trigger recorded, or weight by p.
- **Recast**: apply the published curve as a probability, not as a step at the nominal
  threshold. A trigger row in the cutflow means that the last row includes the trigger.
  If that row follows the cuts on the leptons, multiply your own yield by its step. If
  it stands before them, it also holds part of their losses. Then do not use it as a
  factor; take the value below. Cut tables that HEPData lacks often stand among the
  auxiliary tables on the experiment's own page of the paper. Without one, for ATLAS in
  Run 2 on the plateau: two leptons above 25 and 20 GeV 0.90 where only triggers on two
  leptons are used (cut tables of arXiv:2102.01444; split by our estimate: 0.95 for two
  of one kind, 0.85 for an electron with a muon), and above 0.95 with an electron in the
  pair, 0.90 for two muons, where triggers on one lepton are used as well
  (arXiv:2103.11684), one muon 0.68 in the barrel and 0.85 beyond (arXiv:2004.13447),
  one electron 0.75 at 31 GeV and 0.96 at 60 GeV (arXiv:1909.00761), missing momentum
  above 200 GeV close to 1.

## Decline or stop when

- The region of interest lies on an unmeasured turn-on. Raise the cut to the plateau, or
  carry the loss that the curve could hide as an uncertainty.

## Adverse examples

- Two leptons, one single-lepton trigger, 80% each: the product says 64%, the
  truth is 96%.
- A falling spectrum peaks just above threshold: that is the turn-on.

## Expected evidence and downstream effect

The trigger table, each curve with its reference sample and the offline cut on
it, and the result with the cut raised. If it moves, raise the cut or model the
curve. The uncertainty goes to `systematics.md`.

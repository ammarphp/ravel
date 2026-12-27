# Cross-section and differential measurements

Provenance: adapted from JFC https://github.com/jfc-mit/jfc/blob/9eecb0e/src/conventions/extraction.md: the luminosity advice. All other rules are RAVEL additions.

## Scope

Use when counted events become a cross section: total, fiducial, differential,
normalized, or a ratio. Migration between bins goes to `unfolding.md`, sample
weights to `normalization.md`, the prediction to `prediction.md`.

## Definitions

- **Fiducial region**: cuts on generated particles, close to what the detector
  accepts. **C**: signed weight sum of signal selected after reconstruction,
  divided by the signed sum generated in that region. A selected event may come
  from outside it, so C is a ratio, not an efficiency (`normalization.md`).
  **A**: the part of all produced events that lies in the region, weighted the
  same way. A is theory.
- **Fiducial result**: (N − B) / (C × L), with N − B counted or fitted. **Total**:
  that divided by A and by the branching ratio. For a beam on a target, L is flux
  × number of targets. If the flux was measured by assuming this rate, quote flux
  × cross section.

## Actions

- Write the formula with the value and unit of every term before you compute.
- Define the region in a table: lepton before radiation, after it, or with
  photons in a cone added back; leptons from tau decays in or out; what enters
  jets and missing momentum; the lifetime that counts as stable.
- Keep its cuts close to the reconstructed ones, and name each that differs: C
  carries it. Quote the fiducial result first, and a total only with A and the
  theory uncertainty on A.
- Some selected events are the same process from outside the region: another
  decay, or a smeared threshold. They grow with the signal. Either C counts
  them or a fraction removes them, never both and never a fixed yield.
- **Circularity test**: change the cross section assumed in the simulation by
  20% and repeat everything. The result must hardly move: only through signal
  that simulation takes out of a control region.
- **Luminosity from the data**: events divided by efficiency and a predicted cross
  section give that prediction back, with a chi2 near zero. Look for the measured
  luminosity in the cited papers and HEPData. Another well-known process can supply
  it, with its theory error. Otherwise call the result a consistency check.
- **Shape test**: C averages over the simulated spectrum. Reweight that
  spectrum to match the data and recompute C. Quote a small shift as an
  uncertainty. For a large one correct in bins of what the efficiency depends
  on, which may not be the variable you plot.
- **Differential**: say whether values are divided by the bin width and whether
  the last bin holds the overflow. Average the prediction over each bin.
- **Normalized**: divide by the total after all corrections. Luminosity
  cancels; shape effects do not. Value × width sums to one, so the covariance must
  give that sum no error. Then drop one bin, with its row and column, before a
  chi2 (or project out the sum, `unfolding.md`). Published matrices often fail
  this, for example when channels were combined: then keep all bins and say so.
- **Ratio**: shift each source in numerator and denominator together and take
  the ratio each time. Do not assume that a source cancels.
- Compare only with a prediction that has the same cuts, lepton level and bins.

## Decline or stop when

- The region is not written down: nobody can compare the number. Write it first.
- The result follows the assumed rate: it returns what was put in. Correct in finer
  bins, or give the result only where it does not.

## Adverse examples

- The result equals the generator's value: the subtraction put it there.
- A fiducial result is compared with the total rate, without A.
- A chi2 over all bins of a normalized spectrum is huge, negative, or below that
  of fewer bins.

## Expected evidence and downstream effect

The table of the region, C and A with uncertainties by source, both tests, and
the covariance as a file. A large shift returns the work to the subtraction or to
C, not to a larger uncertainty. The wording goes to `reporting.md`.

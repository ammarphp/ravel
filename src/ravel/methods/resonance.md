# Resonance on a smooth spectrum

## Scope

Use when a peak is sought in a smooth spectrum and the background is fitted to
the data. Limits: `search.md`. Wide or interfering peaks: `interference.md`.

## Definitions

- **Spurious signal**: the signal fitted on a spectrum that has none. It is the
  bias of the background function.

## Actions

- Before you look at the signal region, fix the variable, range, bins, signal
  shapes, candidate functions, the rule that chooses one, and the mass grid.
- **Range**: start above the trigger turn-on (`trigger.md`) and above any bump
  made by the cuts. A smooth falling function describes neither.
- **Likelihood**: unbinned, or Poisson counts in bins no wider than the resolution.
- **Signal**: natural width folded with the resolution, simulated at several
  masses. Test the interpolation with one left out.
- **Function choice**: a good fit does not prove a small bias. Fit signal plus
  background, at every mass, to signal-free spectra like the true background.
  Compare the spurious signal with the expected statistical error. Set the
  bound beforehand, between one fifth and one half. Above it, try another
  function, a shorter range or a control region (`backgrounds.md`). Keep the rest
  as a signal-shaped uncertainty.
- That spectrum's own noise also gives a spurious signal: at the size of the data,
  one standard error. For a bound of one fifth make it 25 times larger. If you
  cannot, draw it from other functions that also fit the data.
- Add a parameter only while a test fixed beforehand asks for it. Or let the
  likelihood choose among functions, with a penalty per parameter.
- **Absorption test**: inject signals of each width and fit signal and
  background together. Do not count the excess above a background fit drawn
  through the peak: that fit can swallow a quarter to three quarters of a
  narrow peak and nearly all of a wide one.
- **Grid**: half the resolution. A step of twice the resolution can hide a
  quarter of the significance.
- **Global significance**: put background toys through the whole scan. Or count
  in a few toys the mean number n of upward crossings of a low level q₀: p =
  p_local + n·exp(−(q − q₀)/2), with q = Z². A scan in mass and width needs the
  two-dimensional form.
- **False peaks**: a wrong particle assignment can make one. Look at wrong-sign and
  sideband samples, and recompute the mass with each particle's identity swapped.
- State the width, spin, production and final state that each limit holds for. A
  limit on gluon pairs can be several times weaker than one on quark pairs.

## Decline or stop when

- The range, function or grid was changed after the signal region was seen: the p-value
  no longer holds. Give the result of the first choice, and the other marked as later.

## Adverse examples

- The fit has p = 0.4 and still makes a signal of one standard deviation.
- A limit for a narrow peak is applied to a width of 15% of the mass.
- A local 3σ is reported alone. Over 50 resolutions it is about 1.5σ global.

## Expected evidence and downstream effect

Spurious signal against mass for each function, injected and fitted signal by
mass and width, the fit with residuals, local and global p-values. A failed
bias test never returns to a looser bound.

# Gallery of good figures

One good figure of each common kind, from invented numbers: a spectrum with a new
signal on top and its ratio, a limit against mass, an exclusion in a mass plane
beside a published one, and a matrix. The
rules behind them are in `plots.md`. Copy the function you need, or draw all four
and open the PNGs:

    sed -n '/^```python/,/^```/{/^```/!p}' /guides/gallery.md > gallery.py && python3 gallery.py

```python
import matplotlib.pyplot as plt
import numpy as np

from ravel import figures

rng = np.random.default_rng(1)


def spectrum():
    """Counts against a prediction, a new signal on top of it, and the ratio below."""
    figures.style()
    edges = np.array([200, 250, 300, 350, 400, 500, 600, 800.])
    width, mid = np.diff(edges)/50, (edges[1:]+edges[:-1])/2
    parts = {"W+jets": 900*np.exp(-edges[:-1]/110)*width, "Top quarks": 500*np.exp(-edges[:-1]/120)*width}
    total = sum(parts.values())
    band, data = .08*total, rng.poisson(total)
    signal = 14*np.exp(-((mid-480)/130)**2)*width
    fig, (a, r) = plt.subplots(2, 1, sharex=True, figsize=(3.4, 3.3), height_ratios=[3, 1])
    low = np.zeros_like(total)
    for (name, v), color in zip(parts.items(), ("#56B4E9", "#E69F00")):
        a.stairs((low+v)/width, edges, baseline=low/width, fill=True, color=color, label=name)  # divided by the bin width
        low = low+v
    step = dict(step="post", facecolor="none", edgecolor=".3", hatch="/////", lw=0)
    end = lambda v: np.append(v, v[-1])
    a.fill_between(edges, end((total-band)/width), end((total+band)/width), label="Uncertainty", **step)
    a.stairs((total+signal)/width, edges, color="#CC79A7", ls="--", lw=1.3, label="Prediction + signal")
    a.errorbar(mid, data/width, yerr=np.sqrt(data)/width, fmt="o", color="black", label="Pseudo-data")
    a.set(yscale="log", ylabel="Events / 50 GeV", ylim=(.5*np.min(total/width), 60*np.max(total/width)))
    a.legend(loc="upper right")
    r.fill_between(edges, end(1-band/total), end(1+band/total), **step)
    r.stairs(1+signal/total, edges, color="#CC79A7", ls="--", lw=1.3)
    r.errorbar(mid, data/total, yerr=np.sqrt(data)/total, fmt="o", color="black")
    r.axhline(1, color=".5", lw=.7)
    r.set(xlim=(edges[0], edges[-1]), ylim=(0, 2), xlabel="Missing transverse momentum [GeV]", ylabel="Ratio")
    figures.save(fig, "spectrum", "Missing transverse momentum in an invented selection. Points: pseudo-data with Poisson errors. "
                 "Filled: the prediction, with its 8% uncertainty hatched. Dashed: a new signal added to it. Unequal bins are divided by their width. "
                 "Lower panel: pseudo-data, and prediction with signal, over the prediction.")


def limits():
    """Observed and expected upper limits against mass, with a prediction."""
    figures.style()
    m = np.linspace(400, 2000, 17)
    middle = 80*np.exp(-m/350)+.1
    seen = middle*np.exp(.35*np.sin(m/170))
    fig, a = plt.subplots()
    a.fill_between(m, middle*.5, middle*2.0, color="#F0E442", lw=0, label=r"Expected $\pm2\sigma$")
    a.fill_between(m, middle*.7, middle*1.4, color="#56B4E9", lw=0, label=r"Expected $\pm1\sigma$")
    a.plot(m, middle, "k--", lw=1, label="Expected")
    a.plot(m, seen, "k-", marker="o", ms=2.5, label="Observed")
    a.plot(m, 4e3*np.exp(-m/170), color="#D55E00", label="Predicted")
    a.set(yscale="log", xlim=(400, 2000), ylim=(.03, 4e3), xlabel="Resonance mass [GeV]", ylabel="95% CL limit on $\\sigma B$ [fb]")
    a.legend(loc="upper right")
    figures.save(fig, "limits", "Invented 95% CL upper limits on cross section times branching fraction. Solid: observed, with a marker at each tested mass. "
                 "Dashed: expected, with its 68% and 95% bands. Masses where the prediction lies above the observed limit are excluded.")


def plane():
    """An exclusion contour from a scan in which some points failed, beside the published one."""
    figures.style()
    points = []
    for x in np.arange(200, 1001, 100):
        for y in np.arange(0, x-99, 100):
            value = .25*np.exp(x/400)*np.exp(y/350)/2
            points.append(dict(x=float(x), y=float(y), value=None if (x, y) in {(700, 200)} else float(value)))
    fig, a = plt.subplots()
    figures.plane(a, points, 1, "Observed limit")
    figures.plane(a, [dict(p, value=p["value"] and 1.25*p["value"]) for p in points], 1, "Expected limit", linestyle="--", show=False)
    edge = np.linspace(430, 805, 40)  # read from the data table of the paper
    a.plot(edge, 350*(np.log(8)-(edge+25)/400), color="#0072B2", ls="-.", label="Published observed limit")
    a.set(xlim=(150, 1050), ylim=(-40, 1250), xlabel="Parent mass [GeV]", ylabel="Invisible particle mass [GeV]")
    a.legend(loc="upper left")
    figures.save(fig, "plane", "Invented 95% CL exclusion in a plane of two masses. The region to the left of each contour is excluded. "
                 "Dash-dotted: the published observed limit. Dots: calculated points. Cross: a failed point. Each contour stops there instead of passing over it.")


def matrix():
    """A signed matrix with its values."""
    figures.style()
    names = ["Jet energy", "Lepton energy", "Luminosity", "Cross section"]
    c = np.array([[1, .35, .02, -.1], [.35, 1, 0, .05], [.02, 0, 1, -.6], [-.1, .05, -.6, 1]])
    fig, a = plt.subplots(figsize=(3.4, 2.7))
    im = a.imshow(c, cmap="RdBu_r", vmin=-1, vmax=1)
    for (i, j), v in np.ndenumerate(c):
        a.text(j, i, f"{v:.2f}", ha="center", va="center", fontsize=7, color="white" if abs(v) > .7 else "black")
    a.set_xticks(range(4), names, rotation=30, ha="right")
    a.set_yticks(range(4), names)
    a.tick_params(which="both", length=0)
    fig.colorbar(im, label="Correlation")
    figures.save(fig, "matrix", "Invented correlations between four fitted parameters. Red is positive and blue is negative.")


if __name__ == "__main__":
    for draw in (spectrum, limits, plane, matrix):
        draw()
```

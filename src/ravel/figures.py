"""Figures fit to print: one style, a check, a save that keeps the caption and the numbers, mass planes and areas that pass a scan.

    from ravel import figures
    figures.style()                                # column width; style("page") for full width
    fig, ax = plt.subplots()
    ...                                            # ordinary matplotlib. Label every curve and every axis with its unit
    figures.save(fig, "spectrum", "What is shown, and what to look at.")   # writes .pdf, .png and .json

Open the PNG before you hand it over. The check sees covered, clipped, empty and missing things. It cannot see
whether the physics is right. Never remove a curve to satisfy it.
"""
import csv
import hashlib
import json
import re
from pathlib import Path

import matplotlib
import numpy as np

matplotlib.use("Agg")
from matplotlib import cm, collections, container, image, patches  # noqa: E402

# Okabe and Ito. Readers with colour blindness can tell these apart. Vary the line style too.
COLORS = ["#000000", "#D55E00", "#0072B2", "#009E73", "#CC79A7", "#E69F00", "#56B4E9"]


def style(width="column"):
    """Journal width, readable type, ticks on all sides. No experiment name: these are our results."""
    try:
        import mplhep  # noqa: F401  registers its fonts
    except ImportError:
        pass
    w = {"column": 3.4, "page": 7.0}[width]
    known = {f.name for f in matplotlib.font_manager.fontManager.ttflist}
    matplotlib.rcParams.update(matplotlib.rcParamsDefault)
    matplotlib.use("Agg")
    matplotlib.rcParams.update({
        "figure.figsize": (w, .78*w if width == "column" else .5*w), "figure.dpi": 150, "savefig.dpi": 300,
        "figure.constrained_layout.use": True, "pdf.fonttype": 42, "font.family": "sans-serif",
        "font.sans-serif": [f for f in ("TeX Gyre Heros", "Helvetica", "Arial", "DejaVu Sans") if f in known],
        "mathtext.fontset": "stixsans", "font.size": 8, "axes.labelsize": 9, "legend.fontsize": 7.5,
        "legend.frameon": False, "xtick.labelsize": 8, "ytick.labelsize": 8, "lines.linewidth": 1.3, "axes.linewidth": .7,
        "xaxis.labellocation": "right", "yaxis.labellocation": "top", "errorbar.capsize": 0, "lines.markersize": 3.5,
        **{f"{a}tick.{k}": v for a in "xy" for k, v in {"direction": "in", "minor.visible": True, "major.size": 4,
                                                       "minor.size": 2, "major.width": .7, "minor.width": .5}.items()},
        "xtick.top": True, "ytick.right": True, "axes.prop_cycle": matplotlib.cycler(color=COLORS)})


def _data(ax):
    return [a for a in [*ax.lines, *ax.patches, *ax.collections, *ax.images] if a.get_visible()]


def _boxes(ax):
    legend = ax.get_legend()
    return ([("the legend", legend)] if legend else []) + [
        (f"{t.get_text().splitlines()[0][:40]!r}", t) for t in ax.texts if t.get_text().strip() and t.get_visible()]


def _overlap(a, b):
    """The shared area as a fraction of the smaller box."""
    w, h = min(a.x1, b.x1)-max(a.x0, b.x0), min(a.y1, b.y1)-max(a.y0, b.y0)
    return w*h/max(1, min(a.width*a.height, b.width*b.height)) if w > 0 and h > 0 else 0


def _flat(a):
    """A fill that a label may sit on."""
    return (isinstance(a, (collections.QuadMesh, collections.PolyCollection, image.AxesImage))
            or isinstance(a, cm.ScalarMappable) and getattr(a, "filled", False))


def _numbers(v):
    v = np.ma.filled(np.ma.asarray(v, float), np.nan).ravel()
    if len(v) > 2000:
        return dict(count=len(v), low=float(np.nanmin(v)), high=float(np.nanmax(v)))
    return [float(f"{x:.6g}") if np.isfinite(x) else None for x in v]


def _label(a):
    text = str(a.get_label() or "")
    return "" if text.startswith("_") else text


def _counts(label, tops, edges, bottoms, across=False):
    """y is where each bin ends on the axis. In a stack a bin starts at base, so it holds y - base."""
    return (dict(kind="horizontal counts" if across else "counts", label=label, y=_numbers(tops), edges=_numbers(edges))
            | (dict(base=_numbers(bottoms)) if bottoms is not None and np.any(bottoms) else {}))


def drawn(ax):
    """The numbers in the picture itself, so a reviewer can compare them with the result."""
    rows, used = [], set()
    for c in ax.containers:
        used |= {id(x) for x in c.get_children()}
        if isinstance(c, container.ErrorbarContainer):
            line, _, bars = c
            row = dict(kind="points", label=_label(c))
            if line is not None:
                row.update(x=_numbers(line.get_xdata()), y=_numbers(line.get_ydata()))
            bars = list(bars)
            for has, key, axis in ((c.has_xerr, "xerr", 0), (c.has_yerr, "yerr", 1)):
                if has:
                    segs = bars.pop(0).get_segments()[:20000]
                    # A bar whose size is not a number is not drawn. Its place stays, so a reviewer sees which points have none.
                    row[key] = [_numbers(s[:, axis]) if s.ndim == 2 else None for s in segs]
                    if none := [i for i, s in enumerate(segs) if s.ndim < 2]:
                        row["no_" + key] = none
            rows.append(row)
        elif isinstance(c, container.BarContainer):
            across = c.orientation == "horizontal"
            bars = [(p.get_y(), p.get_height(), p.get_x(), p.get_width()) if across else (p.get_x(), p.get_width(), p.get_y(), p.get_height()) for p in c]
            rows.append(_counts(_label(c), [low+size for _, _, low, size in bars], [b[0] for b in bars] + [sum(b[:2]) for b in bars[-1:]], [b[2] for b in bars], across))
    for a in _data(ax):
        if id(a) in used:
            continue
        if isinstance(a, patches.StepPatch):
            rows.append(_counts(_label(a), *a.get_data(), a.orientation == "horizontal"))
        elif a in ax.lines:
            rows.append(dict(kind="line", label=_label(a), x=_numbers(a.get_xdata()), y=_numbers(a.get_ydata())))
        elif isinstance(a, collections.PathCollection):
            xy = np.ma.asarray(a.get_offsets())
            rows.append(dict(kind="points", label=_label(a), x=_numbers(xy[:, 0]), y=_numbers(xy[:, 1])))
        elif isinstance(a, (collections.QuadMesh, image.AxesImage)):
            rows.append(dict(kind="map", label=_label(a), value=_numbers(a.get_array())))
        elif isinstance(a, patches.Polygon) or isinstance(a, collections.PolyCollection) and a.get_array() is None:
            # hist(histtype="step") and fill_between draw outlines. Their corners are the bin edges and the values.
            for path in a.get_paths() if isinstance(a, collections.Collection) else [a.get_path()]:
                rows.append(dict(kind="outline, corner by corner", label=_label(a), x=_numbers(path.vertices[:, 0]), y=_numbers(path.vertices[:, 1])))
        else:
            rows.append(dict(kind=type(a).__name__, label=_label(a)))
    return rows


def faults(fig):
    """(what must be fixed, what needs a look). Draws the figure with and without each object and compares."""
    stop, look = [], []
    engine = fig.get_layout_engine()
    fig.canvas.draw()
    fig.set_layout_engine("none")  # hiding an object must not move the others
    boxes = {ax: _boxes(ax) for ax in fig.axes}
    data = {ax: _data(ax) for ax in fig.axes}

    def pixels(hidden):
        for a in hidden:
            a.set_visible(False)
        fig.canvas.draw()
        shot = np.asarray(fig.canvas.buffer_rgba())[..., :3].astype(int)
        for a in hidden:
            a.set_visible(True)
        return shot

    def changed(a, b, least=24):
        return np.abs(a-b).max(axis=2) > least

    try:
        words = [b for row in boxes.values() for _, b in row]
        plain = pixels(words)
        height = plain.shape[0]
        for n, ax in enumerate(fig.axes, 1):
            here = f"Panel {n}" if len(fig.axes) > 1 else "The figure"
            if ax.axison and not changed(plain, pixels(words + data[ax])).any():
                stop.append(f"{here} shows no data.")
                continue
            rows = drawn(ax)
            counts = [r for r in rows if r["kind"].endswith("counts")]
            if counts and len(counts) == len(rows) and not any(any([r["y"]["low"], r["y"]["high"]] if isinstance(r["y"], dict) else r["y"]) for r in counts):
                stop.append(f"{here} shows only zeros.")
            handles, labels = ax.get_legend_handles_labels()
            for h, text in zip(handles, labels):
                parts = [x for x in h.get_children() if x is not None] if isinstance(h, container.Container) else [h]
                i = next((i for i, c in enumerate(ax.containers) if c is h), 0)
                if 0 < i < len(rows) and rows[i]["kind"] == "points" and not rows[i].get("x") and not _label(ax.containers[i-1]):
                    parts += ax.containers[i-1].get_children()  # mplhep puts the label on an empty copy that follows the error bars
                if changed(plain, pixels(words + parts), 8).sum() < 4:
                    stop.append(f"{here}: nothing is visible for {text!r}. It is empty, outside the axes or hidden under another curve.")
            legend = ax.get_legend()
            for t in legend.get_texts() if legend else []:
                if t.get_text() not in labels:
                    look.append(f"{here}: the legend names {t.get_text()!r}, but no drawn object carries that label.")
            solid = [a for a in data[ax] if not _flat(a)]
            ink = changed(pixels(words + [a for a in data[ax] if _flat(a)]), pixels(words + data[ax])) if solid else np.zeros((1, 1), bool)
            extents = [(name, b.get_window_extent()) for name, b in boxes[ax]]
            for i, (name, e) in enumerate(extents):
                under = ink[max(0, int(height-e.y1)):max(0, int(height-e.y0)), max(0, int(e.x0)):max(0, int(e.x1))].sum()
                if under > 20:
                    look.append(f"{here}: {name} covers drawn data.")
                inside = [e.x0 >= ax.bbox.x0-2, e.x1 <= ax.bbox.x1+2, e.y0 >= ax.bbox.y0-2, e.y1 <= ax.bbox.y1+2]
                apart = e.x1 <= ax.bbox.x0+2 or e.x0 >= ax.bbox.x1-2 or e.y1 <= ax.bbox.y0+2 or e.y0 >= ax.bbox.y1-2
                if not all(inside) and not apart:
                    look.append(f"{here}: {name} crosses the frame.")
                for other, o in extents[:i]:
                    if _overlap(e, o) > .1:
                        look.append(f"{here}: {name} overlaps {other}.")
            if any(ax.get_title(k) for k in ("left", "center", "right")):
                look.append(f"{here} has a title. Put it in the caption.")
        if fig.get_suptitle():
            look.append("The figure has a title. Put it in the caption.")
        ticks = []
        for ax in fig.axes:
            for axis, limits in ((ax.xaxis, ax.get_xlim()), (ax.yaxis, ax.get_ylim())):
                low, high = sorted(limits)
                for tick in axis.get_major_ticks() if ax.axison else []:
                    for t in (tick.label1, tick.label2):
                        if t.get_visible() and t.get_text().strip() and low <= tick.get_loc() <= high and not t.get_rotation() % 90:
                            ticks.append((axis, t.get_text(), t.get_window_extent()))
        for i, (one, a, e) in enumerate(ticks):
            for two, b, o in ticks[:i]:
                # The boxes of two axes touch at a corner without the characters doing so.
                if _overlap(e, o) > (.02 if one is two else .15):
                    look.append(f"The tick labels {b!r} and {a!r} collide.")
        page = fig.bbox
        for t in fig.findobj(matplotlib.text.Text):
            text = t.get_text()
            if not text.strip() or not t.get_visible():
                continue
            if raw := re.search(r"\w+_\w+", re.sub(r"\$[^$]*\$", "", text)):
                look.append(f"{raw.group()!r} is an internal name. Write what it means.")
            e = t.get_window_extent()
            axis_text = any(t in (ax.xaxis.label, ax.yaxis.label) for ax in fig.axes)
            if axis_text and (e.x0 < page.x0-1 or e.y0 < page.y0-1 or e.x1 > page.x1+1 or e.y1 > page.y1+1):
                look.append(f"{text[:40]!r} runs off the page.")
    finally:
        fig.set_layout_engine(engine)
    return stop, list(dict.fromkeys(look))


def check(fig):
    stop, look = faults(fig)
    return stop + look


def save(fig, stem, caption):
    """Write stem.pdf, stem.png and stem.json. An empty panel or a missing curve stops here."""
    if not caption.strip():
        raise ValueError("write a caption: what each curve and band is, what to look at and what it means")
    stop, look = faults(fig)
    if stop:
        raise ValueError(" ".join(stop))
    stem = Path(stem)
    out = {k: stem.with_name(stem.name+"."+k) for k in ("pdf", "png", "json")}
    fig.savefig(out["pdf"], metadata={"CreationDate": None})
    fig.savefig(out["png"])
    panels = [dict(x=ax.get_xlabel(), y=ax.get_ylabel(), xlim=_numbers(ax.get_xlim()), ylim=_numbers(ax.get_ylim()),
                   xscale=ax.get_xscale(), yscale=ax.get_yscale(), drawn=drawn(ax)) for ax in fig.axes]
    out["json"].write_text(json.dumps(dict(caption=caption.strip(), look_at=look, width_inches=float(fig.get_figwidth()),
        png=hashlib.sha256(out["png"].read_bytes()).hexdigest(), panels=panels), indent=1, allow_nan=False))
    for line in look:
        print("Look at this:", line)
    return look


def plane(ax, points, level, label, *, color="black", linestyle="-", show=True):
    """Draw where a scanned quantity crosses a level in a plane of two parameters. Set the axis scales first.

    Each point is a dict with x, y and value. Give value=None where the calculation failed or was not run, and
    bound=True where the value is only a limit on the true one. The contour interpolates log(value) between
    neighbouring points in the scale of the axes. It stops at a failed point. It is never smoothed."""
    from matplotlib.figure import Figure
    from matplotlib.tri import Triangulation
    xy = np.array([[p["x"], p["y"]] for p in points], float)
    z = np.array([np.nan if p["value"] is None else p["value"] for p in points], float)
    good = np.isfinite(z) & (z > 0)
    logs = [ax.get_xscale() == "log", ax.get_yscale() == "log"]
    uv = np.column_stack([np.log10(c) if g else c for c, g in zip(xy.T, logs)])
    low, span = uv.min(0), np.ptp(uv, axis=0)
    unit = (uv-low)/span
    tri = Triangulation(*unit.T)
    tri.set_mask(~good[tri.triangles].all(axis=1))
    height = np.log10(np.where(good, z, level)/level)
    paths, note = [], ""
    if good.any() and height[good].min() < 0 < height[good].max():
        found = Figure().subplots().tricontour(tri, height, levels=[0.])
        for seg in found.allsegs[0]:
            if len(seg) > 1:
                back = np.asarray(seg)*span + low
                paths.append(np.column_stack([10**c if g else c for c, g in zip(back.T, logs)]).tolist())
    if paths:
        joined = np.vstack([np.vstack([p, [[np.nan, np.nan]]]) for p in paths])
        ax.plot(*joined.T, color=color, ls=linestyle, label=label)
    else:
        side = "below" if good.any() and height[good].max() <= 0 else "above" if good.any() and height[good].min() >= 0 else "on both sides of"
        note = f"No contour for {label!r}: the calculated points are {side} {level:g}" + (
            "." if side != "on both sides of" else ", but never next to each other.")
        print(note)
    bound = np.array([bool(p.get("bound")) for p in points]) & good
    if show:
        for pick, kw in ((good & ~bound, dict(marker=".", ms=2.5, color=".55", label="Calculated")),
                         (bound, dict(marker="v", ms=3.5, mfc="none", color=".35", label="Bound only")),
                         (~good, dict(marker="x", ms=4, color=COLORS[1], label="Failed or not run"))):
            if pick.any():
                ax.plot(*xy[pick].T, ls="none", zorder=1, **kw)
    return dict(segments=len(paths), paths=paths, failed=int((~good).sum()), bounds=int(bound.sum()), note=note)


def _cell(v):
    """A number as a number, true and false as 1 and 0, an empty cell as None."""
    v = {"true": 1, "false": 0}.get(str(v).strip().lower(), v)
    try:
        return float(v) if float(v) == float(v) else None
    except (TypeError, ValueError):
        return v or None


def region(ax, table, x, y, passes, label, *, hidden="", color=COLORS[3], show=True):
    """Fill the area that passes a scan. Its corners are computed points that pass, and it never runs over a computed one that fails.

    table is the whole table of the scan, all its samples together: the CSV file, a DataFrame or a list of dicts. A list
    of points that somebody picked, or one sample, hides those that failed. x and y are names of its columns.
    passes(row) says whether a point passes every cut that the label claims. In a row, numbers are numbers and an empty cell is None.
    Two values of x are joined only if both have a point that passes and no other value between them was computed.
    At one x the area ends at a point that fails. If other parameters were varied that the plane does not show, name them
    in hidden: the area then spans all that passes at each x. The note says what is filled, why the rest is not, and how
    many failing points lie inside. Say it in the caption."""
    if isinstance(table, (str, Path)):
        table = csv.DictReader([t for t in Path(table).read_text().splitlines() if not t.startswith("#")])
    elif hasattr(table, "to_dict"):
        table = table.to_dict("records")
    at = {}  # each computed x, with whether a point passes at each y there
    for row in ({k: _cell(v) for k, v in r.items()} for r in table):
        if row[x] is not None:
            here, good = at.setdefault(float(f"{row[x]:.9g}"), {}), bool(passes(row))
            if row[y] is not None:
                here[row[y]] = here.get(row[y], False) or good
    spans = {}
    for v, here in sorted(at.items()):
        spans[v], on = [], False
        for w in sorted(here):
            if here[w]:
                spans[v] = [*spans[v][:-1], (spans[v][-1][0], w)] if on else [*spans[v], (w, w)]
            on = here[w] or bool(hidden and on)
    cells, filled = [], []
    for a, b in zip(spans, list(spans)[1:]):
        new = [[(a, p[0]), (b, q[0]), (b, q[1]), (a, p[1])] for p in spans[a] for q in spans[b] if hidden or p[0] <= q[1] and q[0] <= p[1]]
        if new:
            cells += new
            filled = [*filled[:-1], (filled[-1][0], b)] if filled and filled[-1][1] == a else [*filled, (a, b)]
    if cells:
        ax.add_collection(collections.PolyCollection(cells, color=color, alpha=.35, lw=0, zorder=1, label=label))
    if any(spans.values()):
        ax.plot(*np.array([p for v, s in spans.items() for low, high in s for p in ((v, low), (v, high), (np.nan, np.nan))]).T,
                color=color, lw=1.6, marker=".", ms=3, zorder=2, label="_" if cells else label)
    if show:
        for good, kw in ((True, dict(marker=".", ms=2.5, color=color, label="Passes")), (False, dict(marker="x", ms=2.5, mew=.6, color=".55", label="Computed, fails"))):
            if xy := [(v, w) for v, here in at.items() for w, ok in here.items() if ok == good]:
                ax.plot(*zip(*xy), ls="none", zorder=1.5, **kw)
    ax.autoscale_view()
    good, order = [v for v, s in spans.items() if s], list(spans)
    apart = [(a, b, order.index(b)-order.index(a)-1) for a, b in zip(good, good[1:]) if not any(c <= a and b <= d for c, d in filled)]
    between, unmet = [f"{a:g} and {b:g} ({n})" for a, b, n in apart if n], [f"{a:g} and {b:g}" for a, b, n in apart if not n]
    inside = sum(low < w < high for v, s in spans.items() for low, high in s for w, ok in at[v].items() if not ok)
    note = (f"{label}: {len(at)} values of {x} were computed, and a point passes at {len(good)}. Filled: "+(", ".join(f"{a:g} to {b:g}" for a, b in filled) or "nothing")
            + f". Not joined, because nothing passes at computed values between them (how many): {', '.join(between)}"*bool(between)
            + f". Not joined, because their ranges of {y} do not meet: {', '.join(unmet)}. If other parameters were varied too, name them in hidden"*bool(unmet)
            + f". Failing points inside, for other values of {hidden}: {inside}"*bool(inside)
            + ". No computed point fails, so only the end of the table bounds it. Is this the whole table?"*all(all(h.values()) and h for h in at.values()))
    print(note)
    return dict(filled=filled, passing=good, inside=inside, cells=cells, note=note)

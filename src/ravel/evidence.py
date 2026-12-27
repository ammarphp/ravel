"""Grouped weighted spectrum with a ratio-estimator covariance, and the counters of MadAnalysis 5 as sums of weights.

events_b = exposure * sigma * efficiency * branching * sum_i w_i R_ib / sum_i w_i

The denominator comes from the same generated rows as the numerator, so the
covariance linearizes the ratio over independent groups instead of treating
sum(w) as a fixed or independent number.
"""

from __future__ import annotations

import gzip
import math
import re
from collections.abc import Hashable, Mapping, Sequence
from pathlib import Path

import numpy as np
from numpy.typing import ArrayLike

PB_TO_FB = 1000.0

ASSUMPTIONS = [
    "each row is one generated event of the stated population; rows failing selection stay as all-zero responses",
    "groups (each row when no groups are given) are independent, identically distributed primary samples",
    "normalization divides by the signed sum of generated weights of the events the cross section describes (after a matching veto, the events that survive it); cross section pb -> fb (x1000), exposure in fb^-1",
    "efficiency and branching are fixed, exact, and applied once outside the represented process",
    "covariance is first-order ratio linearization over group totals with G/(G-1) finite-group correction",
]
LIMITATIONS = [
    "Monte Carlo statistical covariance only: no exposure, cross-section, efficiency, branching or modelling uncertainty",
    "a zero-acceptance bin has zero value and zero variance; that is not an upper limit",
    "linearization is unreliable with few groups, low effective sample size or strong weight cancellation",
]


def spectrum(weights: ArrayLike, responses: ArrayLike, *, exposure_fb: float, cross_section_pb: float,
             population: str, bins: Sequence[str], groups: Sequence[Hashable] | None = None,
             efficiency: float = 1.0, branching: float = 1.0) -> dict:
    """Expected events per bin and their covariance, as plain JSON-ready data.

    responses[i, b] is row i's selection times efficiency in bin b. Per-row
    differences (variant - nominal on the same rows) give a paired delta.
    """
    w = np.asarray(weights, dtype=float)
    r = np.asarray(responses, dtype=float)
    labels = [str(b) for b in bins]
    if any(not b.strip() for b in labels) or len(set(labels)) != len(labels):
        raise ValueError("each bin needs a distinct nonempty label")
    if not labels or w.ndim != 1 or w.size == 0 or r.shape != (w.size, len(labels)):
        raise ValueError("need weights (n,), responses (n, len(bins)), n >= 1 and at least one bin")
    if not (np.isfinite(w).all() and np.isfinite(r).all()):
        raise ValueError("weights and responses must be finite")
    if not isinstance(population, str) or not population.strip():
        raise ValueError("population must be a nonempty definition")
    # Written as `not a < x` so NaN fails too.
    if not (0 < exposure_fb < np.inf and 0 < abs(cross_section_pb) < np.inf):
        raise ValueError("exposure_fb must be positive, cross_section_pb finite and not zero")
    if not (0 < efficiency <= 1 and 0 < branching <= 1):
        raise ValueError("efficiency and branching must be in (0, 1]")

    ids = np.arange(w.size) if groups is None else np.asarray(groups)
    if ids.shape != w.shape:
        raise ValueError("groups must give one ID per row")
    _, inv = np.unique(ids, return_inverse=True)
    n_groups = int(inv.max()) + 1
    if n_groups < 2:
        raise ValueError("uncertainty unresolvable: need at least two independent groups")

    y = w[:, None] * r
    group_y = np.zeros((n_groups, r.shape[1]))
    np.add.at(group_y, inv, y)
    group_w = np.bincount(inv, weights=w, minlength=n_groups)
    sumw = float(w.sum())
    if not np.isfinite(sumw) or not sumw * cross_section_pb > 0:  # interference alone can have both negative
        raise ValueError("the signed sum of the generated weights and cross_section_pb need the same sign")

    ratio = group_y.sum(axis=0) / sumw
    resid = group_y - group_w[:, None] * ratio
    resid -= resid.mean(axis=0)  # zero by construction of ratio; removes rounding drift
    cov = n_groups / (n_groups - 1) * (resid.T @ resid) / sumw**2
    scale = exposure_fb * cross_section_pb * PB_TO_FB * efficiency * branching
    values, cov = scale * ratio, scale**2 * cov
    if not (np.isfinite(values).all() and np.isfinite(cov).all()):
        raise ValueError("nonfinite result")

    sumw2 = float(w @ w)
    if not np.isfinite(sumw2) or sumw2 <= 0:
        raise ValueError("unrepresentable second moment")
    abs_y = np.abs(y).sum(axis=0)
    return {
        "values": values.tolist(),
        "covariance": cov.tolist(),
        "unit": "events",
        "bins": labels,
        "population": population,
        "generated": int(w.size),
        "groups": n_groups,
        "sumw": sumw,
        "sumw2": sumw2,
        "sum_abs_weights": float(np.abs(w).sum()),
        "effective_sample_size": sumw**2 / sumw2,
        # |sum w R| / sum |w R| per bin: 1 means no cancellation, near 0 means heavy cancellation.
        "cancellation": [float(abs(t) / a) if a else None for t, a in zip(y.sum(axis=0), abs_y)],
        "zero_acceptance_bins": [b for b, col in zip(labels, r.T) if not col.any()],
        "assumptions": list(ASSUMPTIONS),  # copies, so callers cannot mutate module state
        "limitations": list(LIMITATIONS),
    }


def stratified(channels: Mapping, *, fractions: Mapping[str, float], exposure_fb: float,
               population: str, bins: Sequence[str]) -> dict:
    """Add disjoint, independently generated slices. Each retains its own signed denominator.

    Specify one rate per channel. An inclusive parent rate still needs the
    slice fraction. A filtered rate includes it. Fractions and rates are fixed.
    """
    if not channels or not isinstance(population, str) or not population.strip():
        raise ValueError("identify the parent and its simulated channels")
    if not all(0 < f <= 1 for f in fractions.values()) or not math.isclose(
            math.fsum(fractions.values()), 1., rel_tol=0, abs_tol=1e-9):
        raise ValueError("list all positive parent fractions, including unsupported slices")
    out = {}
    for name, ch in channels.items():
        keys = {"inclusive_pb", "filtered_pb"} & ch.keys()
        if (name not in fractions or len(keys)!=1 or not {"weights","responses"} <= ch.keys()
                or ch.keys()-keys-{"weights","responses","groups"}):
            raise ValueError(f"{name}: declare one rate, weights, responses, optional groups and a fraction")
        rate = keys.pop()
        apply = rate == "inclusive_pb"
        share = fractions[name] if apply else 1.
        row = spectrum(ch["weights"], ch["responses"], groups=ch.get("groups"),
                       exposure_fb=exposure_fb, cross_section_pb=ch[rate], branching=share,
                       population=f"{population}: {name}", bins=bins)
        row.update(fraction=fractions[name], cross_section_pb=ch[rate], fraction_applied=apply,
                   precut_events=exposure_fb*PB_TO_FB*ch[rate]*share)
        out[name] = row
    # A missing channel measures nothing. Never extrapolate the covered yield
    # or count it as a zero observation in a coverage or limit calculation.
    combined = {k:np.sum([r[k] for r in out.values()], axis=0).tolist() for k in ("values","covariance")}
    return dict(**combined, unit="events", bins=next(iter(out.values()))["bins"], population=population,
                precut_events=math.fsum(r["precut_events"] for r in out.values()),
                covered_fraction=math.fsum(fractions[c] for c in out), channels=out,
                unsupported={c:f for c,f in fractions.items() if c not in out},
                assumptions=["Mutually exclusive truth slices. Independent samples. Fixed rates and fractions."],
                limitations=["Covered population only. No shared systematic or transfer uncertainty.",
                             "Check rate definitions and per-slice precut yields against independent evidence."])


def counters(*samples, generated) -> dict:
    """What passes each cut of a search in MadAnalysis 5, as sums of weights over everything that was generated.

    samples: the folders OUT/Output/SAF/SAMPLE of the parts of one sample, which are added. In every ANALYSIS/Cutflows/REGION.saf a cut has the number
    of events and below it the sums of their weights and squared weights, each for positive and for negative weights.
    generated: the signed weight sum of all events before the analysis, or the HepMC files that it read.

    A search can multiply every weight by an efficiency, some before their first counter. The number of events hides it, and a ratio to the first
    counter cancels it, as in MadAnalysis' own limit. Here it shows in the efficiency of the first row. The last row is what passes the region:
    yield = efficiency x rate x luminosity, with the same relative error."""
    files = [generated] if isinstance(generated, (str, Path)) else generated
    total = float(generated) if np.isscalar(files) else math.fsum(w for f in files for w in _weights(f))
    if not 0 < abs(total) < math.inf:
        raise ValueError(f"the weights of the generated events add up to {total}")
    regions = {}
    for sample in samples:
        found = sorted(Path(sample).glob("*/Cutflows/*.saf"))
        if not found or regions and {f"{f.parts[-3]}/{f.stem}" for f in found} != set(regions):
            raise ValueError(f"{sample} has " + ("other regions than the parts before it" if found else "no ANALYSIS/Cutflows/REGION.saf: give OUT/Output/SAF/SAMPLE"))
        for f in found:
            rows = re.findall(r'Counter>\s*"([^"]*)".*\n(.*)# nentries\n(.*)# sum of weights\n(.*)# sum of weights\^2', f.read_text())
            cuts, sums = [r[0] for r in rows], np.array([[line.split() for line in r[1:]] for r in rows], dtype=float)
            before = regions.setdefault(f"{f.parts[-3]}/{f.stem}", (cuts, 0 * sums))
            if before[0] != cuts:
                raise ValueError(f"{f} has other cuts than the same region of the parts before it")
            regions[f"{f.parts[-3]}/{f.stem}"] = cuts, before[1] + sums
    out = {}
    for name, (cuts, sums) in regions.items():  # sums[cut, events or weights or squares, positive or negative]
        out[name] = [dict(cut=c, events=[int(n) for n in e], sumw=float(w[0] - abs(w[1])), sumw2=float(v.sum()), efficiency=float((w[0] - abs(w[1])) / total),
                          error=float(v.sum() ** 0.5 / abs(total))) for c, (e, w, v) in zip(cuts, sums)]
        if out[name][0]["efficiency"] > 1.001:
            raise ValueError(f"{name} counted {out[name][0]['sumw']:g} and generated is {total:g}: give the weight sum of the same events")
    return {"generated": total, "regions": out}


def _weights(path):
    """The first weight of every event in a HepMC text file, of version 2 or 3."""
    with (gzip.open if str(path).endswith(".gz") else open)(path, "rt") as f:
        three = event = False
        for line in f:
            if line.startswith("HepMC::Asciiv3"):
                three = True
            elif line.startswith("E "):
                event, words = True, line.split()
                if not three:  # the weights stand behind the random states
                    yield float(words[13 + int(words[11])])
            elif three and event and line.startswith("W "):  # the first line with W names the weights
                event = False
                yield float(line.split()[1])

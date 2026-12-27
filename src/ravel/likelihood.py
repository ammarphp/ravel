"""Fit one HistFactory workspace with pyhf and return a JSON-safe summary.

Public entries: `fit`, `careful` for a program that calls pyhf itself, `upper_limit` and `crossing` for a limit from any fit program, `measured` for
a limit from a measured spectrum, `refit` for a published spectrum with the background that the paper fitted to it, and `noise` for what the finite
number of simulated signal events does to a limit. No scheduling, network or model calls; the graph decides what the numbers mean. Every fit carries its conventions and limitations.
"""

from __future__ import annotations

import ctypes
import functools
import json
import logging
import math
import sys
from contextlib import suppress

import numpy as np
import pyhf
from scipy.optimize import OptimizeResult, brentq, least_squares
from scipy.stats import chi2, norm

from . import checks

TOLERANCE = 1e-5  # of -2lnL: a fit ends when one more step would gain less
STEPS = 200
SMALL = 1e-6  # step for the slope of the expected counts
STEP = 1e-3  # finite-difference step at unit strength
RANK = 1e-7  # smallest/largest Hessian eigenvalue floor: a numerical rank test, not a physics cut

CONVENTIONS = {
    "observed": "main and auxiliary data exactly as supplied in the workspace; whether they are real, blinded or Asimov is not checked",
    "expected": "pyhf asymptotic CLs band from background-only (poi=0) Asimov data with nuisances profiled on the observed data",
    "injection": "pre-fit Asimov: model expectation at the suggested init with poi=injection, auxdata included; built from the fit templates",
    "cls": "CLs = CLs+b / CLb at the tested poi, test statistic qtilde, asymptotic formulae",
    "error": "sqrt(diag(2 inv(H))), H = central finite-difference Hessian of pyhf -2lnL over the free parameters; null when not positive definite or a parameter is at a bound",
    "pull": "(fitted - suggested init) / pre-fit width, constrained parameters only; constraint = error / pre-fit width",
    "impact": "change of fitted poi when one free parameter is fixed at fitted value +-1 post-fit error and the rest are refitted",
}
LIMITATIONS = [
    "asymptotic CLs only; compare with toys for low counts, weak identification or parameter boundaries",
    "injection recovery uses the fit templates, so it checks implementation and identifiability, not bias or coverage",
    "symmetric Hessian errors; no profile-likelihood (MINOS-style) intervals",
    "no goodness of fit or look-elsewhere correction",
    "only the workspace's default measurement and pyhf's default interpolation codes",
]


def _num(x) -> float | None:
    """JSON-safe float: NaN and infinity become None."""
    x = float(np.asarray(x, dtype=float).item())
    return x if math.isfinite(x) else None


@functools.lru_cache(maxsize=8)
def _counts(pdf):
    """The expected counts as a function of the parameters, from a copy of the model in which every region numbers its samples. pyhf's arrays grow with
    the number of sample names, and a published likelihood can have other names in every region."""
    channels = [{**c, "samples": [{**s, "name": f"{i:03d}"} for i, s in enumerate(c["samples"])]} for c in pdf.spec["channels"]]
    copy = pyhf.Model({**pdf.spec, "channels": channels}, validate=False, poi_name=pdf.config.poi_name, modifier_settings=pdf.config.modifier_settings,
                      clip_sample_data=pdf.main_model.clip_sample_data, clip_bin_data=pdf.main_model.clip_bin_data)
    order, test = [pdf.config.par_names.index(name) for name in copy.config.par_names], np.array(pdf.config.suggested_init()) + 0.1

    def counts(x):
        constraints = pdf.constraint_model.make_pdf(x)
        return np.concatenate([copy.expected_actualdata(x[order]), constraints.expected_data() if constraints else []])
    return counts if np.allclose(counts(test), pdf.expected_data(test), rtol=1e-9) else lambda x: np.asarray(pdf.expected_data(x), dtype=float)


def _descend(nll, pdf, data, x, limits):
    """Lowest minimum from x by damped Newton steps. Only the expected counts are differentiated, so a likelihood with hundreds of parameters
    takes seconds, and no narrow slope makes it stand still. How the counts themselves bend is learned from step to step."""
    low, high = np.transpose(limits)
    sets = [pdf.config.param_set(name) for name in pdf.config.auxdata_order]
    width = np.concatenate([[np.nan] * pdf.config.nmaindata, *(p.width() if p.pdf_type == "normal" else [np.nan] * p.n_parameters for p in sets)])
    normal, seen, each = width > 0, data > 0, np.eye(len(x))
    counts, value, damping, bend, last = _counts(pdf), nll(x), 1e-3, 0 * each, None
    start, steps = counts(x), SMALL * 10.0 ** np.arange(16)  # a strength that runs to a million times the prediction needs a longer step: the first that moves a count
    tiny = np.array([next((h for h in steps if h < b - a and (np.abs(counts(x + h * e) - start) > 1e-7 * np.abs(start)).any()), SMALL) if b - a > 10 else SMALL for e, a, b in zip(each, low, high)])
    for _ in range(STEPS if math.isfinite(value) else 0):
        n, shift = counts(x), np.where(x + tiny < high, tiny, -tiny)
        slopes = np.array([(counts(x + s * e) - n) / s if a < b else 0 * n for s, e, a, b in zip(shift, each, low, high)])
        down = slopes @ np.where(normal, (data - n) / width**2, np.where(seen, data / n, 0) - 1)
        curve = (slopes * np.where(normal, width**-2, np.where(seen, data / n**2, 0))) @ slopes.T
        if last:
            moved = x - last[0]
            miss = last[1] - down - (curve + bend) @ moved
            if abs(miss @ moved) > 1e-8 * np.linalg.norm(miss) * np.linalg.norm(moved):
                bend += np.outer(miss, miss) / (miss @ moved)
        last, free = (x, down), np.flatnonzero((low < high) & ~((x <= low) & (down < 0)) & ~((x >= high) & (down > 0)))
        box, scale = np.ix_(free, free), np.diag(np.diag(curve)[free] + SMALL * (SMALL / tiny[free])**2)
        gains = [down[free] @ np.linalg.solve(c[box] + 1e-9 * scale, down[free]) for c in (curve, curve + bend)]  # of a whole step, in -2lnL
        if max(np.abs(gains)) < TOLERANCE:
            i = pdf.config.poi_index  # a flat likelihood can hide a downhill step all the way to a bound
            if i in free:
                distance = (low if down[i] < 0 else high)[i] - x[i]
                if abs(distance)*curve[i, i] <= abs(down[i]) and (new := nll(step := x + distance*each[i])) < value:
                    return step, new
            return x, value
        for damping in damping * 10.0 ** np.arange(20):
            step = x.copy()  # what was learned of the bend counts only where it shows a valley
            move = np.linalg.solve((curve + bend if gains[1] > 0 else curve)[box] + damping * scale, down[free])
            step[free] += move / max(1, np.max(np.abs(move) / np.maximum(1, np.abs(x[free]))))  # a long leap could end in a higher valley
            step = np.clip(step, low, high)
            if (new := nll(step)) < value:
                x, value, damping = step, new, max(damping / 10, 1e-9)
                break
        else:
            if max(np.abs(gains)) < 0.01:  # rounding hides what is left
                return x, value
            break
    raise pyhf.exceptions.FailedMinimization(OptimizeResult(message=f"no valid minimum of -2lnL; lowest value reached {value:.6g}"))


class _Careful(pyhf.optimize.scipy_optimizer):
    """pyhf's optimizer with the descent above. It keeps its last fits: a limit repeats the free ones at every strength, and each new fit starts from the lowest."""
    done, seen, worst = (), (), 0
    limitations = LIMITATIONS

    def minimize(self, objective, data, pdf, *args, **kwargs):
        wanted = {k: v for k, v in kwargs.items() if k.startswith("return_")}  # the rest are settings of another minimizer
        errors = wanted.get("return_uncertainties") or wanted.get("return_correlations")
        return super().minimize(objective, data, pdf, *args, do_grad=False, **wanted, errors=errors, case=(pdf, np.asarray(data, float)))

    def _minimize(self, minimizer, func, x0, do_grad=False, bounds=None, fixed_vals=None, options=None):
        held, (pdf, data) = dict(fixed_vals or []), options["case"]
        if not any(pdf is x for x in self.seen):  # each likelihood once, never in the way of its fit; of many signals the worst so far is told
            self.seen = (*self.seen, pdf)
            with suppress(Exception):
                found = _noise(pdf)
                if "FLAG" in found and found["noise_share"] > self.worst:
                    self.worst = found["noise_share"]
                    print(f"ravel.likelihood.noise, {found['signal']}: {found['FLAG']}", file=sys.stderr)
        limits = [(float(held.get(i, lo)), float(held.get(i, hi))) for i, (lo, hi) in enumerate(bounds)]
        def nll(x):
            return float(np.asarray(func(x)).item())
        with np.errstate(all="ignore"):
            starts = [np.clip(x, *np.transpose(limits)) for x in (np.asarray(x0, float), *(y for other, y in self.done if other is pdf))]
            x, value = _descend(nll, pdf, data, min(starts, key=lambda x: np.nan_to_num(nll(x), nan=np.inf)), limits)
            if (pdf.expected_actualdata(x) < 0).any():
                self.limitations = [*LIMITATIONS, "A fit gave a negative expected event rate. Check the model bounds before using the fit or CLs."]
            self.done = [*self.done[-20:], (pdf, x)]
            m = None
            if options["errors"]:
                from iminuit import Minuit
                m = Minuit(nll, x)
                m.errordef, m.limits, m.fixed = 1, limits, [lo == hi for lo, hi in limits]
                if not m.hesse().accurate:
                    raise pyhf.exceptions.FailedMinimization(OptimizeResult(message="a minimum, but no valid errors from HESSE"))
        errors = {"unc": np.array(m.errors), "corr": m.covariance.correlation()} if m else {}
        return OptimizeResult(x=x, fun=value, success=True, minuit=m, **errors)


def _one_thread() -> list:
    """From about 100 parameters on, numpy's OpenBLAS wakes all its threads for each small step of a fit, and each waits for the rest: on a busy machine
    two limits took 128 and 470 s instead of 20 and 15. Only a program that fits is held to one, training keeps them all. Returns the numbers in force."""
    now = []
    with suppress(OSError):  # a system without /proc keeps its own number
        with open("/proc/self/maps") as f:
            libraries = {"/" + line.partition("/")[2].strip() for line in f if "openblas" in line}
        for library in map(ctypes.CDLL, libraries):
            for name in ("openblas_{}_num_threads", "openblas_{}_num_threads64_", "scipy_openblas_{}_num_threads", "scipy_openblas_{}_num_threads64_"):
                if hasattr(library, name.format("set")):
                    getattr(library, name.format("set"))(1)
                    now.append(getattr(library, name.format("get"))())
    return now


def careful() -> None:
    """Give every later pyhf fit of this program, `hypotest` and `upper_limit` included, the minimizer of `fit`, and its linear algebra one thread."""
    _one_thread()
    pyhf.set_backend("numpy", _Careful())


def _fit(model, data) -> dict:
    """Unconditional fit plus Hessian errors; pyhf raises if the minimizer fails."""
    cfg = model.config
    bounds, fixed = cfg.suggested_bounds(), cfg.suggested_fixed()
    pars, twice_nll = pyhf.infer.mle.fit(data, model, par_bounds=bounds, fixed_params=fixed, return_fitted_val=True)
    pars = np.asarray(pars, dtype=float)
    free = [i for i, f in enumerate(fixed) if not f]

    # A fixed displacement can leave a large strength with no measurable change in the likelihood.
    h = np.maximum(STEP, 1e-4 * np.abs(pars))
    shift = np.diag(h)[free]
    def nll(x):
        return np.asarray(pyhf.infer.mle.twice_nll(x, data, model)).item()
    hess = np.array([[nll(pars+a+b) - nll(pars+a-b) - nll(pars-a+b) + nll(pars-a-b) for b in shift] for a in shift]) / (4 * np.outer(h[free], h[free]))
    at_bounds = [cfg.par_names[i] for i in free if min(pars[i] - bounds[i][0], bounds[i][1] - pars[i]) < STEP]
    eig = np.linalg.eigvalsh(hess) if np.isfinite(hess).all() else np.array([np.nan])
    valid = bool(eig.min() > RANK * np.abs(eig).max()) and not at_bounds
    err = np.full(len(pars), np.nan)
    if valid:
        err[free] = np.sqrt(np.diag(2 * np.linalg.inv(hess)))
    return {"pars": pars, "err": err, "twice_nll": twice_nll, "valid": valid,
            "eigen_ratio": eig.min() / np.abs(eig).max(), "at_bounds": at_bounds}


def _impacts(model, data, res) -> list[dict] | None:
    """Rank free non-POI parameters by the POI shift when fixed at +-1 post-fit error."""
    if not res["valid"]:
        return None  # without post-fit errors the +-1 sigma points are undefined
    cfg, k = model.config, model.config.poi_index
    bounds, fixed = cfg.suggested_bounds(), cfg.suggested_fixed()
    rows = []
    for j in [j for j, f in enumerate(fixed) if not f and j != k]:
        shift = {}
        for side, sign in (("up", 1), ("down", -1)):
            init, fix = res["pars"].copy(), list(fixed)
            init[j], fix[j] = np.clip(init[j] + sign * res["err"][j], *bounds[j]), True
            refit = pyhf.infer.mle.fit(data, model, init_pars=init.tolist(), par_bounds=bounds, fixed_params=fix)
            shift[side] = _num(refit[k] - res["pars"][k])
        rows.append({"name": cfg.par_names[j], **shift})
    return sorted(rows, key=lambda r: -max(abs(r["up"] or 0), abs(r["down"] or 0)))


def fit(spec: dict, *, poi: float = 1.0, injection: float = 1.0, impacts: bool = False) -> dict:
    """Fit a HistFactory workspace to its supplied data and to injected Asimov data; give CLs at `poi`."""
    before = pyhf.get_backend()
    careful()
    try:
        return _summary(spec, poi, injection, impacts)
    finally:
        pyhf.set_backend(*before)


def _width(cfg):
    """The error of each parameter before the fit; NaN where nothing holds it."""
    width = np.full(cfg.npars, np.nan)
    for name in cfg.par_order:
        if cfg.param_set(name).constrained:
            width[cfg.par_slice(name)] = cfg.param_set(name).width()
    return width


def _summary(spec, poi, injection, impacts) -> dict:
    try:
        json.dumps(spec, allow_nan=False)
    except ValueError as err:
        raise ValueError("workspace contains NaN or infinite numbers") from err
    ws = pyhf.Workspace(spec)  # pyhf validates the schema
    model = ws.model()
    cfg, k = model.config, model.config.poi_index
    data = np.asarray(ws.data(model), dtype=float)
    lo, hi = cfg.suggested_bounds()[k]
    if cfg.suggested_fixed()[k]:
        raise ValueError(f"parameter of interest {cfg.poi_name} is fixed")
    for name, value in (("poi", poi), ("injection", injection)):
        if not lo <= value <= hi:
            raise ValueError(f"{name}={value} is outside the POI bounds [{lo}, {hi}]")
    init = np.asarray(cfg.suggested_init(), dtype=float)
    bins = np.array([f"{c}[{b}]" for c in cfg.channels for b in range(cfg.channel_nbins[c])])
    observed, nominal = data[: cfg.nmaindata], np.asarray(model.expected_actualdata(init), dtype=float)
    for bad, why in ((observed < 0, "negative observed counts"),
                     (nominal < 0, "negative nominal expected yield"),
                     ((nominal == 0) & (observed > 0), "observed events where nothing is expected (undefined control or missing sample)")):
        if bad.any():
            raise ValueError(f"{why} in {', '.join(bins[bad])}")

    width = _width(cfg)

    def table(res):
        return {"twice_nll": _num(res["twice_nll"]), "covariance_valid": res["valid"],
                "eigen_ratio": _num(res["eigen_ratio"]), "at_bounds": res["at_bounds"],
                "parameters": [{"name": n, "value": _num(v), "error": _num(e), "pull": _num((v - i) / w), "constraint": _num(e / w)}
                               for n, v, e, i, w in zip(cfg.par_names, res["pars"], res["err"], init, width)]}

    # In this order the free fit is held against the one at the tested strength and never lies above it.
    fixed, nll = pyhf.infer.mle.fixed_poi_fit(poi, data, model, return_fitted_val=True)
    obs = _fit(model, data)
    qtilde = 0. if obs["pars"][k] > poi else float(nll) - float(obs["twice_nll"])
    truth = init.copy()
    truth[k] = injection
    inj = _fit(model, np.asarray(model.expected_data(truth), dtype=float))
    cls, (clsb, clb), band = pyhf.infer.hypotest(poi, data, model, test_stat="qtilde", calctype="asymptotics",
                                                 return_tail_probs=True, return_expected_set=True)
    fitted, error = inj["pars"][k], inj["err"][k]
    try:
        told = _noise(model)
    except ValueError as err:
        told = {"why_not": str(err)}
    return {
        "conventions": CONVENTIONS,
        "model": {"pyhf": pyhf.__version__, "backend": "numpy/careful", "measurement": ws.get_measurement()["name"],
                  "poi": cfg.poi_name, "poi_bounds": [_num(lo), _num(hi)],
                  "channels": {c: cfg.channel_nbins[c] for c in cfg.channels},
                  "parameters": len(init), "free": int(sum(not f for f in cfg.suggested_fixed())),
                  "auxdata": len(data) - cfg.nmaindata},
        "observed": table(obs),
        "conditional": {"tested_poi": _num(poi), "twice_nll": _num(nll), "qtilde": _num(qtilde) if lo == 0 else None,
                        "parameters": dict(zip(cfg.par_names,map(_num,fixed))),
                        "fit_tolerance": TOLERANCE},
        "cls": {"tested_poi": _num(poi), "observed": _num(cls), "observed_clsb": _num(clsb), "observed_clb": _num(clb),
                "expected_band": [_num(c) for c in band], "expected_median": _num(band[2]),
                "band_order": "as returned by pyhf.infer.hypotest: ascending CLs, median in the middle"},
        "injection": {"injected": _num(injection), "fitted": _num(fitted), "error": _num(error),
                      "bias": _num(fitted - injection), "bias_over_error": _num((fitted - injection) / error),
                      "fit": table(inj)},
        "impacts": _impacts(model, data, obs) if impacts else None,
        "signal_noise": told,
        "limitations": pyhf.get_backend()[1].limitations,
    }



def upper_limit(cls, *, level: float = 0.05, start: float = 1.0, precision: float = 5e-4) -> dict | list[dict]:
    """The signal strength at which the CLs of any program falls to `level`. cls(strength) gives one CLs or several, such as pyhf's hypotest with
    return_expected_set=True (observed, then the expected band). Of several, each has a limit of its own, in a list.

    The value was tested itself: its CLs is within `precision` of the level (with simulated experiments, give their error). `between` holds the
    nearest tested strengths on both sides with their CLs. Where the fits fail, or CLs jumps or rises with the strength, value is None and `why`
    gives the reason. So an infinite or failed fit never turns into a limit."""
    seen, failed, single, noise = {}, {}, True, ". With simulated experiments, give their error as precision"

    def test(x, k=None):
        nonlocal single
        if x not in seen and x not in failed:
            try:
                raw = cls(x)
                single = np.ndim(raw) == 0 if isinstance(raw, (int, float, np.ndarray)) else False
                seen[x] = np.concatenate([np.ravel(np.asarray(c, dtype=float)) for c in ([raw] if single else raw)])
            except Exception as error:  # whatever the outside program raises
                failed[x] = f"{type(error).__name__}: {error}"
        return x in seen and (k is None or 0 <= seen[x][k] <= 1)  # NaN fails too

    def search(k):
        for n in range(60):
            good = sorted((x, float(c[k])) for x, c in seen.items() if test(x, k))
            low, high = [p for p in good if p[1] > level], [p for p in good if p[1] <= level]
            value, found = min(good, key=lambda p: abs(p[1] - level), default=(None, math.nan))
            if any(b[1] > a[1] + 4 * precision for a, b in zip(good, good[1:])):
                why = "CLs rises with the strength between tested points, so one of these fits failed. Try another start or another program" + noise
            elif abs(found - level) <= precision:
                why = None
            elif low and high and high[0][0] < low[-1][0] * 1.0001:  # a small step is the noise of the fits, a large one is no limit
                why = f"CLs jumps from {low[-1][1]:.3g} to {high[0][1]:.3g}" + noise if low[-1][1] - high[0][1] > 10 * precision else None
            elif low and high:  # between the two, where a straight line in the logarithm of CLs meets the level
                (a, p), (b, q) = low[-1], high[0]
                part = min(max(math.log(p / level) / math.log(p / max(q, level / 20)), 0.1), 0.9)
                if any(test(a + f * (b - a), k) for f in (part, 0.5, 0.25, 0.75)):  # where one fit fails, another beside it may work
                    continue
                why = "the fits between the two strengths fail"
            else:  # outward, until both sides are seen
                edge, step = (good[0] if high else good[-1] if low else [start])[0], 2 if n < 5 else 10
                if n < 12 and any(test(edge / f if high else edge * f, k) for f in (step, 1.5 * step, 2 * step)):
                    continue
                why = "no tested strength lies on the other side of the level"
            break
        else:
            why = "no convergence"
        return {"value": None if why else value, "cls": None if why else found, "between": [low[-1], high[0]] if low and high else None, "why": why,
                "tested": good, "failed": {**failed, **{x: f"CLs {c[k]}" for x, c in seen.items() if not test(x, k)}}}

    if not any(test(start * f) for f in (1, 2, 0.5, 10, 0.1)):
        raise ValueError(f"no fit works near a strength of {start}: {failed}")
    limits = [search(k) for k in range(len(next(iter(seen.values()))))]
    return limits[0] if single else limits


def crossing(limits, *, at: float = 1.0) -> dict:
    """Where a limit on the signal strength crosses 1 as the mass changes. `limits` gives for each mass a number or the result of `upper_limit`.

    Between two neighbouring masses the logarithm of the limit is taken as a straight line. A mass without a finite limit is a gap: a crossing
    beside it is only known to lie between the finite masses around it, and its mass is None until the fit there is repeated."""
    value = {float(m): x["value"] if isinstance(x, dict) else x for m, x in limits.items()}
    good = sorted((m, float(v)) for m, v in value.items() if v is not None and 0 < float(v) < math.inf)
    gaps = sorted(set(value) - {m for m, _ in good})
    found = []
    for (a, p), (b, q) in zip(good, good[1:]):
        if (p <= at) != (q <= at):
            lost = [m for m in gaps if a < m < b]
            found.append({"mass": None if lost else a + (b - a) * math.log(at / p) / math.log(q / p), "between": [[a, p], [b, q]],
                          "excluded": "below" if p <= at else "above", "fit_failed_at": lost})
    return {"crossings": found, "gaps": gaps, "excluded_masses": [m for m, v in good if v <= at], "not_excluded_masses": [m for m, v in good if v > at]}


def measured(data, covariance, known, expected, *, errors=None, level: float = 0.05, start: float = 1.0) -> dict:
    """A limit on a new state from a measured spectrum with correlated errors.

    data and known: the measured value and the prediction of the known processes in each bin, in one unit. covariance: that of the data, plus that of the
    prediction. expected(strength): the whole prediction of each bin at this strength, the known processes and the interference in it, so that expected(0)
    is known. A coupling enters as it does in the rate: known + s*I + s*s*S for s the square of a coupling. errors: the printed errors of the data.

    Each strength is tested against the known processes alone. With Gaussian errors both probabilities of CLs are exact, however the spectrum depends on the
    strength. The limit is the largest strength that is allowed. Interference can cancel the new state at one strength, so that smaller ones are excluded
    too: `excluded_below` has their ranges. `uncorrelated` is the same limit without the correlations, which shows what they do. `why` says why one is missing."""
    data, known, covariance = (np.asarray(x, dtype=float) for x in (data, known, covariance))
    if data.shape != known.shape or covariance.shape != 2 * data.shape:
        raise ValueError(f"data {data.shape}, known {known.shape} and covariance {covariance.shape} need the same bins")
    width = np.sqrt(np.diag(covariance))
    alike = covariance / np.outer(width, width)
    if not np.allclose(alike, alike.T, atol=1e-3) or (lowest := np.linalg.eigvalsh(alike)[0]) < -1e-3:
        raise ValueError("this is no covariance: it is not symmetric, or a combination of bins has a negative error. Look at the order of the bins and at the unit")
    if lowest < 1e-7:
        raise ValueError("one combination of the bins has no error. A spectrum that is divided by its sum has one bin too many: leave one out, with its row and column")
    if not np.allclose(expected(0.0), known, rtol=1e-4, atol=1e-6 * np.abs(known).max()):
        raise ValueError("expected(0) is not the prediction of the known processes")

    def limits(weight):
        def cls(strength):
            shift = np.asarray(expected(strength), dtype=float) - known
            size = float(shift @ weight @ shift)
            if not math.isfinite(size):
                raise ValueError(f"expected({strength:g}) is not finite")
            if size <= 0:
                return [1.0] * 6
            root = math.sqrt(size)  # below, the chi-square of this strength less that of the known processes: observed, then the expected band
            return [math.exp(norm.logsf((q + size) / (2 * root)) - norm.logsf((q - size) / (2 * root))) for q in (size - 2 * (data - known) @ weight @ shift, *(size + 2 * root * n for n in (2, 1, 0, -1, -2)))]
        grid = start * np.logspace(-4, 4, 801)
        kept, found = np.array([cls(s) for s in grid]) > level, []
        for k in range(6):
            last = max(np.flatnonzero(kept[:, k]), default=-1)
            found.append(float(brentq(lambda s: cls(s)[k] - level, grid[last], grid[last + 1])) if 0 <= last < 800 else None)
        runs = [r for r in np.split(np.arange(801), np.flatnonzero(np.diff(kept[:, 0])) + 1) if not kept[r[0], 0]]
        why = None if None not in found else f"no crossing between {grid[0]:.3g} and {grid[-1]:.3g}: try another start"
        return {"observed": found[0], "expected": found[3], "band": found[1:], "excluded_below": [[float(grid[r[0]]), float(grid[r[-1]])] for r in runs if r[-1] < 800], "why": why}

    off = data - known
    weight, plain = np.linalg.inv(covariance), np.diag(width**-2)
    ratio = None if errors is None else np.asarray(errors, dtype=float) / width
    return {**limits(weight), "uncorrelated": limits(plain), "bins": len(data), "chi2_known": float(off @ weight @ off), "chi2_known_uncorrelated": float(off @ plain @ off),
            "probability_known": float(chi2.sf(off @ weight @ off, len(data))), "printed_error_over_covariance": None if ratio is None else [float(ratio.min()), float(ratio.max())]}


def _solve(rows, held, v, right):
    """The fit of all shifts at once: (rows V^-1 rows^T + held)^-1 right, with V the statistical variance of the bins."""
    curve = (rows / v) @ rows.T + np.diag(held)
    return np.linalg.solve(curve + 1e-12 * np.diag(np.diag(curve)), right)


def _weight(rows, held, v):
    """The inverse covariance of counts that these shifts move. A shift that nothing holds costs its direction."""
    return np.diag(1 / v) - (rows / v).T @ _solve(rows, held, v, rows / v)


def noise(spec: dict, patch: list | None = None, *, errors: dict | None = None, bias: float = 0.03) -> dict:
    """What the finite number of simulated signal events does to a limit, read from the likelihood: no fit and no simulated experiment.

    Noise in a signal looks like sensitivity, so its limit comes out too strong on average. A systematic error that can take up the smooth signal
    takes up none of its noise, so it makes this worse. Look at both signals before you compare your limit with a published one, and choose the
    number of events by it.

    spec: a pyhf workspace with its signal, or that of the background alone with `patch`, the list of operations that adds a signal, your own or a
    published one. errors: {region: statistical error of the signal per bin}; without them the `staterror` of the signal counts, which a published
    patch has and mapyde's has not. bias: by how much the limit may come out too strong.

    Returns the shift of the limit, its scatter from sample to sample, the simulated events in these regions and how many are needed. Every error
    counts as before the fit, free rates are free. Once 100 events decide the limit the shift is right to a few percent, and too large rather than too
    small where the background is a few events; with fewer deciding events it says that it is rough."""
    if patch is not None:
        import jsonpatch  # comes with pyhf
        spec = jsonpatch.apply_patch(spec, patch)
    return _noise(pyhf.Workspace(spec).model(), errors, bias)


def _noise(model, errors=None, bias=0.03):
    cfg, k = model.config, model.config.poi_index
    at = dict(zip(cfg.channels, np.split(np.arange(cfg.nmaindata), np.cumsum([cfg.channel_nbins[c] for c in cfg.channels])[:-1])))
    v, each, x, names = np.zeros(cfg.nmaindata), np.eye(cfg.npars), np.array(cfg.suggested_init(), dtype=float), []
    for region in model.spec["channels"]:
        for sample in region["samples"]:
            if any(m["name"] == cfg.poi_name for m in sample["modifiers"]):
                names.append(sample["name"])
                v[at[region["name"]]] += sum(np.square(m["data"]) for m in sample["modifiers"] if m["type"] == "staterror")
    for region, e in (errors or {}).items():
        v[at[region]] = np.square(e)
    if not v.any():
        raise ValueError("the signal has no statistical errors in this likelihood, so nobody can tell how much of the limit is noise. Give them as errors")
    counts, width, x[k] = _counts(model), _width(cfg), 0
    b, step = counts(x)[:len(v)], np.where(width > 0, width, 0.1)
    free = [i for i, fixed in enumerate(cfg.suggested_fixed()) if not fixed and i != k]
    rows = np.reshape([(counts(x + step[i] * each[i]) - counts(x - step[i] * each[i]))[:len(v)] / 2 for i in free], (-1, len(v)))
    bins = [f"{c}[{i}]" for c in cfg.channels for i in range(cfg.channel_nbins[c])]
    found = checks.noise(counts(x + each[k])[:len(v)] - b, np.sqrt(v), b, lambda on: _weight(rows[:, on], 1.0 * (width[free] > 0), b[on]), bins, bias)
    return {"signal": ", ".join(dict.fromkeys(names)), **found}


READINGS = ("listed errors only", "missing error in every bin by itself", "missing error shared by neighbouring bins")


def _bins(x):
    return np.atleast_1d(np.asarray(x, dtype=float))


def _curve(function, start, aim):
    """A function of free parameters fitted to counts, with its turns: independent shifts of the curve by one statistical error each."""
    def pull(x):  # signed root of the deviance, so that nearly empty bins count as they should
        y = np.maximum(function(x), 1e-9)
        return np.sign(y - aim) * np.sqrt(np.maximum(2 * (y - aim + np.where(aim > 0, aim * np.log(np.maximum(aim, 1e-9) / y), 0)), 0))
    x = least_squares(pull, _bins(start), x_scale="jac", xtol=1e-14, ftol=1e-14, gtol=1e-14, max_nfev=5000).x
    y = np.maximum(function(x), 1e-9)
    slope = np.array([(function(x + d) - function(x - d)) / (2 * d.sum()) for d in np.diag(1e-4 * np.maximum(np.abs(x), 1e-2))])
    size, axes = np.linalg.eigh((slope / y) @ slope.T)
    sound = size > 1e-13 * size.max()
    text = f"deviance {np.sum(pull(x)**2):.0f} in {len(y)} bins, fitted parameters {[float(f'{v:.6g}') for v in x]}"
    return y, (axes[:, sound] / np.sqrt(size[sound])).T @ slope, text


def refit(background: dict, signals: dict, *, free=(), errors: dict | None = None, after: dict | None = None, before: dict | None = None,
          data: dict | None = None, curves: dict | None = None, keep: bool = False) -> dict:
    """Limits from a published spectrum and the background that the paper fitted to it, with the errors as they were before that fit.

    A fit makes the errors of its background small with the same data that later test the signal. Whoever takes these small errors as known
    beforehand, bin by bin, gets a limit that is too strong, by a factor of two to three where a broad signal sits on much background. This makes the
    paper's fit again: each error moves all its bins, processes and regions together, and the rates and functions that float in the paper are free.
    The expected limit for the search's own signals stands beside the published one: give at least one of them with every new signal.

    Counts are events per bin. A fraction is one number, or {region: one number or one per bin}.
    background: {region: {process: events}}, as the paper gives them after its fit, with the control regions of the same fit.
    signals:    {name: {"counts": {region: events}, "errors": {name of an error: fraction}, "mimic": events of signal that a wrong background function
                 can feign, "published" and "published observed": the paper's limits in units of these counts, "simulated": {region: statistical error
                 of the counts per bin}, for what the noise of your own sample does to the limit}}.
    free:       the processes whose rate floats in the paper's fit.
    errors:     {name: {"moves": {process: fraction}, "source": where the paper gives it, or "assumed": why this size, "apart": True where every bin
                 moves by itself, like the statistics of a simulation}}, all as before the fit. An error of a signal, and "mimic", is named here too.
    after:      {region: error of the whole background per bin, after the fit}. What the errors above do not explain of it is called missing. An error above
                 the square root of the counts, which no fit leaves, counts as 0.95 of it, and a missing one is at most the whole background of its bin.
    before:     in place of after, the same for a prediction that has not seen the data of these bins.
    data:       {region: observed events}. A region without them has what the background says.
    curves:     {region: {process: (function, start)}}: function(parameters) gives events per bin. It is fitted to the background, or to the data
                 where the background is None, and its parameters stay free beside the signal.

    Returns for every signal the expected and observed limits in three readings of the missing error, their ratio to the published ones, the range over
    all that is assumed (each such input left out, or twice as large), and in `without` the factor on the expected limit when one input is left out.
    An error that the paper does not list and its fit took up is in none of the readings: only the ratio to the published limit shows it, and
    `unexplained` says how large it would be. `says` has it in sentences: print them. With keep=True the pyhf workspaces come too, for `fit` or for simulated experiments."""
    errors, given, regions, says, turns = errors or {}, after or before or {}, list(background), [], {}
    seen = {r: _bins(v) for r, v in (data or {}).items()}
    parts = {r: {p: None if v is None else _bins(v) for p, v in x.items()} for r, x in background.items()}
    for r, p, function, start in [(r, p, *c) for r, x in (curves or {}).items() for p, c in x.items()]:
        aim = parts[r][p] if parts[r][p] is not None else seen[r] - sum(v for v in parts[r].values() if v is not None)
        parts[r][p], turns[r, p], text = _curve(function, start, aim)
        says.append(f"{p} in {r} is a function with free parameters: {text}.")
    size = {r: len(next(iter(x.values()))) for r, x in parts.items()}
    at = {r: slice(int(a), int(a) + size[r]) for r, a in zip(regions, np.cumsum([0, *size.values()]))}

    def line(pieces):  # one number per bin of all regions
        v = np.zeros(sum(size.values()))
        for r, x in pieces:
            v[at[r]] += x
        return v

    def spread(fraction):
        by_region = fraction if isinstance(fraction, dict) else dict.fromkeys(regions, fraction)
        return {r: np.broadcast_to(_bins(f), size[r]) for r, f in by_region.items()}

    _one_thread()  # some hundred solutions follow before the first fit
    b = np.maximum(line((r, v) for r in regions for v in parts[r].values()), 1e-3)
    n = np.concatenate([seen.get(r, b[at[r]]) for r in regions])
    share = {e: {(r, p): f for p, m in x.get("moves", {}).items() for r, f in spread(m).items() if p in parts[r]} for e, x in errors.items()}
    joint = {e: line((r, f * parts[r][p]) for (r, p), f in m.items()) for e, m in share.items() if not errors[e].get("apart")}
    alone = {e: np.sqrt(line((r, (f * parts[r][p])**2) for (r, p), f in m.items())) for e, m in share.items() if errors[e].get("apart")}
    loose = {f"rate of {p}": line((r, parts[r][p]) for r in regions if p in parts[r]) for p in free}
    loose |= {f"{p} in {r}, turn {k}": line([(r, t)]) for (r, p), x in turns.items() for k, t in enumerate(x)}

    # What the data did to the errors in the paper's fit. The free rates come first: a printed background is a little beside their best values, and an error
    # that moves the same processes would answer for it with a pull of several times its size.
    fitted, best = np.reshape([*loose.values()], (-1, len(b))), b
    for _ in range(20 if len(fitted) and not before else 0):
        best = np.maximum(best + fitted.T @ _solve(fitted, 0 * fitted[:, 0], best, fitted @ (n / best - 1)), 1e-3)
    pull = n / best - 1 if not before else 0 * b

    counts, wobble = {}, {}
    for name, s in signals.items():
        counts[name] = line((r, _bins(v)) for r, v in s["counts"].items())
        if unknown := set(s.get("errors", {})) - set(errors):
            raise ValueError(f"signal {name}: say in errors where {', '.join(sorted(unknown))} comes from")
        wobble[name] = {e: line((r, f * counts[name][at[r]]) for r, f in spread(m).items()) for e, m in s.get("errors", {}).items()}

    def rows(scale={}, extra=(), own={}, feigned=()):
        """Every independent shift of the bins, how firmly it is held (an error at its size, a free rate not at all), and those of single bins."""
        lone = np.sqrt(sum((scale.get(e, 1)**2 * (v**2 + own.get(e, 0 * b)**2) for e, v in alone.items()), 0 * b))
        whole = [*loose.values(), *(scale.get(e, 1) * (v + own.get(e, 0)) for e, v in joint.items()), *feigned]
        single = np.reshape([*np.diag(lone)[lone > 0], *extra], (-1, len(b)))
        held = [scale.get(f, 0) for f in loose] + [1] * (len(whole) - len(loose) + len(single))
        return np.concatenate([np.reshape(whole, (-1, len(b))), single]), np.array(held), single

    def left(extra=(), scale={}):
        """The error that a fit to these counts leaves in every bin, and in the sum of each region."""
        r, held, _ = rows(scale, extra)
        x = _solve(r, held, b, r)
        return np.sqrt(np.einsum("ij,ij->j", r, x)), {k: math.sqrt(r[:, i].sum(1) @ x[:, i].sum(1)) for k, i in at.items()}

    def shifts(u, reach):  # an error u per bin, every bin by itself or shared with its neighbours
        found = []
        for r in given:
            i = np.arange(size[r])
            w, x = np.linalg.eigh(np.exp(-np.subtract.outer(i, i)**2 / (2 * reach**2)) if reach else np.eye(size[r]))
            found += [line([(r, v * u[at[r]])]) for v in (x * np.sqrt(np.maximum(w, 0))).T if v @ v > 1e-6]
        return found

    root, want = np.sqrt(b), line((r, _bins(v)) for r, v in given.items())

    def readings(scale={}):
        """The listed errors alone, and with what they miss of the published error: in every bin by itself, or shared by neighbouring bins."""
        r, held, _ = rows(scale)
        plain, found = np.sqrt(np.maximum(want**2 - np.sum(r[held > 0]**2, axis=0), 0)), {READINGS[0]: ()}
        for text, reach in zip(READINGS[1:], (0, 1)) if given else ():
            u = plain if before else np.where(want > 0, 0.5 * root, 0)
            for _ in range(300 if after else 0):  # until this fit leaves the published error; an error above 100% is not looked for
                last, u = u, np.clip(u * np.minimum(want, 0.95 * root) / left(shifts(u, reach), scale)[0], 0, b)
                if np.abs(u - last).max() < 1e-3 * u.max():
                    break
            found[text] = shifts(u, reach)
        return found

    def weigh(name, scale={}, extra=()):
        """The expected limit in the approximation of straight lines, Poisson in every bin, and the weight of the bins in it."""
        s, v, mu, own = counts[name], b, 0.0, scale.get("mimic", 1) * signals[name].get("mimic", 0)
        for _ in range(50):
            r, held, single = rows(scale, extra, {e: mu * x for e, x in wobble[name].items()}, [own * s / s.sum()] if own else [])
            w = (s - r.T @ _solve(r, held, v, (r / v) @ s)) / v
            last, mu = mu, 1.95996 / math.sqrt(s @ w)
            t = np.maximum(mu * s, 0)
            v = np.where(t > 1e-4 * b, t**2 / (2 * np.maximum(t - b * np.log1p(t / b), 1e-300)), b)
            if abs(mu - last) < 1e-4 * mu:
                break
        reach = single @ w
        return mu, single.T @ reach / max(np.linalg.norm(reach), 1e-300)  # for this signal one shift does what all the single ones do

    def workspace(name, mu, shift):
        """The pyhf workspace, centred so that its fit to the data without a signal gives the published background back."""
        s, own = counts[name], signals[name].get("mimic", 0)
        feigned, channels = own * s / s.sum(), []

        def both(e, f, y):  # one error in one sample: a common factor, or bin by bin
            if np.ptp(f) == 0:
                return {"name": e, "type": "normsys", "data": {"hi": math.exp(f[0]), "lo": math.exp(-f[0])}}
            return {"name": e, "type": "histosys", "data": {"hi_data": list(y * (1 + f)), "lo_data": list(y * (1 - f))}}
        for r in regions:
            samples = [{"name": p, "data": list(y), "modifiers": [{"name": f"rate of {p}", "type": "normfactor", "data": None}] * (p in free)
                        + [both(e, share[e][r, p], y) for e in joint if (r, p) in share[e]]} for p, y in parts[r].items()]
            own_errors = {e: f[r] for e, f in ((e, spread(f)) for e, f in signals[name].get("errors", {}).items()) if r in f and e not in alone}
            largest = max(samples, key=lambda x: sum(x["data"]))
            for e, v in (("single bins", shift[at[r]]), ("feigned signal", feigned[at[r]])):
                if v.any():
                    y = np.array(largest["data"])
                    largest["modifiers"].append({"name": e, "type": "histosys", "data": {"hi_data": list(y + v), "lo_data": list(y - v)}})
            samples += [{"name": f, "data": list(v[at[r]]), "modifiers": [{"name": f, "type": "normfactor", "data": None}]}
                        for f, v in loose.items() if "turn" in f and v[at[r]].any()]
            if s[at[r]].any():
                samples.append({"name": "signal", "data": list(s[at[r]]), "modifiers": [{"name": "mu", "type": "normfactor", "data": None}]
                                + [both(e, f, s[at[r]]) for e, f in own_errors.items()]})
            channels.append({"name": r, "samples": samples})
        used = {m["name"] for c in channels for x in c["samples"] for m in x["modifiers"]}
        config = [{"name": "mu", "inits": [mu], "bounds": [[0, 100 * mu]]}, *({"name": f, "inits": [0.0], "bounds": [[-50, 50]]} for f in loose if "turn" in f),
                  *({"name": e, "auxdata": [-float(v @ pull)]} for e, v in {**joint, "single bins": shift}.items() if e in used)]
        return {"version": "1.0.0", "channels": channels, "observations": [{"name": r, "data": list(n[at[r]])} for r in regions],
                "measurements": [{"name": "refit", "config": {"poi": "mu", "parameters": config}}]}

    said = dict(errors) | ({"mimic": errors.get("mimic", {})} if any(s.get("mimic") for s in signals.values()) else {})
    guessed = [e for e, x in said.items() if "source" not in x]
    base, other = readings(), {(e, k): readings({e: k}) for e in guessed for k in (0, 2)}
    results, specs, was = {}, {}, pyhf.get_backend()
    logging.getLogger("pyhf").setLevel(logging.ERROR)  # it reports every bin that it keeps above zero
    careful()
    try:
        for name, s in signals.items():
            found = results[name] = {"published": s.get("published")} | {k: {} for k in ("expected", "ratio", "band", "observed", "observed ratio", "why")}
            rough = {text: weigh(name, extra=x) for text, x in base.items()}
            for text, (mu, shift) in rough.items():
                spec = workspace(name, mu, shift)
                ws = pyhf.Workspace(spec)
                model = ws.model(clip_bin_data=1e-9)  # a straight line can lead a nearly empty bin below zero
                counted = ws.data(model)
                try:
                    observed, *band = upper_limit(lambda x: pyhf.infer.hypotest(x, counted, model, test_stat="qtilde", return_expected_set=True), start=mu)
                except ValueError as error:  # no fit works, for example where a free rate can take the whole signal
                    observed, *band = [{"value": None, "why": str(error)}] * 6
                found["expected"][text], found["band"][text] = band[2]["value"], [x["value"] for x in band]
                found["observed"][text] = observed["value"] if seen else None
                found["why"] |= {f"{k}, {text}": x["why"] for k, x in (("expected", band[2]), ("observed", observed)) if x["why"]}
                if s.get("published") and band[2]["value"]:
                    found["ratio"][text] = band[2]["value"] / s["published"]
                if s.get("published observed") and seen and observed["value"]:
                    found["observed ratio"][text] = observed["value"] / s["published observed"]
                if keep:
                    specs.setdefault(name, {})[text] = spec
            spans = [(x, text) for text, x in found["expected"].items() if x]
            spans += [(found["expected"][text] * weigh(name, {e: k}, x)[0] / rough[text][0], f"{text}, {'without' if k == 0 else 'twice'} {e}")
                      for (e, k), y in other.items() for text, x in y.items() if found["expected"][text]]
            found["range"] = [min(spans), max(spans)] if spans else None
    finally:
        pyhf.set_backend(*was)
    near = {text: [math.log(x["ratio"][text])**2 for x in results.values() if text in x["ratio"]] for text in base}
    near = {text: sum(x) for text, x in near.items() if x}
    closest = min(near, key=near.get, default=READINGS[0])
    groups = {f"the free rate of {p}": {f"rate of {p}": 1e12} for p in free}
    groups |= {f"the freedom of {p} in {r}": {f: 1e12 for f in loose if f.startswith(f"{p} in {r}, ")} for r, p in turns}
    groups |= {e: {e: 0} for e in said} | ({"every listed error": dict.fromkeys(said, 0)} if said else {})
    for name, found in results.items():
        whole = weigh(name, extra=base[closest])[0]
        found["without"] = {text: weigh(name, scale, base[closest])[0] / whole for text, scale in groups.items()}
        if given:
            found["without"]["the missing error"] = weigh(name)[0] / whole
        if e := signals[name].get("simulated"):
            moved, held, _ = rows(extra=base[closest])
            found["noise"] = checks.noise(counts[name], line((r, _bins(v)) for r, v in e.items()), b, lambda on: _weight(moved[:, on], held, b[on]),
                                          [f"{r}[{i}]" for r in regions for i in range(size[r])])
        own = found["expected"][closest]
        if found["published"] and own and own < 0.9 * found["published"]:  # what an error like the signal itself would have to be
            s, rest = counts[name], math.sqrt(found["published"]**2 - own**2) / 1.96 * counts[name].sum()
            found["unexplained"] = {"events": rest, "share of the background": rest * (s @ (s / b)) / s.sum()**2}

    given_there = [f"{e} ({x['source']})" for e, x in said.items() if "source" in x]
    says += ["From the paper: " + "; ".join(given_there) + "." if given_there else "No error before the fit comes from the paper."]
    says += ["Assumed: " + "; ".join(f"{e} ({said[e].get('assumed', 'no reason given')})" for e in guessed) + "."] if guessed else []
    for f, v in loose.items() if not before else ():
        if (off := abs(v @ (n / b - 1)) / math.sqrt(v @ (v / b))) > 1.5:
            says.append(f"The published background is not where a fit with a free {f} would leave it, but {off:.1f} errors away. Is this rate free in the "
                        "paper, and is the background the fitted one?")
    says += [f"To give the published background, the fit would have to pull {e} by {v @ pull:.1f} of its errors. Is its size right, and is the background "
             "the fitted one?" for e, v in joint.items() if abs(v @ pull) > 2.5]
    for r in given:
        i = np.flatnonzero(line([(r, 1)]) * want)
        part = 100 * left()[0][i] / want[i]
        says.append(f"{r}: the listed errors, after this fit, are {part.min():.0f} to {part.max():.0f}% of the published error of a bin.")
        if after and (want[i] >= root[i]).any():
            says.append(f"In {np.sum(want[i] >= root[i])} of {size[r]} bins of {r} the published error is larger than the square root of the events. No fit to "
                        "these bins leaves so much: it is from before the fit, or its parts were added without their correlations. The missing error is then a guess.")
    for name, x in results.items():
        numbers = "; ".join((f"{text} {v:.3g}" if v else f"{text}: no limit") + (f" ({x['ratio'][text]:.2f} of the published one)" if text in x["ratio"] else "")
                            for text, v in x["expected"].items())
        if x["observed ratio"]:
            numbers += "; observed limit " + ", ".join(f"{v:.2f}" for v in x["observed ratio"].values()) + " of the published one"
        says.append(f"{name}: expected limit " + (f"{x['published']:.3g} published; " if x["published"] else "") + numbers + ".")
        if "noise" not in x:
            says.append(f"{name}: the statistical error of its counts was not given, so nobody has seen whether a handful of simulated events decides this limit. "
                        'Hand it over as "simulated".')
        elif text := x["noise"].get("FLAG"):
            says.append(f"{name}: {text}")
        if "unexplained" in x:
            says.append(f"{name}: an error that looks like this signal would explain the rest of the difference if it had {x['unexplained']['events']:.3g} events, "
                        f"{100 * x['unexplained']['share of the background']:.2g}% of the background under the signal. Look for it in the paper.")
        if x["range"]:
            (low, first), (high, last) = x["range"]
            says.append(f"{name}: over all that is assumed the limit lies between {low:.3g} ({first}) and {high:.3g} ({last}).")
            off = max(low / x["published"], 1) * min(high / x["published"], 1) if x["published"] else 1
            if abs(math.log(off)) > 0.1:
                says.append(f"{name}: the published limit lies outside. This fit is too {'weak' if off > 1 else 'strong'} by a factor of "
                            f"{max(off, 1 / off):.2f} at least, and no input listed here explains it. Look at the signal, its rate and efficiency, at regions "
                            "and errors that are left out, at statements of the paper that contradict each other, and at the units of the published limit.")
    says += [f"For the search's own signals this reading comes closest to the published limits: {closest}."] if len(near) > 1 else []
    fits = {text: left(x) for text, x in base.items()}
    return {"says": says, "signals": results, "closest": closest if near else None, "free": list(free),
            "errors": {e: x.get("source") or f"assumed: {x.get('assumed', 'no reason given')}" for e, x in said.items()},
            "background": {r: {"events": b[i].tolist(), "observed": n[i].tolist(), "published error": want[i].tolist(),
                               "error after this fit": {text: x[0][i].tolist() for text, x in fits.items()},
                               "error of the sum": {text: x[1][r] for text, x in fits.items()}} for r, i in at.items()},
            "conventions": {k: CONVENTIONS[k] for k in ("cls", "expected")}
            | {"without": "factor on the expected limit when this input is left out or held fixed, in the closest reading; straight-line approximation"},
            "limitations": LIMITATIONS[:1], **({"workspaces": specs} if keep else {})}

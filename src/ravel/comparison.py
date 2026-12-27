"""Pure comparison of two committed JSON records. Lists discrepancies only; the graph decides what
they mean and never this module."""

from __future__ import annotations

import math
import re
import sys
from statistics import NormalDist
from typing import Any, Iterator

AGREES = ("agrees, but not as precise as planned", "weak agreement", "units are written differently", "the same value with different uncertainties",
          "agrees within the tolerance, but is too far apart for chance: another setting or definition, a wrong number, or an error that is too small")  # agreements the reader must be told of
# The usual units: a prefix, then barn, electronvolt or metre, or the inverse of one; percent and fraction. Written short or in words.
_PREFIX = dict(a=1e-18, f=1e-15, p=1e-12, n=1e-9, u=1e-6, m=1e-3, c=1e-2, k=1e3, M=1e6, G=1e9, T=1e12)
_WORDS = dict(atto="a", femto="f", pico="p", nano="n", micro="u", milli="m", centi="c", kilo="k", mega="M", giga="G", tera="T", barn="b", electronvolt="eV", metre="m", meter="m")
ASIDE = re.compile(r"(?i)(^|_)(seeds?|timestamp|date|elapsed|created|generated_at|(wall|run|cpu)_?(time|clock|seconds)|(time|timing)_(s|sec|seconds))(_|$)")  # different at every run
_KINDS = (("bool", bool), ("number", (int, float)), ("str", str), ("list", list), ("dict", dict))  # bool is an int in Python; True must not agree with 1
_MISSING = object()  # distinct from JSON null, which is a value and must not look like an absent key


_NUM = r"[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?"


def _finite(x):
    return _kind(x) == "number" and abs(x) <= sys.float_info.max


def _read(x):
    """Only unambiguous numbers. A bound such as <0.01 is not a measurement."""
    if isinstance(x, dict) and isinstance(x.get("value"), str) and isinstance(text := _read(x["value"]), dict):
        return {**x, **text, "unit": text["unit"] or x.get("unit", "")}
    if isinstance(x, str) and x.strip().lower() in {"nan", "inf", "+inf", "-inf", "infinity", "-infinity"}:
        return float(x)
    if isinstance(x, str) and (m := re.fullmatch(rf"\s*({_NUM})(?:\s*±\s*({_NUM}))?\s*(%)?\s*", x)):
        v, e, unit = m.groups()
        if e or unit:
            return dict(value=float(v), uncertainty=float(e or 0), unit=unit or "")
        return int(v) if len(v) < 4300 and v.lstrip("+-").isdecimal() else float(v)
    return x


def some(names, most, by=", "):
    """The first names of a list, and how many more there are."""
    names = [str(x) for x in names]
    return by.join(names[:most])+f" and {len(names)-most} more"*(len(names) > most)


def tolerance(path, rtol, atol, own):
    """The tolerance of one path: its own, that of the nearest path above it which has one, or the one for all."""
    near = next((own[p] for n in range(path.count("/")+1) if (p := path.rsplit("/", n)[0]) in own), None)
    return (near["rtol"], near["atol"]) if near else (rtol, atol)


def resolved(tolerances, *records):
    """Path -> the tolerance that the plan gives it. Where several names fit, the one without a star counts, else the longest."""
    return {"/".join(q): t for p, t in sorted(tolerances.items(), key=lambda x: ("*" not in x[0], len(x[0]))) for q in spread(p, *records)}


def compare(left: dict, right: dict, *, fields: list[str], rtol: float, atol: float, same_events: bool = False, tolerances: dict = {}, where=lambda path: None) -> list[dict]:
    """One record per (field, reason): first offending path, its values, count and error maxima. Paths for which `where` differs have one each.

    A field prefixed with '=' is compared exactly (bin definitions, event identities, counts).
    Other numbers agree when |a - b| <= atol + rtol * max(|a|, |b|), elementwise. In tolerances a path can have an rtol and atol of its own.
    A measured quantity {value, uncertainty} also agrees within one combined standard deviation. Its record then says
    AGREES[0] whenever that deviation is larger than the tolerance, AGREES[1] within two. Beyond two it is a difference.
    AGREES[4] marks two values within the tolerance that lie more than five deviations and a tenth of the tolerance apart.
    Its record is the farthest pair, with errors_apart. It stays with same_events too.
    Two usual units are converted into each other first, so pb and fb agree and equal numbers in pb and fb differ. A cross
    section and an energy are a difference. A unit in other words, or on one side only, is AGREES[2] and left to a reader.
    A plain number beside a measured quantity has an unknown uncertainty: its record gives combined_uncertainty_at_least.
    With same_events both reduced the same rows: only the tolerance counts, and no uncertainty excuses a difference.
    """
    out: list[dict] = []
    own = resolved(tolerances, left, right)
    for field in dict.fromkeys(fields):
        if "" in field.removeprefix("=").split("/"):
            if len(fields) > 1:
                out.append(dict(_rec(field, _MISSING, _MISSING, "invalid path"), count=1))
                continue
            raise ValueError(f"field must be 'key[/key...]' with nonempty keys, optionally '='-prefixed: {field!r}")
        groups: dict[tuple, dict] = {}
        at, exact = (_get, True) if field.startswith("=") else (_quantity, False)
        for rec in (x for q in spread(field, left, right) for x in _field("/".join(q), at(left, q), at(right, q), exact, rtol, atol, own)):
            if same_events and "tolerance" in rec and "errors_apart" not in rec:
                if rec["max_abs_error"] <= rec["tolerance"]:
                    continue
                rec["reason"] = "tolerance"
            # Bounded output: a bad 1000x1000 matrix gives one record per reason, not a million.
            g = groups.setdefault((rec["reason"], str(where(rec["path"]))), {**rec, "count": 0})
            g["count"] += 1
            most = {k: max(g[k], rec[k]) for k in ("max_abs_error", "max_rel_error") if k in rec}
            g.update(rec if rec.get("errors_apart", 0) > g.get("errors_apart", 0) else {}, **most)
        out += groups.values()
    return out


def beside(record):
    """Number -> the name under which its uncertainty stands in the same record: {value, stat, ...} or {shift, shift_stat_error}. A statistical one goes first."""
    word = "(?:stat|statistical|unc|uncertainty|err|error|sd)"
    names = [re.compile(rf"(?i){word}(?:_{word})*|(.+{short})(?:_{word})+") for short in ("", "?")]  # test_stat_error belongs to test_stat, or to test
    there = [((m[1] or "value").lower(), n) for name in names for n, x in record.items() if _kind(x) == "number" and (m := name.fullmatch(str(n)))]
    return dict(reversed(sorted(there, key=lambda p: "stat" not in str(p[1]).lower())))


def leaves(value, path=""):
    """Each number below this value with its path. An uncertainty that stands beside one stays with it."""
    value = _read(value)
    if _kind(value) == "number" or _measured(value):
        yield path, value
    elif isinstance(value, dict):
        if "value" in value and not isinstance(value["value"], (list, dict)) and _kind(v := _read(value["value"])) != "number":
            if isinstance(v, dict):
                yield path, v
            # Neither the error nor the entry count is a substitute for a missing value.
            omit = {"value", "entries", "uncertainty", "unc", "uncertainty_up", "uncertainty_down", beside(value).get("value")}
            value = {k: x for k, x in value.items() if k not in omit}
        errors = {k: n for there in [beside(value)] for k, x in value.items() if _kind(x) == "number" and (n := there.get(str(k).lower()))}
        for k, x in [(k, x) for taken in [{*errors.values()}] for k, x in value.items() if k not in taken and k != "unit"]:
            if k == "value" and "unit" in value and _kind(_read(x)) == "number" and k not in errors:
                x = dict(value=_read(x), uncertainty=0, unit=value["unit"])
            yield from leaves(dict(value=x, uncertainty=value[errors[k]], **{u: value[u] for u in ("unit",) if u in value}) if k in errors else x, f"{path}/{k}".lstrip("/"))
    elif isinstance(value, list):
        for i, x in enumerate(value):
            yield from leaves(x, f"{path}/{i}".lstrip("/"))


def unplanned(left: dict, right: dict, fields: list[str], **terms) -> dict:
    """What both calculators report under the same path and the plan does not name. It decides nothing. The reviewers see where it differs."""
    named = {n for f in fields for q in spread(f, left, right) for n in ("/".join(q), "/".join(q).replace(".", "/"))}
    above = {n.rsplit("/", i)[0] for n in named for i in range(1, n.count("/")+1)}
    there = dict(leaves(right))
    both = {p: (x, there[p]) for p, x in leaves(left) if p in there and p not in above and not any(map(ASIDE.search, p.split("/")))
            and not named.intersection(p.rsplit("/", i)[0] for i in range(p.count("/")+1))}
    own = resolved(terms.pop("tolerances", {}), left, right)
    found = sorted((dict(x, path=p) for p, (a, b) in both.items() for r, z in [tolerance(p, terms["rtol"], terms["atol"], own)]
                    for x in compare({"x": a}, {"x": b}, fields=["x"], **dict(terms, rtol=r, atol=z)) if x["reason"] not in AGREES), key=lambda x: -x.get("max_rel_error", 1))
    return dict(both=len(both), differ=found[:12], **({"further": len(found)-12} if len(found) > 12 else {})) if both else {}


def repeat_view(report, fields):
    """Resolve an explicit verification envelope only when complete and unambiguous.

    A verifier can also report the headline study result outside the comparison.
    Preserve the original report. Never reinterpret a public product, search
    arbitrary nested values or pick a scope by how well its numbers match.
    """
    if isinstance(report, dict) and len(absent(report, fields)) == len(fields):
        envelopes = [name for name in ("compare", "comparison_fields", "comparison_quantities") if name in report]
        if len(envelopes) == 1 and isinstance(nested := report[envelopes[0]], dict) and not absent(nested, fields):
            return nested, envelopes[0]
    return report, ""


def absent(report, fields):
    """Inspect only the author's own report, before any cross-arm comparison."""
    return [p for p in fields if _get(report, spread(p, report)[0] if "*" in p else p.removeprefix("=").split("/")) is _MISSING] if isinstance(report, dict) else []


def spread(field, *records):
    """The paths, as lists of keys, that a field stands for. '*' is every name or place that one of the records has there."""
    keys, paths = field.removeprefix("=").split("/"), [[]]
    for key in keys:
        fits = re.compile(".*".join(map(re.escape, key.split("*")))).fullmatch
        there = lambda p: (str(k) for x in (_get(r, p) for r in records) if isinstance(x, (dict, list)) for k in (x if isinstance(x, dict) else range(len(x))))
        paths = [[*p, k] for p in paths for k in (dict.fromkeys(filter(fits, there(p))) if "*" in key else [key])]
    found = [p for p in paths if any(_get(r, p) is not _MISSING for r in records)] or [keys]
    dotted = found == [keys] and len(keys) == 1 and "." in field and not any(isinstance(r, dict) and keys[0] in r for r in records)
    return spread(field.replace(".", "/"), *records) if dotted else found  # points.*.rate


def values(fields, *records, most=8, then=", second calculation "):
    """The numbers that a plan names, as a reader is told them: path, then what each calculation found. Of a path that holds a table its numbers, those with an uncertainty first."""
    def text(x):
        if not all(map(_finite, _measured(x) or (x,))):
            return "outside numerical range"
        if m := _measured(x):
            return f"{m[0]:.4g} ± {m[1]:.2g} {'' if x.get('unit') in (None, 1, '1') else x['unit']}".strip()
        return f"{x:.6g}"
    rows = {}
    for f in fields:
        there = [{"/".join([*q, *filter(None, [p])]): text(x) for q in spread(f, *records) for p, x in leaves(_quantity(r, q))} for r in records]
        rows |= {p: told for p, told in sorted(((p, [t.get(p, "no number") for t in there]) for p in dict.fromkeys(p for t in there for p in t)), key=lambda x: "±" not in x[1][0]) if p not in rows}
    rows = [f"{p}: {then.join(told)}" for p, told in rows.items()]
    return rows[:most] + [f"and {len(rows)-most} more"]*(len(rows) > most)


def named(record, fields=(), most=500):
    """The numbers that a plan names in this record, or all if it names none: each under its place, as it stands there. A long list is data to plot."""
    def walk(at, x):
        if _finite(_read(x)) or isinstance(x, dict) and _finite(_read(x.get("value"))):
            yield "/".join(at), x
        elif isinstance(x, dict) or isinstance(x, list) and len(x) <= 100:
            for k, v in x.items() if isinstance(x, dict) else enumerate(x):
                yield from walk((*at, str(k)), v)
    places = [((q[:-1], _get(record, q[:-1])) if q[-1] == "value" and isinstance(x, dict) and _kind(_get(record, q)) == "number" else (q, _get(record, q))) for f in fields for q in spread(f, record) for x in [_quantity(record, q)]] if fields else [((), record)]
    return dict([row for at, x in places for row in walk(tuple(at), x)][:most])


def rows(record, path=""):
    """The numbers at this place, each with its uncertainty and under what tells it from the others: the names that the stars stand for, and those below."""
    found, names, out = dict(leaves(record)), path.removeprefix("=").split("/"), {}
    for q in spread(path, record) if path else [[]]:
        asked = names if len(names) == len(q) else path.replace(".", "/").split("/")
        at, stars = "/".join(q), [k for k, a in zip(q, asked) if "*" in a]
        same = {at, at.removesuffix("/value")}  # the value of a quantity, or the quantity
        here = {"" if p in same else p.removeprefix(at+"/"): x for p, x in found.items() if not at or p in same or p.startswith(at+"/")}
        if not here and _kind(x := _get(record, q)) == "number":
            here = {"": x}  # an uncertainty that is itself asked for
        out |= {"/".join([*stars, *([p] if p else [])]): x for p, x in here.items()}
    return out


def summed(record, path):
    """The bins whose sum is the number at this path, by their names beside it. A total that stands still can hide that its bins move."""
    above, at = path.rpartition("/")[0], path.rpartition("/")[2]
    size, groups = (lambda x: (_measured(x) or (x,))[0]), {}
    for n, x in rows(record, above).items():
        if n != at:
            groups.setdefault(n.rpartition("/")[0], {})[n] = x
    total = [size(x) for x in rows(record, path).values()]
    if len(total) == 1 and _finite(total[0]) and total[0]:
        for g in groups.values():
            bins = list(map(size, g.values()))
            if len(bins) > 1 and all(map(_finite, bins)) and math.isclose(sum(map(float, bins)), total[0], rel_tol=2e-3):
                return g
    return {}


def apart(one, two, same_events=False, skipped=None):
    """Two readings of the same numbers: for each name in both the two values, then in percent of the first the second against it with its sign, the error of the
    first, and the error of the difference. Of the same events, counted in two ways, the common error cancels. Usual units are converted into each other."""
    if len(one) == len(two) == 1:
        two = dict(zip(one, two.values()))
    out = []
    for n in (n for n in one if n in two):
        pair = [_read(x) for x in (one[n], two[n])]
        (a, da), (b, db) = (_measured(x) or (x, 0) for x in pair)
        units = [x.get("unit") if isinstance(x, dict) else None for x in pair]
        if not all(map(_finite, (a, b, da, db))):
            if skipped is not None:
                skipped.append(n)
            continue
        if None not in units and units[0] != units[1]:
            u, v = map(_unit, units)
            if not u or not v or u[0] != v[0]:
                if skipped is None:
                    raise ValueError(f"{n or 'the number'} stands in {units[0]} at one place and in {units[1]} at the other")
                skipped.append(n)
                continue
            b, db = b*(v[1]/u[1]), db*(v[1]/u[1])
        share = 100/abs(a) if a else 0
        width = math.hypot(da, db)
        if same_events:
            width = math.sqrt(abs(float(da)*da-float(db)*db)) if max(da, db) < 1e154 else math.sqrt(abs(da-db))*math.sqrt(float(da)+db)
        delta = b-a
        if not _finite(delta) or not all(map(_finite, (b, width, abs(da)*share, width*share, delta*share))):
            if skipped is not None:
                skipped.append(n)
            continue
        out.append(dict(at=n, delivered=a, other=b, percent=delta*share if a or a == b else None, error=abs(da)*share, spread=width*share, width=width))
    return out


def chance(n):
    """How many errors the farthest of n numbers may lie off by the same chance as one number by one."""
    return NormalDist().inv_cdf((1+.6827**(1/max(1, n)))/2)


OUTCOMES = ("It leaves the answer as it is.", "The answer has to change.", "It cannot tell.")


def outcome(rule, *records):
    """What an ordered test says by the rule that was written down before it ran. Both calculations have to say the same, and so has every place that it names."""
    if not rule or not rule.get("number") or None in (rule.get("low"), rule.get("high")):
        return ""
    there = [rows(r, rule["number"]) for r in records]
    value = lambda k: "/".join([*k.split("/")[:-1], "value"])  # a quantity is one number, whatever stands beside its value, and a bin without an event is none
    there = [{k: x for k, x in got.items() if k == value(k) or value(k) not in got and (x or not k.endswith("entries"))} for got in there]
    found = [_measured(x) or (x, rule.get("error") or 0) for got in there for x in got.values()]
    if not all(_finite(v) and _finite(e) for v, e in found):
        return OUTCOMES[2]
    said = {0 if rule["low"] <= v-e and v+e <= rule["high"] else 1 if v+e < rule["low"] or v-e > rule["high"] else 2 for v, e in found}
    return OUTCOMES[said.pop() if len(said) == 1 and all(got.keys() == there[0].keys() for got in there) else 2]


def _get(node: Any, keys: list[str]) -> Any:
    if not keys:
        return node
    if isinstance(node, list) and len(keys[0]) < 4300 and keys[0].isascii() and keys[0].isdigit() and int(keys[0]) < len(node):
        return _get(node[int(keys[0])], keys[1:])
    for n in range(1, len(keys)+1) if isinstance(node, dict) else ():  # a name may hold a slash: 200/150
        if (k := "/".join(keys[:n])) in node and (x := _get(node[k], keys[n:])) is not _MISSING:
            return x
    return _get(node, keys[0].split(".")) if len(keys) == 1 and "." in keys[0] else _MISSING  # a planner may also write a nested path with dots


def _quantity(node: Any, keys: list[str]) -> Any:
    """The same, but a plan that names the bare value of a quantity, such as rate/value, means the quantity if a unit or an uncertainty stands beside it."""
    x, whole = _get(node, keys), _read(_get(node, keys[:-1]))
    named = keys[-1] == "value" and isinstance(whole, dict) and "value" in whole and (_kind(_read(whole["value"])) == "number" and (_measured(whole) or whole.get("unit")) or _empty(whole))
    return {**whole, "uncertainty": (_measured(whole) or (0, 0))[1]} if named else x


def _kind(x: Any) -> str | None:
    return next((kind for kind, t in _KINDS if isinstance(x, t)), None)


def _measured(x: Any) -> tuple | None:
    """The shape both calculators are asked for, also with "unc" for short. Anything else beside it is for the reader, not compared."""
    if isinstance(x, dict) and _kind(v := _read(x.get("value"))) == "number":
        e = x.get("uncertainty", x.get("unc"))
        if e is None and ("uncertainty_up" in x or "uncertainty_down" in x):
            e = [x.get("uncertainty_up"), x.get("uncertainty_down")]
        sides = e.values() if isinstance(e, dict) else e if isinstance(e, list) else [e]
        if errors := [abs(y) for y in map(_read, sides) if _kind(y) == "number"]:
            return v, max(errors) if all(map(_finite, errors)) else math.inf


def _empty(x: Any) -> bool:
    return isinstance(x, dict) and x.get("value", 0) is None and _kind(x.get("entries")) == "number" and x["entries"] == 0


def _field(path: str, a: Any, b: Any, *terms) -> Iterator[dict]:
    try:
        yield from _walk(path, a, b, *terms)
    except OverflowError:  # an integer no float can hold
        yield _rec(path, a, b, "outside numerical range")


def _walk(path: str, a: Any, b: Any, exact: bool, rtol: float, atol: float, own: dict) -> Iterator[dict]:
    if not exact:
        a, b = _read(a), _read(b)
    if exact and {_kind(a), _kind(b)} == {"number", "dict"}:  # a count is the same count as a bare number and as a record without an error
        n = [x["value"] if isinstance(x, dict) and _kind(x.get("value")) == "number" and not x.get("uncertainty") and not (_measured(x) or (0, 0))[1] else x for x in (a, b)]
        if _kind(n[0]) == _kind(n[1]):
            a, b = n
    if _empty(a) and _empty(b):
        return  # both say that nothing was selected here, so there is no value to compare
    said = [None if exact else _measured(x) for x in (a, b)]
    if any(said) and not all(said) and _kind(a) == _kind(b):  # two records, one of another shape: compare them as written, key by key
        said = [None, None]
    bare = any(said) and "number" in (_kind(a), _kind(b))  # one side is a plain number, whose uncertainty and unit nobody gave
    # Both quantities as their authors wrote them, for the person who reads a difference.
    written = [f"{m[0]:.6g}"+f" ± {m[1]:.2g}"*bool(m[1])+f" {x.get('unit', '')}".rstrip() if m else f"{x:.6g}" for m, x in zip(said, (a, b))] if bare or all(said) else None
    units = [x.get("unit") if isinstance(x, dict) else None for x in (a, b)]
    if written and units[0] != units[1]:
        one, two = (None if u is None else _unit(u) for u in units)
        if one and two:  # usual units are converted into each other; two that cannot be are a difference
            f = one[0] == two[0] and two[1]/one[1]
            yield from (dict(x, written=written) for x in _walk(path, a, dict(value=said[1][0]*f, uncertainty=said[1][1]*f, unit=a["unit"]),
                                                                  exact, rtol, atol, own)) if f else [_rec(path, *written, "units")]
            return
        yield _rec(path, *units, AGREES[2])  # "events" and "events in this bin" may mean the same
    # A measured quantity is compared by its value. With one uncertainty known, the combined one is at least that.
    (a, one), (b, two) = (m or (x, 0.0) for m, x in zip(said, (a, b)))
    sigma = math.hypot(one, two)
    # Every invalid state is reported even when both sides share it: equal garbage is not agreement.
    if a is _MISSING or b is _MISSING:
        yield _rec(path, a, b, "missing")
    elif a is None or b is None:
        yield _rec(path, a, b, "null")
    elif _kind(a) is None or _kind(a) != _kind(b):
        yield _rec(path, a, b, "type")
    elif isinstance(a, list) and len(a) != len(b):
        yield _rec(path, a, b, "length")
    elif isinstance(a, (list, dict)) and not a and not b and not exact:
        # Empty is a valid exact answer (no zero-acceptance bins) but never numerical evidence.
        yield _rec(path, a, b, "empty")
    elif isinstance(a, (list, dict)):
        for k, x, y in zip(range(len(a)), a, b) if isinstance(a, list) else ((k, a.get(k, _MISSING), b.get(k, _MISSING)) for k in {**a, **b}):
            yield from _field(f"{path}/{k}", x, y, exact, rtol, atol, own)
    elif _kind(a) != "number":
        if a != b:
            yield _rec(path, a, b, "value")
    elif not (math.isfinite(a) and math.isfinite(b) and math.isfinite(sigma)):
        yield _rec(path, a, b, "nonfinite")
    else:
        err, scale = abs(a - b), max(abs(a), abs(b))
        rtol, atol = tolerance(path, rtol, atol, own)
        if not _finite(err):
            yield _rec(path, a, b, "outside numerical range")
            return
        # Within the tolerance or one combined standard deviation the two agree. An uncertainty larger than the tolerance
        # cannot show the precision the plan asked for, so that agreement is never silent. Up to two deviations it is weak.
        if (a != b) if exact else max(err, sigma) > (tol := atol + rtol * scale):
            reason = "exact" if exact else AGREES[0] if err <= sigma else AGREES[1] if err <= 2 * sigma else "tolerance"
            yield _rec(path, a, b, reason, max_abs_error=err, max_rel_error=err / scale if scale else 0.0,
                       **({"combined_uncertainty" + "_at_least"*bare: sigma, "tolerance": tol} if sigma else {}), **({"written": written} if written else {}))
        # A wide tolerance hides a wrong setting. A tenth of it keeps the last digits of two exact calculations out.
        elif not exact and one and two and err > max(5 * sigma, tol / 10):
            yield _rec(path, a, b, AGREES[4], max_abs_error=err, max_rel_error=err / scale, combined_uncertainty=sigma, errors_apart=round(err / sigma), tolerance=tol, written=written)
        # The same value to nine digits usually means the same events, so one of two very different errors is worth a look.
        if all(said) and err <= 1e-9 * scale and max(one, two) > 2 * min(one, two):
            yield _rec(path, one, two, AGREES[3], written=written)


def _unit(unit):
    """The kind and size of a usual unit: fb is ("b", 1e-15), 1/pb and pb^-1 are ("/b", 1e12), % is ("", 0.01). None for any other."""
    u = re.sub("|".join(_WORDS), lambda w: _WORDS[w[0]], re.sub(r"\s*\(.*\)|\s", "", str(unit).replace("µ", "u").replace("μ", "u")))  # a word in brackets explains the unit
    if u in {"", "1", "%", "fraction", "percent"}:
        return "", .01 if u in {"%", "percent"} else 1.
    if (m := re.fullmatch(r"(1?/)?([afpnumckMGT]?)(b|eV|m)(\^?-1)?", u)) and not (m[1] and m[4]):
        return "/"*bool(m[1] or m[4]) + m[3], _PREFIX.get(m[2], 1.)**(-1 if m[1] or m[4] else 1)


def _rec(path: str, a: Any, b: Any, reason: str, **errors: float) -> dict:
    return {"path": path, "left": _show(a), "right": _show(b), "reason": reason, **errors}


def _show(x: Any) -> Any:
    """JSON-safe, small: containers become a size summary, nonfinite floats a string."""
    if isinstance(x, (list, dict)):
        return f"<{type(x).__name__} of {len(x)}>"
    return "<missing>" if x is _MISSING else str(x) if isinstance(x, float) and not math.isfinite(x) else x

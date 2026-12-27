"""What a tagger is worth, on jets it never saw. Run it with in-env ml python (ml-gpu for large networks).
  judge.py TABLE.h5... --models FOLDER... [--out judged] [--at .3 .5] [--events 51000] [--error .1] [--shape mass] [--second OTHER.h5] [--scores NAME=FILE.h5]

--models   any folders that fit.py wrote: every model below them is judged, with all its starts. Without it only the simple cuts are judged
--at       signal efficiencies at which the background rejection (one over the background efficiency) is quoted
--events   expected background after the full selection, before the tag. Without it the weights of the table are added up, if they are physical
--error    relative error of the background estimate, for the working point; also given are 0 and 0.3
--shape    quantity whose background spectrum is shown before and after the cut: the variable that the search fits, or the jet mass
--second   the same processes from another shower program or detector (sample names as in the first table): the change at the frozen cut is an error of the tagger
--scores   scores of a model of your own: an HDF5 or npz file with event and score, one value for each row of the table in its order

--signals  names of the signal samples to show in full, or all; without it those kept out and, of more than 8 others, every few. judged.json holds every signal anyway;
           only where a model takes parameters (--given) it holds those shown, because the background is scored again for each

Every signal is judged by itself, against all backgrounds, on the test jets. The rivals are the best selections on one and on two quantities, tuned on the
training jets of all signals ("cut") and on this very signal ("own cut"). "own" stands also before a model that was trained on this signal alone: it says
what is possible. Of the other models the best one is chosen on validation jets and gets a verdict. Errors come from drawing whole events again, the same
ones for all methods, so that the ratio of two methods is known better than each of them. Written: judged.json, judged.png, spectrum.png.

judged.json, for your own program: at; chosen: model, validation_rejection; signals: NAME ("all trained signals" for all together): jets, point, kept_out,
verdict (true, false, or null where the jets do not settle it), methods: NAME: rejection and error (one number for each of at), area, over_cut (ratio to the best cut and its error, at the first of at), what (the
cut in words), limit (background_error, signal_efficiency, rejection, gain, for each error); ranges: METHOD: pt, rejection, shift; second: SIGNAL: METHOD: efficiency and rejection, first
simulation and second."""
import argparse, contextlib, glob, io, json, os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from table import FLAGS, auc, column, fold_of, read

DRAWS = 100


def draws(event, n=DRAWS, seed=1):
    """How often each row's event is drawn, for n repetitions (rows, n). The same event always gets the same numbers."""
    key, at = np.unique(event, return_inverse=True)
    return np.random.default_rng(seed).poisson(1, (len(key), n)).astype(np.uint8)[at]


def rejections(score, y, w, at, many=None, seed=1):
    """Background rejection at each signal efficiency in `at`: (len(at),) on the rows themselves, and (len(at), draws). Equal scores are put in random order."""
    order = np.random.default_rng(seed).permutation(len(y)); order = order[np.argsort(-np.nan_to_num(score[order], nan=-np.inf), kind="stable")]
    y, w = y[order] > 0, w[order].astype(np.float64); out = []
    for m in [None] if many is None else [None, *np.array_split(np.arange(many.shape[1]), max(many.shape[1] // 10, 1))]:
        v = w[:, None] if m is None else w[:, None] * many[order][:, m]; s, b = np.cumsum(v * y[:, None], 0), np.cumsum(v * ~y[:, None], 0)
        for k in range(v.shape[1]):
            i = np.minimum(np.searchsorted(s[:, k], np.asarray(at) * s[-1, k]), len(y) - 1); out.append(b[-1, k] / np.maximum(b[i, k], b[-1, k] / max((~y).sum(), 1)))
    return out[0], np.array(out[1:]).T if many is not None else None


def rejection(score, label, weight=None, at=.5, event=None):
    """(rejection, error) at one signal efficiency; whole events are drawn again for the error."""
    y = np.asarray(label) > 0; w = np.ones(len(y)) if weight is None else np.asarray(weight)
    r, many = rejections(np.asarray(score), y, w, [at], draws(np.arange(len(y)) if event is None else event)); return float(r[0]), float(many[0].std())


# ---------------------------------------------------------------- the rivals

def _ratio(columns, y, w, bins):
    """Signal over background in bins of one or two quantities: the best selection on them, as one number for each row."""
    edges = [np.unique(np.nanquantile(x, np.linspace(0, 1, bins + 1)[1:-1])) for x in columns]; size = [len(e) + 2 for e in edges]

    def place(cols):
        k = 0
        for x, e, n in zip(cols, edges, size):
            k = k * n + np.where(np.isfinite(x), np.digitize(x, e), n - 1)
        return k
    k = place(columns); n = int(np.prod(size)); s, b = (np.maximum(np.bincount(k[y == c], w[y == c], n), 0) for c in (1, 0)); s, b = s / max(s.sum(), 1e-12), b / max(b.sum(), 1e-12)
    flat = 1 / max((y == 0).sum(), (y == 1).sum(), 1); value = np.log((s + flat) / (b + flat))
    return lambda cols: value[place(cols)]


def cuts(t, v, at=(.3, .5)):
    """The best selection on one and on two quantities, tuned on t and chosen on v: {"cut on one": (f, text), "cut on two": (f, text)}; f(rows) gives one number a row."""
    names, best = t["inputs"], {}; from_t, from_v = ({k: column(x, k) for k in names} for x in (t, v)); ty, vy = (np.where(x["label"] > 0, 1, 0) for x in (t, v))
    tw = np.ones(len(ty)) if (t["weight"] <= 0).all() else t["weight"].astype(np.float64); pick = np.random.default_rng(1).permutation(len(vy))[:200000]; found = {}

    def worth(group, bins):
        f = _ratio([from_t[k] for k in group], ty, tw, bins); r, _ = rejections(f([from_v[k][pick] for k in group]), vy[pick], v["weight"][pick], at); return np.log(r).mean(), f
    for k in names:
        found[(k,)] = worth((k,), 50)
    good = sorted(names, key=lambda k: -found[(k,)][0])[:12]  # of the 12 best alone every pair, and each of the two best with all others
    pairs = {tuple(sorted((a, b))) for i, a in enumerate(good) for b in good[i + 1:]} | {tuple(sorted((a, b))) for a in good[:2] for b in names if a != b}
    for p in sorted(pairs):
        found[p] = worth(p, 25)
    for size, label in ((1, "cut on one"), (2, "cut on two")):
        group = max((g for g in found if len(g) == size), key=lambda g: found[g][0], default=None)
        if group:
            best[label] = (lambda rows, f=found[group][1], g=group: f([column(rows, k) for k in g])), " and ".join(group)
    return best


# ---------------------------------------------------------------- the working point

def limit(b, error):
    """Signal events that are excluded at 95% confidence with b expected background events of this relative error."""
    return 3 + 2 * np.sqrt(b + (error * b)**2)


def working_point(score, y, w, B, error, least=25):
    """The cut that improves the expected limit of a counting search most: (cut, gain). At least `least` background jets must stay above it."""
    order = np.argsort(-score, kind="stable"); s, g = score[order], y[order] > 0; es, eb = np.cumsum(w[order] * g) / w[y > 0].sum(), np.cumsum(w[order] * ~g) / w[y == 0].sum()
    ok = (np.cumsum(~g) >= least) & np.r_[np.diff(s) < 0, True]; gain = np.where(ok, es * limit(B, error) / limit(np.maximum(eb, 0) * B, error), 0); i = int(np.argmax(gain))
    return float(s[i]), float(gain[i])


def at_cut(score, y, w, cut):
    up = score >= cut; return float(w[up & (y > 0)].sum() / w[y > 0].sum()), float(w[up & (y == 0)].sum() / w[y == 0].sum())


# ---------------------------------------------------------------- all together

def take(t, m):
    return {k: v[m] if isinstance(v, np.ndarray) else v for k, v in t.items()}


def join(a, b):
    return {k: np.concatenate([v, b[k]]) if isinstance(v, np.ndarray) else v for k, v in a.items() if k in b}


class Model:
    """All starts of one training: a folder that fit.py wrote."""
    def __init__(self, folder, starts, signals):
        self.folder, self.starts, self.meta = folder, starts, starts[0][1]; seen = (self.meta.get("rows", {}).get("samples") or {}); self.signals = {k for k, n in seen.items() if n and k in signals}
        self.given, self.held, beside, extra = self.meta.get("given") or [], {}, self.meta.get("beside") or [], [x for x in self.meta.get("extra") or [] if x not in FLAGS[:6]]
        self.name = self.meta.get("method", "model") + (" from first weights" if self.meta.get("begin") else "") + (f", given {', '.join(self.given)}" if self.given else "") + (f" + {len(beside)} quantities" if beside and self.meta.get("method") != "trees" else "") + (f" + {', '.join(extra)}" if extra else "")

    def scores(self, t, which, point=None):
        """One array for each start. The scores of a model without a signal parameter are the same for every signal: they are computed once."""
        import fit
        if self.given and point is None:  # each background jet gets the parameters of some signal jet, as in the training
            t = dict(t, point=t["point"].copy()); back = t["label"] == 0; rows = np.flatnonzero(~back); t["point"][back] = t["point"][np.random.default_rng(1).choice(rows, back.sum())]
        key = (which, json.dumps(point, sort_keys=True) if self.given else "")
        if key not in self.held:
            self.held[key] = [np.asarray(fit.score(f, t, given=point if self.given else None), np.float64) for f, _ in self.starts]
        return self.held[key]


class Together:
    """The mean of the scores of two models, as fit.py score A,B gives it."""
    def __init__(self, a, b):
        self.parts, self.name, self.given, self.signals, self.meta = (a, b), f"{a.name} and {b.name}", a.given or b.given, a.signals, {}

    def scores(self, t, which, point=None):
        a, b = (m.scores(t, which, point if m.given else None) for m in self.parts); return [(a[i % len(a)] + b[i % len(b)]) / 2 for i in range(max(len(a), len(b)))]


def models_below(folders, signals):
    found = {}
    for path in sorted({os.path.abspath(p) for f in folders for p in glob.glob(os.path.join(f, "**", "model.json"), recursive=True)}):
        meta = json.load(open(path))
        if "log" in meta and "check" not in meta:  # fit.py writes the check when a training is over
            print(f"Left out, because its training did not finish: {os.path.dirname(path)}")
            continue
        found.setdefault(os.path.dirname(os.path.dirname(path)), []).append((os.path.dirname(path), meta))
    if folders and not found:
        sys.exit(f"No finished training below {', '.join(folders)}")
    out = [Model(k, v, signals) for k, v in found.items()]; top = os.path.commonpath([m.folder for m in out]) if len(out) > 1 else ""; kind = lambda m: (m.name, next(iter(m.signals)) if len(m.signals) == 1 else "")
    for m in [m for m in out if sum(kind(x) == kind(m) for x in out) > 1]:  # two trainings of one kind: the folder tells them apart
        m.folder_name = os.path.relpath(m.folder, top)
    for m in out:
        m.name += f" ({m.folder_name})" if hasattr(m, "folder_name") else ""
    return out


def measure(entries, y, w, event, at, B=None, error=.1):
    """Every method on the same rows. entries: {name: (scores of each start, text, model or None)}"""
    many, out = draws(event), {}
    for name, (starts, text, model) in entries.items():
        each = [rejections(a, y, w, at, many) for a in starts]; r, drawn = (np.median([e[k] for e in each], 0) for k in (0, 1)); spread = np.std([e[0] for e in each], 0)
        out[name] = dict(rejection=r.tolist(), error=np.hypot(width(drawn), spread).tolist(), area=float(np.median([auc(a, y, w) for a in starts])), what=text, starts=[e[0].tolist() for e in each], drawn=drawn, model=model)
        if B:
            half, got = fold_of(event)[1] % np.uint64(2) == 0, []
            for d in sorted({0.0, error, .3}):  # the cut is chosen on one half of the events and counted on the other, both ways round
                both = []
                for h in (half, ~half):
                    es, eb = at_cut(starts[0][~h], y[~h], w[~h], working_point(starts[0][h], y[h], w[h], B, d)[0]); both.append((es, eb, es * limit(B, d) / limit(eb * B, d)))
                es, eb, g = np.mean(both, 0); got.append(dict(background_error=d, signal_efficiency=float(es), rejection=float(1 / eb) if eb else None, gain=float(g)))
            out[name]["limit"] = got
    return out


def ratio(a, b, k=0):
    """a over b at the k-th efficiency, with the error of the paired draws and the spread of the starts."""
    r = a["rejection"][k] / b["rejection"][k]; more = [np.std([x[k] for x in m["starts"]]) / m["rejection"][k] for m in (a, b)]; return r, float(np.hypot(width(a["drawn"][k] / b["drawn"][k]), r * np.hypot(*more)))


def width(x):
    """Half the width of the middle 68% along the last axis: with few jets left the standard deviation is ruled by single draws."""
    return np.diff(np.quantile(x, (.16, .84), axis=-1), axis=0)[0] / 2


def same_scores(models, tables, known):
    """The scores that each training noted for some validation jets, against those of the saved model here and now: the largest difference."""
    every, worst = read(tables, part=1, opened=known), 0.0; names = [s["name"] for s in every["samples"]]; keys = [(e, names[k]) for e, k in zip(every["event"].tolist(), every["sample"].tolist())]
    for folder, meta in (x for m in models for x in m.starts):
        note = meta.get("check") or dict(event=[], sample=[], score=[]); seen = {(e, k): x for e, k, x in zip(note["event"], note["sample"], note["score"])}; m = np.array([k in seen for k in keys])
        if m.any():
            import fit
            worst = max(worst, float(np.abs(np.asarray(fit.score(folder, take(every, m))) - np.array([seen[k] for k, use in zip(keys, m) if use])).max()))
    print(f"Saved models: the scores of the same jets differ from those at the training by at most {worst:.2g}" + (". Look at the order and the scaling of the inputs before you use any number below" if worst > .01 else ""))
    return worst


def judge(args):
    at = args.at; os.makedirs(args.out, exist_ok=True); info = read(args.tables, part=2, particles=False, limit=1)["samples"]; names = [s["name"] for s in info]
    models = models_below(args.models, {s["name"] for s in info if s["label"] > 0}); known = sorted(set().union(*[m.signals for m in models])) if models else []
    test = read(args.tables, part=2, opened=known, particles=bool(models)); samples = test["samples"]; y, w = test["label"], test["weight"]; back = y == 0  # of a kept-out signal that a model did train on, only events that it did not see
    for m in models:
        if m.meta.get("method") != "trees" and not m.meta.get("extra") and {*FLAGS[:6]} & {*(test["names"].get("extra") or [])}:
            m.name += ", momenta alone"  # the table knows the kinds of the particles, this network did not get them
    train, valid = read(args.tables, part=0, particles=False, limit=300000), read(args.tables, part=1, particles=bool(models)); have = [i for i, s in enumerate(samples) if s["label"] > 0 and (test["sample"] == i).any()]
    if not have or not back.any():
        sys.exit("The test part needs signal and background jets")
    trained = [i for i in have if (train["sample"] == i).any()]; few = trained if len(trained) <= 8 else trained[::-(-len(trained) // 4)]; full = [i for i in have if (names[i] in args.signals or args.signals == ["all"] if args.signals else i in few or i not in trained)]
    shown = full if args.signals or any(m.given for m in models) else have; brief = []  # a model with parameters has to score the background again for each signal
    result = dict(at=at, test_background=int(back.sum()), signals={}, saved_models=same_scores(models, args.tables, known) if models else None); mixture = cuts(train, valid, at) if trained else {}
    whole = sum(s.get("weight_sum", 0) for s in samples if s["label"] == 0); B = args.events or (whole if (w[back] != 1).any() else None)
    other = {n: np.load(f)["score"] if f.endswith(".npz") else __import__("h5py").File(f)["score"][:] for n, f in (x.split("=", 1) for x in args.scores)}
    if other:
        every = read(args.tables, particles=False, mixed=True, opened=known); keys = list(zip(every["event"].tolist(), every["sample"].tolist())); mine = list(zip(test["event"].tolist(), test["sample"].tolist()))
        if bad := [n for n, x in other.items() if len(x) != len(keys)]:
            sys.exit(f"{', '.join(bad)}: the file needs one score for each of the {len(keys)} rows, in the order of the table")
        other = {n: np.array([d[k] for k in mine]) for n, x in other.items() for d in [dict(zip(keys, x))]}
    general = [m for m in models if len(m.signals) != 1 or m.signals == {names[i] for i in trained}]; light = {k: v for k, v in test.items() if k not in ("particles", "extra")}; best = None
    if len(general) > 1:  # chosen on validation jets, never on the test jets
        marks, rows = {}, (valid["label"] == 0) | np.isin(valid["sample"], trained)

        def mark(x):
            marks[x.name] = float(np.mean([rejections(a[rows], valid["label"][rows] > 0, valid["weight"][rows], at[:1])[0][0] for a in x.scores(valid, "valid", None)]))
        for m in general:
            mark(m)
        kinds = [max(g, key=lambda x: marks[x.name]) for g in ([m for m in general if (m.meta.get("method") == "trees") == x] for x in (True, False)) if g]
        if len(kinds) == 2:  # the best trees and the best network, and both together
            general.append(Together(*kinds)); mark(general[-1])
        best = max(marks, key=marks.get); result["chosen"] = dict(model=best, validation_rejection=marks)
        print(f"Chosen on the validation jets of all trained signals, by the rejection at {at[0]:.0%}: {best} (" + ", ".join(f"{k} {v:.0f}" for k, v in sorted(marks.items(), key=lambda x: -x[1])) + ")")
    elif general:
        best = general[0].name
    if B:
        print(f"Expected background before the tag: {B:.4g} events. A gain of 2 means that half the signal rate can be excluded")
    for i in [None] * (len(trained) > 1) + shown:
        s = samples[i] if i is not None else dict(point=None); m = back | (test["sample"] == i if i is not None else np.isin(test["sample"], trained)); part = take(light, m); entries = {k: ([f(part)], text, None) for k, (f, text) in mixture.items()}
        if i is not None and not (len(trained) == 1 and i in trained):
            mine = read(args.tables, sample=[names[i]], particles=False, opened=[names[i]])
            if (mine["part"] == 0).sum() > 200 and (mine["part"] == 1).any():
                own = cuts(join(take(train, train["label"] == 0), take(mine, mine["part"] == 0)), join(take({k: v for k, v in valid.items() if k in mine}, valid["label"] == 0), take(mine, mine["part"] == 1)), at)
                entries.update({f"own {k}": ([f(part)], text, None) for k, (f, text) in own.items()})
        entries.update({n: ([x[m]], "", None) for n, x in other.items()}); entries.update({x.name: ([a[m] for a in x.scores(test, "test", s.get("point"))], "", x) for x in general})
        entries.update({"own " + x.name: ([a[m] for a in x.scores(test, "test", s.get("point"))], "", x) for x in models if x not in general and i is not None and names[i] in x.signals})
        title = names[i] if i is not None else "all trained signals"; methods = measure(entries, y[m] > 0, w[m], test["event"][m] * 1000 + test["sample"][m], at, B, args.error)
        result["signals"][title] = dict(point=s.get("point"), kept_out=bool(s.get("kept_out")), alone=trained == [i], jets=int((y[m] > 0).sum()), methods=methods)
        with contextlib.nullcontext() if i is None or i in full else contextlib.redirect_stdout(io.StringIO()):
            say(title, result, at, best)
        brief += [title] * (i is not None and i not in full)
    if brief:
        print(f"\nThe other signals at {at[0]:.0%}: rejection of the best cut" + (f", of {best}, and the ratio of the two" if best else ""))
    for title in brief:
        m = result["signals"][title]["methods"]; one = max((x for x in m.values() if x["what"]), key=lambda x: x["rejection"][0], default=None)
        print(f"  {title:<30}" + (f"{one['rejection'][0]:>10.1f} +- {one['error'][0]:<8.1f}" if one else "") + (f"{m[best]['rejection'][0]:>10.1f} +- {m[best]['error'][0]:<8.1f}{m[best]['over_cut'][0]:>8.2f} +- {m[best]['over_cut'][1]:.2f}" if best in m else ""))
    if len(shown) < len(have):
        print(f"judged.json holds {len(shown)} of {len(have)} signals" + ("" if args.signals else ", because a model takes parameters and scores the background again for each. --signals all gives every one"))
    ranges(result, test, trained or shown, mixture, general, at, args, best)
    if args.second:
        second(result, args, test, full, mixture, general, at)
    draw({**result, "signals": {k: x for k, x in result["signals"].items() if k not in brief}}, at, args)
    for x in (x for s in result["signals"].values() for x in s["methods"].values()):
        x.pop("drawn"); x.pop("model")
    json.dump(result, open(f"{args.out}/judged.json", "w"), indent=1); print(f"Written: {args.out}/judged.json, judged.png, spectrum.png")


def say(title, result, at, best):
    s = result["signals"][title]; m = s["methods"]; rivals = {k: x for k, x in m.items() if x["what"]}; rival = max(rivals, key=lambda k: rivals[k]["rejection"][0], default=None); verdict, last = {}, ""
    print(f"\n{title}{' (kept out of the training)' if s['kept_out'] else ''}{'  ' + ', '.join(f'{k} {v:g}' for k, v in s['point'].items()) if s['point'] else ''}: {s['jets']} test jets, {result['test_background']} of background")
    print(f"  {'':<30}{'area':>8}" + "".join(f"{f'rejection at {x:.0%}':>22}" for x in at) + f"{'over the best cut':>21}" + "".join(f"{'gain, error ' + format(x['background_error'], '.0%'):>17}" for x in next(iter(m.values())).get("limit", [])))
    for k, x in m.items():
        r, e = ratio(x, rivals[rival]) if rival else (np.nan, np.nan); x["over_cut"] = [r, e]; good = r - 1 > 2 * e; found = [ratio(x, max(rivals.values(), key=lambda c: c["rejection"][j]), j) for j in range(len(at))] if rival else []
        print(f"  {k[:30]:<30}{x['area']:>8.4f}" + "".join(f"{f'{a:.1f} +- {b:.1f}':>22}" for a, b in zip(x["rejection"], x["error"])) + (f"{f'{r:.2f} +- {e:.2f}':>19}{' *' if good else '  '}" if k != rival else f"{'the best cut':>19}  ") + "".join(f"{g['gain']:>17.2f}" for g in x.get("limit", [])) + (f"   {x['what']}" if x["what"] else ""))
        if k == best and (left := [f"{result['test_background'] / r:.0f} at {e:.0%}" for r, e in zip(x["rejection"], at) if result["test_background"] / r < 10]):
            last = f"  Of the background only about {' and '.join(left)} test jets are left for {k}: its rejection and error are guesses there. 100 times the rejection in test jets gives 10%"
        if k == best or k.startswith("own ") and x["model"]:
            verdict.setdefault("own" if k != best else "best", []).append(True if any(a - 1 > 2 * b for a, b in found) else None if any(a + 2 * b > 1.5 for a, b in found) else False)  # at any of the efficiencies; None: these jets do not settle it
    if not rival or not verdict:
        return
    if last:
        print(last)
    one = lambda v: True if True in v else None if None in v or not v else False
    known, possible = one(verdict.get("best", [])), one(verdict.get("own", []) or (verdict["best"] if s["alone"] else [])); s["verdict"] = dict(better_than_cut=known, own_training_better=possible); tried = "own" in verdict or s["alone"]
    r, e = m[best]["over_cut"] if best in m else (np.nan, np.nan); lone = title != "all trained signals"
    print("  * better than the best cut by more than two errors. " + (
        f"{best} beats the cut here" if known else
        "The training on this signal alone beats the cut" if possible and best is None else
        "The training on this signal alone beats the cut, the chosen model does not: this spectrum was missing in the training. Spread the training over signals like it" if possible else
        "Nothing trained here beats the cut, not even on this signal alone: it looks like background, or the training sample is too small. Claim no gain for it" if possible is False else
        "Not settled: too few test jets are left to tell a training on this signal alone from the best cut" if tried else
        f"{best} is {r:.2f} +- {e:.2f} times the best cut: " + ("these test jets do not settle it" if known is None else "no gain") + (f". What is possible, a training on this signal alone would tell: fit.py train ... --only {title}" if lone else ". More jets (curve.py) or another method may help")))


def ranges(result, test, trained, mixture, general, at, args, best):
    """Rejection in three ranges of pT at the first efficiency, one cut for all; and the background's spectrum before and after the tightest cut that leaves 100 of its jets."""
    import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
    back, sig, w, pt = test["label"] == 0, np.isin(test["sample"], trained), test["weight"], column(test, "pt"); edges = np.quantile(pt[back], (0, 1 / 3, 2 / 3, 1)); shown = {k: f(test) for k, (f, _) in mixture.items()}; shown.update({m.name: m.scores(test, "test")[0] for m in general})
    x = column(test, args.shape); ok = np.isfinite(x); lo, hi = np.quantile(x[ok & (back | sig)], (.002, .998)); grid = np.linspace(lo, hi, 21); fig, ax = plt.subplots(figsize=(8.4, 4.6)); share = lambda m, g=grid: np.histogram(x[m], g, weights=w[m])[0] / max(w[m].sum(), 1e-12)
    ax.stairs(share(back & ok), grid, color="black", lw=1.6, label="background, before the cut"); ax.stairs(share(sig & ok), grid, color="0.55", ls="--", label="signals, before the cut"); result["ranges"] = {}; drawn, order = 0, sorted(shown, key=lambda k: (k != best, k != "cut on two"))
    print(f"\nOne cut for all, at {at[0]:.0%} of the trained signals: rejection in the ranges of jet pT {', '.join(f'{a:.0f}-{b:.0f}' for a, b in zip(edges, edges[1:]))} GeV. Last, the largest shift of the background's spectrum in {args.shape} (0 is none, 1 is all) at the tightest cut that leaves 100 of its jets")
    for k in order:
        sc = shown[k]; cut = np.quantile(sc[sig], 1 - at[0]); up = back & (sc >= cut); inside = [(pt >= a) & (pt <= b) for a, b in zip(edges, edges[1:])]; r = [float(w[back & i].sum() / max(w[up & i].sum(), 1e-12)) for i in inside]
        e = next((e for e in sorted({*at, .5, .7, .9}) if (back & (sc >= np.quantile(sc[sig], 1 - e))).sum() >= 100), .9); up = back & (sc >= np.quantile(sc[sig], 1 - e)); fine = np.unique(np.quantile(x[back & ok], np.linspace(0, 1, 101)))
        far = float(np.abs(np.cumsum(share(back & ok, fine)) - np.cumsum(share(up & ok, fine))).max()); result["ranges"][k] = dict(pt=edges.tolist(), rejection=r, shift=far, shift_at=e)
        print(f"  {k[:44]:<44}" + "".join(f"{a:>10.1f}" for a in r) + f"{far:>10.2f} at {e:.0%}")
        if drawn < 4:
            ax.stairs(share(up & ok), grid, color=f"C{drawn}", lw=1.6, label=f"background, after\n{k}, {e:.0%} of the signals"); drawn += 1
    if max(x["shift"] for x in result["ranges"].values()) > .2:
        print(f"  A cut that moves the background towards the signal in {args.shape} leaves no smooth spectrum: before a fit of it flatten the cut in bins of it, or take the shape from a control region")
    ax.set_xlabel(args.shape + (" [GeV]" if args.shape in ("mass", "mass_sd", "pt", "event_mjj", "event_met", "event_ht") else "")); ax.set_ylabel("Share of the jets in each bin"); ax.legend(frameon=False, fontsize=8, loc="center left", bbox_to_anchor=(1, .5)); fig.tight_layout(); fig.savefig(f"{args.out}/spectrum.png", dpi=150); plt.close(fig)


def second(result, args, test, shown, mixture, general, at):
    """The cut at the first efficiency, frozen on the first simulation, applied to the second."""
    t = read([args.second], part=(0, 1, 2), particles=bool(general)); one, two = ([s["name"] for s in x["samples"]] for x in (test, t)); result["second"] = {}
    print(f"\nThe cut at {at[0]:.0%} of each signal, frozen, on {args.second}: signal efficiency and background rejection, first simulation -> second")
    for name in [one[i] for i in shown if one[i] in two]:
        i, j = one.index(name), two.index(name); m, m2 = (test["label"] == 0) | (test["sample"] == i), (t["label"] == 0) | (t["sample"] == j); point = test["samples"][i].get("point"); y, y2 = test["label"][m] > 0, t["label"][m2] > 0; got = result["second"][name] = {}
        for k, a, b in [*((k, f(test)[m], f(t)[m2]) for k, (f, _) in mixture.items()), *((x.name, x.scores(test, "test", point)[0][m], x.scores(t, "second", point)[0][m2]) for x in general)]:
            cut = np.quantile(a[y], 1 - at[0]); (e1, b1), (e2, b2) = at_cut(a, y, test["weight"][m], cut), at_cut(b, y2, t["weight"][m2], cut); r1, r2 = 1 / max(b1, 1e-12), 1 / max(b2, 1e-12)
            got[k] = dict(efficiency=[e1, e2], rejection=[r1, r2]); print(f"  {name[:16]:<17}{k[:30]:<31}{e1:.3f} -> {e2:.3f} ({e2 / e1 - 1:+.0%}){r1:>10.1f} -> {r2:.1f} ({r2 / r1 - 1:+.0%})")


def draw(result, at, args):
    import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
    sig = result["signals"]; every = sorted({k for s in sig.values() for k in s["methods"]}, key=lambda k: (k.startswith("own "), "cut" not in k, k)); fig, ax = plt.subplots(figsize=(max(6.4, 1.1 * len(sig) + 3), 4.8)); marks = "osD^vP*X<>"
    for n, k in enumerate(every):
        i, r, e = zip(*[(i + .07 * (n - len(every) / 2), s["methods"][k]["rejection"][0], s["methods"][k]["error"][0]) for i, s in enumerate(sig.values()) if k in s["methods"]])
        ax.errorbar(i, r, e, fmt=marks[(n + n // 10) % len(marks)], ms=5, label=k, color=f"C{n % 10}", mfc="none" if "cut" in k else None)
    ax.set_yscale("log"); ax.set_xticks(range(len(sig)), [f"{k}\n(kept out)" if s["kept_out"] else k.replace(" signals", "\nsignals") for k, s in sig.items()], fontsize=8); ax.set_ylabel(f"Background rejection at {at[0]:.0%} signal efficiency")
    ax.legend(frameon=False, fontsize=8, loc="center left", bbox_to_anchor=(1, .5)); fig.tight_layout(); fig.savefig(f"{args.out}/judged.png", dpi=150); plt.close(fig)


def main(argv=None):
    sys.stdout.reconfigure(line_buffering=True)  # what is printed before a time limit is kept
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("tables", nargs="+"); ap.add_argument("--models", nargs="*", default=[]); ap.add_argument("--out", default="judged"); ap.add_argument("--at", nargs="+", type=float, default=[.3, .5]); ap.add_argument("--events", type=float)
    ap.add_argument("--error", type=float, default=.1); ap.add_argument("--shape", default="mass"); ap.add_argument("--second"); ap.add_argument("--signals", nargs="*", default=[]); ap.add_argument("--scores", nargs="*", default=[]); judge(ap.parse_args(argv))


if __name__ == "__main__":
    main()

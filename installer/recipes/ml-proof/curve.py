"""How much would more simulation bring? Trains on a quarter, a half and all training jets and compares them on the same validation jets.

  in-env ml-gpu python curve.py TABLE.h5... -o FOLDER --methods trees,pfn --wish 500000     every option of "fit.py train" works here too

For each method and share: jets of each class, minutes for one start, background rejection at one signal efficiency (--at), and the gain in significance,
which is the signal efficiency over the root of the background efficiency; beside them the best cut. With several signal samples one column for each.
Errors: resampled events and the spread of the starts. Then what the wished number of jets of each class would bring: ln(rejection) = a + c ln(jets) is fitted
to the shares and goes on with between half the slope and the full one. In published curves (arXiv:2201.08187, Table 3) the rise slows down, and the later
values lay in this range. A small network flattens out sooner: for more than about five times your jets take the forecast as an upper bound. The
trainings on all jets are ordinary ones (FOLDER/METHOD-1/start-1, ...). The test jets stay closed.
It writes curve.json and curve.png into FOLDER."""
import argparse, json, os, sys
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fit, judge
from table import fold_of


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    fit.options(ap)
    ap.add_argument("--methods", default="trees,pfn"); ap.add_argument("--shares", default="0.25,0.5,1")
    ap.add_argument("--wish", type=float, help="jets of each class that you could still make"); ap.add_argument("--at", type=float, default=.3, help="signal efficiency")
    a = ap.parse_args()
    if not a.out:
        ap.error("-o FOLDER is missing")
    t, v = fit.load(a, 0, limit=a.rows), fit.load(a, 1)
    shares, hashes, y, w = [float(x) for x in a.shares.split(",")], fold_of(t["event"])[1], v["label"], np.abs(v["weight"])
    signals = [i for i in np.unique(v["sample"][y == 1])]
    draws, rng = judge.draws(v["event"]), np.random.default_rng(1)
    os.makedirs(a.out, exist_ok=True); lines = []

    def measure(score_at):
        """ln(rejection) for each signal sample, one row for each draw"""
        out = []
        for i in signals:
            use = (y == 0) | (v["sample"] == i)
            one, many = judge.rejections(score_at(i)[use], y[use], w[use], [a.at], draws[use])
            out.append(np.log(np.concatenate([one, many[0]])))
        return np.stack(out, 1)

    def line(method, share, rows, minutes, logs):
        """logs: starts, draws, signal samples. The error of the rejection: draws of the events and spread of the starts."""
        mean = logs.mean(0); err = np.sqrt(mean[1:].std(0)**2 + (logs[:, 0].var(0, ddof=1)/len(logs) if len(logs) > 1 else 0))
        both = mean.mean(1); one = np.sqrt(both[1:].std()**2 + (logs[:, 0].mean(1).var(ddof=1)/len(logs) if len(logs) > 1 else 0))
        r = np.exp(both[0]); lines.append(dict(method=method, share=share, rows=rows, minutes=minutes, rejection=r, error=r*one, gain=a.at*r**.5, gain_error=.5*a.at*r**.5*one,
                                               samples={v["samples"][i]["name"]: [np.exp(m), np.exp(m)*e] for i, m, e in zip(signals, mean[0], err)}))
        print(f"{' + '.join(f'{n:,}' for n in rows.values()):>22}  {method:12} {minutes:7.1f}  {r:7.0f} +- {r*one:<5.0f}  {a.at*r**.5:6.2f} +- {.5*a.at*r**.5*one:<5.2f}"
              + ("  " + "  ".join(f"{np.exp(m):6.0f} +- {np.exp(m)*e:<4.0f}" for m, e in zip(mean[0], err)) if len(signals) > 1 else ""), flush=True)

    table, forecasts = [], []
    for method in a.methods.split(","):
        logs, rows, minutes = [], [], []
        for share in shares:
            few = {k: x[hashes < share*2.**64] if isinstance(x, np.ndarray) else x for k, x in t.items()}
            folders = fit.train(few, v, method, f"{a.out}/{method}-{share:g}", a.starts or 3, a.first, **fit.chosen(a, method, t))
            about = [json.load(open(f"{f}/model.json")) for f in folders]
            value = lambda i: {k: v["samples"][i]["point"][k] for k in a.given}
            same = {} if a.given else {None: [fit.score(f, v, device=a.device) for f in folders]}
            logs.append(np.stack([measure(lambda i: same[None][n] if same else fit.score(f, v, value(i), a.device)) for n, f in enumerate(folders)]))
            rows.append(about[0]["rows"]["labels"]); minutes.append(np.mean([x["minutes"] for x in about]))
        table.append((method, logs, rows, minutes))
    cuts = [(name, text, measure(lambda i: f(v))[None]) for name, (f, text) in judge.cuts(t, v, (a.at,)).items()]
    print(f"\n{'jets, background + signal':>22}  {'method':12} {'minutes':>7}  {'rejection at ' + format(a.at, '.0%'):>16}  {'gain':>12}" + ("   " + "  ".join(f"{v['samples'][i]['name'][:14]:>14}" for i in signals) if len(signals) > 1 else ""))
    everything = {str(k): int((t["label"] == k).sum()) for k in np.unique(t["label"])}
    for name, text, m in cuts:
        line(name, 1., everything, 0., m); print(" "*24 + text)
    for method, logs, rows, minutes in table:
        for k, share in enumerate(shares):
            line(method, share, rows[k], minutes[k], logs[k])
        if len(shares) > 1:
            n = np.log([min(r.values()) for r in rows]); means = []
            for d in range(draws.shape[1] + 1):  # the draw of the events is the same for all shares, the starts are drawn too
                pick = [rng.integers(len(l), size=len(l)) if d else slice(None) for l in logs]
                means.append([l[p, d].mean() for l, p in zip(logs, pick)])
            slope, start = np.polyfit(n - n[-1], np.array(means).T, 1); wish = np.log(a.wish) if a.wish else n[-1] + np.log(4)
            low, high = (np.exp(start + k*slope*(wish - n[-1])) for k in (.5, 1))
            forecasts.append(dict(method=method, slope=slope[0], slope_error=slope[1:].std(), jets=np.exp(wish), rejection=[low[0], high[0]], error=[low[1:].std(), high[1:].std()], minutes=minutes[-1]*np.exp(wish - n[-1])))
            f = forecasts[-1]
            print(f"  {method}: rejection grows as jets^({f['slope']:.2f} +- {f['slope_error']:.2f}); with {f['jets']:,.0f} of each class {low[0]:.0f} (+- {f['error'][0]:.0f}) to {high[0]:.0f} (+- {f['error'][1]:.0f}), "
                  f"gain {a.at*low[0]**.5:.1f} to {a.at*high[0]**.5:.1f}, about {f['minutes']:.0f} minutes a start" + ("" if f["slope"] > 2*f["slope_error"] else "; this slope is no more than its error: more jets would not help this method"))
    names = [s["name"] for s in t["samples"]]
    print("training jets of each sample: " + ", ".join(f"{s} {int((t['sample'] == i).sum()):,}" for i, s in enumerate(names) if (t["sample"] == i).any()))
    json.dump(dict(at=a.at, lines=lines, forecasts=forecasts), open(f"{a.out}/curve.json", "w"), indent=1, default=float)
    import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=(6, 4.2), constrained_layout=True)
    for k, (method, *_) in enumerate(table):
        mine = [x for x in lines if x["method"] == method]; x = [min(m["rows"].values()) for m in mine]
        ax.errorbar(x, [m["rejection"] for m in mine], [m["error"] for m in mine], color=f"C{k}", marker="o", ms=4, capsize=2, label=method)
        for f in (f for f in forecasts if f["method"] == method):
            ax.fill_between([x[-1], f["jets"]], [mine[-1]["rejection"], f["rejection"][0]], [mine[-1]["rejection"], f["rejection"][1]], color=f"C{k}", alpha=.25, lw=0)
    for m in (m for m in lines if m["method"].startswith("cut")):
        ax.axhline(m["rejection"], color="0.4", ls="--", lw=1)
    ax.set(xscale="log", yscale="log", xlabel="training jets of each class", ylabel=f"background rejection at {a.at:.0%} signal efficiency"); ax.legend(frameon=False)
    fig.savefig(f"{a.out}/curve.png", dpi=200)


if __name__ == "__main__":
    main()

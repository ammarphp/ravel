"""Train classifiers on a table of jets (table.py): boosted trees on the jet quantities, and published networks on the particles (nets.py).

  in-env ml-gpu python fit.py train TABLE.h5... -o FOLDER --method trees,particlenet      trees, pfn, lite, particlenet, transformer, lorentz
  in-env ml     python fit.py score FOLDER/pfn/start-1 TABLE.h5... -o scores.h5             in any later program: the same scores from the saved folder

It prints first how long one round and the whole training take; --time prints only that, --minutes shortens the schedule to the time you have.
Each start gets its own folder FOLDER/METHOD/start-1, ... with all that a later program needs: model.pt or trees.ubj, and model.json (inputs in order,
scaling, recipe, samples, versions, numbers of every round on the validation jets). The training uses part 0 of the table, the choice of the round part 1.
Part 2 stays closed.
model.json holds method, extra, beside, given (the inputs in their order), rows (labels, samples), minutes, recipe, round, log (every round), and validation with loss,
area, accuracy and R30, R50: [background rejection, its error] at 30 and 50% signal efficiency; for trees also importance. scores.h5 holds score, event, sample
(its place in the table's list of samples), label and part, one entry for each row of the tables, in their order.

Which one? Background rejection at 30% signal efficiency on test jets that no training saw, and minutes for one start on half a graphics card, measured with
these programs on three-prong jets against quark and gluon jets, 550 to 650 GeV, from their momenta alone, every network from scratch:
  jets of each class   trees       pfn         lite        particlenet   transformer   lorentz
             3,000     680 (0.1)   370 (1)     350 (1)     360 (1)        -             600 (4)
            30,000     950 (0.4)   680 (2)     640 (3)     890 (4)       710 (5)       1200 (17)
           150,000     1060 (1)    820 (3)     1000 (4)    1100 (8)      -             -
           600,000     1150 (1)    850 (6)     1300 (6)    1700 (26)     1500 (55)     2100 (260)
  The recipes are those of the papers (nets.py). A small sample gets smaller batches, at least 4,000 steps and, below 200,000 jets, for particlenet, lite and
  transformer copies turned and mirrored about the jet's axis: with 30,000 jets of each class particlenet gave 890 that way and 740 +- 40 with its paper's recipe.

Few jets: below 50,000 of a class particlenet and lite go on from first weights by themselves. Those have seen 1.5 million ordinary jets; first/README.md says which,
what was gained and where little. With a graphics card one network from scratch follows last of all, in FOLDER/METHOD-scratch, so that you see the difference on
your own jets; --scratch yes or no decides it.
The same rejection, mean of three draws of the training jets; "and" is the mean of two scores:
  jets of each class   trees   particlenet from scratch   lite   particlenet   trees and lite   trees and particlenet
             1,000    470              160                470       590             710                 820
             3,000    740              360                550       730             880                 980
            10,000    830              610                670       840             990                 1100
  With 30,000 particlenet still gains from the first weights (1060 instead of 890), with 150,000 no longer.
  So take trees and particlenet, or without a card trees and lite, and then both together: judge.py tries the mean by itself, fit.py score A,B writes it.
  On 8 processors lite takes a minute with 3,000 jets of each class and about ten with 10,000 and 25,000; particlenet takes 18 with 3,000.
  --begin none starts from scratch, --begin FOLDER goes on from a training of your own, first.py makes the first weights again.

Inputs: trees take the jet quantities of the table; a network the momenta and, whenever the table has them, charge and kind of each particle. --extra none leaves
the momenta alone. --beside adds jet quantities by name, --given parameters of the signal, such as its masses.
One tagger for a whole range of signals: --given with the names of its parameters. A background jet gets the values of a signal jet drawn at
random, and trees also see each jet quantity divided by each value: on five signals between the trained masses that rejected 1.0 to 2.6 times as much at
50% signal efficiency and 0.7 to 3.6 times at 30%.

In your own program: sys.path.insert(0, FOLDER_OF_THIS_FILE); import fit; from table import read
  fit.train(read(files, part=0), read(files, part=1), "pfn", "out/pfn", starts=3); fit.score("out/pfn/start-1", read(files, part=2)); fit.score([folder, folder], rows)"""
import argparse, json, math, os, sys, time
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
FIRST = f"{HERE}/first"  # FIRST/METHOD: weights that have seen 1.5 million ordinary jets, and a page on them; first.py makes them again

# Charge and kind of each particle, as table.py writes them. A network takes them by itself whenever the tables have them
KINDS = ["charge", "charged_hadron", "neutral_hadron", "photon", "electron", "muon"]

# The recipes of the papers named in nets.py: jets in a batch, rounds over the training jets, highest learning rate, weight decay, optimiser, schedule
RECIPES = dict(
    pfn=dict(batch=500, rounds=40, rate=1e-3, decay=0., optimiser="adam", schedule="cycle"),
    lite=dict(batch=1024, rounds=20, rate=5e-3, decay=1e-4, optimiser="adamw", schedule="cycle"),
    particlenet=dict(batch=384, rounds=20, rate=3e-3, decay=1e-4, optimiser="adamw", schedule="cycle"),
    transformer=dict(batch=512, rounds=20, rate=1e-3, decay=1e-2, optimiser="ranger", schedule="late"),
    lorentz=dict(batch=128, rounds=35, rate=1e-3, decay=1e-2, optimiser="adamw", schedule="restarts"))


def processors():
    """Those of this run: RAVEL names its share in $CPUS, and the machine often shows more."""
    return int(os.environ.get("CPUS") or 0) or len(os.sched_getaffinity(0))


def factor(schedule, t):
    """The learning rate at the share t of the training, as a share of the highest one."""
    if schedule == "constant":
        return 1.
    if schedule == "cycle":  # arXiv:1902.08570: 8 rounds up from a tenth, 8 down again, 4 to nearly zero
        return .1 + 2.25*t if t < .4 else 1 - 2.25*(t - .4) if t < .8 else max(.1*(1 - 5*(t - .8)), 2e-4)
    if schedule == "late":  # arXiv:2202.03772: constant, then down to a hundredth over the last 30%
        return .01**max(0., (t - .7)/.3)
    r = 35*t  # restarts, arXiv:2201.08187: 4 rounds of warm-up, cosines over 4, 8 and 16 rounds, 3 rounds halving a small rate
    if r < 4:
        return max(r/4, .01)
    for start, length in ((4, 4), (8, 8), (16, 16)):
        if r < start + length:
            return max(.5*(1 + math.cos(math.pi*(r - start)/length)), .01)
    return .01*.5**(int(r) - 31)


class Ranger:
    """Lookahead (arXiv:1907.08610, k = 6, half way) around RAdam (arXiv:1908.03265), as for the transformer"""
    def __init__(self, groups):
        import torch
        self.torch, self.inner = torch, torch.optim.RAdam(groups, betas=(.95, .999), eps=1e-5, decoupled_weight_decay=True)
        self.param_groups, self.n = self.inner.param_groups, 0
        self.fast = [p for g in self.param_groups for p in g["params"]]
        self.slow = [p.detach().clone() for p in self.fast]

    def step(self):
        self.inner.step(); self.n += 1
        if self.n % 6 == 0:
            with self.torch.no_grad():
                self.torch._foreach_lerp_(self.slow, self.fast, .5); self.torch._foreach_copy_(self.fast, self.slow)

    def zero_grad(self):
        self.inner.zero_grad()

    def state_dict(self):
        return dict(inner=self.inner.state_dict(), n=self.n, slow=self.slow)

    def load_state_dict(self, s):
        self.inner.load_state_dict(s["inner"]); self.n = s["n"]
        for a, b in zip(self.slow, s["slow"]):
            a.copy_(b)


def shares(t, same=None):
    """Training weights from table.balance: classes and signal points equal, and, if asked, the same spectrum of one quantity in every class."""
    from table import auc, balance, column
    w = balance(t, by=same)
    if not same and len(np.unique(t["label"])) == 2 and "pt" in t["names"]["quantities"] and abs((a := auc(column(t, "pt"), t["label"])) - .5) > .03:
        print(f"note: the momentum of the jet alone separates the classes (area {a:.2f}); --same pt gives them one spectrum, --unit 500 hides it from a network")
    for y in np.unique(t["label"]):
        m = t["label"] == y
        if (n := w[m].sum()**2/(w[m]**2).sum()) < .5*m.sum():
            print(f"note: {m.sum()} rows of label {y} count as {n:.0f} because of their weights")
    return w


def quality(score, label, weight):
    """On one set of rows: area under the curve, accuracy at even odds, background rejection with its error at 30 and 50% signal efficiency (class 1 against 0)."""
    import torch
    keep = label < 2
    score, label, weight = score[keep], label[keep], weight[keep].double()
    order = score.argsort(descending=True)
    s, b = (label[order] == 1)*weight[order], (label[order] == 0)*weight[order]
    es, eb = s.cumsum(0)/s.sum(), b.cumsum(0)/b.sum()
    out = dict(area=float(torch.trapezoid(es, eb)), accuracy=float(((score > 0) == (label == 1)).double().mul(weight).sum()/weight.sum()))
    for e in (.3, .5):
        i = min(int(torch.searchsorted(es, e)), len(es) - 1)
        k = int((label[order[:i + 1]] == 0).sum())
        out[f"R{100*e:.0f}"] = [1/max(float(eb[i]), 1e-12) if k else None, 1/max(float(eb[i]), 1e-12)/math.sqrt(k) if k else None]
    return out


def matrix(t, beside=(), given=(), value=None):
    """Named jet quantities, then signal parameters, in the order of the names. value: {parameter: number} sets it for every row."""
    out = []
    for kind, wanted in (("quantities", beside), ("point", given)):
        for name in wanted:
            if kind == "point" and name in (value or {}):
                out.append(np.full(len(t["label"]), value[name]))
            elif t.get(kind) is not None and name in t["names"][kind]:
                out.append(t[kind][:, t["names"][kind].index(name)])
            else:
                sys.exit(f"The table has no {'jet quantity' if kind == 'quantities' else 'signal parameter'} {name}; it has {', '.join(t['names'].get(kind) or ['none'])}")
    return np.stack(out, 1).astype(np.float32) if out else None


def drawn(x, given, pool):
    """The last columns of x are signal parameters. A background jet has none (NaN): it gets those of a signal jet drawn at random."""
    import torch
    if not given:
        return x
    x = x.clone(); empty = x[:, -given].isnan().nonzero()[:, 0]
    x[empty, -given:] = pool[torch.randint(len(pool), (len(empty),), device=pool.device)].to(x.device)
    return x


def compared(x, given):
    """For trees: behind the columns each jet quantity divided by each signal parameter. A jet mass that fits is then one cut for all signals instead of one for each"""
    q, p = x[:, :x.shape[1] - given], np.where(x[:, x.shape[1] - given:] == 0, np.nan, x[:, x.shape[1] - given:])
    return np.concatenate([x] + [q/p[:, [k]] for k in range(given)], 1)


def turned(p4):
    """Each jet turned by a random angle about its own axis and mirrored every other time: a copy that nature makes as often."""
    import torch
    unit = lambda x: torch.nn.functional.normalize(x, dim=-1)
    v, n, chance = p4[..., :3], unit(p4[..., :3].sum(1, keepdim=True)), p4.new_empty(len(p4), 2, 1).uniform_()
    a = 2*math.pi*chance[:, :1]
    v = v*a.cos() + torch.linalg.cross(n.expand_as(v), v)*a.sin() + n*(n*v).sum(-1, keepdim=True)*(1 - a.cos())
    u = unit(torch.linalg.cross(n, p4.new_tensor([[[0., 0., 1.]]]).expand_as(n)))
    v = v - 2*u*(u*v).sum(-1, keepdim=True)*(chance[:, 1:] < .5)
    return torch.cat([v, p4[..., 3:]], -1)


class Rows:
    """The rows of a table as tensors, on the card if they fit; batches are cut to their longest jet."""
    def __init__(self, t, device, extra=(), beside=(), given=(), value=None, unit=None):
        import torch
        self.torch, self.device, self.unit = torch, device, unit
        self.p4 = torch.from_numpy(t["particles"])
        if missing := [k for k in extra if k not in (t["names"].get("extra") or [])]:
            sys.exit(f"The network takes {', '.join(missing)} of each particle and the table has no such column; a training with --extra none does without")
        self.extra = torch.from_numpy(t["extra"][..., [t["names"]["extra"].index(k) for k in extra]]) if extra else None
        m = matrix(t, beside, given, value)
        self.beside = None if m is None else torch.from_numpy(m)
        size = sum(x.nbytes for x in (self.p4, self.extra) if x is not None)
        if device.type == "cuda":
            fits = size < .4*torch.cuda.mem_get_info()[0]
            for k in ("p4", "extra", "beside"):
                if (x := getattr(self, k)) is not None:
                    setattr(self, k, x.to(device) if fits else x.pin_memory())
        self.count = (self.p4[..., 3] > 0).sum(1)

    def __call__(self, i):
        n = int(self.count[i.to(self.count.device)].max())
        take = lambda x: None if x is None else x[i.to(x.device)].to(self.device, non_blocking=True)
        p4 = take(self.p4[:, :n])
        if self.unit:  # no network then knows how hard the jet was
            total = p4.sum(1, keepdim=True)
            p4 = p4*(self.unit/self.torch.hypot(total[..., 0], total[..., 1]))[..., None]
        return p4, None if self.extra is None else take(self.extra[:, :n]), take(self.beside)


def run(net, rows, index, batch=2000):
    """The network's numbers for these rows, without half precision, so that every program and machine gets the same."""
    import torch
    net.eval()
    with torch.no_grad():
        return torch.cat([net(*rows(i)).float() for i in index.split(batch)])


def odds(out):
    """Two classes: the logarithm of the odds. More: the logarithm of each class's probability."""
    return out[:, 1] - out[:, 0] if out.shape[1] == 2 else out.log_softmax(1)


def versions():
    import torch, xgboost
    return dict(python=sys.version.split()[0], numpy=np.__version__, torch=torch.__version__, xgboost=xgboost.__version__)


def described(t, method, start, **more):
    rows = dict(labels={str(k): int((t["label"] == k).sum()) for k in np.unique(t["label"])},
                samples={s["name"]: n for i, s in enumerate(t["samples"]) if (n := int((t["sample"] == i).sum()))})
    return dict(method=method, start=start, rows=rows, samples=t["samples"], versions=versions(), **more)


def checked(folder, v):
    """Scores of 200 validation jets, computed anew from the saved folder: with them a later program can see that nothing has changed."""
    i = np.flatnonzero(v["label"] > 0 if json.load(open(f"{folder}/model.json"))["given"] else v["label"] >= 0); i = i[::max(1, len(i)//200)][:200]
    few = {k: x[i] if isinstance(x, np.ndarray) else x for k, x in v.items()}
    return dict(event=few["event"].tolist(), sample=[v["samples"][k]["name"] for k in few["sample"]], score=np.asarray(score(folder, few), float).tolist())


def save(folder, about):
    with open(f"{folder}/model.json.new", "w") as f:
        json.dump(about, f, indent=1)
    os.replace(f"{folder}/model.json.new", f"{folder}/model.json")


def train_trees(t, v, folder, start=1, beside=(), given=(), same=None, device="cpu", **recipe):
    """Boosted trees (xgboost) on named quantities; the number of trees is chosen on the validation rows."""
    import torch, xgboost
    t0, names, given = time.time(), list(beside or t["inputs"]), list(given)
    x, xv = (torch.from_numpy(matrix(a, names, given)) for a in (t, v)); torch.manual_seed(start)
    if given:
        pool = x[t["label"] > 0][:, -len(given):]; x, xv = drawn(x, len(given), pool), drawn(xv, len(given), pool)
    x, xv = (compared(a.numpy(), len(given)) for a in (x, xv))
    r = {**dict(max_depth=5, learning_rate=.05, subsample=.8, colsample_bytree=.8, min_child_weight=5, n_estimators=3000, early_stopping_rounds=50), **recipe}
    classes = int(t["label"].max()) + 1
    model = xgboost.XGBClassifier(tree_method="hist", device=device, random_state=start, n_jobs=processors(), objective="binary:logistic" if classes == 2 else "multi:softprob",
                                  eval_metric="logloss" if classes == 2 else "mlogloss", **r)
    w, wv = shares(t, same), shares(v, same)
    if (w < 0).any():
        print("note: xgboost takes no negative weights; they are set to zero, which bends the shapes. LightGBM and scikit-learn take them")
    model.fit(x, t["label"], sample_weight=w.clip(0), eval_set=[(xv, v["label"])], sample_weight_eval_set=[wv.clip(0)], verbose=False)
    os.makedirs(folder, exist_ok=True)
    model.save_model(f"{folder}/trees.ubj")
    s = tree_scores(model, xv)
    q = quality(torch.tensor(s if s.ndim == 1 else s[:, 1] - s[:, 0]), torch.tensor(v["label"]), torch.tensor(wv)) if classes == 2 else {}
    about = described(t, "trees", start, beside=names, given=given, same=same, classes=classes, recipe=r, trees=int(model.best_iteration) + 1, validation=dict(loss=float(model.best_score), **q),
                      importance=dict(sorted(zip(names + given + [f"{n}/{g}" for g in given for n in names], map(float, model.feature_importances_)), key=lambda x: -x[1])), minutes=(time.time() - t0)/60)
    save(folder, about); save(folder, {**about, "check": checked(folder, v)})
    print(f"trees, start {start}: {about['trees']} trees in {60*about['minutes']:.0f} s; validation {short(about['validation'])}", flush=True)
    return folder


def tree_scores(model, x):
    out = model.predict(x, output_margin=True, iteration_range=(0, model.best_iteration + 1))
    return out if out.ndim == 1 else out - np.logaddexp.reduce(out, axis=1, keepdims=True)


def short(q):
    r = lambda k: f"{q[k][0]:.0f} +- {q[k][1]:.0f}" if q.get(k) and q[k][0] else "-"
    return f"loss {q['loss']:.4f}" + (f", area {q['area']:.4f}, rejection {r('R30')} at 30% and {r('R50')} at 50% efficiency" if "area" in q else "")


def fitted(net, old, was, now):
    """Arrays of an earlier training with other particle columns (was) for this network (now): a column that both know is taken over, a new one starts without
    influence, one that is missing here drops out, as if it were unknown for every particle."""
    import torch
    out, mine = {}, net.state_dict()
    for k, (d, own) in {"scale.mean": (0, net.own), "scale.std": (0, net.own), **net.enter}.items():
        out[k], n, m = mine[k].clone() if k.startswith("scale") else torch.zeros_like(mine[k]), own + len(was), own + len(now)
        for r in range(out[k].shape[d]//m if m else 0):  # an edge of the graph holds all columns twice
            for i, j in [(i, i) for i in range(own)] + [(own + now.index(c), own + was.index(c)) for c in now if c in was]:
                out[k].select(d, r*m + i).copy_(old[k].select(d, r*n + j))
    return out


def train_net(t, v, method, folder, start=1, extra=None, beside=(), given=(), same=None, unit=None, mirror=None, begin=None, minutes=None, only_time=False, device=None, choose="loss", settings=None, blank=0., **recipe):
    """One start of one network. begin: a folder of an earlier training whose weights this one goes on from. given: signal parameters as inputs. extra: particle columns,
    without it KINDS if the tables have them. blank: share of the training jets whose particles stay of unknown kind, so that the network also serves tables without."""
    import torch
    from nets import NETS
    t0 = time.time()
    device = torch.device(device or ("cuda" if torch.cuda.is_available() else "cpu"))
    torch.set_num_threads(processors())
    torch.manual_seed(start)
    r = {**RECIPES[method], **{k: x for k, x in recipe.items() if x is not None}}
    extra = [k for k in KINDS if all(k in (a["names"].get("extra") or []) for a in (t, v))] if extra is None else list(extra)
    classes, beside, given = int(t["label"].max()) + 1, list(beside), list(given)
    data, valid = (Rows(a, device, extra, beside, given, unit=unit) for a in (t, v))
    on = lambda x: torch.as_tensor(x, device=device)
    y, w, yv, wv = on(t["label"].astype(np.int64)), on(shares(t, same)), on(v["label"].astype(np.int64)), on(shares(v, same))
    pool = data.beside[y.to(data.beside.device) > 0][:, -len(given):] if given else None
    if given:
        valid.beside = drawn(valid.beside, len(given), pool)
    net = NETS[method](extra=len(extra), beside=len(beside + given), classes=classes, **(settings or {})).to(device)
    some = torch.randperm(len(y))[:20000]
    p4, x, b = data(some)
    net.learn(p4, x, drawn(b, len(given), pool))
    groups = [dict(params=list(net.parameters()), top=r["rate"])]
    if begin:  # arXiv:2202.03772, Sec. 5.2: learned weights move slowly, the new last layers fast
        old = torch.load(f"{begin}/model.pt", map_location=device)
        mine = net.state_dict()
        was = json.load(open(f"{begin}/model.json")).get("extra", [])
        taken = {k: x for k, x in {**old, **(fitted(net, old, was, extra) if was != extra else {})}.items() if k in mine and mine[k].shape == x.shape and not k.startswith("last.")}
        net.load_state_dict(taken, strict=False)
        groups = [dict(params=[p for k, p in net.named_parameters() if k in taken], top=.1*r["rate"]), dict(params=[p for k, p in net.named_parameters() if k not in taken], top=5*r["rate"])]
        print(f"goes on from {begin}: {len(taken)} of {len(mine)} arrays taken over" + ("" if taken else "; none fits, so this is a training from scratch: was it another network?")
              + (". They have seen 1.5 million ordinary jets, first/README.md says which; --begin none starts from scratch" if begin.startswith(FIRST) else ""))
    make = dict(adam=lambda g: torch.optim.Adam(g, lr=r["rate"], weight_decay=r["decay"]), adamw=lambda g: torch.optim.AdamW(g, lr=r["rate"], weight_decay=r["decay"]), ranger=Ranger)
    for g in groups:
        g["weight_decay"] = r["decay"]
    opt = make[r["optimiser"]](groups)
    half = device.type == "cuda" and r.get("half", True)
    batch, rounds = min(r["batch"] if recipe.get("batch") else min(r["batch"], max(128, len(y)//400)), len(y)), r["rounds"]
    steps = max(1, len(y)//batch, r.get("steps", 1200 if begin else 4000)//rounds)  # a small sample is gone through several times in one round
    if mirror is None:  # few jets are learned by heart otherwise; the other two networks do not see a turn, or hardly
        mirror = len(y) < 200000 and method in ("particlenet", "lite", "transformer")
    done, spent, best, log = 0, 0., math.inf, []

    def step(i, share):
        for g in opt.param_groups:
            g["lr"] = g["top"]*factor(r["schedule"], share)
        p4, x, b = data(i)
        if blank and x is not None:
            x = x*(torch.rand(len(x), 1, 1, device=x.device) >= blank)
        with torch.autocast(device.type, dtype=torch.bfloat16, enabled=half):
            loss = torch.nn.functional.cross_entropy(net(turned(p4) if mirror else p4, x, drawn(b, len(given), pool)).float(), y[i], reduction="none")
        loss = (loss*w[i]).sum()/len(i)
        opt.zero_grad(); loss.backward(); opt.step()
        return loss.detach()

    # The same validation rows for every round and start; not more than training rows, or a small training would mostly wait for them
    some = torch.randperm(len(yv), generator=torch.Generator().manual_seed(0))[:min(max(10000, len(y)), 200000)].to(device)

    def check(rows):
        out, u, z = run(net, valid, rows), wv[rows], yv[rows]
        loss = float((torch.nn.functional.cross_entropy(out, z, reduction="none")*u).sum()/u.sum())
        return dict(loss=loss, **(quality(odds(out), z, u) if classes == 2 else {}))

    # How long will it take? Up to 40 steps or ten seconds, the first half for warming up; then everything starts anew from the same weights.
    kept = {k: x.clone() for k, x in net.state_dict().items()}
    net.train(); ticks = [time.time()]
    for i in torch.randperm(len(y), device=device)[:batch*40].split(batch):
        float(step(i, 0.)); ticks.append(time.time())
        if ticks[-1] - ticks[0] > 10:
            break
    k = min(len(ticks)//2, len(ticks) - 2)
    one = (ticks[-1] - ticks[k])/(len(ticks) - 1 - k)*steps
    print(f"{method}, start {start}: {sum(p.numel() for p in net.parameters())} parameters on {device}; {len(y)} jets; a round is {steps} batches of {batch} and takes {one:.1f} s, {rounds} rounds {rounds*one/60:.1f} min", flush=True)
    if minutes and rounds*one > 60*minutes:
        rounds = max(1, int(60*minutes/one))
        print(f"note: only {rounds} rounds fit into {minutes} minutes; the learning rate runs through its whole schedule in them")
    sys.stdout.flush()
    if only_time:
        return one, rounds*one
    net.load_state_dict(kept); opt = make[r["optimiser"]](groups)
    os.makedirs(folder, exist_ok=True)
    going = f"{folder}/going.pt"  # a training that was cut off goes on from its last round
    key = json.dumps([method, len(y), rounds, r, extra, beside, given, start], sort_keys=True)
    if os.path.exists(going) and (c := torch.load(going, map_location=device, weights_only=False))["key"] == key:
        net.load_state_dict(c["net"]); opt.load_state_dict(c["opt"]); done, spent, best, log = c["done"], c["spent"], c["best"], c["log"]
        print(f"goes on after round {done}")
    about = described(t, method, start, extra=extra, beside=beside, given=given, same=same, unit=unit, classes=classes, settings=settings or {}, recipe={**r, "rounds": rounds, "mirror": mirror}, choose=choose,
                      scaling=dict(mean=net.scale.mean.tolist(), std=net.scale.std.tolist()), device=str(device), begin=begin)
    for n in range(done, rounds):
        tick = time.time()
        net.train(); torch.manual_seed(1000*start + n)
        order, total = torch.cat([torch.randperm(len(y), device=device) for _ in range(-(-steps*batch//len(y)))]), 0.
        for k in range(steps):
            total += step(order[k*batch:(k + 1)*batch], (n + (k + .5)/steps)/rounds)
        q = check(some); spent += time.time() - tick
        log.append(dict(round=n + 1, training_loss=float(total)/steps, seconds=round(time.time() - tick, 1), **q))
        now = q["loss"] if choose == "loss" else -q[choose]
        if now < best:
            best = now
            torch.save(net.state_dict(), f"{folder}/model.pt.new"); os.replace(f"{folder}/model.pt.new", f"{folder}/model.pt")
            save(folder, {**about, "round": n + 1, "validation": q, "minutes": spent/60, "log": log})
        torch.save(dict(key=key, net=net.state_dict(), opt=opt.state_dict(), done=n + 1, spent=spent, best=best, log=log), going + ".new"); os.replace(going + ".new", going)
        if n == done or (n + 1) % max(1, rounds//5) == 0:  # all rounds stand in model.json
            print(f"round {n + 1}/{rounds}  training loss {float(total)/steps:.4f}  validation {short(q)}  {time.time() - tick:.0f} s", flush=True)
    about = json.load(open(f"{folder}/model.json")); net.load_state_dict(torch.load(f"{folder}/model.pt", map_location=device))
    about.update(minutes=spent/60, log=log, check=checked(folder, v), validation=check(torch.arange(len(yv), device=device)))  # now on all validation rows
    save(folder, about)
    os.remove(going)
    print(f"{method}, start {start}: round {about['round']} is kept; validation {short(about['validation'])}; {(time.time() - t0)/60:.1f} min", flush=True)
    return folder


def train(t, v, method, out, starts=1, first=1, **more):
    """Train several starts one after the other; returns their folders. t: training rows, v: validation rows, both from table.read."""
    for name, rows in (("training", t), ("validation", v)):
        if len(np.unique(rows["label"])) < 2:
            sys.exit(f"The {name} rows hold the labels {np.unique(rows['label']).tolist()} only: two classes are needed")
    if method == "trees":
        return [train_trees(t, v, f"{out}/start-{k}", k, **more) for k in range(first, first + starts)]
    return [train_net(t, v, method, f"{out}/start-{k}", k, **more) for k in range(first, first + starts)]


def score(folder, t, given=None, device=None):
    """One number for each row of t, larger for signal (more classes: one column each), from the saved folder alone. given: {parameter: value} if the training had one.
    A list of folders gives the mean of their scores: several starts, or trees and a network, are better together than each alone."""
    if not isinstance(folder, (str, os.PathLike)):
        return np.mean([score(f, t, given, device) for f in folder], 0)
    a = json.load(open(f"{folder}/model.json"))
    if a["given"] and np.isnan(matrix(t, (), a["given"], given)).any():
        sys.exit(f"This model takes {', '.join(a['given'])} of the signal as an input and some rows have none: say at which value, for example given={{'{a['given'][0]}': 500}}")
    if a["method"] == "trees":
        import xgboost
        model = xgboost.XGBClassifier(); model.load_model(f"{folder}/trees.ubj")
        return tree_scores(model, compared(matrix(t, a["beside"], a["given"], given), len(a["given"])))
    import torch
    from nets import NETS
    device = torch.device(device or ("cuda" if torch.cuda.is_available() else "cpu"))
    net = NETS[a["method"]](extra=len(a["extra"]), beside=len(a["beside"] + a["given"]), classes=a["classes"], **a["settings"]).to(device)
    net.load_state_dict(torch.load(f"{folder}/model.pt", map_location=device))
    rows = Rows(t, device, a["extra"], a["beside"], a["given"], given, a["unit"])
    return odds(run(net, rows, torch.arange(len(t["label"])))).cpu().numpy()


def starts_for(a, method):
    """Three, which shows their spread. A network without a graphics card gets one: there it takes minutes, not seconds"""
    if a.starts or method == "trees":
        return a.starts or 3
    import torch
    return 3 if (a.device or ("cuda" if torch.cuda.is_available() else "cpu")).startswith("cuda") else 1


def options(a):
    """The options of a training, shared with curve.py"""
    names = lambda text: [k for k in text.split(",") if k and k != "none"]
    a.add_argument("tables", nargs="+"); a.add_argument("-o", "--out", help="folder for the trained models")
    a.add_argument("--starts", type=int, help="trainings that differ in their random numbers: three, but one for a network where there is no graphics card"); a.add_argument("--first", type=int, default=1, help="number of the first start: give each batch job its own")
    a.add_argument("--rows", type=int, help="at most so many training rows of each class")
    a.add_argument("--only", type=names, help="train on these signal samples alone (all backgrounds stay), also on one that is otherwise kept out")
    a.add_argument("--beside", type=names, default=[], help="jet quantities by name, comma between: for trees all their inputs, for a network numbers beside the particles")
    a.add_argument("--extra", type=names, help="what a network takes of each particle beside its momentum; without this option charge and kind whenever the table has them, or none"); a.add_argument("--given", type=names, default=[], help="signal parameters as inputs")
    a.add_argument("--same", help="give all classes the same spectrum in this quantity, for example pt"); a.add_argument("--unit", type=float, help="scale every jet to this transverse momentum, so that a network cannot use it")
    a.add_argument("--mirror", action=argparse.BooleanOptionalAction, default=None, help="turn and mirror each jet at random about its axis, anew each time; without this option only below 200,000 jets")
    a.add_argument("--begin", help="go on from the weights in this folder of an earlier training, or none; with fewer than 50,000 jets of a class those in first/ are taken by themselves"); a.add_argument("--minutes", type=float, help="for one start")
    a.add_argument("--choose", default="loss", choices=["loss", "accuracy", "area"], help="what decides on the validation rows which round is kept")
    for k, kind in dict(rounds=int, batch=int, steps=int, rate=float, decay=float, schedule=str, optimiser=str).items():
        a.add_argument("--" + k, type=kind, help=argparse.SUPPRESS)
    a.add_argument("--full", dest="half", action="store_false", default=None, help="without half precision")
    a.add_argument("--settings", type=json.loads, help="of the network, as JSON: '{\"drop\": 0.2}'"); a.add_argument("--device")


def load(a, part, **more):
    """The rows of the tables that the options ask for"""
    from table import read
    if a.only:
        more.update(sample=[s["name"] for s in read(a.tables, particles=False)["samples"] if not s["label"]] + a.only, opened=a.only)
    return read(a.tables, part=part, **more)


def chosen(a, method, t):
    """The options that this method understands. With fewer than 50,000 jets of a class a network goes on from the first weights by itself, if there are some for it."""
    wanted = ["beside", "given", "same", "device"]
    if method != "trees":
        wanted += ["extra", "unit", "mirror", "begin", "minutes", "choose", "settings", "rounds", "batch", "steps", "rate", "decay", "schedule", "optimiser", "half"]
    more = {k: x for k in wanted if (x := getattr(a, k)) is not None}
    if ready(method) and not a.begin and not a.settings and fewest(t) < 50000:
        more["begin"] = f"{FIRST}/{method}"
    if more.get("begin") == "none":
        del more["begin"]
    return more


def fewest(t):
    return int(np.unique(t["label"], return_counts=True)[1].min())


def ready(method):
    return os.path.exists(f"{FIRST}/{method}/model.pt")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="step", required=True)
    a = sub.add_parser("train"); options(a); a.add_argument("--method", default="trees,pfn", help="one or several, comma between: " + ", ".join(["trees", *RECIPES])); a.add_argument("--time", action="store_true", help="only say how long it will take")
    a.add_argument("--scratch", choices=["yes", "no"], help="beside a network that goes on from first weights train one from scratch, last of all, to see what they are worth on your jets; without this option only with a graphics card")
    a = sub.add_parser("score"); a.add_argument("folder", help="one, or several with commas between: then the mean of their scores"); a.add_argument("tables", nargs="+"); a.add_argument("-o", "--out", required=True)
    a.add_argument("--given", type=json.loads, help='for rows without the signal parameter, as JSON: \'{"mass": 500}\''); a.add_argument("--part", type=int); a.add_argument("--device")
    a = ap.parse_args()
    if not a.out and not getattr(a, "time", False):
        ap.error("-o FOLDER is missing: where shall the models go?")
    if a.step == "score":
        import h5py
        from table import read
        t = read(a.tables, part=a.part, mixed=True)  # every jet gets a score, also those that no training used
        with h5py.File(a.out, "w") as f:
            for k, x in dict(score=score(a.folder.split(","), t, a.given, a.device), event=t["event"], sample=t["sample"], label=t["label"], part=t["part"]).items():
                f[k] = x
        return
    t, v = load(a, 0, limit=a.rows), load(a, 1)
    if fewest(t) < 10000 and not a.begin and not any(ready(m) for m in a.method.split(",")):
        print(f"proposal: {fewest(t)} training jets of one class are few. " + ("Add particlenet to --method: it goes on from first weights that ordinary jets have given" if ready("particlenet") else
              "Let a network go on from first weights: in-env ml-gpu python first.py make first-weights, then here --method particlenet --begin first-weights/particlenet/start-1")
              + ". With 1,000 to 10,000 top jets this and the trees together rejected 1.3 to 1.7 times as much background as the trees alone", flush=True)
    later = []
    for method in a.method.split(","):
        if method != "trees" and method not in RECIPES:
            sys.exit(f"No method {method}; there are trees, {', '.join(RECIPES)}")
        more, n = chosen(a, method, t), starts_for(a, method)
        if method != "trees":
            print(f"{method}: {n} training{'s, one after the other' if n > 1 else ''}; --starts says how many" + ("" if a.starts or n > 1 else ", three show the spread"), flush=True)
        if not a.time:
            folders = train(t, v, method, f"{a.out}/{method}", n, a.first, **more)
            if more.pop("begin", None) and a.first == 1 and a.scratch != "no":
                later.append((method, folders[0], more))
        elif method != "trees":
            train(t, v, method, a.out, only_time=True, **more)
    import torch
    if later and not a.scratch and not (a.device or ("cuda" if torch.cuda.is_available() else "cpu")).startswith("cuda"):
        print(f"What the first weights are worth on your jets was not measured: without a graphics card no {' and no '.join(x[0] for x in later)} from scratch is trained beside. --scratch yes does it. "
              "What they gained on other jets stands in first/README.md; do not state it as a gain on yours", flush=True); later = []
    for method, folder, more in later:  # what the first weights are worth on these jets
        print(f"All models are finished. Now one {method} from scratch, only to see what the first weights are worth on your jets; --scratch no leaves it out", flush=True)
        for f, text in ((folder, "from first weights"), (*train(t, v, method, f"{a.out}/{method}-scratch", 1, **more), "from scratch")):
            print(f"{method} {text}: validation {short(json.load(open(f + '/model.json'))['validation'])}", flush=True)


if __name__ == "__main__":
    main()

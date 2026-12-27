"""Make the first weights again: networks that have seen 1.5 million ordinary jets. A training with few jets of a new kind goes on from them (fit.py --begin).

  in-env ml-gpu python first.py make FOLDER [--jets 1500000] [--jobs N] [--method lite,particlenet]    all steps; the weights are then in FOLDER/METHOD/start-1
It takes 2 processor hours for the jets (2 minutes on 64 processors, a quarter of an hour on 8), one minute for the table, then on half a B200 card 9 minutes
for lite and 36 for particlenet; each step says how long it will take before it starts. Without a card take --method lite: about 4 hours on 8 processors.
A run that was cut off goes on where it stopped. In batch jobs:
  in-env pythia python first.py jets SEED EVENTS OUT.npz      jets of one kind; the seed draws the kind, momentum, radius, mass of the boson, and detector or none
  in-env ml     python first.py table FIRST.h5 FILES.npz...   one table of all of them, a class for each kind
  in-env ml-gpu python fit.py train FIRST.h5 -o FOLDER --method particlenet --starts 1 --same pt

The weights in first/ come from seeds 1 to 384 with 2,500 events each. Proton collisions at 13.6 TeV from Pythia 8 with its own settings (parton showers,
underlying event, hadrons; no pile-up), anti-kt jets of radius 0.4 to 1.0, transverse momenta from about 200 to 2,200 GeV. The jets of every second set of six
seeds are seen by a simple detector. To add a kind of jet of your own: one more line in CLASSES and HARD, and its label in jets()."""
import argparse, os, sys, time
import numpy as np

CLASSES = ["gluon", "light quark", "bottom quark", "boson to two light quarks", "boson to two bottom quarks", "top quark"]
HARD = [["HardQCD:gg2gg", "HardQCD:qqbar2gg"], ["HardQCD:qq2qq"], ["HardQCD:hardbbbar"], ["WeakDoubleBoson:ffbar2WW"], ["HiggsSM:ffbar2HZ"], ["Top:gg2ttbar", "Top:qqbar2ttbar"]]


def seen(p, kind, flags, rng):
    """What a detector keeps of a jet: tracks above 0.5 GeV (95% of them), photons in cells of 0.02 and neutral hadrons in cells of 0.1, energies smeared."""
    pt = np.hypot(p[:, 0], p[:, 1]); m = (kind == 0) & (pt > .5) & (rng.random(len(p)) < .95)
    out, flag = [p[m]*(1 + .01*rng.standard_normal((m.sum(), 1)))], [flags[m]]
    for k, size, a, b, least in ((1, .02, .1, .01, .5), (2, .1, .7, .05, 1.)):
        q, t = p[kind == k], pt[kind == k]
        if not len(q):
            continue
        cells, i = np.unique(np.stack([np.arcsinh(q[:, 2]/t), np.arctan2(q[:, 1], q[:, 0])], 1)//size, axis=0, return_inverse=True)
        e = np.bincount(i.ravel(), weights=q[:, 3]); e = e*(1 + np.sqrt(a*a/e + b*b)*rng.standard_normal(len(e)))
        (eta, phi), t = (cells.T + .5)*size, e/np.cosh((cells[:, 0] + .5)*size)
        out.append(np.stack([t*np.cos(phi), t*np.sin(phi), t*np.sinh(eta), e], 1)[e > least]); flag.append(np.repeat(flags[kind == k][:1], len(out[-1]), 0))
    return np.concatenate(out), np.concatenate(flag)


def jets(seed, events, out, keep=100):
    import pythia8
    rng, kind = np.random.default_rng(seed), seed % 6
    radius = rng.uniform(.4, 1.)
    low = max(200, [0, 0, 0, 80, 80, 345][kind]/radius); pt = low*(2000/low)**rng.random(); mass = rng.uniform(40, min(250, .5*radius*pt))
    p = pythia8.Pythia("", False)
    for s in ["Print:quiet = on"] + [f"{h} = on" for h in HARD[kind]] + ["Beams:eCM = 13600", f"PhaseSpace:pTHatMin = {pt}", f"PhaseSpace:pTHatMax = {1.3*pt}", "Next:numberCount = 0", "Random:setSeed = on", f"Random:seed = {seed}",
              "23:onMode = off", "23:onIfAny = 1 2 3 4 5", "24:onMode = off", "24:onIfAny = 1 2 3 4 5", "25:onMode = off", "25:onIfAny = 5"] + {
              3: [f"24:m0 = {mass}", f"24:mMin = {.8*mass}", f"24:mMax = {1.2*mass}"], 4: [f"25:m0 = {mass}", "25:mMin = 10", "25:doForceWidth = on", "25:mWidth = 0.01"]}.get(kind, []):
        assert p.readString(s), s
    assert p.init()
    find = pythia8.SlowJet(-1, radius, .7*pt, 2.5, 2, 2)
    rows, kinds, labels, numbers = [], [], [], []
    for n in range(events):
        if not p.next():
            continue
        e, objects = p.event, []
        for i in (5, 6):  # what the collision made: a parton must point at the jet, of a boson or top quark all quarks must lie inside
            k = abs(e[i].id())
            if k in (6, 23, 24, 25):
                ends, todo = [], list(e[e[i].iBotCopyId()].daughterList())
                while todo:
                    d = todo.pop()
                    if abs(e[d].id()) == 24:
                        todo += list(e[e[d].iBotCopyId()].daughterList())
                    else:
                        ends.append(d)
                objects.append((5 if k == 6 else 4 if all(abs(e[d].id()) == 5 for d in ends) else 3, radius, ends))
            elif k != 4:
                objects.append(({21: 0, 5: 2}.get(k, 1), .5*radius, [e[i].iBotCopy()]))
        find.analyze(e)
        for j in range(min(find.sizeJet(), 4)):
            axis = find.p(j)
            hit = [label for label, reach, ends in objects if all(np.hypot(axis.eta() - e[d].eta(), (axis.phi() - e[d].phi() + np.pi) % (2*np.pi) - np.pi) < reach for d in ends)]
            if len(hit) != 1:
                continue
            c = [e[d] for d in find.constituents(j)]
            q, kind_of = np.array([(x.px(), x.py(), x.pz(), x.e()) for x in c]), np.array([0 if x.isCharged() else 1 if x.id() == 22 else 2 for x in c])
            flags = np.array([(np.sign(x.charge()), x.isCharged() and x.isHadron(), x.isNeutral() and x.id() != 22, x.id() == 22, abs(x.id()) == 11, abs(x.id()) == 13) for x in c], np.int8)
            if seed//6 % 2:
                q, flags = seen(q, kind_of, flags, rng)
            order = np.argsort(-np.hypot(q[:, 0], q[:, 1]))[:keep]; fill = ((0, keep - len(order)), (0, 0))
            rows.append(np.pad(q[order], fill).astype(np.float32)); kinds.append(np.pad(flags[order], fill)); labels.append(hit[0]); numbers.append(seed*1000000 + n)
    np.savez(out + ".part.npz", particles=np.array(rows), kinds=np.array(kinds), label=np.array(labels, np.int8), event=np.array(numbers))
    os.replace(out + ".part.npz", out)
    print(f"seed {seed}: {CLASSES[kind]}, radius {radius:.2f}, from {pt:.0f} GeV" + (f", mass {mass:.0f} GeV" if kind in (3, 4) else "") + f", {'simple detector' if seed//6 % 2 else 'as generated'}; jets of each class {np.bincount(labels, minlength=6).tolist()}")


def together(out, files):
    import fit, table
    a = [np.load(f) for f in files]
    p, kinds, label, event = (np.concatenate([x[k] for x in a]) for k in ("particles", "kinds", "label", "event"))
    s = p.sum(1, dtype=np.float64); pt = np.hypot(s[:, 0], s[:, 1])
    q = np.stack([pt, np.sqrt((s[:, 3]**2 - (s[:, :3]**2).sum(1)).clip(0)), (p[..., 3] > 0).sum(1)], 1)
    table.write(out, p, label, event=event, samples=[dict(name=k, label=i) for i, k in enumerate(CLASSES)], sample=label, quantities=(q, ["pt", "mass", "count"]), extra=(kinds, fit.KINDS), parts=(9, 1, 0), keep=p.shape[1])
    print(f"{len(label)} jets, of each class {np.bincount(label).tolist()}; momentum {np.percentile(pt, 1):.0f} to {np.percentile(pt, 99):.0f} GeV; {(p[..., 3] > 0).sum(1).mean():.0f} particles a jet")


def make(folder, wish, jobs, methods):
    import json, subprocess
    from concurrent.futures import ThreadPoolExecutor
    import fit, table
    jobs = jobs or fit.processors(); seeds = range(1, 12*max(1, round(wish/46800)) + 1); os.makedirs(f"{folder}/jets", exist_ok=True); tick = time.time()  # 12 seeds: every kind with and without detector

    def one(k):
        out = f"{folder}/jets/{k}.npz"
        if os.path.exists(out):
            return ""
        r = subprocess.run(["in-env", "pythia", "python", os.path.abspath(__file__), "jets", str(k), "2500", out], capture_output=True, text=True, env={**os.environ, "OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1"})
        if r.returncode:
            sys.exit(f"seed {k} failed: {(r.stderr or r.stdout)[-1500:]}")
        return r.stdout.strip().split("\n")[-1]

    print(f"{len(seeds)} files of jets on {jobs} processors, about {20*len(seeds)/60/jobs*1.1:.0f} to {40*len(seeds)/60/jobs*1.1:.0f} minutes", flush=True)
    with ThreadPoolExecutor(jobs) as pool:
        for k, line in zip(seeds, pool.map(one, seeds)):
            if line:
                print(line, flush=True)
    print(f"jets made in {(time.time() - tick)/60:.1f} minutes", flush=True)
    if not os.path.exists(f"{folder}/first.h5"):
        together(f"{folder}/first.h5.part", [f"{folder}/jets/{k}.npz" for k in seeds]); os.replace(f"{folder}/first.h5.part", f"{folder}/first.h5")
    t, v = (table.read(f"{folder}/first.h5", part=k) for k in (0, 1))
    for method in methods:
        out = f"{folder}/{method}/start-1"
        if not os.path.exists(f"{out}/model.json") or "check" not in json.load(open(f"{out}/model.json")):  # written last
            fit.train(t, v, method, f"{folder}/{method}", same="pt", blank=.5)
        print(f"Use them with: fit.py train TABLE.h5 -o OUT --method {method} --begin {os.path.abspath(out)}", flush=True)


if __name__ == "__main__":
    if sys.argv[1:2] == ["jets"]:
        jets(int(sys.argv[2]), int(sys.argv[3]), sys.argv[4])
    elif sys.argv[1:2] == ["table"]:
        together(sys.argv[2], sys.argv[3:])
    else:
        a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
        a.add_argument("step", choices=["make", "jets", "table"]); a.add_argument("folder"); a.add_argument("--jets", type=float, default=1.5e6); a.add_argument("--jobs", type=int, help="processors to use")
        a.add_argument("--method", default="lite,particlenet"); a = a.parse_args(); make(a.folder, a.jets, a.jobs, a.method.split(","))

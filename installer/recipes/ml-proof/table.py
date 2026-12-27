"""One table of jets from event files, the form that fit.py, curve.py and judge.py read. Run it with in-env ml python.
  table.py make PLAN.json OUT.h5 [--jobs N]    cluster the events of several samples, label the jets, write the table
  table.py show TABLE.h5...                    rows for each sample and part, and what may be wrong: leaks, cut-off jets, missing values

PLAN.json, one entry for each sample; what is not named takes the value shown:
  {"radius": 0.8, "pt": [500, 1000], "eta": 2.0, "jets": 1, "particles": 128,
   "samples": [
     {"name": "signal_1000", "label": 1, "files": ["signal_1000/*.root"], "from": [25], "share": 0.75, "point": {"mass": 1000}, "expected": 120.0},
     {"name": "signal_1500", "label": 1, "files": ["signal_1500/*.root"], "from": [25], "point": {"mass": 1500}, "kept_out": true},
     {"name": "dijets", "label": 0, "files": ["dijets/*.root"], "expected": 51000}]}
  jets       leading jets taken from each event, of those above the lower pT; the row must then lie inside pt and eta
  from       PDG numbers of the particles that make a signal jet. "share": at least so much of the visible pT of the quarks, leptons and photons
             that one of them decays to lies inside the jet. "purity" (for particles that shower): at least so much of the jet's pT comes from them.
             The other jets of the sample get the label -1 (mixed) and are read only on request. Without "from" every jet takes the sample's label
  expected   cross section times luminosity of the whole sample: the weights then add up to the expected number
  kept_out   no jet of this sample is ever used for training: a spectrum to test the method on
Recorded events, or any without a label: a plan of their own with one sample, "label": 0. The column event says where a row comes from: its remainder by
10**10 is the place of the event in its file, counted from 0; the rest, less one, the file in the order of the sample's files.
Files with events: Delphes ROOT files (tracks, photons and neutral hadrons of the particle flow; "branches" names others), HepMC 2 and 3 as text or .gz
(visible final particles), or .npz with p4 (particles, 4: px, py, pz, E) and counts (particles of each event). HepMC files are read side by side,
one processor each, so make many small ones.
Files that hold jets already, such as public samples (.h5, also those pandas wrote, .npz, .root): name their columns, * for the number of the particle,
  {"files": ["train.h5"], "part": 0, "columns": {"px": "PX_*", "py": "PY_*", "pz": "PZ_*", "E": "E_*", "label": "is_signal"}, "classes": {"0": "dijets", "1": "top"}}
  or pt, eta, phi (and mass or E); further charge, event, weight; "tree" names the ROOT tree; "part" keeps the authors' own parts.

From Python, for arrays of any other origin: write(), read(), column(), jet_quantities(), balance()."""
import argparse, glob, gzip, json, os, re, sys
import numpy as np

FORM = "jets 1"
FLAGS = ["charge", "charged_hadron", "neutral_hadron", "photon", "electron", "muon", "d0", "dz"]
EVENT = ["rank", "event_jets", "event_ht", "event_mjj", "event_met", "event_dphi_met"]  # of the whole event: never an input by default


# ---------------------------------------------------------------- the form

def fold_of(event):
    """0 to 9 for each hard event, from its number alone (splitmix64)."""
    with np.errstate(over="ignore"):
        x = np.asarray(event).astype(np.uint64) + np.uint64(0x9E3779B97F4A7C15)
        x = (x ^ (x >> np.uint64(30))) * np.uint64(0xBF58476D1CE4E5B9)
        x = (x ^ (x >> np.uint64(27))) * np.uint64(0x94D049BB133111EB)
        x ^= x >> np.uint64(31)
    return (x % np.uint64(10)).astype(np.int8), x


def write(path, particles, label, event=None, samples=None, sample=None, quantities=None, extra=None, point=None, truth=None,
          weight=None, part=None, parts=(6, 2, 2), inputs=None, radius=0.8, keep=128, about=None):
    """Write a table. particles: (rows, particles, 4) px, py, pz, E in GeV, zeros where there is none. quantities, extra, point, truth: (array, names).
    Without quantities they are computed. Without event every row is an event of its own. samples: list of dicts with name, label, point, kept_out."""
    import h5py
    p = np.asarray(particles, np.float32); n = len(p); label = np.asarray(label, np.int8)
    event = np.arange(n, dtype=np.int64) if event is None else np.asarray(event, np.int64)
    quantities = quantities or jet_quantities(p, radius, extra[0] if extra and list(extra[1]) == FLAGS else None); p, x, more = largest(p, None if extra is None else np.asarray(extra[0], np.float32), keep)
    extra = extra and (x, extra[1])
    if samples is None:
        samples = [dict(name=f"label_{k}", label=int(k)) for k in np.unique(label)]
        sample = np.searchsorted(np.unique(label), label)
    sample = np.zeros(n, np.int16) if sample is None else np.asarray(sample, np.int16)
    fold = fold_of(event)[0]
    if part is None:
        part = np.digitize(fold, np.cumsum(parts)[:2])
        part[np.isin(sample, [i for i, s in enumerate(samples) if s.get("kept_out")])] = 2
    weight = np.ones(n) if weight is None else np.asarray(weight)
    for i, s in enumerate(samples):
        s.update(rows=int((sample == i).sum()), weight_sum=float(weight[sample == i].sum()))
    about = {"cut_off": float(more.mean()) if n else 0.0, **(about or {}), "radius": radius}
    with h5py.File(path, "w") as f:
        f.attrs.update(form=FORM, samples=json.dumps(samples), about=json.dumps(about))
        for name, a in dict(label=label, weight=np.float32(weight), event=event, fold=fold, part=np.int8(part), sample=sample).items():
            f.create_dataset(name, data=a)
        for name, a in dict(particles=(p, ["px", "py", "pz", "E"]), extra=extra, quantities=quantities, point=point, truth=truth).items():
            if a is not None:
                a, names = np.asarray(a[0], np.float32), list(a[1])
                assert a.shape[0] == n and a.shape[-1] == len(names), f"{name}: {a.shape} for {n} rows and the names {names}"
                f.create_dataset(name, data=a, chunks=(min(max(n, 1), 1024), *a.shape[1:]) if n else None, compression="gzip" if n else None, compression_opts=1 if n else None, shuffle=bool(n))
                f[name].attrs["names"] = json.dumps(names)
        f["quantities"].attrs["inputs"] = json.dumps(list(inputs) if inputs else [x for x in quantities[1] if x not in ("pt", "eta", "phi", *EVENT)])
    return path


def read(files, part=None, sample=None, limit=None, mixed=False, particles=True, opened=()):
    """Rows of one or more tables as a dict of arrays, with t["names"], t["samples"], t["inputs"], t["about"]. part: 0 training, 1 validation, 2 test.
    limit: at most so many rows of each label; a smaller limit takes a part of the rows of a larger one, always the same. mixed: also rows with label -1.
    opened: names of kept-out samples that are split into parts like the others here, for a training on that very signal."""
    import h5py
    files = [files] if isinstance(files, (str, os.PathLike)) else list(files)
    samples, picked, seen = [], [], {}
    for path in files:
        with h5py.File(path) as f:
            if f.attrs.get("form") != FORM:
                sys.exit(f"{path} is not a table of the form {FORM!r}: make it with table.py")
            own, about = [], json.loads(f.attrs["about"])
            for s in json.loads(f.attrs["samples"]):
                own.append(next((i for i, x in enumerate(samples) if x["name"] == s["name"]), len(samples)))
                if own[-1] == len(samples):
                    samples.append(dict(s))
                else:
                    samples[own[-1]].update({k: samples[own[-1]].get(k, 0) + s.get(k, 0) for k in ("rows", "weight_sum", "events")})
            a = {k: f[k][:] for k in ("label", "event", "fold", "part", "sample")}
            a["sample"] = np.array(own, np.int16)[a["sample"]] if own else a["sample"]
            for i in np.unique(a["sample"]):  # a further share of the same sample: its event numbers must not meet those of the first
                seen[i] = seen.get(i, -1) + 1
                a["event"][a["sample"] == i] += seen[i] * 10**16
            picked.append(a)
    joined = {k: np.concatenate([a[k] for a in picked]) for k in picked[0]}
    use = np.ones(len(joined["label"]), bool) if mixed else joined["label"] >= 0
    for i in (i for i, x in enumerate(samples) if x["name"] in opened and x.get("kept_out")):
        m = joined["sample"] == i; joined["part"][m] = np.digitize(joined["fold"][m], np.cumsum(about.get("parts", (6, 2, 2)))[:2])
    if part is not None:
        use &= np.isin(joined["part"], np.atleast_1d(part))
    if sample is not None:
        use &= np.isin(joined["sample"], [i for i, s in enumerate(samples) if s["name"] in np.atleast_1d(sample)])
    if limit is not None:
        for y in np.unique(joined["label"][use]):
            rows = np.flatnonzero(use & (joined["label"] == y))
            use[rows[np.argsort(fold_of(joined["event"][rows] ^ 0x5851F42D)[1], kind="stable")[limit:]]] = False
    t = {k: v[use] for k, v in joined.items()}
    t.update(names={}, samples=samples, files=[str(x) for x in files]); start, out = 0, {}
    for path, a in zip(files, picked):
        with h5py.File(path) as f:
            mine, start = use[start:start + len(a["label"])], start + len(a["label"])
            t.setdefault("about", json.loads(f.attrs["about"])); t.setdefault("inputs", json.loads(f["quantities"].attrs["inputs"]))
            for k in ("weight", *(["particles"] * particles), *(["extra"] * (particles and "extra" in f)), "quantities", *(x for x in ("point", "truth") if x in f)):
                d = f[k]; names = json.loads(d.attrs["names"]) if "names" in d.attrs else None
                if names != t["names"].setdefault(k, names):
                    sys.exit(f"{path}: the columns of {k} are {names}, in the first table {t['names'][k]}")
                got = np.empty((int(mine.sum()), *d.shape[1:]), np.float32); at = 0
                for i in range(0, len(d), 16384):  # in slices, so that only the chosen rows fill the memory
                    m = mine[i:i + 16384]
                    if m.any():
                        got[at:at + m.sum()] = d[i:i + 16384][m]; at += m.sum()
                out.setdefault(k, []).append(got)
    t.update({k: np.concatenate(v) for k, v in out.items() if len(v) == len(files)})
    return t


def column(t, name):
    """One column by its name, from quantities, point or truth (one number a row) or from extra or particles (one a particle)."""
    for k in ("quantities", "point", "truth", "extra", "particles"):
        if k in t and name in (t["names"].get(k) or []):
            return t[k][..., t["names"][k].index(name)]
    raise KeyError(f"no column {name}; there are {', '.join(n for k, v in t['names'].items() if k in t for n in v or [])}")


def balance(t, by="pt", bins=20):
    """Weights for a training: every signal point counts the same, every class the same, and all classes get the same spectrum in the quantity `by`
    (None: leave it). Inside a sample the physical weights stay, with their signs."""
    y, w = t["label"], t["weight"].astype(np.float64)
    for i in np.unique(y):
        for s in np.unique(t["sample"][y == i]) if i > 0 else [None]:  # the backgrounds keep their shares
            m = (y == i) & ((t["sample"] == s) if s is not None else True)
            w[m] /= w[m].sum()
    if by:
        x = column(t, by); edges = np.unique(np.quantile(x, np.linspace(0, 1, bins + 1))[1:-1]); b = np.digitize(x, edges)
        h = np.maximum([np.bincount(b[y == i], w[y == i], len(edges) + 1) / w[y == i].sum() for i in np.unique(y)], 0)
        for i, own in zip(np.unique(y), h):
            w[y == i] *= (h.min(0) / np.maximum(own, 1e-12))[b[y == i]]
    for i in np.unique(y):
        v = w[y == i]; w[y == i] = v / v.mean(); worth = v.sum()**2 / (v**2).sum()
        if worth < .5 * len(v):
            print(f"The weights leave label {i} with {worth:.0f} effective events of {len(v)}: a few of them carry the training")
    return w.astype(np.float32)


# ---------------------------------------------------------------- quantities of a jet

def _events(p, counts):
    import awkward as ak, vector
    vector.register_awkward()
    return ak.unflatten(ak.zip(dict(px=p[:, 0], py=p[:, 1], pz=p[:, 2], E=p[:, 3]), with_name="Momentum4D"), counts)


def angles(p):
    """Rapidity and azimuth, as fastjet uses them."""
    e, z = np.maximum(p[..., 3], np.abs(p[..., 2]) * (1 + 1e-9) + 1e-12), p[..., 2]
    return .5 * np.log((e + z) / (e - z)), np.arctan2(p[..., 1], p[..., 0])


def turn(phi):
    return (phi + np.pi) % (2 * np.pi) - np.pi


def jet_quantities(particles, radius, extra=None):
    """(array, names) from the particles (rows, particles, 4) of each jet. extra: their kinds, columns as in FLAGS, or their charge alone.
    Angles with the energy recombination axis; tauN (N-subjettiness, exponent 1) with winner-take-all kT axes; mass_sd, zg, rg after soft drop with z 0.1
    and exponent 0; e2, e3, c2, d2, n2 with exponent 1; charged_share, photon_share, neutral_share of the jet's momentum. subN_...: the jet taken apart into
    N kT subjets: share of the softest, masses of the two (sub2), lowest and highest mass of a pair (low, high), and of four the mean mass of the two
    pairs that agree best (pair), how far these differ (uneven) and the heaviest subjet; all masses as fractions of the jet's."""
    import awkward as ak, fastjet
    __import__("warnings").filterwarnings("ignore", message="dcut and exclusive jets")  # fastjet says it for every call; the reclustering here is with kt and Cambridge/Aachen
    p = np.asarray(particles, np.float64); n = len(p); real = p[..., 3] > 0; count = real.sum(1)
    jet = p.sum(1); pt = np.hypot(p[..., 0], p[..., 1]); sumpt = np.maximum(pt.sum(1), 1e-12); z = pt / sumpt[:, None]; mass = lambda v: np.sqrt(np.maximum(v[..., 3]**2 - (v[..., :3]**2).sum(-1), 0))
    y, phi = angles(p); yj, phij = angles(jet); dr = np.hypot(y - yj[:, None], turn(phi - phij[:, None])) * real
    out = dict(pt=np.hypot(jet[:, 0], jet[:, 1]), eta=np.arcsinh(jet[:, 2] / np.maximum(np.hypot(jet[:, 0], jet[:, 1]), 1e-12)), phi=phij,
               mass=mass(jet), count=count, width=(z * dr).sum(1), ptd=np.sqrt((z**2).sum(1)),
               lha=(z * np.sqrt(dr / radius)).sum(1), thrust=(z * (dr / radius)**2).sum(1), lead=z.max(1) if p.shape[1] else np.zeros(n))
    if extra is not None:
        x = np.asarray(extra); c = (x if x.ndim == 2 else x[..., 0]) * real
        out.update(charged=(c != 0).sum(1), jet_charge=(np.sign(c) * z**.5).sum(1), charged_share=(z * (c != 0)).sum(1))
        if x.ndim == 3:
            out.update({f"{k}_share": (z * x[..., FLAGS.index(name)]).sum(1) for k, name in (("photon", "photon"), ("neutral", "neutral_hadron"))})
    parts = "sub2_mass1 sub2_mass2 sub2_share sub2_angle sub3_share sub3_low sub3_high sub4_share sub4_low sub4_high sub4_pair sub4_uneven sub4_heaviest".split()
    axes = {k: np.full(n, np.nan) for k in ("tau1", "tau2", "tau3", "tau4", "tau5", "mass_sd", "zg", "rg", "e2", "e3", "c2", "d2", "n2", *parts)}
    for i in range(0, n, 5000):  # fastjet takes many jets at once
        s = slice(i, i + 5000); r, k = real[s], count[s]; q = p[s]
        for N in (1, 2, 3, 4, 5):
            ok = k >= N
            if not ok.any():
                continue
            ev, at = _events(q[ok][r[ok]], k[ok]), np.flatnonzero(ok) + i

            def subjets(*scheme):
                a = fastjet.ClusterSequence(ev, fastjet.JetDefinition(fastjet.kt_algorithm, 100., *scheme)).exclusive_jets(n_jets=N)
                return np.stack([ak.to_numpy(ak.flatten(a[x])).reshape(-1, N) for x in ("px", "py", "pz", "E")], -1)
            ya, fa = angles(subjets(fastjet.WTA_pt_scheme)); d = np.hypot(y[s][ok][..., None] - ya[:, None], turn(phi[s][ok][..., None] - fa[:, None])).min(-1)
            axes[f"tau{N}"][at] = (pt[s][ok] * d).sum(1) / (sumpt[s][ok] * radius)
            if N in (2, 3, 4):
                a = subjets(); a = np.take_along_axis(a, np.argsort(-np.hypot(a[..., 0], a[..., 1]), 1)[..., None], 1); own = mass(a); whole = np.maximum(out["mass"][at], 1e-6)
                found = {"share": np.hypot(a[:, -1, 0], a[:, -1, 1]) / sumpt[at]}
                if N == 2:
                    ya, fa = angles(a); found.update(mass1=own[:, 0] / whole, mass2=own[:, 1] / whole, angle=np.hypot(ya[:, 0] - ya[:, 1], turn(fa[:, 0] - fa[:, 1])))
                else:
                    pair = mass(a[:, np.triu_indices(N, 1)[0]] + a[:, np.triu_indices(N, 1)[1]]); found.update(low=pair.min(1) / whole, high=pair.max(1) / whole)
                if N == 4:  # the three ways to make two pairs of four
                    one, two = pair[:, :3], pair[:, :2:-1]; best = np.abs(one - two).argmin(1); one, two = (v[np.arange(len(v)), best] for v in (one, two))
                    found.update(pair=(one + two) / 2 / whole, uneven=np.abs(one - two) / np.maximum(one + two, 1e-6), heaviest=own.max(1) / whole)
                for name, v in found.items():
                    axes[f"sub{N}_{name}"][at] = v
        ok = k >= 2
        if ok.any():
            seq, at = fastjet.ClusterSequence(_events(q[ok][r[ok]], k[ok]), fastjet.JetDefinition(fastjet.cambridge_algorithm, 100.)), np.flatnonzero(ok) + i
            sd = seq.exclusive_jets_softdrop_grooming(njets=1, beta=0, symmetry_cut=.1, R0=radius)
            for name, x in (("mass_sd", "msoftdrop"), ("zg", "symmetrysoftdrop"), ("rg", "deltaRsoftdrop")):
                axes[name][at] = np.maximum(ak.to_numpy(ak.flatten(sd[x], axis=None)), 0)
            for name, form in (("e2", dict(func="generic", npoint=2)), ("e3", dict(func="generic", npoint=3)), ("c2", dict(func="c2")), ("d2", dict(func="d2")), ("n2", dict(func="n2"))):
                axes[name][at] = ak.to_numpy(ak.flatten(seq.exclusive_jets_energy_correlator(njets=1, beta=1, **form), axis=None))
    with np.errstate(divide="ignore", invalid="ignore"):
        out.update(axes, **{f"tau{a}{b}": np.where(axes[f"tau{b}"] > 1e-9, axes[f"tau{a}"] / axes[f"tau{b}"], np.nan) for a, b in ((2, 1), (3, 2), (4, 3), (5, 4), (4, 2))})
    a = np.stack([np.asarray(v, np.float32) for v in out.values()], 1); a[~np.isfinite(a)] = np.nan
    return a, list(out)


# ---------------------------------------------------------------- event files

def visible(pid):
    a = np.abs(pid)
    return np.isin(a, (11, 13, 22)) | (a > 100) & (a < 10**6) | (a > 10**9)  # not neutrinos, not new stable particles


def flags(pid):
    a = np.abs(pid); q = np.isin(a, (211, 321, 2212, 3222)) * np.sign(pid) - np.isin(a, (11, 13, 3112, 3312, 3334)) * np.sign(pid)
    hadron = (a > 100); zero = np.zeros(len(a))
    return np.stack([q, hadron & (q != 0), hadron & (q == 0), a == 22, a == 11, a == 13, zero, zero], 1).astype(np.float32)


def came_from(g, wanted):
    """From the record of the simulated particles. of: for each quark, lepton, gluon or photon that a wanted particle (its last copy) decays to, the row of
    that particle, else -1. new: which rows descend from any wanted particle, also through a string."""
    pid, one, two = g["pid"], g["mother"], g["mother2"]; n = np.arange(len(pid)); hit = np.isin(np.abs(pid), wanted); again = np.zeros(len(pid), bool)
    again[one[hit & (pid[one] == pid) & (one != n)]] = True  # it only goes on as the same particle
    last = hit & ~again; light = np.isin(np.abs(pid), (1, 2, 3, 4, 5, 11, 12, 13, 14, 15, 16, 21, 22)) & ~hit
    to = np.where(last | light, n, one)
    while not np.array_equal(up := to[to], to):
        to = up
    of = np.where(light & (one != n) & last[to[one]], to[one], -1); new = hit
    while (more := new | new[one] | new[two]).sum() > new.sum():
        new = more
    return of, new


def hepmc(path, step=500):
    """Batches of events from HepMC 2 or 3 text: lists of (place of the event in the file, weight, record (n, 4), pid, status, first and last mother)."""
    with (gzip.open if str(path).endswith(".gz") else open)(path, "rb") as f:
        rows, up, new, vertex, event, batch = [], {}, None, None, None, []

        def close():
            if event is None or not rows:
                return
            a = np.array(b" ".join(rows).split(), np.float64).reshape(len(rows), -1) if new else None
            if new:  # HepMC 3: id, mother or vertex, pid, px, py, pz, E, m, status
                ids = a[:, 0].astype(int); where = np.zeros(ids.max() + 1, int); where[ids] = np.arange(len(ids))
                mums = np.array([[where[m] if m > 0 else i for m in (up.get(int(v), (0, 0)) if v < 0 else (int(v),) * 2)] for i, v in enumerate(a[:, 1])])
                batch.append((event, weight, a[:, 3:7], a[:, 2].astype(int), a[:, 8].astype(int), mums))
            else:  # HepMC 2: barcode, pid, px, py, pz, E, m, status, theta, phi, end vertex, ...; the vertex it stands under was noted
                a = np.array([r.split()[:11] for r in rows], np.float64); pid = a[:, 1].astype(int)
                enters = {}
                for i, v in enumerate(a[:, 10].astype(int)):
                    if v:
                        enters[v] = (enters.get(v, (i,))[0], i)
                mums = np.array([enters.get(v, (i, i)) if out else (i, i) for i, (v, out) in enumerate(up[0])])
                batch.append((event, weight, a[:, 2:6], pid, a[:, 7].astype(int), mums))

        for line in f:
            c = line[:2]
            if c == b"P ":
                rows.append(line[2:])
                if not new:
                    orphans -= 1
                    up[0].append((vertex, orphans < 0))
            elif c == b"V ":
                if new:
                    k, _, inside = line[2:].split(None, 2); m = [int(x) for x in inside[1:inside.index(b"]")].split(b",") if x]
                    up[int(k)] = (m[0], m[-1]) if m else (0, 0)
                else:
                    w = line.split(); vertex, orphans = int(w[1]), int(w[7])
            elif c == b"E ":
                close()
                w = line.split(); event, weight, rows, orphans, vertex = 0 if event is None else event + 1, 1.0, [], 0, None
                new = len(w) < 7 or b"@" in w
                up = {} if new else {0: []}
                if not new:
                    k = 10 + 1; k += 1 + int(w[k]); weight = float(w[k + 1]) if int(w[k]) else 1.0
                if len(batch) >= step:
                    yield batch
                    batch = []
            elif c == b"W " and new and rows == [] and event is not None and line[2:3] not in b"NW":
                weight = float(line.split()[1])
        close()
        if batch:
            yield batch


def from_hepmc(path):
    for batch in hepmc(path):
        num, w, p4, pid, status, mums = zip(*batch); size = np.array([len(x) for x in pid]); start = np.repeat(np.cumsum(size) - size, size)
        p4, pid, status, mums = np.concatenate(p4), np.concatenate(pid), np.concatenate(status), np.concatenate(mums) + start[:, None]
        final = (status == 1); see = final & visible(pid); of = np.repeat(np.arange(len(size)), size)
        lost = np.stack([np.bincount(of[final & ~see], p4[final & ~see, k], len(size)) for k in (0, 1)], 1)
        yield dict(number=np.array(num), weight=np.array(w), p4=p4[see], counts=np.bincount(of[see], minlength=len(size)), extra=flags(pid[see]), met=lost,
                   gen=dict(p4=p4, pid=pid, final=see, mother=mums[:, 0], mother2=mums[:, 1], event=of))


def from_delphes(path, branches, start=0, stop=None, step=2000):
    import awkward as ak, uproot
    tree = uproot.open(path)["Delphes"]; have = set(tree.keys(recursive=False))
    if gone := [b for b in branches if b not in have]:
        sys.exit(f"{path} has no branch {', '.join(gone)}; name others under \"branches\". It has {', '.join(sorted(have))}")
    for i in range(start, stop or tree.num_entries, step):
        def leaf(name):
            return tree[name].array(entry_start=i, entry_stop=min(i + step, stop or tree.num_entries), library="ak")
        blocks, extra = [], []
        for b in branches:
            keys = {k.split(".")[-1] for k in tree[b].keys()}; g = lambda k: leaf(f"{b}/{b}.{k}")
            pt, eta, phi = g("PT" if "PT" in keys else "ET"), g("Eta"), g("Phi"); m = g("Mass") if "Mass" in keys else 0 * pt; zero = 0 * pt
            blocks.append(ak.zip(dict(px=pt * np.cos(phi), py=pt * np.sin(phi), pz=pt * np.sinh(eta), E=np.sqrt((pt * np.cosh(eta))**2 + m**2))))
            q, pid = (g("Charge"), abs(g("PID"))) if "PID" in keys else (zero, zero)
            photon = pt * 0 + 1 if "Photon" in b else (g("Eem") > g("Ehad")) * 1. if "Eem" in keys else zero
            neutral = 1 - photon if "PID" not in keys else zero
            extra.append(ak.zip(dict(zip(map(str, range(8)), (q, (q != 0) & (pid != 11) & (pid != 13), neutral, photon, pid == 11, pid == 13, g("D0") if "D0" in keys else zero, g("DZ") if "DZ" in keys else zero)))))
        p, x = ak.concatenate(blocks, axis=1), ak.concatenate(extra, axis=1)
        flat = lambda a, names: np.stack([ak.to_numpy(ak.flatten(a[k])).astype(np.float64) for k in names], 1)
        out = dict(number=np.arange(i, i + len(p)), weight=ak.to_numpy(ak.flatten(leaf("Event/Event.Weight"))).astype(float) if "Event" in have and "Event.Weight" in str(tree["Event"].keys()) else None,
                   p4=flat(p, ("px", "py", "pz", "E")), counts=ak.to_numpy(ak.num(p)), extra=flat(x, map(str, range(8))), gen=None)
        out["met"] = -np.stack([np.bincount(np.repeat(np.arange(len(out["counts"])), out["counts"]), out["p4"][:, k], len(out["counts"])) for k in (0, 1)], 1)
        if "MissingET" in have:
            met, phi = (ak.to_numpy(ak.firsts(leaf(f"MissingET/MissingET.{k}"))) for k in ("MET", "Phi")); out["met"] = np.stack([met * np.cos(phi), met * np.sin(phi)], 1)
        if "Particle" in have:
            g = {k: leaf(f"Particle/Particle.{k}") for k in ("Px", "Py", "Pz", "E", "PID", "Status", "M1", "M2")}; size = ak.to_numpy(ak.num(g["PID"])); at = np.repeat(np.cumsum(size) - size, size)
            g = {k: ak.to_numpy(ak.flatten(v)) for k, v in g.items()}; m = np.where(g["M1"] >= 0, g["M1"] + at, np.arange(len(at)))
            out["gen"] = dict(p4=np.stack([g[k] for k in ("Px", "Py", "Pz", "E")], 1).astype(np.float64), pid=g["PID"].astype(int), final=(g["Status"] == 1) & visible(g["PID"].astype(int)),
                              mother=m, mother2=np.where(g["M2"] >= 0, g["M2"] + at, m), event=np.repeat(np.arange(len(size)), size))
        yield out


def from_npz(path):
    d = np.load(path); c = d["counts"]; end = np.concatenate([[0], np.cumsum(c)])
    for i in range(0, len(c), 5000):
        k = min(i + 5000, len(c)); p = d["p4"][end[i]:end[k]].astype(np.float64); of = np.repeat(np.arange(k - i), c[i:k])
        yield dict(number=d["event"][i:k] if "event" in d else np.arange(i, k), weight=d["weight"][i:k] if "weight" in d else np.ones(k - i), p4=p, counts=c[i:k], extra=d["extra"][end[i]:end[k]] if "extra" in d else None,
                   met=-np.stack([np.bincount(of, p[:, x], k - i) for x in (0, 1)], 1), gen=None)


def made_by(g, wanted, ev, jet, R):
    """How each jet comes from the wanted particles: share (of the visible pT of the decay products of one of them that lies inside the jet), purity (share of the
    pT inside the jet that comes from any of them), distance (jet axis to that one)."""
    of, new = came_from(g, np.abs(wanted)); y, phi = angles(g["p4"]); yj, fj = angles(jet); pt = np.hypot(g["p4"][:, 0], g["p4"][:, 1]); seen = ~np.isin(np.abs(g["pid"]), (12, 14, 16))
    size = np.bincount(g["event"], minlength=ev.max() + 1); end = np.cumsum(size); out = np.zeros((len(ev), 3)); out[:, 2] = np.inf
    for r, e in enumerate(ev):
        s = slice(end[e] - size[e], end[e]); inside = np.hypot(y[s] - yj[r], turn(phi[s] - fj[r])) < R; final = g["final"][s] & inside; mine = of[s]
        out[r, 1] = pt[s][final & new[s]].sum() / max(pt[s][final].sum(), 1e-12)
        for k in np.unique(mine[mine >= 0]):
            c = (mine == k) & seen[s]; f = pt[s][c & inside].sum() / max(pt[s][c].sum(), 1e-12)
            if f > out[r, 0]:
                out[r, 0], out[r, 2] = f, np.hypot(y[k] - yj[r], turn(phi[k] - fj[r]))
    return out


def largest(p, x, keep):
    """The particles by falling pT, at most keep of them; and which jets had more."""
    pt = np.hypot(p[..., 0], p[..., 1]); order = np.argsort(-pt, axis=1, kind="stable")[:, :keep]  # an empty place has pT 0 and goes last
    return np.float32(np.take_along_axis(p, order[..., None], 1)), None if x is None else np.float32(np.take_along_axis(x, order[..., None], 1)), np.count_nonzero(pt > 0, 1) > keep


def jets_of(job):
    """All rows of one file, or of a share of it."""
    import awkward as ak, fastjet
    path, s, plan, number, start, stop = job; R, (low, high), eta = plan["radius"], plan["pt"], plan["eta"]; rows, wsum, events = [], 0.0, 0
    if s.get("columns"):
        return given(job)
    for e in from_npz(path) if path.endswith(".npz") else from_delphes(path, plan["branches"], start, stop) if path.endswith(".root") else from_hepmc(path):
        n = len(e["counts"]); w = np.ones(n) if e["weight"] is None else e["weight"]; wsum += w.sum(); events += n
        full = e["counts"] > 0; first = np.cumsum(e["counts"]) - e["counts"]
        if not full.any():
            continue
        seq = fastjet.ClusterSequence(_events(e["p4"], e["counts"][full]), fastjet.JetDefinition(fastjet.antikt_algorithm, R))
        j, idx = seq.inclusive_jets(min_pt=low), seq.constituent_index(min_pt=low); order = ak.argsort(np.hypot(j.px, j.py), axis=1, ascending=False); j, idx = j[order], idx[order]
        many = ak.to_numpy(ak.num(j)); ev = np.repeat(np.flatnonzero(full), many); rank = ak.to_numpy(ak.flatten(ak.local_index(j)))
        jet = np.stack([ak.to_numpy(ak.flatten(j[k])) for k in ("px", "py", "pz", "E")], 1); pt = np.hypot(jet[:, 0], jet[:, 1])
        two = np.flatnonzero(many > 1); at = (np.cumsum(many) - many)[two]; lead = jet[at] + jet[at + 1]
        mjj = np.full(n, np.nan); mjj[np.flatnonzero(full)[two]] = np.sqrt(np.maximum(lead[:, 3]**2 - (lead[:, :3]**2).sum(1), 0))
        ht, njet, met = np.bincount(ev, pt, n), np.bincount(ev, minlength=n), e["met"]
        ok = (rank < plan["jets"]) & (pt < high) & (np.abs(np.arcsinh(jet[:, 2] / pt)) < eta)
        if not ok.any():
            continue
        idx = ak.flatten(idx, axis=1)[ok]; ev, rank, jet = ev[ok], rank[ok], jet[ok]
        pos = ak.to_numpy(ak.fill_none(ak.pad_none(idx, int(ak.max(ak.num(idx))), clip=True), -1)); real = pos >= 0; pos = np.where(real, pos + first[ev][:, None], 0)
        p = e["p4"][pos] * real[..., None]; x = e["extra"][pos] * real[..., None] if e["extra"] is not None else None
        q, names = jet_quantities(p, R, x); truth = np.full((len(ev), 3), np.nan); label = np.full(len(ev), s["label"])
        if s.get("from"):
            if e["gen"] is None:
                sys.exit(f"{path} has no record of the simulated particles, which \"from\" needs")
            truth = made_by(e["gen"], s["from"], ev, jet, R)
            label[(truth[:, 0] < s.get("share", 0 if "purity" in s else .75) - 1e-6) | (truth[:, 1] < s.get("purity", 0))] = -1
        own = np.stack([rank, njet[ev], ht[ev], mjj[ev], np.hypot(*met[ev].T), np.abs(turn(np.arctan2(jet[:, 1], jet[:, 0]) - np.arctan2(met[ev, 1], met[ev, 0])))], 1)
        p, x, more = largest(p, x, plan["particles"])
        rows.append(dict(p=p, x=x, q=np.concatenate([q, own], 1), label=label, event=number * 10**10 + e["number"][ev].astype(np.int64), weight=w[ev], truth=truth, more=more))
    return dict(rows=rows, wsum=wsum, events=events, names=names + EVENT if rows else None)


# ---------------------------------------------------------------- files that hold jets already

def unblosc(raw):
    """One block that PyTables (pandas) compressed with blosc and its own code, which h5py does not know. The code is that of FastLZ: runs of plain bytes, and copies from further up."""
    flags, unit = raw[2], raw[3]; size, block, _ = np.frombuffer(raw, "<i4", 3, 4); out = bytearray()
    if flags & 2:
        return raw[16:16 + size]
    if flags >> 5:
        sys.exit("This file is compressed with blosc and a code that is not built in: save it again without blosc")
    for b, i in enumerate(np.frombuffer(raw, "<i4", -(-size // block), 16).tolist()):
        want = int(min(block, size - b * block)); parts = unit if not flags & 16 and unit <= 16 and block // unit >= 128 and want == block else 1; got = bytearray()
        for _ in range(parts):
            n = int.from_bytes(raw[i:i + 4], "little"); i += 4; end = i + n
            if n == want // parts:
                got += raw[i:end]; i = end
                continue
            here = bytearray(); c = raw[i] & 31; i += 1
            while True:
                if c < 32:
                    here += raw[i:i + c + 1]; i += c + 1
                else:
                    n, far = (c >> 5) + 2, (c & 31) << 8
                    while n >= 9 and (k := raw[i]) == 255:
                        n += 255; i += 1
                    if n >= 9:
                        n += raw[i]; i += 1
                    k = raw[i]; i += 1; back = far + k + 1
                    if k == 255 and far == 31 << 8:
                        back = (raw[i] << 8) + raw[i + 1] + 8192; i += 2
                    at = len(here) - back; piece = here[at:at + n]
                    here += piece if back >= n else (piece * (n // back + 1))[:n]
                if i >= end:
                    break
                c = raw[i]; i += 1
            got += here; i = end
        out += np.frombuffer(bytes(got), np.uint8).reshape(unit, -1).T.tobytes() if flags & 1 and unit > 1 else got
    return bytes(out)


def sheet(path, tree=None):
    """The columns of a file of jets: {name: function of (start, stop)} and the number of rows."""
    if path.endswith(".npz"):
        d = np.load(path); return {k: (lambda a, b, k=k: d[k][a:b]) for k in d.files}, max(len(d[k]) for k in d.files if d[k].ndim)
    if path.endswith(".root"):
        import awkward as ak, uproot
        f = uproot.open(path); t = f[tree] if tree else next(f[k] for k, c in f.classnames().items() if c == "TTree")

        def branch(a, b, k):
            x = t[k].array(entry_start=a, entry_stop=b, library="ak")
            return ak.to_numpy(x if x.ndim == 1 else ak.fill_none(ak.pad_none(x, int(ak.max(ak.num(x)) or 1), clip=True), 0))
        return {k: (lambda a, b, k=k: branch(a, b, k)) for k in t.keys()}, t.num_entries
    import h5py
    f, out, size = h5py.File(path), {}, []

    def rows(d, a, b):
        plan = d.id.get_create_plist()
        if 32001 not in [plan.get_filter(i)[0] for i in range(plan.get_nfilters())]:
            return d[a:b]
        n = d.chunks[0]; got = [np.frombuffer(unblosc(d.id.read_direct_chunk((c * n,) + (0,) * (d.ndim - 1))[1]), d.dtype).reshape(-1, *d.shape[1:]) for c in range(a // n, -(-b // n))]
        return np.concatenate(got)[a % n:][:b - a]

    def look(name, d):
        if not isinstance(d, h5py.Dataset) or "_i_table" in name or not d.shape:
            return
        size.append(len(d))
        if d.dtype.names:  # a table; pandas keeps the names of the columns of a block in an attribute
            for block in d.dtype.names:
                kind = d.attrs.get(f"{block}_kind", b""); names = [(x or y).decode() for x, y in re.findall(rb"(?m)^a?(?:S'([^'\n]*)'|V(.*))$", bytes(kind))]
                if names and len(d.dtype[block].shape):
                    out.update({k: (lambda a, b, d=d, block=block, i=i: (d, a, b, block, i)) for i, k in enumerate(names)})
                else:
                    out[block] = lambda a, b, d=d, block=block: (d, a, b, block, None)
        elif name.endswith("_items"):
            values = f[name.replace("_items", "_values")]
            out.update({k.decode(): (lambda a, b, d=values, i=i: (d, a, b, None, i)) for i, k in enumerate(d[:])})
        else:
            out[name] = lambda a, b, d=d: (d, a, b, None, None)
    f.visititems(look); held = {}

    def fetch(d, a, b, block, i):
        if held.get("key") != (d.name, a, b):  # a block is opened once for all its columns
            held.update(key=(d.name, a, b), x=rows(d, a, b))
        x = held["x"] if block is None else held["x"][block]
        return x if i is None else x[:, i]
    return {k: (lambda a, b, v=v: fetch(*v(a, b))) for k, v in out.items()}, max(size)


def given(job):
    """Rows of a file that holds jets."""
    path, s, plan, number, start, stop = job; cols, c = sheet(path, s.get("tree"))[0], s["columns"]

    def get(key):
        name = c[key]
        if "*" not in name:
            if name not in cols:
                sys.exit(f"{path} has no column {name}. It has {', '.join(list(cols)[:30])}" + " ..." * (len(cols) > 30))
            return np.asarray(cols[name](start, stop))
        found = sorted((int(m[1]), k) for k in cols if (m := re.fullmatch(re.escape(name).replace(r"\*", r"(\d+)"), k)))
        if not found:
            sys.exit(f"{path}: no column fits {name}. It has {', '.join(list(cols)[:30])}")
        return np.stack([cols[k](start, stop) for _, k in found], 1)
    if "px" in c:
        px, py, pz = (get(k).astype(np.float64) for k in ("px", "py", "pz")); E = get("E").astype(np.float64) if "E" in c else np.sqrt(px**2 + py**2 + pz**2)
    else:
        pt, eta, phi = (get(k).astype(np.float64) for k in ("pt", "eta", "phi")); px, py, pz = pt * np.cos(phi), pt * np.sin(phi), pt * np.sinh(eta)
        E = get("E").astype(np.float64) if "E" in c else np.sqrt(px**2 + py**2 + pz**2 + (get("mass")**2 if "mass" in c else 0))
    p = np.stack([px, py, pz, E], -1); p[np.hypot(px, py) <= 0] = 0; n = len(p); x = None
    if "charge" in c:
        x = np.zeros((*p.shape[:2], len(FLAGS))); x[..., 0] = get("charge")
    label = get("label").astype(int) if "label" in c else np.full(n, s["label"]); jet = p.sum(1); pt = np.hypot(jet[:, 0], jet[:, 1])
    ok = (pt >= plan["pt"][0]) & (pt < plan["pt"][1]) & (np.abs(np.arcsinh(jet[:, 2] / np.maximum(pt, 1e-12))) < plan["eta"]); w = get("weight").astype(float) if "weight" in c else np.ones(n)
    q, names = jet_quantities(p[ok], plan["radius"], None if x is None else x[ok][..., 0]); p, x, more = largest(p[ok], None if x is None else x[ok], plan["particles"])
    event = get("event").astype(np.int64) if "event" in c else np.arange(start, start + n)
    return dict(rows=[dict(p=p, x=x, q=q, label=label[ok], event=number * 10**10 + event[ok], weight=w[ok], truth=None, more=more)], wsum=w.sum(), events=n, names=names)


def shares(job):
    """A large file is read in shares, so that all processors have work."""
    path, s, plan, number = job
    if s.get("columns"):
        n, step = sheet(path, s.get("tree"))[1], 10000
    elif path.endswith(".root"):
        import uproot
        n, step = uproot.open(path)["Delphes"].num_entries, 5000
    else:
        return [(path, s, plan, number, 0, None)]
    return [(path, s, plan, number, a, min(a + step, n)) for a in range(0, n, step)]


def make(args):
    from concurrent.futures import ProcessPoolExecutor; from multiprocessing import get_context
    plan = json.load(open(args.plan)); plan = dict(dict(radius=.8, pt=[500, 1000], eta=2.0, jets=1, particles=128, branches=["EFlowTrack", "EFlowPhoton", "EFlowNeutralHadron"]), **plan)
    plan["pt"] = [plan["pt"][0] or 0, plan["pt"][1] or np.inf]; files, base = [], os.path.dirname(os.path.abspath(args.plan)); samples, blocks = [], []
    for s in plan["samples"]:
        s["found"] = sorted({f for x in ([s["files"]] if isinstance(s["files"], str) else s["files"]) for f in glob.glob(os.path.join(base, x))})
        if not s["found"]:
            sys.exit(f"sample {s.get('name', '')}: no file matches {s['files']}")
        s["rows_of"] = {int(k): v for k, v in s["classes"].items()} if s.get("classes") else {s["label"]: s["name"]}
        files += [(f, s, plan, k + 1) for k, f in enumerate(s["found"])]
    main, sys.modules["__main__"] = sys.modules["__main__"], sys.modules[make.__module__]  # the helpers start from this file, not from the caller's program: that may be text without a file, or start them again
    try:
        with ProcessPoolExecutor(args.jobs or int(os.environ.get("CPUS") or 0) or len(os.sched_getaffinity(0)), mp_context=get_context("spawn")) as pool:
            jobs = [x for some in pool.map(shares, files) for x in some]; done = list(pool.map(jets_of, jobs))
    finally:
        sys.modules["__main__"] = main
    names = next((d["names"] for d in done if d["names"]), None); fields = sorted({k for s in plan["samples"] for k in s.get("point") or {}})
    if names is None:
        sys.exit("No jet passes: look at pt, eta and radius in the plan")
    for k, s in enumerate(plan["samples"]):
        mine = [d for d, job in zip(done, jobs) if job[1]["rows_of"] == s["rows_of"] and job[1]["found"] == s["found"]]; total = sum(d["wsum"] for d in mine); scale = s["expected"] / total if s.get("expected") else 1.0
        for y, name in s["rows_of"].items():
            i = len(samples); samples.append(dict(name=name, label=y, point=s.get("point"), kept_out=bool(s.get("kept_out")), files=s["found"], events=sum(d["events"] for d in mine), generated_weight=float(total * scale)))
            for r in (r for d in mine for r in d["rows"]):
                m = (r["label"] == y) | (r["label"] < 0) if len(s["rows_of"]) == 1 else r["label"] == y; n = int(m.sum())
                part = np.full(n, s["part"]) if "part" in s else np.full(n, 2) if s.get("kept_out") else np.digitize(fold_of(r["event"][m])[0], np.cumsum(plan.get("parts", (6, 2, 2)))[:2])
                blocks.append(dict({a: r[a][m] for a in ("p", "q", "label", "event", "more")}, x=None if r["x"] is None else r["x"][m], truth=np.full((n, 3), np.nan) if r["truth"] is None else r["truth"][m], part=part,
                                   sample=np.full(n, i), weight=r["weight"][m] * scale, point=np.tile(np.array([(s.get("point") or {}).get(f, np.nan) for f in fields], float), (n, 1))))
    if len({b["q"].shape[1] for b in blocks}) > 1:
        sys.exit("Some files name the particles' charges, or the whole event, and others do not: make one table for each kind")
    keep = max(b["p"].shape[1] for b in blocks); pad = lambda a: np.pad(a, ((0, 0), (0, keep - a.shape[1]), (0, 0))); get = lambda k: np.concatenate([b[k] for b in blocks])
    write(args.out, np.concatenate([pad(b["p"]) for b in blocks]), get("label"), get("event"), samples, get("sample"), (get("q"), names), (np.concatenate([pad(b["x"]) for b in blocks]), FLAGS) if all(b["x"] is not None for b in blocks) else None,
          (get("point"), fields) if fields else None, (get("truth"), ["share", "purity", "distance"]) if np.isfinite(get("truth")).any() else None, get("weight"), get("part"), radius=plan["radius"], keep=keep,
          about=dict({k: v for k, v in plan.items() if k != "samples"}, pt=[x if np.isfinite(x) else None for x in plan["pt"]], algorithm="as given" if all(s.get("columns") for s in plan["samples"]) else "anti-kt",
                     level="as given" if all(s.get("columns") for s in plan["samples"]) else "detector" if any(j[0].endswith(".root") for j in jobs) else "particles", cut_off=float(get("more").mean())))
    show(argparse.Namespace(tables=[args.out]))


# ---------------------------------------------------------------- a look

def auc(score, label, weight=None):
    """Chance that a signal row (label 1) lies above a background row."""
    ok = np.isfinite(score); score, label = score[ok], label[ok] > 0; w = np.ones(ok.sum()) if weight is None else np.abs(weight[ok])
    if label.all() or not label.any():
        return np.nan
    order = np.argsort(score, kind="stable"); s, y, w = score[order], label[order], w[order]
    ends = np.r_[np.flatnonzero(np.diff(s)), len(s) - 1]; b = np.r_[0, np.cumsum(w * ~y)[ends]]; g = np.r_[0, np.cumsum(w * y)[ends]]
    return float((np.diff(g) * (b[1:] + b[:-1]) / 2).sum() / (g[-1] * b[-1]))


def show(args):
    t = read(args.tables, mixed=True, particles=False); a = t["about"]; y, part = t["label"], t["part"]
    print(f"{len(y)} rows; {a.get('algorithm', '')} radius {a.get('radius')}, pT {a.get('pt', '')}, {a.get('level', '')}; {100 * a.get('cut_off', 0):.1f}% of the jets have more particles than the table keeps")
    print(f"{'sample':<24}{'label':>6}{'events':>10}{'rows':>9}{'training':>9}{'valid.':>8}{'test':>8}{'mixed':>7}{'expected':>12}  pT 10/50/90%")
    for i, s in enumerate(t["samples"]):
        m = t["sample"] == i; pt = np.quantile(column(t, "pt")[m], (.1, .5, .9)) if m.any() else [np.nan] * 3
        print(f"{s['name']:<24}{s['label']:>6}{s.get('events', 0):>10}{m.sum():>9}" + "".join(f"{(m & (part == k)).sum():>{8 + (k == 0)}}" for k in (0, 1, 2)) + f"{(m & (y < 0)).sum():>7}{t['weight'][m].sum():>12.4g}  " + " / ".join(f"{x:.0f}" for x in pt) + ("  kept out" if s.get("kept_out") else ""))
    ok = y >= 0; names = t["names"]["quantities"]; alone = {k: auc(column(t, k)[ok], y[ok]) for k in names}; power = {k: max(v, 1 - v) for k, v in alone.items() if np.isfinite(v)}
    print("One quantity alone (chance that a signal jet lies above a background jet, 0.5 is none): " + ", ".join(f"{k} {alone[k]:.3f}" for k in sorted(power, key=power.get, reverse=True) if k in t["inputs"]))
    warn = [f"{k} alone separates the classes almost fully ({alone[k]:.3f}): is it a leak, such as a threshold or a default value in one sample only?" for k in power if power[k] > .98 and k in t["inputs"]]
    warn += [f"{k} differs between the classes ({alone[k]:.2f}): a network learns the spectrum, not the jet. Train with the weights of balance(t, \"{k}\"), and quote the rejection in ranges of it" for k in ("pt",) if power.get(k, 0) > .53]
    warn += [f"{100 * np.isnan(column(t, k)[ok]).mean():.0f}% of the rows have no {k}" for k in t["inputs"] if np.isnan(column(t, k)[ok]).mean() > .02]
    n = {k: int(((part == 0) & (t["sample"] == i) & (y >= 0)).sum()) for i, k in enumerate(s["name"] for s in t["samples"])}; back = sum(n[s["name"]] for s in t["samples"] if s["label"] == 0); sig = [n[s["name"]] for s in t["samples"] if s["label"] > 0 and n[s["name"]]]
    if back and sig:
        print(f"Training jets: {back} of background, {sum(sig)} of signal" + (f" ({min(sig)} to {max(sig)} for each of {len(sig)} signal samples)" if len(sig) > 1 else "") + ". For orientation, from published comparisons on top jets: trees on the quantities lead with some thousand jets of each class, "
              "a network with Lorentz symmetry from about 30,000, a graph network on the particles from about 150,000, a transformer from a million. curve.py measures it on your jets")
    if not any(s.get("kept_out") for s in t["samples"]) and sum(s["label"] == 1 for s in t["samples"]) > 1:
        warn.append("No signal sample is kept out: the table cannot say how the tagger does on a spectrum it never saw")
    if (y < 0).any():
        warn.append(f"{100 * (y < 0).sum() / np.isin(t['sample'], [i for i, s in enumerate(t['samples']) if s['label'] > 0]).sum():.0f}% of the jets in the signal samples are mixed or not from the signal particle: they are left out of training, and an efficiency for events must count them")
    print("\n".join("Look at: " + w for w in warn) or "Nothing stands out")


def main(argv=None):
    sys.stdout.reconfigure(line_buffering=True)  # what is printed before a time limit is kept
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); sub = ap.add_subparsers(dest="step", required=True)
    a = sub.add_parser("make"); a.add_argument("plan"); a.add_argument("out"); a.add_argument("--jobs", type=int); a.set_defaults(run=make)
    a = sub.add_parser("show"); a.add_argument("tables", nargs="+"); a.set_defaults(run=show)
    args = ap.parse_args(argv); args.run(args)


if __name__ == "__main__":
    main()

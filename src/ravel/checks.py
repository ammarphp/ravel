"""Cheap physics checks on a simulation's own files. They need no reference result.

  rate TABLE... --at X [--mine RATE]             a production rate against published tables
       ... --limits MAP --line LINE              and against the rate that a search used itself, read from its limit map
  events ROOT... --card CARD [--jets Jet]        invisible particles, missing momentum, uncounted objects, late decays
  signal FILE [--patch PATCH]                    how much of a limit is noise in the simulated signal, and how many events it needs

A FLAG is a question to settle by calculation. It is never a correction factor.
"""
import argparse
import collections
import html
import json
import math
import re
from contextlib import suppress

NEUTRINOS = {12, 14, 16}


def parts(path):
    """The tables of a file, each with the words before it and its lines: those of a web page, or what stands between empty lines."""
    text = open(path, encoding="utf-8", errors="replace").read()
    if not re.search(r"<t[dh]\b", text, re.I):
        return [(" ".join(re.split(r"(?m)^\s*[+-]?\.?\d", part)[0].split())[-80:], part.splitlines()) for part in re.split(r"\n\s*\n", text)]
    plain = lambda x: " ".join(html.unescape(re.sub(r"<[^>]*>", " ", x)).split())
    pieces = re.split(r"<table\b", text, flags=re.I)
    return [(plain(re.split(r"</table>", before, flags=re.I)[-1])[-80:], [plain("<"+row) for row in re.split(r"<tr\b", part, flags=re.I)[1:]])
            for before, part in zip(pieces, pieces[1:])]  # a line for each row of the page


def numbers(line):
    """The numbers of a row of a table in any text form. A heading holds more words than numbers and gives none. Units and errors do not matter."""
    grouped = r"[+-]?[1-9]\d{0,2}(?:,\d{3})+(?:\.\d*)?"
    line = re.sub(f'"{grouped}"', lambda m: m[0].replace(",", ""), line.split("#", 1)[0])
    if len(cells := [w for w in line.split() if re.match(r"[+-]?\.?\d", w)]) > 1 and all("," not in w or re.fullmatch(grouped, w) for w in cells):
        line = line.replace(",", "")  # spaces set the numbers apart, so a comma groups thousands
    words = [w for w in re.split(r"""[\s,;&|"']+|±|\+/-""", line) if w]
    found = [float(re.sub("[dD]", "e", w.rstrip("%"))) for w in words if re.fullmatch(r"(?i)[+-]?((\d+\.?\d*|\.\d+)([ed][+-]?\d+)?|nan)%?", w)]
    return found if len(found) >= len(words)/2 else []


def table(path, x, column, lines=None):
    """Two columns of a published table, counted among the numbers of a row."""
    rows = {}
    for row in map(numbers, lines or [line for _, part in parts(path) for line in part]):
        if len(row) >= max(x, column):
            if row[x-1] in rows and rows[row[x-1]] != row[column-1]:
                raise ValueError(f"{path} has several rates at {row[x-1]:g}. Keep only the rows of one case")
            rows[row[x-1]] = row[column-1]
    return rows


def cases(path, x, column, at):
    """A file as one table. If it gives several rates, its tables one by one: those that hold this row, by the words before them."""
    try:
        return {path: table(path, x, column)}
    except ValueError:
        found = {}
        for n, (title, lines) in enumerate(parts(path), 1):
            with suppress(ValueError):
                rows = table(path, x, column, lines)
                if rows and min(rows) <= at <= max(rows):
                    found[f"{path}, table {n}: {title}"] = rows
        if not found:
            raise
        return found


def plane(path, width):
    """The rows of a map (two masses, limit) or of a line (two masses), the heavier particle first: a text table, or FILE.root:NAME for a histogram or a graph."""
    file, root, name = str(path).partition(".root")
    if not root:
        rows = [row[:width] for _, lines in parts(path) for row in map(numbers, lines) if len(row) >= width]
    else:
        import uproot
        held = uproot.open(file+root)
        if name[1:] not in held:
            raise ValueError(f"{file+root} holds {', '.join(held.keys(cycle=False))}. Name one: {file+root}:NAME")
        found = held[name[1:]]
        if hasattr(found, "to_numpy"):  # the limit of a cell belongs to its middle
            limit, xs, ys = found.to_numpy()
            rows = [[a, b, limit[i, j]] for i, a in enumerate((xs[1:]+xs[:-1])/2) for j, b in enumerate((ys[1:]+ys[:-1])/2)]
        else:
            rows = [list(row) for row in zip(*(found.member(k) for k in ("fX", "fY", "fZ")[:width]))]
    if len(rows) < 5:
        raise ValueError(f"{path} has {len(rows)} rows of {width} numbers. It needs two masses"+(" and the limit" if width == 3 else "")+" in each row")
    return [[b, a, *more] for a, b, *more in rows] if sum(r[1] > r[0] for r in rows) > len(rows)/2 else rows


def authors(limits, line, published, at, mine=None):
    """The rate a search used, for each line in the file, beside each table. On the exclusion line that it drew, the excluded rate equals this rate."""
    import numpy as np
    from scipy.interpolate import LinearNDInterpolator
    grid, points, out = np.array(plane(limits, 3), float), np.array(plane(line, 2), float), []
    steps = np.hypot(*(np.diff(points, axis=0)/np.ptp(points, axis=0)).T)
    strands = [s for s in np.split(points, np.flatnonzero(steps > max(.15, 5*np.median(steps)))+1) if len(s) > 4]  # one file can hold several lines
    tables = {name: (sorted(rows), [math.log(rows[m]) for m in sorted(rows)]) for name, rows in published.items()}
    for strand in strands or [points]:
        over, points = {}, {}
        for name, (masses, logs) in tables.items():
            table = lambda m: np.interp(m, masses, logs, left=np.nan, right=np.nan)
            g = grid[(grid[:, 2] > 0) & np.isfinite(table(grid[:, 0]))]
            if len(g) < 5:
                continue
            scale = np.ptp(g[:, :2], axis=0)
            # The ratio to a table changes much less from point to point of the map than the limit.
            ratio = np.exp(LinearNDInterpolator(g[:, :2]/scale, np.log(g[:, 2])-table(g[:, 0]))(strand/scale))
            met = np.isfinite(ratio)
            if (near := met & (np.abs(strand[:, 0]/at-1) < .1)).sum() > 4:  # where the own point lies
                met = near
            if met.sum() > 4:
                over[name], points[name] = np.quantile(ratio[met], [.5, .16, .84]), (strand[met, 0], ratio[met])
                n, low, high = int(met.sum()), float(f"{strand[met, 0].min():g}"), float(f"{strand[met, 0].max():g}")
                where = f"{n} points at masses {low:g} to {high:g}"
        if not over:
            continue
        unit = lambda n: 1000.**round(math.log10(over[n][0])/3)  # a map in fb beside a table in pb
        best = min(over, key=lambda n: abs(math.log(over[n][0]/unit(n))))
        one = unit(best)
        over, scatter = {n: r[0]/one for n, r in over.items()}, list(over[best][1:]/one)
        row = dict(line=where, points=n, low=low, high=high, their_rate_over_table=over, middle_two_thirds=scatter)
        # A map is coarse where masses lie close together, and there the line misses it. A rate that was used shows on most of the other points.
        row["follow_within_5_percent"] = {name: [round(float(near.mean()), 2), float(m[near].min()), float(m[near].max())] for name, (m, r) in points.items() if (near := np.abs(np.log(r/one)) < .05).any()}
        if np.isfinite(rate_ := np.interp(at, *tables[best], left=np.nan, right=np.nan)):
            row["their_rate"] = over[best]*math.exp(rate_)
            if mine is not None:
                row["mine_over_theirs"] = mine/row["their_rate"]
        out.append(row)
    if not out:
        raise ValueError(f"The line of {line} does not cross the map of {limits} where a table has a rate. All need the masses in one unit")
    return out


def rate(paths, at, x=1, column=2, states=1.0, mine=None, limits=None, line=None):
    """A production rate between two rows of each published table, straight in the logarithm of the rate, and the own rate beside it."""
    found, tables = {}, {name: rows for p in paths for name, rows in cases(p, x, column, at).items()}
    for path, rows in tables.items():
        below, above = max((m for m in rows if m <= at), default=None), min((m for m in rows if m >= at), default=None)
        if below is None or above is None:
            raise ValueError(f"{path} has no rate at {at:g}: column {x} " + (f"runs from {min(rows):g} to {max(rows):g}" if rows else "gives no number"))
        if not all(0 < rows[m] < math.inf for m in (below, above)):
            raise ValueError(f"{path} needs positive finite rates for logarithmic interpolation at {at:g}")
        f = 0 if above == below else (at-below)/(above-below)
        found[path] = states*math.exp((1-f)*math.log(rows[below])+f*math.log(rows[above]))
    out = dict(at=at, states=states, published=found, largest_over_smallest=max(found.values())/min(found.values()))
    if mine is not None:
        out["mine_over_published"] = {k: mine/v for k, v in found.items()}
        out["FLAG"] = ("Is the ratio the one you expect from order, energy, parton densities and scale? Near 2, 1/2, 4 or another simple fraction it is a matter "
                       "of counting: charges, generations, chiralities, flavours, or a branching ratio that only one of the two numbers holds.")
    if limits:
        out["authors"] = [{k: v for k, v in r.items() if k not in ("points", "low", "high")} for r in authors(limits, line, {k: {m: states*r for m, r in rows.items() if r > 0} for k, rows in tables.items()}, at, mine)]
        out["READ"] = ("their_rate is the rate the search used for its limits and its signal yields, whatever its text says, in the unit of the table. Use it where you compare with them, "
                       "and give your own beside it. It hardly depends on the table. A ratio of 1 names their table. Otherwise the cause is the count of states (a squark table holds ten, five flavours "
                       "of two chiralities: eight give 0.8 and one 0.1), the year of the calculation (for squarks and gluinos the 13 TeV tables of 2024 lie 10 to 25% above those of 2015) or the mass "
                       "of the partner. The table of the paper's year tells these apart. Lines with different ratios are different cases: take yours.")
    return out


def modules(card):
    """The modules of a Delphes card: kind, name and body, without comments."""
    return re.findall(r"^module\s+(\S+)\s+(\S+)\s*\{(.*?)^\}", "\n".join(x.split("#", 1)[0] for x in card.splitlines())+"\n", re.M | re.S)


def kept_out(card, module="ParticlePropagator"):
    """Codes that a Delphes card takes out of the particles before they reach this module."""
    made, codes, at = {name: (kind, body) for kind, name, body in modules(card)}, set(), next((name for kind, name, _ in modules(card) if module in (kind, name)), None)
    while at in made and (source := re.search(r"^\s*set\s+InputArray\s+(\w+)/", made[at][1], re.M)) and made.pop(at):
        at = source[1]
        if at in made and made[at][0] == "PdgCodeFilter" and not re.search(r"^\s*set\s+Invert\s+true", made[at][1], re.M):
            codes |= {abs(int(c)) for c in re.findall(r"^\s*add\s+PdgCode\s+\{(-?\d+)\}", made[at][1], re.M)}
    return codes


def deposits(card, code):
    """Calorimeters of a Delphes card that record energy from this stable particle."""
    if code in kept_out(card):
        return []
    seen = []
    for kind, name, body in modules(card):
        if kind in {"SimpleCalorimeter", "Calorimeter", "DualReadoutCalorimeter"}:
            rows = {abs(int(c)): [float(x) for x in v.split()] for c, v in
                    re.findall(r"^\s*add\s+EnergyFraction\s+\{\s*(-?\d+)\s*\}\s+\{([^}]*)\}", body, re.M)}
            if any(rows.get(code, rows.get(0, [1.0]))):
                seen.append(name)
    return seen


def tracker(card):
    """Radius and half length in mm within which a Delphes card takes up what is born: its tracking volume, or RadiusMax and HalfLengthMax."""
    body = re.search(r"^module\s+ParticlePropagator\s.*?^\}", card, re.M | re.S)
    size = [[float(x) for x in re.findall(rf"^\s*set\s+{k}\w*\s+([\d.eE+-]+)", body[0], re.M)] if body else [] for k in ("Radius", "HalfLength")]
    return [1000*max(x) for x in size] if all(size) else None


EDGES = [20, 30, 50, 100, 200, 400, 800, math.inf]  # GeV, of the true value


def bins(true, value, edges=EDGES):
    """In each bin of the true value: how many, the mean of the other, and its statistical error."""
    parts = [(low, value[(true >= low) & (true < high)]) for low, high in zip(edges, edges[1:])]
    return {low: (len(x), round(float(x.mean()), 4), round(float(x.std()/len(x)**.5), 4)) for low, x in parts if len(x) >= 20}


def told(found, unit=" GeV"):
    return ", ".join(f"from {low:g}{unit} {mean:.3g} ± {error:.1g} ({n})" for low, (n, mean, error) in found.items())


def fresh(code):
    """A code of a new particle. The generators use 81 to 100 for marks of their own, excited mesons begin at 9000111, colour octets at 9940003, nuclei at 1e9."""
    return (code == 7) | (code == 8) | (code == 17) | (code == 18) | (code > 25) & (code < 81) | (code > 1000000) & (code < 9000100) | (code > 9900000) & (code < 9900100)


def brief(code):
    """A code of a particle that decays before anything could see it: top, W, Z, Higgs boson, and a new particle with the strong charge, such as a squark, a gluino or a heavy quark."""
    last = code % 1000
    return (code >= 6) & (code <= 8) | (code >= 23) & (code <= 25) | (code == 42) | fresh(code) & (code > 1000000) & (code < 9000000) & ((last > 0) & (last < 9) | (last == 21) & (code//100000 != 49))


def _events(paths, card, jets="Jet", threshold=30.0, invisible=(), objects=("Photon", "Electron", "Muon"), most=20000, precision=0.02):
    """What the detector step made of the events, held against the generated particles that its files keep, in bins of the true momentum.
    A flag says first what is wrong, and after the colon how much of it was found."""
    import awkward as ak
    import numpy as np
    import uproot
    text = open(card).read() if card else ""
    size, hidden, stable, sums, got = tracker(text), set(invisible), set(), collections.Counter(), collections.defaultdict(list)
    taken_out, traceless = kept_out(text, "GenJetFinder") or NEUTRINOS, kept_out(text)
    muons = {13} if re.search(r"^\s*set\s+Bz\s+2(\.0*)?\s*$", text, re.M) else set()  # ATLAS, by its field: its true jets hold no muons, though a card may leave them in

    def near(a, b, reach):
        """For each of a, the place of the nearest of b in the same event within this distance, or -1."""
        eta, other = ak.unzip(ak.cartesian([a.Eta, b.Eta], nested=True))
        phi, turn = ak.unzip(ak.cartesian([a.Phi, b.Phi], nested=True))
        away = np.hypot(eta-other, (phi-turn+np.pi) % (2*np.pi)-np.pi)
        return ak.fill_none(ak.where(ak.min(away, axis=-1) < reach, ak.argmin(away, axis=-1), -1), -1)

    flat = lambda x: ak.to_numpy(ak.flatten(x))
    central = lambda x: abs(x.Eta) < 2.4
    blocks = []
    for path in paths:
        t = uproot.open(path)["Delphes"]
        step = max(1, t.num_entries*len(paths)//max(1, most)) if t.num_entries*len(paths) > most else 1
        wide = 500 if step > 1 else t.num_entries
        blocks += [(t, a, min(a+wide, t.num_entries)) for a in range(0, t.num_entries, max(1, wide*step))]
    for t, a, b in blocks:
        leaves = {k.rsplit("/", 1)[-1] for k in t.keys()}
        have = {k.split(".")[0] for k in leaves}

        def take(name, *more):
            keys = ["PT", "Eta", "Phi", *more]
            x = t.arrays([f"{name}.{k}" for k in keys], entry_start=a, entry_stop=b)
            return ak.zip({k: x[f"{name}.{k}"] for k in keys})

        sums["events"] += b-a
        reco = {k: take(k) for k in {jets, *objects} & have}
        for k in {*objects} & {*reco} if jets in reco else ():
            hard = reco[k].PT > threshold
            also = near(reco[k], reco[jets][reco[jets].PT > 0], 0.4) >= 0
            got["beside", k].append(np.stack([ak.to_numpy(ak.sum(reco[k].PT[hard & ~also], axis=1)), ak.to_numpy(ak.any(hard & also, axis=1))]))
        gen = next((g for g in ("Particle", "SusyParticle") if g in have), None)
        if not gen:
            continue
        p = take(gen, "PID", "Status", "Charge", *(("X", "Y", "Z", "M1") if gen == "Particle" else ()))
        many = ak.to_numpy(ak.num(p.PID))
        back = lambda which: ak.unflatten(which, many)
        pid, state, charge = abs(flat(p.PID)), flat(p.Status), flat(p.Charge)
        new = fresh(pid)  # Delphes writes charge -999 for a code it does not know
        stable |= {*np.unique(pid[new & (state == 1)]).tolist()}
        undecayed = ((state == 1) | (state > 70) & (state < 75)) & brief(pid)  # 71 to 74: Pythia took it into a string as it was
        for c in np.unique(pid[undecayed]).tolist():
            sums["whole", c] += int(ak.sum(ak.any(back(undecayed & (pid == c)), axis=1)))
        if not invisible:  # Delphes cuts a charge of a third or two thirds down to 0
            hidden |= {*np.unique(pid[new & (state == 1) & ~undecayed & ((charge == 0) | (charge == -999) | np.isin(pid, [*traceless]))]).tolist()}
        final, unseen = back(state == 1), back((state == 1) & np.isin(pid, [*NEUTRINOS | hidden]))
        sums["recorded"] += b-a
        if gen != "Particle":
            continue
        # Where each particle comes from: through copies of itself, and through a tau, up to what made it.
        up = flat(p.M1)
        up = np.where((up >= 0) & (up < np.repeat(many, many)), up+np.repeat(np.cumsum(many)-many, many), -1)
        left = (up >= 0) & new[up] & (pid[up] != pid)  # what a new particle leaves where it decays
        if left.any():  # how far it flew, by one of its daughters: over its momentum, which times its mass is its c tau
            gone, i = np.unique(up[left], return_index=True)
            i = np.flatnonzero(left)[i]
            got["flight", ""].append(np.stack([pid[gone], np.sqrt(sum((flat(p[k])[i]-flat(p[k])[gone])**2 for k in "XYZ"))/np.maximum(flat(p.PT)[gone]*np.cosh(flat(p.Eta)[gone]), 1e-3)]))
        if size and size[0] > 1e4:
            sums["left"] += int(left.sum())
            sums["behind"] += int((left & ((np.hypot(flat(p.X), flat(p.Y)) > 3000) | (abs(flat(p.Z)) > 6000))).sum())
        if size:  # the card takes nothing up that is born outside. After a new particle that lives so long it is missing momentum indeed
            far, lost = (np.hypot(flat(p.X), flat(p.Y)) > size[0]) | (abs(flat(p.Z)) > size[1]), left
            lost = lost & far
            for _ in range(200*bool(lost.any())):
                more = lost | (up >= 0) & lost[up]
                if (more == lost).all():
                    break
                lost = more
            sums["late"] += float(ak.sum(p.PT[final & ~unseen & back(far & ~lost)]))
            sums["seen"] += float(ak.sum(p.PT[final & ~unseen]))
            unseen = unseen | final & back(lost)
        if "MissingET" in have:
            x, y = (ak.to_numpy(ak.sum((p.PT*f(p.Phi))[unseen], axis=1)) for f in (np.cos, np.sin))
            m = t.arrays(["MissingET.MET", "MissingET.Phi"], entry_start=a, entry_stop=b)
            met, phi = (ak.to_numpy(ak.fill_none(ak.firsts(m[f"MissingET.{k}"]), np.nan)) for k in ("MET", "Phi"))
            got["met", ""].append(np.stack([np.hypot(x, y), met, met*np.cos(phi-np.arctan2(y, x))]))
        hadron = (pid > 100) & (pid < 1000000) & (pid//10 % 10 > 0) & (up >= 0)
        maker = lambda i: np.where(up[i] >= 0, pid[up[i]], 0)

        def prompt(which):
            """Made in the hard collision or by the decay of a W, Z, H or new particle, and not by a hadron or a shower."""
            i = np.flatnonzero(which)
            top = i.copy()
            for _ in range(200):
                on = (up[top] >= 0) & ((maker(top) == pid[top]) | (maker(top) == 15) & (pid[i] != 22))
                if not on.any():
                    break
                top = np.where(on, up[top], top)
            m, out = maker(top), np.zeros(len(pid), bool)
            out[i[(state[top] == 22) | (state[top] == 23) | (m == 23) | (m == 24) | (m == 25) | fresh(m)]] = True
            return out

        made = {kind: p[back(prompt((pid == c) & (state == 1)))] for kind, c in (("Photon", 22), ("Electron", 11), ("Muon", 13))}
        tau = (pid == 15) & ~np.isin(np.arange(len(pid)), up[pid == 15])  # the last copy of each
        light = np.isin(np.arange(len(pid)), up[(pid == 11) | (pid == 13)])
        made["tau"] = p[back(prompt(tau & ~light))]
        for k in objects:
            kind = next((c for c in made if k.startswith(c)), None)
            if k in reco and kind:
                true = made[kind][central(made[kind]) & (made[kind].PT > EDGES[0])]
                got["kept", k].append(np.stack([flat(true.PT), flat(near(true, reco[k], 0.1) >= 0)]))
        if jets not in have:
            continue
        labels = [x for x in ("Flavor", "BTag", "TauTag") if f"{jets}.{x}" in leaves]
        j = take(jets, *labels)
        j = j[(j.PT > threshold) & central(j)]
        beauty = hadron & ((pid//100 % 10 == 5) & (pid//1000 % 10 == 0) & (pid//10 % 10 != 5) | (pid//1000 % 10 == 5))
        beauty &= ~np.isin(np.arange(len(pid)), up[beauty])  # those that decay next
        b_hadron = p[back(beauty)]
        b_hadron = b_hadron[b_hadron.PT > 5]
        for name, whose, mark in (("b", b_hadron, "BTag"), ("tau", made["tau"], "TauTag")):
            holds = ak.any(ak.local_index(j.PT)[:, :, None] == near(whose, j, 0.4)[:, None, :], axis=-1)
            if name == "b" and "Flavor" in labels:
                called = j.Flavor == 5
                got["label", name].append(np.stack([ak.to_numpy(ak.sum(called, axis=1)), ak.to_numpy(ak.sum(called & ~holds, axis=1)), ak.to_numpy(ak.sum(holds, axis=1))]))
            if mark in labels:
                got["tag", name].append(np.stack([flat(j.PT), flat(j[mark] % 2), flat(holds)]))
        if (truth := "Gen"+jets) in have:
            g, out = take(truth), p[back((state == 1) & np.isin(pid, [*(hidden | muons)-taken_out]))]
            x, y = (ak.sum(ak.where(near(out, g, 0.4)[:, None, :] == ak.local_index(g.PT)[:, :, None], (out.PT*f(out.Phi))[:, None, :], 0.), axis=-1) for f in (np.cos, np.sin))
            g = ak.with_field(g, np.hypot(g.PT*np.cos(g.Phi)-x, g.PT*np.sin(g.Phi)-y), "PT")
            for lepton in made.values():  # what is no jet, though it stands among them
                g = g[near(g, lepton, 0.4) < 0]
            g = g[central(g) & (g.PT > EDGES[0])]
            every = take(jets)
            k = near(g, every, 0.2)
            there = k >= 0
            got["jets", ""].append(np.stack([flat(g.PT[there]), flat(every.PT[k[there]])]))

    out, flags = dict(events=sums["events"], stable_new_particles=sorted(stable), taken_as_invisible=sorted(hidden)), []
    whole = {k: np.concatenate(x, axis=1) for k, x in got.items()}
    if ("flight", "") in whole:
        codes, flown = whole["flight", ""]
        out["flight_over_momentum"] = {int(c): (int((codes == c).sum()), float(flown[codes == c].mean())) for c in np.unique(codes)}
    if whole_ones := {k[1]: n for k, n in sums.items() if k[0] == "whole"}:
        flags.insert(0, ("whole", "Particles that decay at once never decayed, so everything they decay to is missing. Their width on the parameter card is zero, or their decays are not on it, or the shower "
                     "was told not to decay them. A coloured one went into a hadron that does not exist, and most such events are lost in the shower: compare the number of events with the event file: "
                     + ", ".join(f"{c} in {n/sums['recorded']:.1%} of the events" for c, n in sorted(whole_ones.items()))))
    if sums["seen"]:
        out["share_born_outside_tracker"] = round(sums["late"]/sums["seen"], 4)
    if sums["late"] > 0.01*sums["seen"]:
        flags.append(("late", "What is born behind the card's tracking volume is lost. K0S and Lambda decayed in flight, and jets and missing momentum come out wrong. Use a card with RadiusMax and "
                     "HalfLengthMax far out, as RAVEL's own have, or leave those hadrons to the detector: "
                     f"{sums['late']/sums['seen']:.1%} of the visible transverse momentum"))
    if sums["behind"] > 0.01*sums["left"]:
        flags.append(("behind", "New particles decay behind the calorimeter, and the card gives it what they leave there. Set RadiusMax and HalfLengthMax of ParticlePropagator to its outer face, 4.25 and 6.10 m for ATLAS, "
                     f"2.95 and 5.70 m for CMS: {sums['behind']/sums['left']:.1%} of what they leave is born more than 3 m from the beam or 6 m along it"))
    into = {c: seen for c in sorted(stable & hidden) if (seen := deposits(text, c))}
    for c, seen in into.items():
        flags.append(("deposit", f"The card takes a stable neutral particle for a hadron, and its energy is lacking in the missing momentum. python3 $TOOLS/cards/invisible.py CARD.tcl {c} makes it invisible: "
                     f"{c} leaves its energy in {', '.join(seen)}"))
    if seen := sorted(stable-hidden):
        flags.append(("visible", "The card sees a new particle that is stable, as a track or a jet. Is it neutral in your model? Delphes gives some codes a charge, as 52. Then python3 $TOOLS/cards/invisible.py CARD.tcl "
                     f"{' '.join(map(str, seen))} makes it invisible, and jets and missing momentum are right only after that: {', '.join(map(str, seen))}"))
    if not sums["recorded"]:
        out["note"] = "No generator record in these files. Run again on a small sample that keeps every stable particle."
    sound = False
    if ("met", "") in whole:
        true, met, along = whole["met", ""]
        hard = true > 100
        if hard.sum() >= 50:
            same = float(np.corrcoef(true[hard], met[hard])[0, 1])
            out["missing_momentum"] = dict(reco_over_true=bins(true, along/np.maximum(true, 1e-9), EDGES[3:]), correlation=round(same, 3) if math.isfinite(same) else None)
            ratio = float(np.median(met[hard]/true[hard]))
            sound = abs(ratio-1) < .03 and not into and not stable-hidden
            if not (0.9 < ratio < 1.1 and same >= 0.8):
                flags.append(("missing", f"Reconstructed missing momentum does not follow the undetected particles: median ratio {ratio:.2f}, correlation {same:.2f}"))
    if ("jets", "") in whole:
        true, seen = whole["jets", ""]
        out["jets"] = bins(true, seen/true, EDGES[2:])
        if apart := {low: x for low, x in out["jets"].items() if abs(x[1]-1) > precision+2*x[2]}:  # beyond what one flavour alone may be off, and beyond chance: a few hundred events stray by 3%
            flags.append(("jets", f"The jets are not at the scale of the true jets, though a published selection is made with calibrated ones{'. The missing momentum is right as it stands, so correct the jets alone' if sound else ''}"
                         f": {told(apart)}. True jets without neutrinos, {'and without muons, as ATLAS calibrates' if 13 in taken_out | muons else 'with muons, as CMS calibrates'}"))
    for (what, k), x in whole.items():
        if what == "beside":
            alone, both = x
            out[f"uncounted_{k.lower()}"] = dict(fraction_of_events=round(float((alone > 0).mean()), 3), median_pt_GeV=round(float(np.median(alone[alone > 0])), 1) if (alone > 0).any() else 0,
                                                 fraction_with_one_that_is_also_a_jet=round(float(both.mean()), 3))
        elif what == "kept":
            out[f"kept_{k.lower()}"] = bins(*x)
        elif what == "tag":
            pt, tagged, holds = x
            out[f"tagged_as_{k}"] = dict(true=bins(pt[holds > 0], tagged[holds > 0]), others=round(float(tagged[holds == 0].mean()), 4) if (holds == 0).any() else None)
        elif what == "label" and x[0].sum() >= 50:
            called, empty, holding = x
            out[f"called_{k}"] = dict(jets=int(called.sum()), without_its_hadron=round(float(empty.sum()/called.sum()), 3),
                                      events_with_three_or_more=dict(by_label=round(float((called > 2).mean()), 4), by_hadrons=round(float((holding > 2).mean()), 4)))
            if empty.sum() > max(0.05, precision)*called.sum():
                flags.append((f"called {k}", f"Jets are called {k} that hold no {k} hadron, since they lie near a {k} quark. The tag efficiency then acts on the wrong jets: {empty.sum()/called.sum():.1%} of {called.sum():.0f}; "
                             f"three or more in {(called > 2).mean():.1%} of the events by label and in {(holding > 2).mean():.1%} by hadrons"))
    return dict(out, flags=flags)


def events(paths, card, jets="Jet", threshold=30.0, invisible=(), objects=("Photon", "Electron", "Muon"), most=20000, precision=0.02):
    out = _events(paths, card, jets, threshold, invisible, objects, most, precision)
    return dict(out, flags=[text for _, text in out["flags"]])


def enough(path, wanted):
    """How many events every region or bin needs for the wanted error, from what a small run left in it."""
    d = json.load(open(path))
    made, names, above, empty = d.get("generated"), d.get("names") or [f"entry {i} (from 0)" for i in range(len(d["signal"]))], {}, []
    for name, s, e in zip(names, d["signal"], d["error"], strict=True):
        if not s > 0 or not e > 0:
            empty.append(name)
        elif (times := (e/s/wanted)**2) > 1:
            above[name] = dict(error=round(e/s, 3), **(dict(events_needed=math.ceil(made*times)) if made else dict(times_as_many=round(times, 1))))
    return {"wanted_error": wanted, "above_it": above, **({"without_events": empty} if empty else {}),
            "FLAG" if above or empty else "all": ("These entries need more events, or a sample of their own above a lower cut." if above or empty else "every entry is known this well")}


def noise(signal, error, background, weight, names=None, bias=0.03):
    """What the noise of a simulated signal does to its limit: its share of s W s, with W the inverse variance of the background count. weight(on) gives W for
    the regions `on`. A region without background has no such share. It is left out and named, with the signal that lies there."""
    import numpy as np
    s, e, b = (np.asarray(x, float) for x in (signal, error, background))
    on, names = b > 0, names or [f"entry {i} (from 0)" for i in range(len(b))]
    if not on.any():
        raise ValueError("No region has a background, so none has such a share. Fit them in the full likelihood.")
    w, v = weight(on), e[on]**2
    whole = float(s[on] @ w @ s[on])
    share, scatter, events = float(np.diag(w) @ v / whole), float(np.sqrt((w @ s[on])**2 @ v) / whole), float(s[on].sum()**2 / v.sum()) if v.any() else math.inf
    low, wanted = 1 - (1 - share)**0.5 if share < 1 else math.nan, 1/(1 - bias)**2 - 1
    out = dict(noise_share=round(share, 3), expected_limit_too_low_by=round(low, 3) if share < 1 else "no signal above its own noise", scatter_of_the_limit=round(scatter, 3),
               simulated_events=round(events) if math.isfinite(events) else None,
               events_needed=math.ceil(events * max(share/(1 - share)/wanted, (scatter/0.1)**2)) if share < 1 and math.isfinite(events) else None,
               needed_for=f"a limit that is on average at most {bias:.0%} too strong, and scatters by at most 10%")
    said = []
    if not low <= bias:  # also where it is no number
        said.append(f"Noise in the simulated signal makes this limit too strong, by {low:.0%} on average" if share < 1 else "This signal does not stand out of the noise of its simulation")
        said[-1] += ", and neither resampling nor a second sample as small shows it" + (f": {out['events_needed']} events in these regions are needed, not {out['simulated_events']}." if out["events_needed"] else ".")
    if scatter > 0.1:
        said.append(f"Only {1/scatter**2:.0f} events decide this limit. It scatters by {scatter:.0%} from sample to sample, so one sample can also make it too weak, and the average shift is a rough number.")
    if said:
        out["FLAG"] = " ".join(said)
    if not on.all():
        out["left_out"] = dict(regions=[n for n, x in zip(names, on) if not x], share_of_the_signal=round(float(s[~on].sum() / s.sum()), 3), signal=float(s[~on].sum()),
                               why="no background above zero, so this check cannot judge them. They stay in the fit")
    return out


def signal(path, patch=None, bias=0.03):
    import numpy as np
    d = json.load(open(path))
    if "channels" in d:
        from .likelihood import noise as read
        return read(d, json.load(open(patch)) if patch else None, bias=bias)
    b = np.asarray(d["background"], float)
    whole = np.asarray(d.get("covariance", np.zeros((len(b), len(b)))), float) + np.diag(b)
    return noise(d["signal"], d["error"], b, lambda on: np.linalg.inv(whole[np.ix_(on, on)]), d.get("names"), bias)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("rate")
    r.add_argument("tables", nargs="+", help="text or CSV. Several tables, such as one for each set of parton densities, are shown side by side")
    r.add_argument("--at", type=float, required=True, help="the mass, energy or cut at which the rate is wanted")
    r.add_argument("--x", type=int, default=1, help="which number of a row holds it, counted from 1")
    r.add_argument("--rate", type=int, default=2, help="which number of a row holds the rate")
    r.add_argument("--states", default="1", help="states in your process / states in the table, e.g. 1/2 for one of two charges")
    r.add_argument("--mine", type=float, help="your own rate, in the unit of the table")
    r.add_argument("--limits", help="the published map of upper limits on the rate: rows of two masses and the limit, or FILE.root:NAME. With --line it gives the rate the authors used themselves")
    r.add_argument("--line", help="the published observed exclusion line in the same plane: rows of two masses, or FILE.root:NAME")
    e = sub.add_parser("events")
    e.add_argument("root", nargs="+")
    e.add_argument("--card", required=True)
    e.add_argument("--jets", default="Jet")
    e.add_argument("--threshold", type=float, default=30.0)
    e.add_argument("--invisible", type=int, nargs="+", default=[], metavar="CODE",
                   help="particle codes that leave no signal. Default: every stable neutral new particle in the files")
    e.add_argument("--objects", nargs="+", default=["Photon", "Electron", "Muon"], help="branches an event sum over jets could miss")
    n = sub.add_parser("signal")
    n.add_argument("file", help="a likelihood in pyhf's JSON, or JSON with the lists signal, error (of the simulated signal) and background, one entry per region, covariance if the background has one, and names of the regions if you like")
    n.add_argument("--patch", help="the JSON patch that adds the signal to a likelihood, your own or a published one. Its staterror counts")
    n.add_argument("--bias", type=float, default=0.03, help="by how much the limit may come out too strong")
    n.add_argument("--error", type=float, help="the relative statistical error wanted in every region or bin. The answer is the number of events that each needs for it. The file then needs no background, but generated, the number of events made for it")
    a = ap.parse_args()
    if a.cmd == "rate":
        if bool(a.limits) != bool(a.line):
            ap.error("--limits and --line belong together")
        top, _, bottom = a.states.partition("/")
        result = rate(a.tables, a.at, a.x, a.rate, float(top)/float(bottom or 1), a.mine, a.limits, a.line)
    elif a.cmd == "signal":
        try:
            result = enough(a.file, a.error) if a.error else signal(a.file, a.patch, a.bias)
        except ValueError as error:
            raise SystemExit(str(error)) from None
    else:
        result = events(a.root, a.card, a.jets, a.threshold, a.invisible, a.objects)
    print(json.dumps(result, indent=1))


if __name__ == "__main__":
    main()

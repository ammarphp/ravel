"""What a run that makes events really did, read from what it leaves in its folder: the generator's log, event files, the decay table, the detector's card.

    python3 -m ravel.samples FOLDER      prints it, for any folder

No model is asked and nothing is stopped. An entry says what was done and how often that was counted. What cannot be read is "unknown", with the reason.
A mark is a question to the author and to the reviewers: a particle that is meant to live long is no fault."""

import collections
import csv
import gzip
import hashlib
import json
import math
import os
import re
import subprocess
import sys
import time
import zipfile
from contextlib import suppress
from pathlib import Path

from .checks import _events, deposits, fresh as new, tracker
from .comparison import some

NEUTRINOS, LIGHT = {12, 14, 16}, {1, 2, 3, 4, 5, 21}
HEAVY = {6, 23, 24, 25}  # in nature they always decay
WORDS = {5: "b", 6: "t", 11: "e", 13: "mu", 15: "tau", 21: "g", 22: "photon", 23: "Z", 24: "W", 25: "H"}
CODES = {w: c for c, w in WORDS.items()}
OBJECTS = dict(photon="photon|gamma", jet="jet", electron="electron", muon="muon", tau="tau")  # lists of the detector step, by their names
PROGRAMS = (".py", ".sh", ".C", ".cc", ".cpp", ".cxx")
WEIGHT = re.compile(r"w|w(ei)?gh?ts?|(evt|event|gen|mc|tot|total|nominal)_?w(eight)?s?|w(eight)?_\w+|\w+_w(eight)?", re.I)
KIND = re.compile(r"sample|proc|part|job|file|mass|point|signal|dataset|slice", re.I)  # columns that name where an event comes from
EACH, WHOLE, MOST = 200, 60, 8  # events of each process that are looked at in a file, seconds for all event files together, samples told in full
MISSING = dict(log="neither the generator's log", events="the detector's file", card="its card is not left")
Counter = collections.Counter

# ------------------------------------------------------------------------------------------------ particles in words


def word(code):
    a = abs(code)
    return "q" if a < 5 else "nu" if a in NEUTRINOS else WORDS.get(a, str(a))


def mode(codes):
    """The daughters of a decay. Hadrons that a decay hands over at once stand for its quarks, and what is radiated beside two others is left out."""
    codes = [abs(c) for c in codes]
    kept = [c for c in codes if c not in (21, 22)]
    names = ["hadrons" if 100 < c < 1000000 else word(c) for c in (kept if len(kept) > 1 else codes)]
    return " ".join(sorted((n for i, n in enumerate(names) if n != "hadrons" or n not in names[:i]), key=lambda x: (not x.isdigit(), x)))


def show(shares, most=5):
    top = sorted(shares.items(), key=lambda x: -x[1])
    return ", ".join(f"{m or 'nothing'} {v:.3g}" for m, v in top[:most])+(f" and {len(top)-most} more" if len(top) > most else "")


def parted(c):
    return {k: v/sum(c.values()) for k, v in c.items() if v}


# ------------------------------------------------------------------------------------------------ one event, from any kind of file


def piece(**more):
    """What one log or one event file tells."""
    return dict(dict(settings={}, data={}, made=Counter(), partons=Counter(), fates=[], errors={}, flight=[0, 0], weights=[0, 0., 0., 0], lives={}, asked=[], cuts={}, card={}, table=None, version=None), **more)


def count(x, parts):
    """Enter one event. parts: [code, stage, mothers, daughters], with the stage "in" for what collides, "hard" for what comes out of that, "end" for what is left."""
    into, carry = {i for i, p in enumerate(parts) if p[1] == "in"}, set()
    out = [i for i, p in enumerate(parts) if p[1] in ("hard", "end") and i not in into and not into.isdisjoint(p[2])]
    for i in list(out):  # a W, Z, photon or H between the collision and the new particles only carries them
        last = i
        while abs(parts[i][0]) in (22, 23, 24, 25) and (copy := next((j for j in parts[last][3] if j > last and parts[j][0] == parts[i][0]), None)):
            last = copy
        if abs(parts[i][0]) in (22, 23, 24, 25) and any(new(abs(parts[j][0])) for j in parts[last][3]):
            out[out.index(i):out.index(i)+1] = parts[last][3]
            carry.add(last)
    codes = [abs(parts[i][0]) for i in out]
    made = " ".join(sorted(word(c) for c in codes if c not in LIGHT)) or ("light quarks and gluons" if codes else "")
    done, left = collections.defaultdict(Counter), Counter()
    for i, (code, stage, _, kids) in enumerate(parts):
        a = abs(code)
        if i in carry:
            continue
        if a in HEAVY or new(a):
            if stage == "end":
                left[word(a)] += 1
            elif kids and all(parts[j][0] != code for j in kids):
                done[word(a)][mode(parts[j][0] for j in kids)] += 1
        elif a in (310, 3122):
            x["flight"][stage == "end"] += 1
    if made:
        x["made"][made] += 1
        x["partons"][sum(c in LIGHT for c in codes)] += 1
    x["fates"].append((made, done, left))
    return made


STAGE = {21: "in", 22: "hard", 23: "hard", 1: "end"}  # the states of a particle in an event file from after the shower


def opened(path):
    with open(path, "rb") as f:
        zipped = f.read(2) == b"\x1f\x8b"
    return gzip.open(path, "rb") if zipped else open(path, "rb")


# ------------------------------------------------------------------------------------------------ the generator's own log

SETTING = re.compile(r"^ \| (\w[\w+*-]*:[\w+*:-]+)\s+\|\s+(.*?)\s+\|", re.M)
PARTICLE = re.compile(r"^\s*(\d+)\s+(\S+)(?:\s+([^\s\d]\S*))?\s+(\d+)\s+(-?\d+)\s+(-?\d+)((?:\s+-?\d\S*){5})((?:\s+[01]){5})\s*$")
ASKED = re.compile(r"(?<![\w:])(\d{1,7}):(m0|tau0|mayDecay|isResonance)\s*=\s*(on|off|true|false|yes|no|[\d.]+(?:[eE][+-]?\d+)?)(?![\w.{])")
CHANNEL = re.compile(r"^\s+\d+\s+([0-3])\s+(\d\.\d+)\s+\d+((?:\s+-?\d+)+)\s*$")
LISTED = re.compile(r"^\s*(\d+)\s+(-?\d+)\s+(.*?)\s+(-?\d+)((?:\s+\d+){6})((?:\s+-?[\d.]+){5})\s*$")


def between(text, start, end, at=0):
    i = text.find(start, at)
    j = text.find(end, i+1) if i >= 0 else -1
    return text[i:j] if j > 0 else ""


def listed(block):
    """An event as Pythia lists it: number, code, name, state, two mothers, two daughters, colours, momentum."""
    rows = {int(m[1]): (int(m[2]), int(m[4]), [int(x) for x in m[5].split()]) for m in map(LISTED.match, block.splitlines()) if m}
    span = lambda a, b: [] if not a else [a] if b in (0, a) else [*range(a, b+1)] if b > a else [b, a]
    empty = (0, 0, [0]*6)
    return [(c, "end" if s > 0 else STAGE.get(-s, ""), [m for m in x[:2] if m], span(*x[2:4])) for c, s, x in (rows.get(i, empty) for i in range(max(rows, default=-1)+1))]


def runs(text):
    """A log can hold several runs of the generator, one after the other."""
    for sign in ("Welcome to the Lund Monte Carlo", "PYTHIA Process Initialization  -", "Settings (changes only)"):
        at = [m.start() for m in re.finditer(re.escape(sign), text)]
        if len(at) > 1:
            return [text[a:b] for a, b in zip([0, *at[1:]], [*at[1:], len(text)])]
    return [text]


def pythia(text):
    """One run in a log of Pythia: the settings and particle data in use, the events it lists in full, how many it read and kept, its rate, its errors."""
    x = piece(settings=dict(SETTING.findall(between(text, "Settings (changes only)", "End PYTHIA Flag"))), none="its log lists no whole event")
    now = None
    for line in between(text, "Particle Data Table (changed only)", "End PYTHIA Particle Data Table").splitlines():
        if m := CHANNEL.match(line):
            if now and m[1] != "0" and float(m[2]) > 0:
                now["open"][mode(map(int, m[3].split()))] += float(m[2])
        elif m := PARTICLE.match(line):
            v = [float(y) for y in m[7].split()]
            now = x["data"][word(int(m[1]))] = dict(charge=int(m[5])/3, colour=int(m[6]), mass=v[0], least=v[2], life=v[4], late=m[8].split()[:2] == ["0", "1"], whole=m[8].split()[1] == "0", open=Counter(),
                                                    used=dict(m0=v[0], tau0=v[4], isResonance=float(m[8].split()[0]), mayDecay=float(m[8].split()[1])))
    x["table"] = next(iter(re.findall(r"Parsing: (\S+)", text)), None)
    x["version"] = next(iter(re.findall(r"PYTHIA version (\d+\.\d+)", text)), None)
    x["aside"] = re.findall(r"Warning in SLHAinterface::initSLHA: (switched off DECAY.*|ignoring DECAY tables for id = \{.*)", text)
    x["modules"] = {*re.findall(r"INFO: adding module\s+\S+\s+(\S+)", text)}
    x["written"] = max(map(int, re.findall(r"(\d+) events processed", text)), default=None)
    x["errors"] = {w.strip(): int(n) for n, w in re.findall(r"^ \|\s+(\d+)\s+((?:Error in|Abort from) Pythia::next.*?)\s*\|", text, re.M) if "end of Les Houches" not in w}
    if m := re.search(r"^ \| sum\s+\|\s+(\d+)\s+(\d+)\s+(\d+)\s+\|\s+(\S+)", text, re.M):
        x.update(read=int(m[1 if x["settings"].get("Beams:frameType") in ("4", "5") else 3]), kept=int(m[3]), rate=1e9*float(m[4]))
    if first := between(text, "Event Listing  (hard process)", "End PYTHIA Event Listing"):
        hard = piece()
        count(hard, listed(first))
        x.update(made=hard["made"], partons=hard["partons"])
    at = 0
    while (at := text.find("Event Listing  (complete event)", at+1)) > 0:
        whole = piece()
        count(whole, listed(text[at:text.find("End PYTHIA Event Listing", at)]))
        x["fates"] += whole["fates"]
        x["flight"] = [a+b for a, b in zip(x["flight"], whole["flight"])]
    return x


def totals(text):
    """The end of a run of MadGraph or Herwig: its rate and its number of events."""
    x = piece(asked=asked(text), none="the log of this generator lists no event")
    if m := re.findall(r"Cross-section :\s+(\S+) \+- \S+ pb\s+Nb of events :\s+(\d+)", text):
        return dict(x, rate=float(m[-1][0]), read=int(m[-1][1]), kept=int(m[-1][1]), parton=True)
    if m := re.search(r"Total \(from generated events\):\s+(\d+)\s+\d+\s+([\d.]+)(?:\(\d+\))?(e[+-]\d+)?", text):
        return dict(x, rate=1000*float(m[2]+(m[3] or "")), read=int(m[1]), kept=int(m[1]), version=next(("Herwig "+v for v in re.findall(r"Herwig (\d+\.\d+\.\d+)", text)), None))


CUT = re.compile(r"^\s*(\S[^=!\n]*?)\s*=\s*((?:x?pt|eta|dr[jbal]{2}|mm[jbaln]{2}|mxx_min|mll|misset|x?i?ht|xeta|deltaeta)\w*|e[jbal](?:max)?|e_m\w+|xqcut|ktdurham|bwcutoff|cut_decays|dsqrt_shat(?:max)?)\s*(?:!|$)", re.M)


def cuts(card):
    """The cuts that a run card of MadGraph applies, also those that nobody asked for."""
    out = {}
    for value, name in CUT.findall(card):
        try:
            on = 0 < float(value.lower().replace("d", "e")) < 1e5
        except ValueError:
            on = value.lower() not in ("false", "f", "{}", "none", ".false.") and "default" not in value
        if on:
            out[name] = value
    return out


def limits(g):
    """The limits within which Pythia makes a hard collision by itself, also those that nobody asked for."""
    s, low = g["physics"], {"Z": 10, "W": 10, "t": 86, "H": 50}
    own = [f"{a} from {g['data'].get(a, {}).get('least', low[a]):g}" for a in low if any(a in made.split() for made in g["made"])]
    return ", ".join([f"mHat from {s.get('PhaseSpace:mHatMin', 4)}", f"pTHat from {s.get('PhaseSpace:pTHatMin', 0)}", *own])+" GeV"


LINE = re.compile(r"^\s*([^\s=!#][^=!#\n]*?)\s*=\s*([a-z]\w*)\s*(?:!.*)?$", re.M)  # of a run card: the value stands first


def asked(text):
    return [" ".join(m.split()) for m in re.findall(r"^\s*((?:generate|add process)\s+[^#\n]+)", text.replace("\\\n", " "), re.M)]


# ------------------------------------------------------------------------------------------------ decay tables and event files


def decays(text):
    """The decay table of a text in SLHA form: the open channels of each particle that has any."""
    out, now = {}, None
    for line in text.splitlines():
        s = line.split("#")[0].split()
        if not s:
            continue
        if s[0].upper() in ("BLOCK", "DECAY"):
            now = out.setdefault(word(int(s[1])), Counter()) if s[0].upper() == "DECAY" and len(s) > 1 and s[1].lstrip("-").isdigit() else None
        elif now is not None and len(s) > 2 and re.fullmatch(r"[\d.]+(e[+-]?\d+)?", s[0], re.I) and float(s[0]) > 0 and s[1].isdigit():
            now[mode(int(float(c)) for c in s[2:2+int(s[1])])] += float(s[0])
    return {a: c for a, c in out.items() if c}


def lhe(path, end):
    """Events from before the shower: every one counts for the weights, and up to EACH of each process for what it holds."""
    x, head, rows, inside, seen = piece(parton=True), [], [], None, Counter()
    with opened(path) as f:
        for line in f:
            s = line.strip()
            if s.startswith(b"<event"):
                inside, rows = "event", []
            elif s.startswith(b"</event"):
                n, process, w, t, inside = int(rows[0][0]), rows[0][1], float(rows[0][2]), x["weights"], None
                t[0] += 1; t[1] += w; t[2] += w*w; t[3] += w < 0
                seen[process] += 1
                if seen[process] <= EACH:
                    got = [(int(r[0]), int(r[1]), int(r[2])-1, int(r[3])-1) for r in rows[1:n+1]]
                    kids = [[j for j, q in enumerate(got) if 0 <= q[2] <= i <= max(q[2:4])] for i in range(n)]
                    for r in rows[1:n+1]:
                        if new(abs(int(r[0]))) and len(r) > 11 and float(r[11]) > 0:
                            k, far = x["lives"].get(a := word(int(r[0])), (0, 0.))
                            x["lives"][a] = (k+1, far+float(r[11]))
                    count(x, [(c, {-1: "in", 1: "end"}.get(s, "hard"), [*range(a, max(a, b)+1)] if a >= 0 else [], k) for (c, s, a, b), k in zip(got, kids)])
                if time.time() > end:
                    x["cut"] = True
                    break
            elif inside == "event":
                if s and s[:1] not in b"<#":
                    rows.append(s.split())
            elif s.startswith(b"<init"):
                inside, rows = "init", []
            elif s.startswith(b"</init"):
                rows, inside = [r for r in rows if len(r) > 3], None
                if rows and len(rows[0]) > 9:
                    x.update(rate=sum(float(r[0]) for r in rows[1:1+int(rows[0][9])]), means=abs(int(rows[0][8])) == 4)
            elif inside == "init":
                rows.append(s.split())
            elif len(head) < 200000:
                head.append(line)
    head = b"".join(head).decode(errors="replace")
    x.update(asked=asked(head), cuts=cuts(card := between(head, "<MGRunCard>", "</MGRunCard>")), card={k: v for v, k in LINE.findall(card)}, own=decays(head), version=next(("MadGraph "+v for v in re.findall(r"VERSION\s+(\d+\.\d+\.\d+)", head)), None))
    return x


def hepmc(path, end, three):
    """Events from after the shower, as text of version 2 or 3. Of a long file: events from twenty places all over it, since files are often joined process by process."""
    x, size = piece(), path.stat().st_size
    parts, ends, born, vertex, orphans = [], {}, {}, 0, 0
    with opened(path) as f:  # how many there are, and the first weight of each, by the first letters of their lines
        rest, line, n, t = b"", re.compile(rb"\nW (\S+)" if three else rb"\nE ([^\n]+)"), 0, [0, 0., 0., 0]
        while (block := f.read(2**24)) and time.time() < end:
            block = rest+block
            cut = block.rfind(b"\n")
            block, rest = block[:cut], block[cut:]
            if not n:
                block = block[max(0, block.find(b"\nE ")):]  # version 3 names its weights in a line of the head with the same letter
            n += block.count(b"\nE ")
            for m in line.finditer(block):
                v = m[1].split()
                w = float(v[0] if three else v[12+int(v[10])] if len(v) > 12+int(v[10]) else 1)  # version 2: the random numbers of the event stand before its weights
                t[0] += 1; t[1] += w; t[2] += w*w; t[3] += w < 0
        x.update({} if block else dict(written=n), weights=t if n else [0, 0., 0., 0], cut=bool(block))

    def close():
        x["parton"] = x.get("parton", True) and not any(100 < abs(c) < 1000000 and s != 4 for c, s, _ in parts)  # events without a hadron stand before the shower
        kids, up = collections.defaultdict(list), collections.defaultdict(list)
        for i, p in enumerate(parts):
            for m in p[2] if three else ends.get(p[2], ()):
                kids[m].append(i); up[i].append(m)
        count(x, [(c, STAGE.get(s, ""), up[i], kids[i]) for i, (c, s, _) in enumerate(parts)])

    with opened(path) as f:
        places = [size*k//20 for k in range(20)] if isinstance(f, gzip.GzipFile) is False and size > 2e7 else [0]
        for place in places:
            f.seek(place)
            parts, taken = None, len(x["fates"])  # nothing counts before the first event that begins here
            for line in f:
                kind, s = line[:2], line.split()
                if kind == b"E ":
                    if parts:
                        close()
                    if time.time() > end or len(x["fates"])-taken >= 5*EACH/len(places):
                        parts = None
                        break
                    parts, ends, born = [], {}, {}
                elif parts is None:
                    continue
                elif kind == b"V ":
                    if three:
                        born[int(s[1])] = [int(i)-1 for i in re.search(rb"\[([\d,]*)\]", line)[1].split(b",") if i]
                    else:
                        vertex, orphans = int(s[1]), int(s[7])
                elif kind == b"P " and three:
                    parts.append((int(s[3]), int(s[9]), born.get(int(s[2]), [int(s[2])-1] if int(s[2]) > 0 else [])))
                elif kind == b"P ":
                    if int(s[11]):
                        ends.setdefault(int(s[11]), []).append(len(parts))
                    parts.append((int(s[2]), int(s[8]), 0 if orphans > 0 else vertex))
                    orphans -= 1
            if parts:
                close()
    return x


def delphes(path, tree, end):
    """Events from after the detector, if the file keeps the generator's particles, taken from twenty places all over the file."""
    have = {k.rsplit("/", 1)[-1].split(".")[0] for k in tree.keys() if "." in k}
    x = piece(written=tree.num_entries, lists=have)
    if "Particle" not in have:
        return dict(x, none="the detector's file keeps no generator particles")
    names = [f"Particle.{n}" for n in ("PID", "Status", "M1", "M2", "D1", "D2")]
    for start in range(0, tree.num_entries, max(1, tree.num_entries//20)):
        for event in zip(*(tree.arrays(names, entry_start=start, entry_stop=min(start+EACH//20, tree.num_entries), library="np")[n].tolist() for n in names)):
            count(x, [(c, STAGE.get(s, ""), [m for m in (m1, m2) if m >= 0], [*range(d1, max(d1, d2)+1)] if d1 >= 0 else []) for c, s, m1, m2, d1, d2 in zip(*map(list, event))])
        if time.time() > end:
            x["cut"] = True
            break
    return x


# ------------------------------------------------------------------------------------------------ the detector's card


def modules(card):
    return {n: (k, b) for k, n, b in re.findall(r"^module\s+(\S+)\s+(\S+)\s*\{(.*?)^\}", card, re.M | re.S)}


def chain(card):
    """For each list that the detector step writes: what was done to it, the last thing first, as (kind of row, words)."""
    module = modules(card)

    def says(body, name):
        x = re.search(rf"^[ \t]*set\s+{name}\s+(\{{.*?\}}|\S+)", body, re.M | re.S)
        x = " ".join(x[1].strip("{} \n").split()) if x else "not set"
        return x if len(x) < 100 else x[:90]+" ..."

    def back(array, depth=0):
        name, _, leaf = array.partition("/")
        if name not in module or depth > 14:
            return []
        kind, body = module[name]
        inputs = re.findall(r"^\s*(?:set|add)\s+(?:Candidate|Jet)?InputArray\s+(\S+)(?:[ \t]+(\S+))?", body, re.M)
        if kind == "Merger":
            return [("object", f"the sum of {', '.join(a for a, _ in inputs)} in {name}")]
        here = {"FastJetFinder": ("object", f"clustered in {name} with radius {says(body, 'ParameterR')} (algorithm {says(body, 'JetAlgorithm')}) above {says(body, 'JetPTMin')} GeV"),
                "EnergyScale": ("object", f"energy scaled in {name} by {says(body, 'ScaleFormula')}"),
                "Efficiency": ("object", f"kept in {name} with the efficiency {says(body, 'EfficiencyFormula')}"),
                "Isolation": ("isolation", f"isolated in {name}: cone {says(body, 'DeltaRMax')}, sum over pT below {says(body, 'PTRatioMax')}, from {says(body, 'PTMin')} GeV"),
                "JetPileUpSubtractor": ("object", f"pile-up subtracted in {name}")}.get(kind)
        if kind == "UniqueObjectFinder":
            here = ("failed candidate", f"what overlaps with an earlier list is dropped in {name}, order {', '.join(b or a for a, b in inputs)}")
            inputs = [(a, b) for a, b in inputs if (b or a.split("/")[-1]) == leaf] or inputs
        last = not inputs or kind in ("SimpleCalorimeter", "Calorimeter", "ParticlePropagator")
        return [here]*bool(here)+([("object", f"from {name}")] if last else [("object", f"from {inputs[0][0]}")] if kind == "FastJetFinder" else back(inputs[0][0], depth+1))

    tree = next((b for k, b in module.values() if k == "TreeWriter"), "")
    return {branch: back(array) for array, branch in re.findall(r"^\s*add\s+Branch\s+(\S+)\s+(\S+)\s+\S+", tree, re.M)}


def used(cards, ran, program):
    """The cards that the detector step used, each once: those with the modules that a log names, or else those that the program names."""
    fits = [(p, t) for p, t in cards if (modules(t).keys() >= ran if ran else Path(p).name in program)] or cards
    bare = [{n: (k, " ".join(b.split())) for n, (k, b) in modules(t).items()} for _, t in fits]
    return [x for i, x in enumerate(fits) if bare[i] not in bare[:i]], bare


def reads(name, program):
    """Whether a program names this list of the event file. That it uses what it reads is not said."""
    return re.search(rf"(?<=['\"/.]){re.escape(name)}(?=['\"/._])|\b{re.escape(name)}\.(?:PT|Eta|Phi|MET)\b", program)


def thing(branch):
    """What a list of the detector step holds, by its name."""
    if re.match("Gen|EFlow|Track|Tower|Particle", branch):
        return None
    return "missing momentum" if re.fullmatch(r"(Puppi)?MissingET", branch) else next((o for o, p in OBJECTS.items() if re.search(p, branch, re.I)), None)


def detector(folder, cards, bare, program):
    """The lists of objects that the detector step writes, and what its card did to each: those that the program names, or else all."""
    if not cards:
        return []
    out, (path, text) = [], cards[0]
    lists = {b: steps for b, steps in chain(text).items() if thing(b)}
    named = {b for b in lists if reads(b, program)} or {*lists}
    from_card = lambda *a, **k: entry(*a, source=source(folder, path), **k)
    for branch in sorted(named):
        for kind in dict.fromkeys(k for k, _ in lists[branch]):
            of = thing(branch)
            out.append(from_card(of if of == "missing momentum" else kind, of, f"{branch}: {'; '.join(s for k, s in lists[branch] if k == kind)}.", list=branch))
    if rest := sorted({*lists}-named):
        out.append(from_card("object", "events", f"{len(rest)} more lists are in the detector's file, and this program does not name them: {', '.join(rest)}."))
    for name, body in ((n, b) for n, (k, b) in modules(text).items() if k in ("BTagging", "TauTagging")):
        if reads("BTag" if modules(text)[name][0] == "BTagging" else "TauTag", program.replace("Jet.", '"').replace("Jet/", '"')) or not any(b in program for b in lists):
            rules = re.findall(r"^\s*add\s+EfficiencyFormula\s+\{(\d+)\}\s+\{(.*?)\}", body, re.M | re.S)
            out.append(from_card("tag", "jet", f"{name} tags with: {'; '.join({'0': 'others', '4': 'c', '5': 'b', '15': 'tau'}.get(c, c)+' '+' '.join(f.split())[:90] for c, f in rules)}.", list="Jet"))
    for (other, _), its in zip(cards[1:5], [b for i, b in enumerate(bare) if b not in bare[:i]][1:]):
        apart = sorted(n for n in {*its, *bare[0]} if its.get(n) != bare[0].get(n))
        out.append(entry("object", "events", f"Another card, {other}, differs in {some(apart, 8)}.", source(folder, other)))
    return out


INSTALLED = Path(sys.prefix).parent/"tools"
AT = (50., 150., 500.)  # GeV, where two cards are held against each other
TAGS = {"5": "b jets tagged", "4": "c jets tagged as b", "0": "other jets tagged as b"}  # by the codes of the card
RATE = re.compile(r"""(?<![A-Za-z])(?:eff|e|b?_?tag|mis_?tag|rate|p)(?:_?(?:eff|tag|rate))?_?(b|c|l|light)(?:jets?)?["'\]]*\s*[:=]\s*(?:\w+\(\s*)?(\d*\.\d+|1\.?\s*/\s*\d+(?:\.\d+)?)(?![\w.])""", re.I)
FLAVOUR = re.compile(r"(?:\b(5|4|0)\s*:|==\s*(5|4|0)\s*\)?\s*,)\s*(\d*\.\d+|1\.?\s*/\s*\d+(?:\.\d+)?)(?![\w.])")


def worth(formula, pt=0.):
    """A formula of Delphes for a central particle of this momentum, or None."""
    text = " ".join(formula.replace("\\", " ").split()).replace("&&", " and ").replace("||", " or ").replace("^", "**")
    known = dict(pt=pt, energy=pt*math.cosh(.5), eta=.5, phi=0., abs=abs, min=min, max=max, **{k: getattr(math, k) for k in ("sqrt", "exp", "log", "log10", "tanh", "cosh", "sinh", "erf", "pow")})
    if not re.fullmatch(r"[\w\s.,+*/()<>=!-]+", text) or {*re.findall(r"(?<![\w.])[A-Za-z_]\w*", text)}-{*known, "and", "or"} or re.search(r"\.\s*[A-Za-z_]|__", text):
        return None
    with suppress(ArithmeticError, SyntaxError, TypeError, ValueError):
        return float(eval(text, {"__builtins__": {}}, known))


def facts(card):
    """What a card gives an object, as far as a yield depends on it: tag rates, kept shares and energy scale at three momenta, isolation, and how a jet gets its flavour.
    The field tells the experiment, for a copy keeps it whatever its name is."""
    have, out = modules(card), {}

    def number(body, name):
        x = re.search(rf"^[ \t]*set\s+{name}\s+(.+?)\s*$", body, re.M)
        text = re.sub(r"\$::(\w+)::(\w+)", lambda v: str(number(have.get(v[1], ("", ""))[1], v[2])), x[1]) if x else ""
        return worth(re.sub(r"\[expr|[{}\]]", " ", text))

    curve = lambda formula: tuple(worth(formula, pt) for pt in AT)
    first = lambda body, name: next(iter(re.findall(rf"^[ \t]*set\s+{name}\s+\{{(.*?)\}}", body, re.M | re.S)), "")
    for name, (kind, body) in have.items():
        if name == "BTagging" and "tag rates of" not in body:
            out |= {TAGS[c]: curve(f) for c, f in re.findall(r"^[ \t]*add\s+EfficiencyFormula\s+\{(\d+)\}\s+\{(.*?)\}", body, re.M | re.S) if c in TAGS}
        elif name == "BTagging":
            out["rates"] = body
        elif name == "JetFlavorAssociation":
            out["a jet has the flavour of a quark within"] = (number(body, "DeltaR"),)
        elif name == "ParticlePropagator":
            out["field"] = (number(body, "Bz"),)
        elif m := re.fullmatch(r"(Photon|Electron|Muon)Efficiency", name):
            out[f"{m[1].lower()}s kept"] = curve(first(body, "EfficiencyFormula"))
        elif m := re.fullmatch(r"(Photon|Electron|Muon)Isolation", name):
            cone, share, least = (number(body, k) for k in ("DeltaRMax", "PTRatioMax", "PTMin"))
            out[f"{m[1].lower()}s isolated"] = (cone, share, least) if None in (cone, share, least) or share < 100 else (0., 0., 0.)
        elif name == "JetEnergyScale":
            out["jet energy times"] = curve(first(body, "ScaleFormula"))
    return out


def told(what, v):
    """One of these facts in words."""
    if None in v:
        return "a formula that cannot be read"
    if "isolated" in what:
        return "cone {:g}, share below {:g}, from {:g} GeV".format(*v) if any(v) else "not at all"
    each = [f"{100*x:.2g}%" if x < .1 else f"{100*x:.0f}%" for x in v] if "tagged" in what or "kept" in what else [f"{x:.3g}" for x in v]
    return each[0]+" at every momentum"*(len(v) > 1) if len({*each}) == 1 else ", ".join(each[:-1])+" and "+each[-1]


def rates(program):
    """The shares of b, c and other jets that a program tags, where it holds them as plain numbers: (number of the line, {kind: share})."""
    share = lambda x: float(x) if "/" not in x else float(x.split("/")[0])/float(x.split("/")[1])
    out, lines = {}, program.splitlines()
    for i, line in enumerate(lines):
        if re.search(r"\bdetected\b|tag-card|EfficiencyFormula", line) or not re.search("tag|eff|flav", " ".join(lines[max(0, i-2):i+1]), re.I):
            continue
        found = [("0" if k.lower() in ("l", "light") else "5" if k.lower() == "b" else "4", share(x)) for k, x in RATE.findall(line)]+[(a or b, share(x)) for a, b, x in FLAVOUR.findall(line)]
        near = next((j for j in out if i-j < 4), i)
        for code, x in found:
            if 0 < x < 1:
                out.setdefault(near, {}).setdefault(code, x)
    return [(i+1, r) for i, r in out.items() if .3 < r.get("5", 0) < .98 and len(r) > 1 and all(r["5"] > 1.5*x for c, x in r.items() if c != "5")]


def own(folder, cards, program):
    """Where the detector step of a run differs from the one that RAVEL has installed for this experiment, by its card or by tag rates that its program holds as plain numbers.
    Nothing, if it is an installed card, or a copy that differs in nothing on which a yield of this program depends."""
    have = {p: facts(p.read_text(errors="replace")) for d in ("cards/delphes", "detector/cards") for p in sorted((INSTALLED/d).glob("delphes_card_*.tcl")) if re.search("ATLAS|CMS", p.name)}
    out, name = [], next(iter(Counter(re.findall("ATLAS|CMS", program)).most_common(1)), " ")[0]
    same = lambda what, a, b: len(a) == len(b) and all(x == y or None not in (x, y) and abs(x-y) <= (.2 if "tagged" in what and max(x, y) < .2 else .03)*max(abs(x), abs(y)) for x, y in zip(a, b))
    published = lambda p: facts(p.read_text(errors="replace").replace("tag rates of", ""))  # the installed card names its tag rates, and so does a copy that tag-card.py filled with those of a paper
    flat = [facts(t).get(TAGS["5"]) for _, t in cards]
    named = {thing(b) for _, t in cards for b in chain(t) if reads(b, program)}
    tags = reads("BTag", program.replace("Jet.", '"').replace("Jet/", '"'))
    for path, text in cards[:3]:
        # Only what the program reads: a study without b tags need not hear of them.
        mine = {k: v for k, v in facts(text).items() if not named or (tags if "tagged" in k or "flavour" in k or k == "rates" else next((o in named for o in ("photon", "electron", "muon") if k.startswith(o)), True))}
        near = {p: sum(not same(k, mine[k], its[k]) for k in mine.keys() & its.keys() - {"rates"})+(TAGS["5"] in mine) for p, its in have.items() if mine.get("field") and its.get("field") == mine["field"]}
        best = min(near, key=lambda p: (near[p], "_R04" not in p.name), default=None)
        name = re.search("ATLAS|CMS", best.name)[0] if best else name
        if best and near[best]:
            its = published(best)
            if said := [f"{k}: {told(k, mine[k])} (installed: {told(k, its[k])})" for k in [*TAGS.values(), *(k for k in mine if k not in TAGS.values())] if k in mine and k in its and not same(k, mine[k], its[k])]:
                out.append(entry("object", "events", f"The detector card is not the installed one for {name}, {best.name}. At 50, 150 and 500 GeV: {'; '.join(said)}.", source(folder, path), own=True))
    if len(cards) > 3:
        out.append(entry("object", "events", f"{len(cards)-3} more detector cards lie there and were not read: {some((p for p, _ in cards[3:]), 6)}.", own=True))
    for line, r in rates(program)[:2]:
        its = next((published(p) for p in have if name in p.name), {}) if (r["5"],)*len(AT) not in flat else {}  # those that the program writes into its card are told above
        if said := [f"{TAGS[c]}: {told(TAGS[c], (r[c],)*3)} (installed for {name}: {told(TAGS[c], its[TAGS[c]])})" for c in ("5", "4", "0") if c in r and TAGS[c] in its and not same(TAGS[c], (r[c],)*3, its[TAGS[c]])]:
            out.append(entry("tag", "jet", f"Line {line} of the program holds tag rates as plain numbers. At 50, 150 and 500 GeV: {'; '.join(said)}.", own=True))
    return out


def counted(folder, g, cards, program, precision=.02, data={}):
    """What the detector step made of a sample, counted against the generated particles in its own files."""
    letter, path = g["letter"], cards[0][0] if cards else None
    lists = [b for b in g["lists"] if thing(b) in ("photon", "electron", "muon")]
    lists = [b for b in lists if reads(b, program)] or lists
    jets = next((b for b in g["lists"] if thing(b) == "jet" and reads(b, program)), "Jet")
    try:
        found = _events([folder/f for f in g["files"][::max(1, len(g["files"])//20)][:20]], folder/path if path else None, jets=jets, objects=lists, most=4000, precision=precision)
    except (ValueError, LookupError, OSError, TypeError) as e:
        return [entry("object", "events", f"unknown: the lists of sample {letter} could not be counted against the true particles ({type(e).__name__}: {str(e)[:120]}).", sample=letter)]
    flags = {k: text.split(": ", 1) for k, text in found["flags"]}
    mark = lambda key: flags[key][0]+"." if key in flags else None
    add, out = lambda *a, **k: out.append(entry(*a, source=source(folder, g["files"]), sample=letter, **k)), []
    per = lambda x: ", ".join(f"from {low:g} GeV {mean:.3g} ± {error:.1g}" for low, (n, mean, error) in x.items())
    for b in lists:
        if kept := found.get(f"kept_{b.lower()}"):
            add("object", thing(b), f"Sample {letter}: of the true ones with |eta| below 2.4 that no hadron and no shower made, {b} holds, by true momentum: {per(kept)}. Counted on {sum(x[0] for x in kept.values())}, before the program's own cuts.", list=b)
        if beside := found.get(f"uncounted_{b.lower()}"):
            if max(beside["fraction_of_events"], beside["fraction_with_one_that_is_also_a_jet"]) > .05:
                add("failed candidate", thing(b), f"Sample {letter}: one above 30 GeV in {b} is in no jet of {jets} in {beside['fraction_of_events']:.1%} of the events, and is a jet there too in {beside['fraction_with_one_that_is_also_a_jet']:.1%}.", list=b)
    if found.get("jets"):
        add("object", "jet", f"Sample {letter}: momentum in {jets} over that of the true jet without what leaves no trace: {per(found['jets'])}.", list=jets, mark=mark("jets"))
    if m := found.get("missing_momentum"):
        add("missing momentum", "missing momentum", f"Sample {letter}: reconstructed over true, along the true one: {per(m['reco_over_true'])}.", list="MissingET", mark=mark("missing"))
    for name in ("b", "tau"):
        said = []
        if c := found.get(f"called_{name}"):
            said.append(f"{c['without_its_hadron']:.1%} of the {c['jets']} jets called {name} hold no {name} hadron; three or more in {c['events_with_three_or_more']['by_label']:.1%} of the events by label, in {c['events_with_three_or_more']['by_hadrons']:.1%} by hadrons")
        if (c := found.get(f"tagged_as_{name}")) and c["true"]:
            said.append(f"tagged as {name} of the true ones: {per(c['true'])}; of the others {c['others']}")
        if said and re.search("Flavor|BTag|btag|b_tag" if name == "b" else "TauTag", program):
            add("tag", "jet", f"Sample {letter}: {'. '.join(said)}.", list=jets, mark=mark(f"called {name}"))
    if lost := mark("late"):
        add("generation", "events", f"Sample {letter}: {found['share_born_outside_tracker']:.1%} of the visible transverse momentum is born where the card takes nothing up.", mark=lost)
    if behind := mark("behind"):
        add("generation", "events", f"Sample {letter}: {flags['behind'][1]}.", mark=behind)
    for code, (n, way) in found.get("flight_over_momentum", {}).items():
        if (d := data.get(str(code))) and (d["life"] > .1 or way*d["mass"] > .1) and n >= 20:
            add("generation", str(code), f"Sample {letter}: {code} has c tau {d['life']:g} mm in the generator's particle data, and flies {way*d['mass']:.3g} mm in the events, by {n} decays.",
                mark=f"{code} does not live as long in the events as the generator's particle data say. An event file brings lifetimes of its own: with LesHouches:setLifetime = 2 Pythia takes those of its particle data."
                     if not .5 < way*d["mass"]/max(d["life"], 1e-9) < 2 else "")
    return out


# ------------------------------------------------------------------------------------------------ all that a run left

SKIP = re.compile(r"\.(py|json|csv|npz|npy|so|o|a|f|inc|h|cc|C|cpp|tcl|png|pdf|pkl|yaml|yml|parquet|h5|grid)$")
STARTS = re.compile(r"Delphes(Pythia8|HepMC)|MG5_aMC|mg5_aMC|\b(Herwig|Sherpa|EvtGen|powheg)\b")
# These say how the generator ran and not which physics it made.
LEVELS = re.compile("(Process|Parton|Hadron)Level:all$")
TECHNICAL = re.compile(r"Beams:(LHEF|frameType|new|nSkip|setProd|strict)|(Random|Main|Next|Init|Print|Stat|Check|SLHA|HEPMC|LHEFInputs|SysCalc):|JetMatching:(?!qCut|nJetMax)|Higgs(H|A|Hchg)\d?:|SUSY:")


def entry(kind, of, says, source=None, value=None, unit="", **more):
    return dict(kind=kind, of=of, says=says, value=value, unit=unit, source=source, **{k: v for k, v in more.items() if v})


def source(folder, names):
    """A file as its program knows it, with the first digits of its hash."""
    names = [names] if isinstance(names, str) else names
    try:
        with open(folder/names[0], "rb") as f:
            mark = f"sha256 {hashlib.file_digest(f, 'sha256').hexdigest()[:12]}" if os.fstat(f.fileno()).st_size else "an input of the run"
    except OSError:
        mark = "which is gone"
    return f"{names[0].removeprefix('view/')}, {mark}"+f", and {len(names)-1} like it"*(len(names) > 1)


def pieces(folder, end):
    """Every log and event file below a folder that says something about events."""
    seen = set()
    for p in sorted(folder.rglob("*")):
        try:
            if p.is_symlink() or not p.is_file() or p.stat().st_size < 300 or SKIP.search(p.name) or {"Source", "SubProcesses", "internal", "Template"} & {*p.relative_to(folder).parts}:  # MadGraph's own patterns
                continue
            with open(p, "rb") as f:
                root = f.read(4) == b"root"
            if root:
                import uproot
                with uproot.open(p) as h:
                    if "Delphes" in h:
                        yield p, delphes(p, h["Delphes"], end)
                continue
            with opened(p) as f:
                start = f.read(4000)
            if b"<LesHouchesEvents" in start:
                yield p, lhe(p, end)
            elif b"HepMC::" in start:
                yield p, hepmc(p, end, b"Asciiv3" in start)
            elif p.stat().st_size < 1e8 and start.isascii() or b"PYTHIA" in start:
                text = p.read_text(errors="replace")
                if "Particle Data Table (changed only)" in text or "PYTHIA Event Listing" in text:
                    found = [pythia(t) for t in runs(text)]
                elif "Nb of events" in text or "ThePEG" in text:
                    found = [totals(text)]
                else:
                    continue
                if (same := hash(text)) not in seen:  # a copy under another name
                    seen.add(same)
                    yield from ((p, x) for x in found if x and (x["fates"] or x["settings"] or x["data"] or x.get("rate")))
        except (OSError, EOFError, ValueError, LookupError, ImportError) as e:
            yield p, dict(broken=f"{type(e).__name__}: {e}"[:200])


def whole(g):
    """It holds events, and is not only a banner or the last lines of a run."""
    return bool(g["fates"] or g["weights"][0])


def grouped(folder, end):
    """The samples of a run: all pieces that were made with the same settings, masses and decays."""
    samples, odd, tables = {}, [], []
    for p, x in pieces(folder, end):
        name = str(p.relative_to(folder))
        if "broken" in x:
            odd.append(f"{name.removeprefix('view/')} cannot be read: {x['broken']}")
            continue
        s, like = x["settings"], re.sub(r"\d+", "#", name)
        physics = {k: v for k, v in s.items() if not TECHNICAL.match(k)}
        present = {a for _, done, left in x["fates"] for a in [*done, *left]}
        ways = {a: [dict(d["open"]), d["late"], d["mass"]] for a, d in x["data"].items() if a in present}
        table = x["table"] and ("the event file" if "lhe" in Path(x["table"]).name else Path(x["table"]).name)
        kind = "before the shower" if x.get("parton") else "log" if s or x["data"] else "events"
        g = samples.setdefault((kind, json.dumps([physics, ways, s and table], sort_keys=True), "" if s else like), dict(
            piece(physics=physics, data=x["data"], table=table, version=x["version"], none=x.get("none"), errors=Counter(), lives={}), kind=kind, files=[], named=Path(s.get("SLHA:file", "")).name,
            modules=set(), lists=set(), read=0, kept=0, written=0, unwritten=0, rate=[], again=Counter(), deaf=0, aside=[], cut=0, inputs=[], fed=[], seen=[], heads=[]))
        g["files"].append(name)
        for k in ("made", "partons", "errors"):
            g[k].update(x[k])
        for k in ("read", "kept", "written"):
            g[k] += x.get(k) or 0
        for k in ("weights", "flight"):
            g[k] = [a+b for a, b in zip(g[k], x[k])]
        g["fates"] += x["fates"]
        g["lives"] |= {a: tuple(map(sum, zip(v, g["lives"].get(a, (0, 0.))))) for a, v in x["lives"].items()}
        for k in ("modules", "lists"):
            g[k] |= x.get(k, set())
        g["asked"], g["cuts"], g["card"] = g["asked"] or x["asked"], g["cuts"] or x["cuts"], g["card"] or x["card"]
        g["aside"] += [a for a in x.get("aside", []) if a not in g["aside"]]
        g["unwritten"] += x.get("written") is None
        g["rate"] += [x["rate"]] if x.get("rate") else []
        g["cut"] += bool(x.get("cut"))
        g["heads"] += [(x["rate"], x["weights"])] if x.get("means") and x.get("rate") and x["weights"][0] else []
        g["deaf"] += "Random:seed" in s and s.get("Random:setSeed") != "on"
        g["inputs"] += [s["Beams:LHEF"]] if "Beams:LHEF" in s else []
        if s and s.get("Beams:LHEF", "/").startswith("/"):  # a plain name may be another file in every folder
            g["again"][like, s.get("Random:seed", "the default one"), s.get("Beams:LHEF", "")] += 1
        tables += [x["own"]] if x.get("own") else []
    order = sorted(samples.values(), key=lambda g: (g["kind"] != "log", g["kind"] != "events", -len(g["files"])))
    for g in order:  # an event file that a log names belongs to the sample of that log
        if g["kind"] == "before the shower":
            own, at = {Path(f).name for f in g["files"]}, {Path(f).parent for f in g["files"] if "Events" in Path(f).parts}
            for o in order:  # MadGraph showers copies in parts, and leaves the log beside the whole
                if o["kind"] == "log" and (own & {Path(f).name for f in o["inputs"]} or o["inputs"] and whole(g) and at & {Path(f).parent for f in o["files"]}):
                    o["fed"].append(g)
    for g in order:  # so does the detector's file, if one log alone tells of as many events
        if g["kind"] == "events" and g["written"] and len(like := [o for o in order if o["kind"] == "log" and o["kept"] == g["written"] and o["made"].keys() <= g["made"].keys()]) == 1:
            like[0]["seen"].append(g)
            like[0].update(made=g["made"], partons=g["partons"])
            like[0]["fates"] += g["fates"]
    order = [g for g in order if not any(g is f for o in order for f in [*o["fed"], *o["seen"]])]
    # A banner or the last lines of a run are told only if no sample with events says the same.
    same = lambda g, o: whole(o) and (any(abs(g["rate"][0]/r-1) < .002 for f in [o, *o["fed"]] for r in f["rate"] if r) if g["rate"] else g["asked"] and any(g["asked"] == f["asked"] for f in [o, *o["fed"]]))
    order = [g for g in order if whole(g) or not any(same(g, o) for o in order)]
    # Nor is a run told that made nothing and only printed its tables, with the settings of a sample that is there.
    plain, open_ = lambda g: {k: v for k, v in g["physics"].items() if not LEVELS.match(k)}, lambda g: {a: (d["mass"], dict(d["open"])) for a, d in g["data"].items()}
    empty = lambda g: g["kind"] == "log" and not (whole(g) or g["rate"] or g["modules"] or g["errors"])
    order = [g for g in order if not empty(g) or not any(whole(o) and plain(o) == plain(g) and all(open_(o).get(a) == x for a, x in open_(g).items()) for o in order)]
    for n, g in enumerate(order):
        for f in [g, *g["seen"]]:
            f["letter"] = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"[n] if n < 26 else str(n)
    return order, odd, tables


def off(g):
    """No detector sees the events of this sample as they are."""
    return g["kind"] == "before the shower" or "off" in [g["physics"].get(k) for k in ("HadronLevel:all", "HadronLevel:Hadronize", "HadronLevel:Decay")]


def names(gs):
    return ", ".join(g["letter"] for g in gs)


def unasked(folder, order, program):
    """The cuts on leptons and photons of the hard process that MadGraph sets by itself and that no program names. Those on jets keep most rates finite, so they are only told."""
    found = {}
    for g in order:
        for o in [*g["fed"], g]:
            n = {}
            for line in o["asked"]:
                end = re.split(r"[@/$\[]| --", re.sub(r"\s\w+(?:\^\d)?\s*(?:[<>=]=|[<>=])\s*\d+", "", line.partition(",")[0]))[0].rpartition(">")[2].lower().split()
                for what, own in dict(lepton="l+ l- e+ e- mu+ mu- ta+ ta-", photon="a", jet="j g u u~ d d~ s s~ c c~ b b~").items():
                    n[what] = max(n.get(what, 0), sum(x in own.split() for x in end))
            l, a, j = (n.get(k, 0) for k in ("lepton", "photon", "jet"))
            for what, own in dict(lepton=dict(ptl=(10, l), etal=(2.5, l), drll=(.4, l > 1), drjl=(.4, l and j)), photon=dict(pta=(10, a), etaa=(2.5, a), draa=(.4, a > 1), draj=(.4, a and j), dral=(.4, a and l))).items():
                cut = [f"{k} {x:g}" for k, (x, there) in own.items() if there and k in o["cuts"] and float(o["cuts"][k].lower().replace("d", "e")) == x and not re.search(rf"\b{k}\b", program)]
                if cut and g not in found.setdefault((what, ", ".join(cut)), []):
                    found[what, ", ".join(cut)].append(g)
    return [entry("cut", what, f"Sample {names(gs)}: cuts that MadGraph sets by itself act on each {what} of the process: {cut}.", source(folder, gs[0]["files"]), sample=names(gs), mark=
                  "Nobody asked for these cuts, and the program does not name them. The rate, and every share of the events, count only what passes them. Open them as far as the process stays finite (0, and -1 for etal and etaa), "
                  "or show on a small sample without them what they take.") for (what, cut), gs in found.items()]


def sample(folder, g, before):
    """How one sample was made, at which rate, and which share of all decays it holds."""
    fed, marks, says = g["fed"], [], f"Sample {g['letter']}: "
    says += ("made "+(show(parted(g["made"])) if len(g["made"]) > 1 else next(iter(g["made"])))) if g["made"] else "unknown what was made, no event tells it"
    if any(g["partons"][n] for n in g["partons"] if n):
        says += "; extra partons "+", ".join(f"{k}: {v:.2f}" for k, v in sorted(parted(g["partons"]).items()))
    apart = lambda o: sorted(k for k in {*g["physics"], *o["physics"]} if g["physics"].get(k) != o["physics"].get(k))
    near = min((o for o in before if o["physics"] and o["kind"] == g["kind"]), key=lambda o: len(apart(o)), default=None)
    if near and g["physics"] and len(apart(near)) < 4:
        says += f". Settings as in {near['letter']}"+", but "*bool(apart(near))+", ".join(f"{k} {g['physics'].get(k, 'not set')}" for k in apart(near))
    elif g["physics"]:
        first = re.compile("Tune|PDF|JetMatching|HadronLevel|PartonLevel|ParticleDecays")
        changed = [f"{k} {v}" for k, v in sorted(g["physics"].items(), key=lambda x: (not first.match(x[0]), x[0])) if not (k.startswith("MultipartonInteractions:") and "Tune:pp" in g["physics"])]
        says += ". Settings changed: "+", ".join(changed[:12])+f" and {len(changed)-12} more"*(len(changed) > 12)
    order = lambda x: f"asked for: {'; '.join(x['asked'][:4]) or 'not said'}"+f"; cuts in force: {', '.join(f'{k} {v}' for k, v in x['cuts'].items())}"*bool(x["cuts"])
    if g["inputs"]:
        same = next((o["letter"] for o in before if {*o["inputs"]} & {*g["inputs"]}), None)
        says += f". Showers the events that {same} showers too" if same else ". Showers events of "+(
            ", ".join(f"{source(folder, f['files'])} ({order(f)})" for f in fed[:2]) or f"{g['inputs'][0]}, which is gone or came from an earlier step")
    elif g["asked"] or g["cuts"]:
        says += ". "+order(g)[0].upper()+order(g)[1:]
    elif g["kind"] == "log" and g["made"]:
        says += f". Limits in force: {limits(g)}"
    made_with = dict.fromkeys(v for v in [*(f["version"] for f in fed), g["version"] and "Pythia "*(g["kind"] == "log")+g["version"]] if v)
    says += f". Made with {' and '.join(made_with)}"*bool(made_with)
    if g["read"]:
        says += f". {g['read']} events read, {g['kept']} kept ({g['kept']/g['read']:.3f})" if g["read"] != g["kept"] else f". {g['kept']} events"
    if g["written"]:
        says += f", {g['written']} written by the detector" if g["lists"] or g["modules"] else f", {g['written']} in the event file"
    if g["kind"] == "before the shower" and whole(g):
        says += ". No log here says that they were showered"
    elif g["kind"] != "before the shower" and off(g):
        says += ". Hadronisation is off: no detector sees such events"
    if g["deaf"]:
        says += f". A seed without Random:setSeed in {g['deaf']} of {len(g['files'])} runs"
        marks.append("A seed is given, but Random:setSeed is off, so the generator does not use it.")
    if again := [k for k, n in g["again"].items() if n > 1 and not g["deaf"]]:
        says += f". {len(again)} seed{'s' if len(again) > 1 else ''} used more than once, such as {again[0][1]}"+f" on {again[0][2]}"*bool(again[0][2])
        marks.append("The generator ran more than once with the same seed, so the same events are there again. They must not count as new ones.")
    if lost := [(n, w) for w, n in g["errors"].items() if g["read"] and n > 0.01*g["read"]]:
        says += f". The generator gave up on {max(lost)[0]} events"
        marks.append(f"The generator gave up on more than one event in a hundred: {max(lost)[1]}.")
    if g["lists"] and not g["written"] and not g["unwritten"]:
        marks.append("The detector's file holds no event at all. DelphesHepMC2 and DelphesHepMC3 read one format each, and end without an error on the other.")
    if g["written"] and not g["unwritten"] and g["kept"] and g["written"] != g["kept"]:
        marks.append("The detector wrote another number of events than the generator kept.")
    out = [entry("generation", "events", says+".", source(folder, g["files"]), sample=g["letter"], mark=" ".join(marks))]
    if g["rate"]:  # no value: a study takes its rate from a better calculation, and the two differ by right
        low, high, mean = min(g["rate"]), max(g["rate"]), sum(g["rate"])/len(g["rate"])
        window, n = next(((float(f["cuts"]["bwcutoff"]), max(m.partition(",")[2].count(">") for m in f["asked"])) for f in [g, *fed] if f["asked"] and "bwcutoff" in f["cuts"]), (1e9, 0))
        lost = 1-(2/math.pi*math.atan(2*window))**n
        t = [sum(x) for x in zip([0, 0.], *(f["weights"][:2] for f in g["seen"]))]
        old = t[1]/t[0] if t[0] and 0 < g["kept"] < g["read"] else mean
        out.append(entry("rate", "events", f"Sample {g['letter']}: the generator's own rate is {mean:.4g} pb"+f" ({low:.4g} to {high:.4g})"*(high > 1.0001*low)
                         +", after the matching"*(0 < g["kept"] < g["read"] and "JetMatching:qCut" in g["physics"])
                         +f". Its events carry the rate from before the matching as weight, {old:.4g} on average: their sum over the {g['read']} events that went into the shower gives the rate, their mean does not"*(abs(old/mean-1) > .02)
                         +f". The process names {n} decays, each within {window:g} widths (bwcutoff), and {lost:.1%} of the rate lies outside and is missing"*(lost > .002)+".", source(folder, g["files"]), sample=g["letter"]))
    total = {a: sum(d["open"].values()) for a, d in g["data"].items()}
    each = [math.prod(total[a]**sum(c.values()) for a, c in done.items() if 0 < total.get(a, 1) < .995) for _, done, _ in g["fates"]]
    if each and (held := sum(each)/len(each)) < .995:
        out.append(entry("branching or filter", "events", f"Sample {g['letter']} holds {held:.4g} of all decays, since the shower closed some. "+(
            "The rate of the event file does not have this in it." if g["inputs"] else "The rate of the generator's own process has this in it already."), source(folder, g["files"]), float(f"{held:.4g}"), sample=g["letter"]))
    return out


TUNES = {"14": "Monash", "18": "CUETP8M1", "21": "A14"}  # as Pythia numbers them


def meant(v):
    """A value without the way in which it is written."""
    v = v.strip().strip("'\"").lower()
    try:
        return float(v)
    except ValueError:
        return "on" if v in ("on", "true", "yes", "t") else "off" if v in ("off", "false", "no", "f") else v


def further(lines):
    """Up to how many partons beyond the least the lines of a process ask for."""
    n = [len(re.findall(r"(?<=\s)j(?=[\s@]|$)", x.partition(">")[2].partition(",")[0])) for x in lines if ">" in x]
    return max(n)-min(n) if n else None


def pair(lines):
    """What a process makes besides further partons, by the names of its own lines."""
    return {" ".join(sorted(w for w in re.split(r"[$/@,=]|\s\w+(?=[=<])", x.partition(">")[2])[0].split() if w != "j")) for x in lines if ">" in x}


def held(g, row):
    """The settings of the experiment's own sample held against those of this one: what is the same, what differs, and what holds there only under a condition or beside another value, in words."""
    mine, asked = {k: v for o in [*g["fed"], g] for k, v in [*o["card"].items(), *o["physics"].items()]}, next((o["asked"] for o in [*g["fed"], g] if o["asked"]), [])
    same, other, unclear, alike_ = [], [], [], False
    for name, value in ((x["name"], x["value"]) for x in row["settings"]):
        ways = [v.partition(" (only if ") for v in value.split(" | ") if not re.search(r"^[%$]|worked out", v)]
        there, only = [*dict.fromkeys(v for v, *_ in ways)], {v: c+what for v, c, what in ways if c and (v, "", "") not in ways}
        if name == "process":
            alike_ = bool(pair(there) & pair(asked))
            name, there, here = "further partons in the process", [f"up to {n}" for n in [further(there)] if n is not None], f"up to {n}" if (n := further(asked)) is not None else None
            only = dict.fromkeys(there, next(iter(only.values()), "")) if only else {}
        elif name == "tune":
            here = TUNES.get(mine.get("Tune:pp", "14"), f"Tune:pp {mine.get('Tune:pp')}")
            there, only = [[*dict.fromkeys(here if v.startswith(here) else v for v in x if re.match("A14|A2|AU2|AZ|CP\\d|CUET|Monash|4C", v))] for x in (there, only)]
            only = dict.fromkeys(only, " (only under a condition)")
        elif TECHNICAL.match(name) or re.match("Merging:(?!nJetMax|TMS)", name) or ":" not in name and name not in mine:
            continue
        else:
            here = mine.get(name, "the default of the program")
        if there and here:
            fits = {v for v in there if meant(v) == meant(here)}
            (other if not fits else same if len(fits) == len(there) and fits-{*only} else unclear).append((name, " or ".join(v+only.get(v, "") for v in there[:3]), here))
    return alike_, same, other, unclear


def compared(order, public):
    """This run's signal beside the experiment's own, where its settings are public and the study goes by them. Of several such rows the one counts that makes the same particles, then the nearest."""
    out = {}
    for g in ([g for g in order if any(w.isdigit() and new(int(w)) for m in g["made"] for w in m.split())] or order)[:MOST]:
        found = [(not alike_, -len(same), len(other), n, same, other, unclear) for n, row in enumerate(public) for alike_, same, other, unclear in [held(g, row)] if same or other or unclear]
        if found:
            *_, n, same, other, unclear = min(found)
            of = [public[n]["name"], *([public[n]["signal"]] if public[n].get("signal") else []), *([f"the nearest of {len(found)}"] if len(found) > 1 else [])]
            says = [f"{name} {there} there, {here} here" for name, there, here in other[:10]]+[f"{len(other)-10} more differ"]*(len(other) > 10)
            says += ["that file does not tell which holds for this signal: "+", ".join(f"{name} {there} there, {here} here" for name, there, here in unclear[:6])]*bool(unclear)
            says += ["the same: "+", ".join(f"{name} {here}" for name, _, here in same[:10])]*bool(same)
            out.setdefault(f"beside the experiment's own signal ({', '.join(of)}): {'; '.join(says)}.", []).append(g)
    return [entry("generation", "events", f"Sample {names(gs)} {says}", sample=names(gs)) for says, gs in out.items()]


def shared(folder, order, cards):
    """What is the same for several samples, said once: weights, and the hadrons that fly."""
    out, sums = [], {}
    for g in order:
        sums.setdefault(tuple(sum(x) for x in zip(*(f["weights"] for f in g["fed"] or [g, *g["seen"]]))), []).append(g)
    for (n, w, w2, minus), gs in sums.items():
        files = gs[0]["fed"] or [f for f in [gs[0], *gs[0]["seen"]] if f["weights"][0]] or gs
        heads = [(r, t) for f in files for r, t in f["heads"]]
        wrong = any(abs(t[1]/t[0]-r) > max(.02*abs(r), 5*math.sqrt(max(0, t[2]/t[0]-(t[1]/t[0])**2)/t[0])) for r, t in heads)
        out.append(entry("weights", "events", f"Sample {names(gs)}: "+(
            f"{n:.0f} events in the event file, sum of weights {w:.5g}, mean {w/n:.5g}, {minus:.0f} negative, worth {w*w/w2 if w2 else 0:.0f} events of equal weight"+", read only in part"*any(f["cut"] for f in files) if n else
            "unknown, no event file with weights is left")+".", source(folder, files[0]["files"]) if n else None, sample=names(gs), mark="The mean weight of the events is not the rate that stands at the head of their file."*wrong))
    if late := [g for g in order if g["flight"][0] and (g["modules"] or cards) and not off(g)]:
        far = cards and all((tracker(t) or [0])[0] > 1e4 for _, t in cards)
        out.append(entry("generation", "events", f"Sample {names(late)}: K0S and Lambda decay in flight before the detector step ({sum(g['flight'][0] for g in late)} of {sum(sum(g['flight']) for g in late)} that were listed)"
                         +("; the card takes up what they leave behind its tracker" if far else "" if cards else "; whether the card takes up what they leave behind its tracker is unknown")+".", source(folder, late[0]["files"]),
                         sample=names(late), mark="" if far or not cards else "K0S and Lambda decay in flight, and the card drops what is born behind its tracking volume, so jets and missing momentum come out too soft. RAVEL's own cards for ATLAS and CMS "
                                                  "take it up (RadiusMax and HalfLengthMax in ParticlePropagator). In Pythia, ParticleDecays:limitTau0 = on with ParticleDecays:tau0Max = 10 leaves these hadrons to the detector."))
    return out


def alike(shares):
    """The same without the codes: programs rename a new particle for the next one that reads it."""
    out = Counter()
    for m, v in shares.items():
        out[re.sub(r"\b\d+\b", "new", m)] += v
    return out


def fits(ways, done, table):
    """Whether the decays that were used, or else those that were counted, are those of a table at hand. That some were closed on purpose is no difference."""
    plain = {m: v for m, v in (ways or done).items() if "hadrons" not in m}
    if ways:
        part, all_ = {m: table.get(m, 0) for m in plain}, sum(plain.values())
        return sum(part.values()) > 0 and all(abs(v/all_-part[m]/sum(part.values())) < .02 for m, v in plain.items())
    return sum(v for m, v in plain.items() if m not in table) <= max(2, .05*sum(done.values()))


def wanted(program):
    """What a program sets for single particles."""
    want = collections.defaultdict(set)
    for line in program.splitlines():
        for m in ASKED.finditer(line):
            if not re.search("[!#]", line[:m.start()]):
                want[word(int(m[1])), m[2]].add({"on": 1., "true": 1., "yes": 1., "off": 0., "false": 0., "no": 0.}.get(m[3]) if m[3].isalpha() else float(m[3]))
    return want


def overruled(folder, order, program):
    """What a program sets for a particle, and no run of the generator has in its particle data."""
    out = []
    for (a, key), asked_ in sorted(wanted(program).items()):
        there = [g for g in order if a in g["data"]]
        have = {g["data"][a]["used"][key] for g in there}
        if have and not any(abs(x-y) <= max(1e-3, .02*abs(x)) for x in asked_ for y in have):
            out.append(entry("generation", str(CODES.get(a, a)), f"Sample {names(there)}: the program sets {a}:{key} = {' or '.join(f'{x:g}' for x in sorted(asked_))}, and the generator's particle data have {' or '.join(f'{x:g}' for x in sorted(have))}.",
                             source(folder, there[0]["files"]), sample=names(there), mark=f"{a}:{key} is not in force as the program sets it. "+(
                                 f"Pythia takes the lifetime from the width: mWidth = {1.97327e-13/max(max(asked_), 1e-30):.6g} gives this one, or tauCalc = off keeps tau0." if key == "tau0" else
                                 "A decay table read with SLHA overrules such a setting, unless SLHA:allowUserOverride is on.")))
    return out


def particles(folder, order, cards, program, tables):
    """What the generator could do with each heavy or new particle, and what became of it in the events. Samples that agree share one entry."""
    seen, out, blind, often, want = {}, [], {}, Counter(), wanted(program)
    for g in order:
        if not g["fates"]:
            blind.setdefault((g["none"] or "no whole event is listed")+f". Decay table: {g['table']}"*bool(g["table"]), []).append(g)
        done, left, where_ = collections.defaultdict(Counter), Counter(), collections.defaultdict(Counter)
        for made, d, l in g["fates"]:
            left.update(l)
            for a, c in d.items():
                done[a].update(c)
            for a, n in l.items():
                where_[a][made or "events of an unknown process"] += n
        for a in {*done, *left}:
            d = g["data"].get(a) or {}
            r = seen.setdefault((a, json.dumps(d.get("open"), sort_keys=True), g["table"] if a.isdigit() else None, off(g), bool(done[a]), bool(left[a])), dict(d=d, g=g, gs=[], done=Counter(), left=0, where=Counter()))
            r["gs"].append(g); r["done"].update(done[a]); r["left"] += left[a]; r["where"].update(where_[a])
        if g["named"] and g["table"] != g["named"]:
            out.append(entry("branching or filter", "events", f"Sample {g['letter']}: the settings name the decay table {g['named']}, but the generator read {g['table'] or 'none'}.", source(folder, g["files"]), sample=g["letter"],
                             mark="The decay table in use is not the one that the settings name."))
        for text in g["aside"]:
            codes = sorted({word(int(c)) for c in re.findall(r"-?\d+", text.split("->")[0])} & {*done, *left})
            if "switched off" in text and codes:
                out.append(entry("branching or filter", str(CODES.get(codes[0], codes[0])), f"The generator set a decay aside: {text.strip()}.", source(folder, g["files"]), sample=g["letter"], mark="A decay of the table was not used."))
    for why, gs in blind.items():
        out.append(entry("branching or filter", "events", f"Sample {names(gs)}: unknown what became of the particles, {why}.", source(folder, gs[0]["files"]), sample=names(gs)))
    for (a, _, table, early, _, _), r in sorted(seen.items(), key=lambda x: (not x[0][0].isdigit(), x[0][0], -sum(x[1]["done"].values())-x[1]["left"])):
        n, stay, d, g, ways, says, mark = sum(r["done"].values()), r["left"], r["d"], r["g"], r["d"].get("open") or {}, [], None
        lives = [v for o in r["gs"] for f in [o, *o["fed"]] for v in [f["lives"].get(a)] if v]
        life = max(d.get("life", 0), sum(v for _, v in lives)/sum(k for k, _ in lives) if lives else 0)
        total, own = sum(ways.values()), [t[a] for t in tables if a in t]
        if ways:
            says.append(f"open {show(ways)}"+f", together {total:.3g} of all decays"*(abs(total-1) > .005))
        elif n:
            says += ["open as the generator ships it"] if not d and g["kind"] == "log" else ["decayed in the event file"] if d else []
        if n:
            says.append(f"counted {show(parted(r['done']))}, of {n}")
        if stay:
            known = f" (charge {d['charge']:.2g}, colour {d['colour']}, mass {d['mass']:.4g} GeV)" if d else ""
            says.append(f"{stay} of {n+stay} {'are left to the shower' if g['kind'] == 'before the shower' else 'reach the end undecayed'}{known}"+f", in {show(parted(r['where']), 3)}"*(len(r["where"]) > 1)
                        +(", as the program has it (mayDecay = off)" if 0. in want.get((a, "mayDecay"), ()) else ", since the generator has its decay off (mayDecay)")*bool(d and d["whole"]))
        if lives:
            says.append(f"c tau {life:.4g} mm on average in the event file")
        if early:
            pass  # the shower or the detector step is still to come, or was never meant to
        elif stay and a in CODES:
            late = dict.fromkeys(k for o in r["gs"] for k, x in o["data"].items() if x["late"] and any(a in m.split() for m in x["open"]))
            mark = f"{a} does not decay"+" in all events"*bool(n)+", although in nature it always does."+f" The generator lets {' and '.join(late)} decay only after the shower (isResonance is off), and then leaves its {a} as it is."*bool(late)
        elif stay and d and d["whole"] and 0. not in want.get((a, "mayDecay"), ()) and (own or any(want.get((a, "tau0"), ()))):
            mark = f"{a} stays whole because the generator switched its decay off. Pythia does so with a particle whose width is zero. mWidth = 1.97327e-13 divided by c tau in mm lets it decay there."
        elif stay and not (d and d["whole"]) and (n or d and (d["charge"] or d["colour"]) or own):
            long = d and d["life"] > float(g["physics"].get("ParticleDecays:tau0Max", 10)) and g["physics"].get("ParticleDecays:limitTau0") == "on"
            mark = (f"{a} reaches the end of the event undecayed, although "+("the decay table lets it decay" if own else "it decays in other events" if n else "it is charged or coloured")
                    +", since it lives longer than ParticleDecays:tau0Max"*bool(long)+". Is it meant to?")
        elif stay and a.isdigit() and not re.search(rf"EnergyFraction[^\n]*\b{a}\b", program) and (into := sorted({m for _, card in cards for m in deposits(card, int(a))})):
            mark = f"The detector's card gives {a} all of its energy in {', '.join(into)}, as to a hadron. If it is invisible, python3 $TOOLS/cards/invisible.py CARD.tcl {a} takes it out of the calorimeters, the tracks and the true missing momentum."
        elif life > 500 and cards and all((tracker(t) or [0])[0] > 1e4 for _, t in cards) and not any("Particle" in f["lists"] for o in r["gs"] for f in [o, *o["seen"]]):
            mark = (f"{a} lives long, and the detector's card gives its calorimeter what is born anywhere, also behind it. Set RadiusMax and HalfLengthMax of ParticlePropagator to the calorimeter's outer face, "
                    "4.25 and 6.10 m for ATLAS, 2.95 and 5.70 m for CMS.")
            says += [f"c tau {life:g} mm"]*(not lives)
        elif ways and not fits(ways, r["done"], ways) or (other := Counter({m: k for m, k in r["done"].items() if ways and m not in ways and "hadrons" not in m})) and sum(other.values()) > max(2, .05*n):
            mark = f"{a} decays to what is closed or missing in the table that the generator used."
        elif n and own and not any(fits(alike(ways), alike(r["done"]), alike(t)) for t in own):
            mark = f"{a} decays in the events otherwise than in the decay table that the run holds. The generator did not use that table for it."
        often[a, early] += not mark
        if mark or often[a, early] < 5:
            file = next((p for p in folder.rglob(table) if p.is_file()), None) if table and table != "the event file" else None
            out.append(entry("branching or filter", str(CODES.get(a, a)), f"{a}: {'; '.join(says)}."+f" Decay table: {table}"*bool(table)+(f", {source(folder, str(file.relative_to(folder))).split(', ', 1)[1]}" if file else "")+"."*bool(table),
                             source(folder, g["files"]), float(f"{total:.4g}") if ways else None if stay or d else 1., sample=names(r["gs"]), mark=mark))
    return out+[entry("branching or filter", str(CODES.get(a, a)), f"{a}: open in other shares in {n-4} more samples.") for (a, _), n in often.items() if n > 4]


def kept(folder):
    """The tables of events that programs of their own leave: how many events, and their weights if a column holds them."""
    found = {}
    for p in sorted(folder.rglob("*.npz"))+sorted(folder.rglob("*.csv")):
        try:
            if p.is_symlink() or not 2000 < p.stat().st_size < 3e8 or p.name.startswith("selected_events"):
                continue
            if p.suffix == ".npz":
                import numpy as np
                with np.load(p) as z:
                    first = {k: z[k] for k in [*z.files[:3], *(k for k in z.files[3:] if WEIGHT.fullmatch(k))]}
                    rows = {len(x) for x in first.values() if x.ndim}
                    rows, w = max(rows) if len(rows) == 1 and len(z.files) > 3 else 0, next((x.astype(float) for k, x in first.items() if WEIGHT.fullmatch(k) and x.ndim == 1 and x.dtype.kind in "fiu"), None)
            else:
                with open(p) as f:
                    head = next(f).strip().split(",")
                    at = next((i for i, k in enumerate(head) if WEIGHT.fullmatch(k.strip())), None)
                    lines = [l.split(",") for l in f] if at is not None and p.stat().st_size < 5e7 else []
                    w = [float(l[at]) for l in lines]
                    rows = len(w)
        except (OSError, ValueError, LookupError, StopIteration, UnicodeDecodeError, zipfile.BadZipFile):
            continue
        if rows >= 100:
            t = found.setdefault(re.sub(r"\d+", "#", p.name), [0, 0, 0, 0., 0., 0])
            t[0] += 1; t[1] += rows
            if w is not None and len(w):
                t[2] += len(w); t[3] += float(sum(w)); t[4] += float(sum(x*x for x in w)); t[5] += int(sum(x < 0 for x in w))
    most = sorted(found.items(), key=lambda x: -x[1][1])
    return [entry("weights", "events", "Tables of events that the run left: "+"; ".join(
        f"{name}{f' ({n} files)' if n > 1 else ''} {rows} rows"+(f", weights with sum {s:.5g}, {minus} negative, worth {s*s/s2 if s2 else 0:.0f} of equal weight" if of else ", no column of weights") for name, (n, rows, of, s, s2, minus) in most[:6])
        +f"; and {len(most)-6} more kinds"*(len(most) > 6)+".")]*bool(most)


def figure(x):
    """A text as a number, if it is one."""
    try:
        return float(x)
    except ValueError:
        return None


def selected(folder):
    """Whether a weight that differs from event to event is in a number, or was only meant for its error: the table of the selected events tells it, column by column."""
    out, taken, asked_for = [], set(), set()
    for p in sorted(folder.rglob("*.json"))[:20]:  # a column can have the name of its output
        with suppress(OSError, ValueError, RecursionError):
            asked_for |= {n for n, *_ in numbers(json.loads(p.read_text()))} if p.stat().st_size < 3e6 else set()
    for p in sorted(folder.rglob("selected_events*.csv*"))[:6]:
        try:
            if p.is_symlink() or p.stat().st_size > 1e8:
                continue
            with opened(p) as f:
                rows = list(csv.reader(line.decode(errors="replace") for line in f if not line.startswith(b"#")))
            head, rows, says = [x.strip() for x in rows[0]], [r for r in rows[1:] if len(r) == len(rows[0])], {}
            columns = dict(zip(head, zip(*rows)))
            weights = [k for k in columns if (WEIGHT.fullmatch(k) or k in asked_for) and figure(columns[k][0]) is not None]
            values = {k: {*columns[k]} for k in columns if KIND.search(k) and k not in weights}  # neither a weight nor what differs from event to event is the label of a sample, whatever its name
            labels = [k for k, x in values.items() if len(x) <= len(rows)/2 and (re.search("mass|point", k, re.I) or not any((figure(y) or 0) % 1 for y in x))]
            kinds = [k for k in labels if len(values[k]) <= min(200, len(rows)/10)]
            single = lambda ks, v: ks and len({x for x in zip(*(columns[c] for c in ks), v) if x[-1]}) == len({x[:-1] for x in zip(*(columns[c] for c in ks), v) if x[-1]})
            for k in weights if len(rows) >= 100 else ():
                v = [float(f"{float(x):.6g}") for x in columns[k]]
                if not (some := {x for x in v if x}):
                    continue
                one = len(some) == 1 or single(kinds, v)
                many = f"{len(some)} different weights, from {min(some):.4g} to {max(some):.4g}"
                says.setdefault(f"one weight for {'all events' if len(some) == 1 else 'each sample'}, so no weight that differs from event to event is in the number, neither for a scale or a density nor for recoil, tags or a trigger" if one else
                                f"{many}. One for each sample, or steps of a weight that differs from event to event: no column tells" if not kinds and len(some) <= 12 or single(labels, v) else
                                f"{many}, so a weight that differs from event to event is in the number", []).append(k)
            told_ = f"The selected events, {len(rows)} lines. "+". ".join(f"{', '.join(ks[:8])}{' and more' if len(ks) > 8 else ''}: {what}" for what, ks in says.items())+"."
            if says and told_ not in taken:
                taken.add(told_)
                out.append(entry("weights", "events", told_, source(folder, str(p.relative_to(folder)))))
        except (OSError, EOFError, ValueError, LookupError):
            continue
    return out


def effective(folder, program="", precision=.02, public=()):
    """The entries for the table of the number: what was really done, by the kinds of its rows."""
    folder = Path(folder).resolve()
    texts = {p: p.read_text(errors="replace") for p in sorted(folder.rglob("*")) if not p.is_symlink() and p.is_file() and 300 < p.stat().st_size < 3e6 and re.search(r"\.(tcl|dat|slha|txt|spc)$", p.name)}
    # A folder of MadGraph holds the cards of every experiment, and uses the one without a name.
    cards = [(str(p.relative_to(folder)), t) for p, t in texts.items() if "TreeWriter" in t and (p.suffix == ".tcl" or p.name == "delphes_card.dat" or p.name in program)]
    order, odd, tables = grouped(folder, time.time()+WHOLE)
    tables += [t for x in texts.values() if re.search(r"^DECAY\s", x, re.M | re.I) and (t := decays(x))]
    cards, bare = used(cards, set().union(*(g["modules"] for g in order)), program)
    if len(cards) > 6:
        odd.append(f"unknown which detector card was used: the run holds {len(cards)}, and neither a log nor the program names one")
        cards = []
    code = "\n".join(l for l in program.splitlines() if not l.lstrip().startswith(("#", "//")))
    makes = STARTS.search(code) and re.search(r"subprocess|os\.system|Popen", code) or re.search(r"import pythia8|Pythia8/Pythia\.h", code) and ".next()" in code
    lists = detector(folder, cards, bare, code)+own(folder, cards, program)
    if makes and not lists and re.search(r"Delphes(Pythia8|HepMC)", code):
        lists = [entry(k, "events", f"unknown: a detector step ran, but {MISSING['card']}.") for k in ("object", "isolation", "failed candidate", "tag", "missing momentum")]
    if not order:
        why = ". ".join([f"unknown: the program makes events, but {MISSING['log']} nor an event file is left", *odd[:1]])
        return [entry(k, "events", why+".") for k in ("rate", "branching or filter", "generation", "weights")]+lists+selected(folder) if makes else lists+selected(folder)
    large = sorted(order, key=lambda g: -(g["kept"] or g["written"] or g["weights"][0]))
    out = [e for i, g in enumerate(order) for e in sample(folder, g, order[:i]) if "mark" in e or any(g is x for x in large[:MOST])]
    if rest := large[MOST:]:
        out.append(entry("generation", "events", "Smaller samples, not told one by one: "+"; ".join(f"{g['letter']} {g['kept'] or g['written'] or g['weights'][0]:.0f} events of {g['files'][0].removeprefix('view/')}" for g in rest[:12])
                         +f" and {len(rest)-12} more"*(len(rest) > 12)+".", sample=names(rest)))
    seen = [e for g in large[:MOST] for f in [g, *g["seen"]] if "Particle" in f["lists"] for e in counted(folder, f, cards, code, precision, g["data"])]
    if not seen and any(f["lists"] or f["modules"] for g in order for f in [g, *g["seen"]]):
        left = any(f["lists"] for g in order for f in [g, *g["seen"]])
        seen = [entry("object", "events", f"unknown: {MISSING['events']}{'s keep no generator particles' if left else ' is not left'}, so nothing tells what its lists lose, what its labels mean and at which scale its jets are.")]
    return out+unasked(folder, order, program)+compared(order, public)+shared(folder, order, cards)+kept(folder)+selected(folder)+overruled(folder, order, code)+particles(folder, order, cards, program, tables)+lists+seen+[entry("generation", "events", x+".") for x in odd[:3]]


def text(entries):
    return "\n".join(f"{e['kind']}, {e['of']}: {e['says']}"+f" [{e['source']}]"*bool(e.get("source"))+(f"\n    ? {e['mark']}" if "mark" in e else "") for e in entries)


# ------------------------------------------------------------------------------------------------ how far the events reach

COUNTS = re.compile(r"(n|raw|entries|events|counts?|passing|selected)(_?(n|raw|mc|events|entries|counts?|selected|passing|rows))*", re.I)
ENOUGH, LARGE = .01, .1  # the statistical error that more events should reach, in each number above this share of its result
plain = lambda x: type(x) in (int, float) and math.isfinite(x)


def numbers(x, path=()):
    """Each number of a report that has an uncertainty or a count of events beside it: path, value, uncertainty, events in it, different generated events in it."""
    from .comparison import beside
    if isinstance(x, dict):
        n, own = (next((y for k, y in x.items() if fits(str(k)) and plain(y) and y >= 0), None) for fits in (COUNTS.fullmatch, "generated".__eq__))
        there = {k: beside(x).get(str(k).lower()) for k, y in x.items() if plain(y)}
        yield from (("/".join([*path, str(k)][:len(path)+(k != "value")]), x[k], x[e] if e and plain(x[e]) else None, n, own) for k, e in there.items() if e or k == "value" and n is not None)
    for k, y in x.items() if isinstance(x, dict) else enumerate(x) if isinstance(x, list) else ():
        yield from numbers(y, (*path, str(k)))


def scatter(report, fields=()):
    """The relative statistical error of each number that a step has to deliver: (path, error, share of its result, different generated events). It is the one that stands beside the number,
    or else comes from the count of events in it. Paths that differ only in their digits are the bins of one result."""
    from .comparison import repeat_view, spread
    report, _ = repeat_view(report, fields or [])
    rows = [*numbers(report)]
    if paths := {"/".join(p).removesuffix("/value") for f in fields or () if not f.startswith("=") for p in spread(f, report)}:
        rows = [r for r in rows if any(r[0] == p or r[0].startswith(p+"/") for p in paths)]
    else:
        rows = [r for r in rows if r[0].count("/") <= min(x[0].count("/") for x in rows)]
    bins = lambda path: re.sub(r"\d+", "#", path)
    total = Counter()
    for path, value, *_ in rows:
        total[bins(path)] += abs(value)
    return [(path, abs(error/value) if error and value else 1/math.sqrt(n) if n and value else None, abs(value)/(total[bins(path)] or 1), own) for path, value, error, n, own in rows if error != 0 or n]


def span(seconds):
    return f"{seconds/3600:.1f} h" if seconds > 5400 else f"{max(1, seconds/60):.0f} min"


def reach(report, fields, planned, spent, limit, processors):
    """What the planned numbers of events leave of the statistical error, by the error of the small run; what more would take, and what fits. Nothing, if there is nothing to decide."""
    rows = scatter(report, fields)
    big = sorted(((e, path, own) for path, e, share, own in rows if e and share > LARGE), reverse=True)
    if not big:
        return (f"The error is unknown: {', '.join(r[0] for r in rows[:4]) or 'no number of the report'} has an uncertainty or a count of events beside it. "
                'Write each number as {"value", "uncertainty", "unit"}, with the events in it under "entries".')
    if not planned:
        return f'The small run has {big[0][0]:.1%} in {big[0][1]}. How far the recorded run gets is unknown: "events" in your reply is empty. Fill it in.'
    more = {k: x["recorded"]/x["rehearsal"] for k, x in planned.items()}
    least = min(more.values())
    after = [(e/math.sqrt(least), path, own) for e, path, own in big]
    worst, where, own = after[0]
    if worst <= ENOUGH:
        return ""
    says = "With the events that you plan, the statistical error will be about "+", ".join(f"{e:.1%} in {path}" for e, path, _ in after[:4])+f". The small run has {big[0][0]:.1%} there."
    times = (worst/ENOUGH)**2
    says += f" For {ENOUGH:.0%} in every number that carries more than a tenth of its result you need about {times:.2g} times as many: "+", ".join(f"{k} {float(format(x['recorded']*times, '.2g')):,.0f}" for k, x in planned.items())+"."
    takes = min((t for t in (sum(x.get("seconds") or 0 for x in planned.values()), spent*max(more.values())) if t), default=0)  # the small run holds the start of every program, so it gives an upper limit
    if takes:
        room = .9*limit/takes
        says += f" That takes about {span(takes*times)} on {processors} processors, and this run has {span(limit)}."
        says += "" if room >= times else f" About {room:.2g} times as many fit into it, which leaves {worst/math.sqrt(room):.1%}." if room > 1.1 else " No more fit into it."
    parts, steps = {}, {*where.split("/")[:-1]}
    for path, value, error, n, _ in numbers(report):
        for k in more.keys() & {*path.split("/")} if len(more) > 1 and steps <= {*path.split("/")} else ():
            parts[k] = max(parts.get(k, 0), (error or abs(value)/math.sqrt(n or 1))**2/more[k])
    if len(parts) == len(more) and (all_ := sum(parts.values())):
        top = max(parts, key=parts.get)
        says += f" {parts[top]/all_:.0%} of the square of this error comes from {top}, so its events help most."
    elif len(more) > 1:
        says += " Which process brings most of the error is unknown: the report does not give the part of each process in this number."
    if again := [k for k, x in planned.items() if x.get("passes", 1) > 1]:
        says += f" The events of {', '.join(again)} pass the shower or the detector more than once. That lowers only what these steps add. "+(
            f"The different generated events alone leave about {1/math.sqrt(own*least):.1%}." if own else 'What the different generated events alone leave is unknown: count them in each number too, under "generated".')
    else:
        says += " It takes new generated events: the same ones once more through the detector lower only what the detector adds."
    return says


def errors(report, fields=()):
    """The statistical error of each number of a finished run, for its reviewers."""
    rows = sorted(((e, path, share > LARGE) for path, e, share, _ in scatter(report, fields) if e), reverse=True)
    big, small = [r for r in rows if r[2]], [r for r in rows if not r[2]]
    says = ", ".join(f"{path} {100*e:.2g}%" for e, path, _ in big[:12])+f" and {len(big)-12} more"*(len(big) > 12)
    says += f"; up to {small[0][0]:.0%} in {len(small)} that carry less than a tenth of their result" if small else ""
    return [entry("weights", "events", f"Statistical error of the numbers, by the report: {says}.")] if big else []


def needed(plan):
    """The finest precision that a plan asks of its numbers, and two percent at the least."""
    return min([.02, *(r["rtol"] for x in (plan or {}).get("steps", {}).values() if (r := x.get("repeat")) and r.get("rtol", 0) > 0)])


def look(folder, program="", seconds=300, precision=.02, public=()):
    """The entries, read by a process of its own that can neither stop nor hold up the one that asks. public: the settings of the experiment's own samples, where the study goes by them."""
    try:
        p = subprocess.run([sys.executable, "-m", __spec__.name if __spec__ else "ravel.samples", str(folder), "--json", str(precision)], input=json.dumps([program, public]), capture_output=True, text=True, errors="replace", timeout=seconds,
                           env={**os.environ, "PYTHONPATH": str(Path(__file__).parents[1])})
        return json.loads(p.stdout)
    except (OSError, ValueError, subprocess.TimeoutExpired) as e:
        return [entry("generation", "events", f"unknown: what the run left could not be read ({type(e).__name__}).")]


def main():
    folder, as_json = Path(sys.argv[1]), "--json" in sys.argv
    program, public = json.load(sys.stdin) if as_json else ("", ())
    theirs = {p.parent for p in folder.rglob("SubProcesses")}  # a folder that MadGraph wrote: its programs name the cards of every experiment, and none is the author's
    programs = [p for p in folder.rglob("*") if p.is_file() and p.name.endswith(PROGRAMS) and p.stat().st_size < 1e6 and not theirs & {*p.parents}]
    found = effective(folder, "\n".join([program, *(p.read_text(errors="replace") for p in programs[:200])]), float(sys.argv[3]) if len(sys.argv) > 3 else .02, public)
    print(json.dumps(found) if as_json else text(found) or "Nothing here says how events were made.")


if __name__ == "__main__":
    main()

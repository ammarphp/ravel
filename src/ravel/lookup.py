"""What is public beside a published analysis. RAVEL looks by itself, without a model, and lays it before everybody who works on the study.

It lays inputs, not answers. What enters a calculation comes with its content: the authors' programs, the settings of their signal, the efficiencies,
the edges of the bins, and the production rate behind their limits. Of a published result only the place is named. Who needs the values for a comparison
opens it there, once the own number stands.
"""
from __future__ import annotations

import base64
import fcntl
import hashlib
import html
import io
import json
import math
import os
import re
import shutil
import subprocess
import tarfile
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from collections import Counter
from contextlib import suppress
from pathlib import Path

import yaml

from . import checks, papers
from .comparison import some

NUMBER = re.compile(r"(?<![\w.])(\d\d(?:0[1-9]|1[0-2])\.\d{4,5})(?:v\d+)?(?![\w.]*\d)|\b((?:CMS-)?[A-Z][A-Z0-9]{2}-\d\d-\d{3})\b|\b((?:ATLAS-)?[A-Z]{4}-20\d\d-\d\d+)\b")
CODE = re.compile(r"\b[A-Z][A-Z0-9]{2}-\d\d-\d{3}\b|\b[A-Z]{4}-20\d\d-\d\d+\b")
PROGRAM = papers._PROGRAM
FORGE = r"(?:github\.com|gitlab\.com|git[\w.]*\.cern\.ch)"
KINDS = dict(code="programs", generator="settings of the signal", rate="the production rate", efficiency="efficiencies of objects", covariance="a likelihood or a covariance", model="files of the model", bins="edges of bins", simulation="a word on fast or full simulation of the signal")
FILE, KEPT = 200_000, 8  # bytes of one file, and the number of files that are laid out one by one. A larger package stays packed
SECONDS = 240  # for one paper, all places together
UNOPENED = "did not open"
# Where the experiments keep the settings with which they make their signals. Folders and files carry the names of the signals.
SETTINGS = {"CMS": ("https://github.com/CMS-SUS-XPAG/GenLHEfiles.git", "https://github.com/cms-sw/genproductions.git"),
            "ATLAS": ("https://gitlab.cern.ch/atlas-physics/pmg/mcjoboptions.git", "https://gitlab.cern.ch/atlas-physics/pmg/infrastructure/mc15joboptions.git"),
            "LHCb": ("https://gitlab.cern.ch/lhcb-datapkg/Gen/DecFiles.git",)}
SIGNAL = {"CMS": r"(?<![A-Za-z0-9])T(?:\d[A-Za-z]{2,12}|(?:Chi|Slep|Stau|Snu)[A-Za-z0-9]{1,18})(?![A-Za-z0-9])",
          "ATLAS": r"(?<![A-Za-z0-9])(?:GG|SS|TT|BB|C1N2|C1C1|N2C1|SlepSlep|StauStau)_[A-Za-z0-9]{2,20}(?![A-Za-z0-9])"}
# The names of the simplified models (for CMS arXiv:1301.2175), for a paper that describes its signal in words only.
SPECIAL = r"(?i)LLP|long.?lived|R.?hadron|displaced|yy.?fusion|photon.?fusion|(?<![a-z])VBF|(?<![a-z])RPV|lifetime"  # variants with the same first name
MODELS = (("gluino.{0,40}(?:top squark|top quark)", "T1tttt", "GG_ttn1"), ("gluino.{0,40}bottom", "T1bbbb", "GG_bbn1"), ("gluino.{0,60}(?:light|first)", "T1qqqq", "GG_direct"), ("top squark", "T2tt", "TT_directTT"),
          ("bottom squark", "T2bb", "BB_direct"), ("squark", "T2qq", "SS_direct"), ("(?:chargino|neutralino).{0,60}Higgs", "TChiWH", "C1N2_Wh"), (r"chargino.{0,4}pair|pairs? of (?:\w+ )?charginos", "TChiWW", "C1C1_WW"), ("chargino.{0,40}neutralino", "TChiWZ", "C1N2_WZ"),
          ("slepton", "TSlepSlep", "SlepSlep_direct"), ("stau", "TStauStau", "StauStau_directLRtautau"))
# What decides a signal sample, as it stands in a card, a fragment or a job option.
SETTING = re.compile(r"^\s*(?:import model|define|generate|add process)\s|\bx?qcut\s*(?:=|:|$)|\bqcut\b.*\d|=\s*(?:xqcut|ickkw|ktdurham|ptj1?min|maxjetflavor|pdlabel|lhaid|bwcutoff)\b|(?:nJetMax|nQmatch|njets|Merging:\w+|ktdurham|xqcut|m0|mMin|meMode)\s*=\s*|['\"](?:pdlabel|lhaid|xqcut|ickkw|ktdurham)['\"]\s*(?::|\]\s*=)|"
                     r"\bTune:|Tune\w*Settings|Pythia8?C[UP]\w+?Settings_cfi|madspin|spinmode|decays?\s*\[|SLHATableForPythia8|evgenConfig\.(?:process|description)|filt(?:er)?(?:Seq|Eff)", re.I)
SPARTICLES = (("go", (21,)), ("t[12]", (6,)), ("b[12]", (5,)), ("[udsc][lr]", (1, 2, 3, 4)), ("x[12][+-]", (24, 37)), ("n[1-4]", (22, 23, 25, 35)), ("(?:el|er|mul|mur|ta1|ta2)[+-]", (11, 13, 15)), ("sv[emt]", (12, 14, 16)))  # MadGraph's names
DECAY = re.compile(r"^\s*(?:DECAY\s+(-?\d+)\s+([\d.Ee+-]+)|([\d.]+(?:[Ee][+-]?\d+)?)\s+([2-5])((?:\s+-?\d+){2,5}))")
# What a map of limits is about: the particle that is made in pairs, the pages with its published rates, the shares of such a table that a line can follow, and its names in the reaction on record, among
# the experiments' short names of models, and in a caption. The page counts ten light squarks: lines are drawn for all, eight and one, and one also as an eighth of the table. It counts one generation of sleptons.
MADE = (("pairs of gluinos", ("gluglu",), (1,), "GLUINO", r"T[135][a-zA-Z]\w*|GG_\w+|G(?:tt|bb|tb)\b", r"gluinos?"),
        ("pairs of top or bottom squarks", ("stopsbottom",), (1,), r"STOP|SBOTTOM|(?:TOP|BOTTOM) SQUARK", r"T2(?!qq)[a-z]\w*|T6(?:tt|bb|bt|tb)\w*|(?:TT|BB)_\w+", r"(?:top|bottom) squarks?|stops?|sbottoms?"),
        ("pairs of light squarks", ("squarkantisquark",), (1, .8, .125, .1), "SQUARK", r"T2qq\w*|T6(?!tt|bb|bt|tb)[a-zA-Z]\w*|SS_\w+", r"(?:light |light-flavou?r )?squarks?"),
        ("pairs of sleptons", ("slepslep",), (1, 2), "SLEPTON|SELECTRON|SMUON|STAU", r"TS(?:lep|tau)\w+|(?:Slep|Stau)(?:Slep|Stau)\w*", r"sleptons?|selectrons?|smuons?|staus?|tau sleptons?"),
        ("pairs of charginos", ("x1x1wino", "x1x1hino"), (1,), r"CHARGINO\S*\s+CHARGINO", r"TChi(?:WW|pmSlepSlep|pmStauSnu)\w*|C1C1\w*", r"charginos?"),
        ("a chargino and a neutralino", ("n2x1wino", "n2x1hino"), (1,), r"CHARGINO\S*\s+NEUTRALINO|NEUTRALINO\S*\s+CHARGINO", r"TChi(?:W[HZG]|SlepSnu|StauStau|Stau)\w*|(?:C1N2|N2C1)\w*", r"chargino\W{1,3}(?:and |next-to-lightest )*neutralinos?|neutralino\W{1,3}charginos?"),
        ("higgsinos", ("hino", "n1n2hino"), (1,), "HIGGSINO", r"TChi(?:HH|HZ|ZZ)\w*", r"higgsinos?"))
SHARES = {1: "all {} states of the table, however many the caption names", .8: "eight tenths of a table for {} states, which is eight states", .125: "an eighth of a table for {} states, drawn for one state",
          .1: "a tenth of a table for {} states, which is one state"}
CUT = "No answer for the rate from"
RATE_PAGE = "https://twiki.cern.ch/twiki/bin/view/LHCPhysics/SUSYCrossSections{energy}TeV{family}"
ARCHIVE = "https://web.archive.org/web/{day}id_/"  # a page as it stood nearest to a day
SIDE = re.compile(r"[-+−±]\s?[12]\b|\b[12]\s?(?:s\.?d|sigma|σ)|plus|minus|up$|down|dn|_[pm][12]|s(?:dn|up)\d?$|sigma|theory|Obs[PM]$|L[UD]$|\d[pm]$|[em][mp][12]", re.I)
OBJECT = re.compile(r"lepton|electron|muon|photon|\bb.?(?:tag|jet)|\btaus?\b|tagg|trigger|track|vertex|identif|isolat|reconstruct|\bobjects?\b", re.I)
RESULT = re.compile(r"accept|signal region|\bSRs?\b|\bSR[-_ ]?\d|signal (?:selection )?efficienc|efficienc\w* (?:of|for) the signal|\byields?\b|cut.?flow|(?:expected|number of|observed) (?:signal )?events|event counts?|SModelS", re.I)
HELD = re.compile(r"\d[\d.,]*\s*(?:±|\\pm|\+/-|\+-)\s*[\d.,]+|\b\d[\d.,]*\s*(?:events|[fp]b\b(?!\s*(?:-1|\^|−1|⁻)))", re.I)
# Words of a title that do not tell this analysis from others, and the short names under which physicists file a subject.
PLAIN = frozenset("""a an and any the of in with for to at from by on or between using use used via search searches measurement measurements new physics phenomena phenomenon proton proton-proton pp collisions
collision collected data final state states event events produced production pair pairs pair-produced sqrt tev gev detector cms atlas lhcb alice lhc experiment evidence beyond standard model particles particle
containing several multiple exploiting angular correlation supersymmetry supersymmetric two one three four least large variable variables all their decays decaying decay into center-of-mass centre-of-mass energy
run mass masses direct splitting splittings near boson both its same signature signatures based significant transverse momentum missing scenarios scenario simplified models top bottom quark quarks light heavy flavor flavour associated lepton leptons
jet jets full combination constraints study studies first observation""".split())
# Words of a title that name no search: "Analysis Analysis" found a course in data science, and its notebooks stood beside a calculator's claims as public sources.
GENERAL = re.compile(r"(?:analy[sz]|approach|method|techni|result|present|guide|appli|python|statisti|tools?$|toolkit|unified|implement|status|recommend|introduc|overview|review|test|low$|high$|limit|set(?:ting)?$|formula|asympto|reus|re-?interpret|packag|soft(?:ware)?$|frame)", re.I)
FILED = (("top squark", "stop"), ("bottom squark", "sbottom"), ("gluino", "gluino"), ("chargino", "ewkino"), ("neutralino", "ewkino"), ("slepton", "slepton"), ("photon", "photon"), ("higgs", "Higgs"),
         ("dark matter", "DM"), ("dijet", "dijet"), ("single lepton", "1l"), ("one lepton", "1l"), ("single-lepton", "1l"), ("two leptons", "2l"), ("dilepton", "2l"), ("supersymmetr", "SUSY"))
FIELD = re.compile(r"\bCMS|\bATLAS|\bLHC|SUSY|\bHEP\b|\bROOT\b|ntuple|looper|squark|gluino|collider|particle phys|nano ?AOD|mini ?AOD|Delphes", re.I)
TOOL = re.compile(r"lattice|CombinedLimit|CombineHarvester|cms-?sw|genproductions|delphes|nanoAOD-?tools|madgraph|pythia|geant|documentation|tutorial|homework|github\.io", re.I)  # copies of common tools
# On which events a program works. A selection of true particles is not the analysis of the experiment.
# On what a program works, by what its text calls. The first that fits counts.
LEVELS = ((r"Smeared(?:Jets|Particles|MET)|JET_SMEAR|(?:ELECTRON|MUON|PHOTON)_(?:EFF|SMEAR|RECO)|applyEfficienc", "true particles, with the efficiencies and resolutions that are written in it"),
          (r"SimpleAnalysis|AnalysisClass\.h|DefineAnalysis\s*\(|Rivet/Analysis", "true particles, without reconstruction, identification, isolation or trigger"),
          (r"CheckMATE|SampleAnalyzer|MadAnalysis|GAMBIT|HackAnalysis", "written by others for their own fast simulation of the detector"),
          (r"Delphes|ExRootAnalysis", "objects of the fast simulation Delphes"), (r"nanoAOD|edm::|\bpat::|\breco::|xAOD::|FWCore", "the experiment's own reconstructed objects"))
CONTAINS = {"object": r"identif|reconstruct", "isolation": r"isolat|\biso\b", "trigger": "trigger", "tag": r"b.?tag|tagg", "branching or filter": r"branching|\bBR\b|filter", "weights": r"weight|normali[sz]ed to|scaled to"}
# What a published number can contain, in the words of the account, and what its reader has to know of each kind. Where the source is silent about it, RAVEL says so.
WANTED = dict(efficiency=("isolation",), cutflow=("trigger", "branching or filter", "weights"), yields=("trigger", "branching or filter"), limit=("branching or filter",))
SAYS = dict(executes="the program, card or table itself", declares="a statement, no proof that it was run so", labels="a name only, look inside", follows="follows from the published limits")
FASTSIM, FULLSIM = r"\bfast(?:er)?\b[^.;]{0,40}simulat|simulat[^.;]{0,30}\bfast(?:er)?\b|fast.?sim\b|AtlFast|\bAF(?:2|3|II)\b|parametri[sz]ed (?:shower|calorimeter|response)", r"\b(?:full|detailed)\b[^.;]{0,40}simulat|full.?sim\b|geant"
KEYS = dict(xqcut=r"\bxqcut\W+([\d.]+)", qcut=r"(?<!x)qcut\W+([\d.]+)", partons=r"nJetMax\W+(\d)", shower=r"\b(CUETP8\w+|CP[25]\b|A14\w*|Monash)")  # settings that two sources of one signal can give differently
TELLING = re.compile(r"cut.?flow|signal|b.?tag|scale.?factor|(?<![a-z])sfs?(?![a-z])|yield|limit|datacard|systemat|weight", re.I)


def named(question, addresses):
    """The papers that the question names by number, then those among the sources, each once."""
    said = [next(filter(None, m)) for m in NUMBER.findall(question)]
    return list(dict.fromkeys([*said, *(m[1].split("v")[0] for a in addresses if (m := papers._ADDRESS.match(a.strip())))]))


def rows(held):
    """All that RAVEL found public for a study, of every paper (its frame)."""
    return [r for paper in ((held or {}).get("public") or {}).values() for r in paper["rows"]]


def missing(plan, held, most=6):
    """The papers that a plan names and beside which nobody has looked, the one it names most often first."""
    met = Counter(next(filter(None, m)) for m in NUMBER.findall(json.dumps(plan, ensure_ascii=False)))
    return [n for n, _ in met.most_common() if n not in held][:most]


class Hub:
    """GitHub without a sign-in: sixty calls an hour and ten searches a minute for everybody at this address. It is sparing, and remembers what cut it off."""

    def __init__(self, end):
        self.end, self.last, self.cut = end, 0., {}

    def get(self, path, **asked):
        kind = path.partition("/")[0]
        if time.time() > self.end:
            self.cut["all"] = "the time for one paper"
        if kind in self.cut or "all" in self.cut:
            return {}
        if kind == "search":
            time.sleep(max(0, self.last+6.2-time.time()))
            self.last = time.time()
        for again in (True, False):
            try:
                return json.loads(papers._get(f"https://api.github.com/{path}"+("?"+urllib.parse.urlencode(asked) if asked else ""), "application/json"))
            except urllib.error.HTTPError as err:
                if err.code not in (403, 429):
                    break
                wait = float((err.headers or {}).get("x-ratelimit-reset") or 0)-time.time()+1
                if again and 0 < wait < 65 and time.time()+wait < self.end:  # the limit of a minute
                    time.sleep(wait)
                else:
                    self.cut[kind] = "GitHub's limit of calls without a sign-in"
                    break
            except (OSError, ValueError):
                self.cut[kind] = "a request without an answer"
                break
        return {}


EMPTY = "4b825dc642cb6eb9a060e54bf8d69288fbee4904"  # Git's own name for an empty folder


class Repository:
    """The names of the files of a public repository as it stood at a date, and single files of it. No sign-in, and no file is fetched before it is asked for."""

    def __init__(self, address, folder, until=None):
        self.at, self.folder = address, folder
        self.git("clone", "-q", "--filter=blob:none", "--no-checkout", *(() if until else ("--depth", "1")), address, str(folder), inside=False)
        self.state = self.git("rev-list", "-1", *([f"--before={until}T23:59:59"] if until else []), "HEAD").strip()
        if not self.state:  # begun after the paper: its first state is the nearest
            self.state = self.git("rev-list", "--max-parents=0", "HEAD").split()[-1]
        self.date = self.git("show", "-s", "--format=%cs", self.state).strip()
        self.files = self.git("ls-tree", "-r", "--name-only", self.state).split("\n")[:-1]

    def git(self, *args, inside=True, raw=False):
        # The person's own settings and sign-ins stay out of it.
        env = {**os.environ, "GIT_TERMINAL_PROMPT": "0", "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull}
        try:
            done = subprocess.run(["git", *(("-C", str(self.folder)) if inside else ()), *args], capture_output=True, timeout=120, env=env)
        except subprocess.TimeoutExpired:
            raise OSError(f"{self.at}: no answer in two minutes") from None
        if done.returncode:
            raise OSError(f"{self.at}: {done.stderr.decode(errors='replace').strip()[-200:]}")
        return done.stdout if raw else done.stdout.decode(errors="replace")

    def show(self, file):
        return self.git("show", f"{self.state}:{file}", raw=True)

    def texts(self, files):
        """The content of many files. A checkout of single files asks for them one by one. A count of their lines, against an empty folder, asks for all at once, with an old Git too."""
        for n in range(0, len(files), 400):
            self.git("diff-tree", "-r", "--numstat", EMPTY, self.state, "--", *files[n:n+400])
            self.git("checkout", "-q", self.state, "--", *files[n:n+400])
        found = {f: self.folder/f for f in files}
        return {f: at.read_text(errors="replace") for f, at in found.items() if at.is_file() and not at.is_symlink() and at.stat().st_size <= FILE}

    def link(self, file):
        base = self.at.removesuffix(".git")
        return f"{base.replace('github.com', 'raw.githubusercontent.com')}/{self.state}/{file}" if "github.com" in base else f"{base}/-/raw/{self.state}/{file}"


def topics(title):
    """The words under which a repository of this analysis may be filed, the most telling first."""
    text = re.sub(r"\bM\s?_?\s?T\s?2\b", "MT2", re.sub(r"_\s*", "", papers._readable(title)))
    own = [w for w in re.findall(r"[A-Za-z][\w-]{2,}", text) if w.lower() not in PLAIN and not GENERAL.match(w) and not any(w.lower().rstrip("s") in long for long, _ in FILED)]
    return list(dict.fromkeys(sorted(own, key=lambda w: not re.search(r"\d|[A-Z]{2}", w))[:2]+[short for long, short in FILED if long in text.lower()]))


def theses(found):
    """Theses that cite the paper, those first that share its words, its experiment and its years. A thesis often says what the paper leaves out."""
    split = lambda title: {w.lower() for w in re.findall(r"[\w-]{3,}", papers._readable(title))}-PLAIN
    words, year = split(found["title"]), int(found["date"][:4])
    rows = [t for t in papers.inspire(f"refersto:recid:{found['record']} and tc t", 100, "titles.title,authors.full_name,earliest_date,urls.value,documents,control_number") if t.get("authors")]

    def near(t):
        title = t["titles"][0]["title"]
        return 2*len(words & split(title))+2*bool(re.search(found["group"].split("/")[0] or "$^", title))-abs(int(t.get("earliest_date", "1990")[:4])-year)
    rows.sort(key=near, reverse=True)
    pdf = lambda t: next((d["url"] for d in t.get("documents", []) if d.get("fulltext")), "")
    return len(rows), [dict(kind="thesis", what=f"{papers._readable(t['titles'][0]['title'])[:160]} ({t['authors'][0]['full_name']}, {t.get('earliest_date', '')[:7]})", author=t["authors"][0]["full_name"], same=len(words & split(t["titles"][0]["title"])),
                            at=pdf(t) or ([u["value"] for u in t.get("urls", [])] or [f"https://inspirehep.net/literature/{t['control_number']}"])[0]) for t in rows[:5]]


def candidates(found, people, linked, hub, said):
    """Repositories that may hold the analysis: by the words of the title, then the forks of what is found, and what else belongs to whoever forked it, worked on it or wrote a thesis."""
    year, seen, known, seeds, words = int(found["date"][:4]), {}, {}, [], topics(found["title"])
    about = lambda r: f"{r['full_name']} {r.get('description') or ''}"
    foreign = "|".join({"CMS", "ATLAS", "LHCb", "ALICE", "heavy.?ion"}-{*found["group"].split("/")})
    fits = lambda r: int((r.get("created_at") or "2100")[:4]) <= year+1 and int((r.get("pushed_at") or "1990")[:4]) >= year-1 and not TOOL.search(about(r)) \
        and (not re.search(rf"(?<![A-Za-z])(?:{foreign})(?![a-z])", about(r)) or bool(re.search(found["group"].split("/")[0] or "$^", about(r))))

    def note(r, why):
        if fits(r):
            seen.setdefault(r["full_name"], dict(why=why, about=(r.get("description") or "")[:80], changed=r["pushed_at"][:10]))
    if linked:
        seeds += hub.get("search/repositories", q=" ".join(f"repo:{name}" for name in linked[:5])+" fork:true").get("items", [])
        known |= {name.split("/")[0]: f"owns {name}" for name in linked}
    for w in words[:4]:
        asked = f"{w} Analysis" if w != "SUSY" else f"SUSY {found['group'].split('/')[0]} Analysis"
        d = hub.get("search/repositories", q=asked, per_page=20)
        hits = [r for r in d.get("items", []) if fits(r) and (FIELD.search(about(r)) or found["group"] and re.search(re.escape(w), r["name"]) and re.search("analy|loop|search", r["name"], re.I)
                                                             and (r.get("language") or "C++") in ("C++", "C", "Python", "Jupyter Notebook", "TeX"))]
        said.append(f"GitHub, repositories with '{asked}': {d.get('total_count', 0)}, of this field and these years {len(hits)}")
        for r in hits[:5]:
            note(r, f"found with '{asked}'")
        seeds += hits[:2]
    for who in people[:4]:
        last, _, first = who.partition(", ")
        name = f"{first.split()[0] if first else ''} {last}".strip()
        logins = [x["login"] for x in hub.get("search/users", q=f'"{name}" in:name', per_page=5).get("items", [])]
        said.append(f"GitHub, accounts of '{name}': {len(logins)}")
        for u in logins[:3]:
            known.setdefault(u, "has the name of the author of a thesis")
    for r in seeds[:3]:
        for what in ("forks", "contributors"):
            for x in hub.get(f"repos/{r['full_name']}/{what}?per_page=30") or ():
                if what == "forks":
                    note(x, f"fork of {r['full_name']}")
                known.setdefault((x.get("owner") or x)["login"], f"{'forked' if what == 'forks' else 'worked on'} {r['full_name']}")
    for n in range(0, min(len(known), 24), 8):  # everybody's repositories of these years, eight people in one question
        for r in hub.get("search/repositories", q=" ".join(f"user:{u}" for u in [*known][n:n+8])+f" fork:true pushed:>={year-1}-01-01 created:<={year+1}-12-31", sort="updated", per_page=100).get("items", []):
            if not r.get("fork") or FIELD.search(about(r)):
                note(r, f"belongs to somebody who {known.get(r['full_name'].split('/')[0], 'worked on it')}")
    said.append(f"GitHub: {len(known)} people who own, forked or worked on these, or wrote a thesis, and their {len(seen)} repositories of these years")
    said += [f"The search on GitHub was cut off by {why}{'' if kind in ('all', 'search') else ', so the forks and the people who worked on a program are missing'}" for kind, why in hub.cut.items()]

    def near(item):
        name, r = item
        words_ = f"{name} {r['about']}"
        return 2*sum(bool(re.search(re.escape(w), words_, re.I)) for w in words)+bool(re.search("analy|thesis|susy|loop|plot|limit|combine", words_, re.I))+bool(FIELD.search(words_)) \
            + (r["why"][:5] in ("found", "fork "))+4*(" owns " in r["why"])+(abs(int(r["changed"][:4])-year) <= 1)
    return [(name, r) for name, r in sorted(seen.items(), key=near, reverse=True) if near((name, r)) > 2 and name not in linked]


def dated(state, paper):
    return f"as it stood on {state}, the paper is of {paper}" if state <= paper else f"begun on {state}, after the paper of {paper}: it can differ from the program behind the tables"


def packed(data, name):
    """The program files of an archive, or the file itself: name and content."""
    fits = lambda n, size: size <= FILE and PROGRAM.search(n) and not Path(n).name.startswith(".")
    if data[:2] in (b"\x1f\x8b", b"BZ") or data[257:262] == b"ustar":
        with tarfile.open(fileobj=io.BytesIO(data)) as tar:
            return {Path(m.name).name: tar.extractfile(m).read() for m in tar if m.isfile() and fits(m.name, m.size)}
    if data[:2] == b"PK":
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            return {Path(i.filename).name: z.read(i) for i in z.infolist() if fits(i.filename, i.file_size)}
    return {name: data} if len(data) <= FILE and not data[:200].lstrip().lower().startswith((b"<!doctype html", b"<html")) else {}


def programs(found, folder, hosts, limit):
    """The authors' own programs, laid out file by file where they are few. Those in a repository as they stood when the paper came out."""
    linked = []
    for n, row in enumerate(r for r in found["rows"] if r["kind"] == "code" and r["at"]):
        try:
            papers.locate(row["at"], hosts)
            if (m := re.match(rf"(https://{FORGE}/[\w./-]+?)(?:/-)?/(?:tree|blob)/(\S+/)?([^/]+)$", row["at"])) and PROGRAM.search(m[3]):  # one file, as it stands today
                row.update(dated="as it stands today, which can be later than the paper",
                           content={m[3]: papers._get(f"{m[1].replace('github.com', 'raw.githubusercontent.com')}{'' if 'github.com' in m[1] else '/-/raw'}/{m[2] or ''}{m[3]}", limit=limit)})
            elif m := re.match(rf"https://({FORGE})/([\w.-]+/[\w./-]*?[\w.-]+?)(?:\.git)?/?(?:(?:/-)?/(?:tree|blob)/.*)?$", row["at"]):
                r = Repository(f"https://{m[1]}/{m[2]}.git", folder/f"code{n}", found["date"])
                wanted = [f for f in r.files if PROGRAM.search(f) and not re.search(r"(?i)licen[cs]e|(^|/)\.", f)]
                row.update(state=f"{r.state[:10]} of {r.date}", dated=dated(r.date, found["date"]), count=len(r.files), content={Path(f).name: r.show(f) for f in wanted} if len(wanted) <= KEPT else {})
                linked += [m[2]]*(m[1] == "github.com" and not re.search(r"\[[\w ]+\]$", row["what"]))  # HEPData marks the programs of others by their framework
            else:
                name = urllib.parse.unquote(urllib.parse.urlparse(row["at"]).path.rstrip("/").rsplit("/", 1)[-1]) or "code"
                data = papers._get(row["at"], limit=limit)
                files = packed(data, name if PROGRAM.search(name) else name+".txt")
                row.update(dated=f"attached to version {found['version']} of the HEPData record" if "hepdata" in row["at"] else "from the page of the analysis", content=files if len(files) <= KEPT else {name: data})
        except (OSError, ValueError, EOFError, tarfile.TarError, zipfile.BadZipFile, subprocess.SubprocessError) as err:
            row["open"] = f"It {UNOPENED} ({str(err)[:120]}). Read it by hand"
        seen = " ".join([row["what"], row["at"], *(f"{n} {data[:20000].decode(errors='replace')}" for n, data in row.get("content", {}).items())])
        row.update(says="executes", level=next((words for form, words in LEVELS if re.search(form, seen, re.I)), ""))
        if not row["level"] and not row.get("open"):
            row["open"] = "Nothing says whether it works on true particles or on reconstructed objects. See what it reads"
    return linked


def explained(address, code):
    """A page of efficiencies, section by section: what its numbers contain, in its own words, the line that names this analysis, and the files there."""
    page = re.sub(r"<!--.*?-->|<(script|style|nav)\b.*?</\1>", "", papers._get(address).decode("utf-8", "replace"), flags=re.S | re.I)
    part = lambda title: dict(title=title, said=[], own=[], files=[], any=[])
    parts = [part("")]
    for block in re.split(r"(?=<(?:h\d|li|p|tr|br|div|hr)\b)", page, flags=re.I):
        words = " ".join(html.unescape(re.sub(r"<[^>]+>", " ", block)).split())
        files = [urllib.parse.urljoin(address, html.unescape(x)) for x in re.findall(r"""href\s*=\s*["']?([^"'\s>]+\.(?:root|txt|csv|json))["'\s>]""", block, re.I)]
        if re.match(r"<h\d", block, re.I):
            parts.append(part(words))
        elif "?filename=" in block:  # the list of everything attached to the page
            continue
        elif code and code in words:
            parts[-1]["own"].append(words)
            parts[-1]["files"] += files
        elif not CODE.search(words):
            parts[-1]["any"] += files
            if re.search("efficienc", words, re.I) and len(words) > 40:
                parts[-1]["said"].append(words)
    parts = [p for p in parts if p["said"]]
    return [dict(what=(f"{'; '.join(p['own'])}. " if p["own"] else "This analysis is not named there. " if CODE.search(page) else "")+f"{p['title']}: {' '.join(p['said'])}", files=(p["files"] or p["any"])[:6])
            for p in [p for p in parts if p["own"]] or parts]


def small(address, name):
    try:
        return re.sub(r"[^\w.-]", "-", name), papers._get(address, limit=2_000_000)
    except (OSError, ValueError):
        return None


def inside(kind, words):
    """What a published number contains already, in its publisher's words, and what they leave unsaid that its reader has to know."""
    without = r"(?:without|exclud\w+|except|not (?:contain|includ)\w*)"
    told = {k: [s for s in re.split(r"(?<=[.;|])\s", words) if re.search(form, s, re.I)] for k, form in CONTAINS.items()}
    holds = [k for k, form in CONTAINS.items() if any(not re.search(rf"{without}[^.;]{{0,60}}(?:{form})|(?:{form})[^.;]{{0,60}}(?:not (?:contain|includ)|exclud)", s, re.I) for s in told[k])]
    silent = [k for k in WANTED.get(kind, ()) if not told[k]]
    return holds, f"Its source does not say whether it contains: {', '.join(silent)}" if silent else ""


def efficiencies(found):
    """Each efficiency of an object: what it contains already, for which events it was measured, in the publisher's words, and its map in the study. The efficiency of a whole selection is a result."""
    out, code = [], next((x[0] for n in found["numbers"] if (x := CODE.search(n))), "")
    for row in found["rows"]:
        if row["kind"] != "efficiency":
            out.append(row)
            continue
        file, parts = re.search(r"\.(?:root|txt|csv|json)$", row["at"]), []
        if row["at"] and not file and not RESULT.search(row["what"]) and not re.search(r"\.(?:pdf|png|tar|t?gz|zip|C|py)$", row["at"]):
            try:
                parts = explained(row["at"], code)
            except (OSError, ValueError) as err:
                row["open"] = f"It {UNOPENED} ({str(err)[:120]}). Read it by hand"
        for p in parts or [dict(what=row["what"], files=[row["at"]] if file else [])]:
            of_all = RESULT.search(p["what"]) and not re.match(r"[^.:]*\b(?:object|lepton|electron|muon|photon|b.?tag\w*|tau|jet|trigger|tagg\w*) (?:\w+ )?efficienc", p["what"], re.I)
            holds, silent = inside("efficiency", p["what"])
            if {*holds}-{"branching or filter", "weights"} and OBJECT.search(p["what"]) and re.search("efficienc|scale factor|rate", p["what"], re.I) and not of_all:
                where = re.search(r"[^.;]*\b(?:simulat\w+|data|events?|samples?|Drell|t\\bar|ttbar|Z|W)\b[^.;]*", p["what"])
                out.append(dict(row, what=p["what"], contains=holds, measured_for=where[0].strip()[:200] if where else "not said there", says="declares", dated="as the page stands today",
                                open="; ".join(filter(None, (row.get("open"), silent if "object" in holds else ""))), content=dict(filter(None, (small(at, at.rsplit("/", 1)[-1]) for at in p["files"])))))
            else:
                out.append(dict(row, kind="yields"))
    found["rows"] = out


def listed(name, data, known=None):
    """The settings that decide a sample, under the generator's own names, each with its value, file and line, so that they stand line by line beside what this study runs: process, matching, tune, decays that are open.
    What the file sets under a condition carries the condition: a filter of some samples was read as one of all. known holds the plain numbers that the files before this one have set."""
    out, parent, own, blocks, quoted, opened, made = {}, ("", 0), {}, [], False, set(), {}
    known = {} if known is None else known
    number = lambda x: known.get(x, own.get(x))

    def holds(condition):
        """Whether a condition on a plain number is met. Any other stays as it is written."""
        m = re.fullmatch(r"(\w+)\s*([<>]=?|==|!=)\s*(-?[\d.]+)", condition)
        if not m or number(m[1]) is None:
            return condition
        a, b = float(number(m[1])), float(m[3])
        return a == b and "=" in m[2] and m[2] != "!=" or a < b and m[2] in ("<", "<=", "!=") or a > b and m[2] in (">", ">=", "!=")

    def put(key, value, n):
        value, met = " ".join(value.replace("'", " ").replace('"', " ").split()).strip(" ,;"), [holds(c) for _, c in blocks if c]
        value = number(value) or value
        if value in ("", "None", "-1", key.rpartition(".")[2]) or not all(met):
            return
        value = "%" if re.search("cut|durham", key, re.I) and re.match(r"[a-z]\w*[.(]", value) else value
        here = out.setdefault(key, {})
        if len(here) < 12:
            only = " and ".join(c[:90] for c in met if c is not True)
            here.setdefault("worked out in this file" if value.startswith("%") else value[:160]+f" (only if {only})"*bool(only), n)
    for n, line in enumerate(data.decode(errors="replace").splitlines(), 1):
        bare = line.strip()
        if bare and not quoted and not bare.startswith("#"):
            depth, last = len(line)-len(line.lstrip()), ""
            while blocks and blocks[-1][0] >= depth:
                last = blocks.pop()[1]
            if m := re.match(r"(if|elif|else|for|while|def|try|except|with)\b\s*(.*?)\s*:\s*(?:#.*)?$", bare):
                blocks.append((depth, m[2] if m[1] in ("if", "elif") else f"not ({last})" if m[1] == "else" and last else ""))
            elif not blocks and (m := re.fullmatch(r"(\w+)\s*=\s*(-?\d[\d.]*)\s*(?:#.*)?", bare)):
                own[m[1]] = m[2]
        quoted ^= (line.count("'''")+line.count('"""')) % 2 == 1
        line = re.sub(r"(['\"])\s*\+\s*str\((\w+)\)", lambda m: (number(m[2]) or f"{m[2]} (worked out by the program)")+m[1], line)  # "nJetMax = "+str(njets)
        if m := DECAY.match(line):
            if m[1]:
                parent = (re.sub(r"\s*decays?$", "", line.partition("#")[2].strip()) or m[1], float(m[2]), max(0, abs(int(m[1]))-1000000) % 1000000)
            elif float(m[3]) and parent[1]:
                opened |= {parent[2]}-{0}
                put(f"decay of {parent[0]}", f"{float(m[3]):g} to {' '.join(m[5].split())}", n)
        elif SETTING.search(line) and len(line) < 300 and not line.lstrip().startswith(("#", "//")):
            line = re.split(r"\s[#!]", line.strip().strip("',\""))[0]
            if m := re.match(r"(import model|generate|add process|define \w+)\s+=?\s*(.+)", line):
                if ">" in m[2]:
                    made.update({i: (m[2], n) for x in re.split(r"[@$/,(]", m[2].partition(">")[2])[0].split() for name, ids in SPARTICLES if re.fullmatch(rf"{name}~?", x) for i in ids})
                put({"import model": "model", "generate": "process", "add process": "process"}.get(m[1], m[1]), m[2], n)
            elif m := re.match(r"['\"]?([\w.+-]+)['\"]?\s*=\s*([a-z]\w+)\s*$", line):  # a run card: the value stands first
                put(m[2], m[1], n)
            elif m := re.search(r"\b(pdlabel|lhaid|xqcut|ickkw|ktdurham)['\"]\s*(?::|\]\s*=)\s*([^,}]+)", line):
                put(m[1], m[2], n)
            elif m := re.search(r"Pythia8?(C[UP]\w+?)Settings", line):
                put("tune", m[1], n)
            elif pairs := re.findall(r"(\w+:[\w:]+)\s*=\s*([^'\",\]]+)", line):
                for key, value in pairs:
                    put(key, value, n)
            elif m := re.match(r"([\w.]+)\s*\+?=\s*(?:cms\.[\w.]+\()?(.+)", line):
                put(m[1], m[2].rstrip(")") if "cms." in line else m[2], n)
            elif not re.match(r"(?:from|import|print|if|elif|for|def|return)\b|(\w+)['\"]?\s*:\s*\1\b", line):
                put("also", line, n)
    for key, value in own.items():
        known.setdefault(key, value)
    if made and opened and not made.keys() & opened:  # lists of masses and decays are passed on with the header of another sample
        first, n = next(iter(made.values()))
        out = {k: v for k, v in out.items() if k.startswith("decay of ")} | {"header": {f"it names {first}, but what that makes does not decay in this file: the header looks like that of another sample, and nothing of it is listed": n}}
    if "process" in out:  # a card defines more groups of particles than its process names
        out = {k: v for k, v in out.items() if not k.startswith("define ") or k[7:] in re.findall(r"[\w+~-]+", " ".join(out["process"]))}
    order = ("model|process", "qcut|jetmax|njets|ickkw|merging|ktdurham|durham", "tune|spin|filt", "decay")
    rank = lambda key: next((i for i, x in enumerate(order) if re.search(x, key, re.I)), len(order))
    return [dict(name=key, value=" | ".join(here), at=f"{name}:{','.join(map(str, here.values()))}") for key, here in sorted(out.items(), key=lambda x: rank(x[0]))][:200]


def model(group, words):
    """The experiment's short name of a signal that a caption describes."""
    return next((m[1 if group == "CMS" else 2] for m in MODELS if re.search(m[0], papers._readable(words), re.I)), "") if group in ("CMS", "ATLAS") else ""


def settings(found, text, folder, hosts, end, said):
    """How the experiment made its signal: process, extra jets and matching, decay tables, shower. Found by the signal's name in the experiment's own public records."""
    group, rows = found["group"].split("/")[0], []
    names = [re.sub(r"_(?:\d|(?i:limits?|obs|exp|sr|grid|slha)).*$", "", n) for n in re.findall(SIGNAL.get(group, "$^"), text)]
    names, behind = sorted(set(names), key=lambda n: (-names.count(n), n))[:6], {}
    if not names and group in ("CMS", "ATLAS"):  # the paper describes its signals in words
        limits = [*(r["what"] for r in found["rows"] if r["kind"] == "limit"), *(f"{n} {a}" for n, a in found["tables"] if "limit" in (papers._kind(n), papers._kind(a)))]
        about = [papers._readable(x) for x in (*limits, f"{found['title']}. {found['abstract']}")]
        names = list(dict.fromkeys(n for x in about[:-1] if (n := model(group, x))))[:6] or [n for n in [model(group, about[-1])] if n]
        # Other models carry capital letters or stand before the word model.
        names = names or [w for w in dict.fromkeys(re.findall(r"(?<![A-Za-z0-9])(?!CMS|ATLAS|LHC|QCD|SUSY|BSM|SM\b|CL\b|TeV|GeV)[A-Z]{2,5}(?![A-Za-z0-9])", about[-1])
                                                      + [w.capitalize() for w in re.findall(r"\b([a-z]{5,12}) (?:supersymmetry |SUSY )?models?\b", about[-1]) if w not in PLAIN | {"these", "other", "signal"}])][:3]
        behind = {n: next((x for x in about if model(group, x) == n), found["title"]) for n in names}
    guess = lambda name: dict(open=f"The paper names no sample. {name} follows from its words \"{behind[name][:120].strip()}\": decide whether that is your signal") if name in behind else {}
    for name in names if group == "CMS" else ():
        if time.time() > end:
            break
        try:
            d = json.loads(papers._get("https://opendata.cern.ch/api/records/?"+urllib.parse.urlencode(dict(q=f"title:*{name}*", size=100)), "application/json"))["hits"]
        except (OSError, ValueError, KeyError) as err:
            said.append(f"CERN Open Data did not answer for {name}: {str(err)[:80]}")
            continue
        said.append(f"CERN Open Data, simulated datasets with {name} in their name: {d.get('total', 0)}")
        sets = {}
        for h in d.get("hits", []):
            kind = re.sub(r"_(?:Tune|\d+(?:p\d)?TeV).*", "", (h["metadata"]["title"].split("/")+[""])[1])
            sets.setdefault(re.sub(r"[_-][A-Za-z]{0,9}-?\d[\dp.]*(?:to-?\d+)?(?=[_-]|$)", "", kind), []).append(h["metadata"])
        if best := next((k for k in sets if re.search(rf"(?<![A-Za-z0-9]){name}(?![A-Za-z0-9])", k)), None):
            meta = sets[best][0]
            files = [(c["title"].rpartition(":")[2].strip().replace(" ", "-"), urllib.parse.urljoin("https://opendata.cern.ch", c["url"])) for x in (meta.get("methodology") or {}).get("steps", [])
                     for c in x.get("configuration_files", []) if c.get("url") and re.search("generator|hadroni", c.get("title", ""), re.I)]
            rows.append(dict(guess(name), kind="generator", signal=name, says="executes", dated="recorded with the dataset itself", processed=(meta["title"].split("/")+[""])[2], what=f"CMS, dataset {meta['title'].split('/')[1]} with {(meta.get('distribution') or {}).get('number_events') or 'an unknown number of'} simulated events, one of {len(sets[best])} of this signal, for the masses in its name", at=f"https://opendata.cern.ch/record/{meta['recid']}",
                             content=dict(filter(None, (small(at, f"{name}-{title}{'' if '.' in title else '.txt'}") for title, at in files[:4])))))
        elif sets:
            rows.append(dict(guess(name), kind="generator", signal=name, says="labels", dated="recorded with the datasets themselves", what=f"CMS, datasets with {name} in their name, each with its cards and its shower settings: "+", ".join(f"{k} ({len(v)})" for k, v in list(sets.items())[:12]),
                             at=f"https://opendata.cern.ch/api/records/?q=title:*{name}*&size=100"))
    for n, place in enumerate(SETTINGS.get(group, ())):
        try:
            papers.locate(place, hosts)
            if time.time() > end:
                raise OSError("no time left for it")
            r = Repository(place, folder/f"made{n}")
        except (OSError, ValueError, subprocess.SubprocessError) as err:
            said.append(f"{place.removesuffix('.git')}: {str(err)[:100]}")
            continue
        met = []
        for name in names:
            own = [f for f in r.files if any(re.fullmatch(rf"(?i)(?:.*[_.-])?{re.escape(name)}(?:[_.-].*)?", part) for part in Path(f).parts)]
            rest = lambda f: len(re.split(re.escape(name), Path(f).name, flags=re.I)[-1])  # what follows the signal's name makes the variant
            own.sort(key=lambda f: (bool((odd := re.search(SPECIAL, Path(f).name)) and not re.search(SPECIAL, f"{found['title']} {found['abstract']}")), not re.search(r"fragment|Control", f), not re.search(r"slha|banner|param_card|customizecards|proc_card|\.py$", f), rest(f), len(Path(f).name), len(f)))
            if own:
                met.append(name)
                full, kinds, beyond = {}, set(), []
                for f in own[:6]:
                    data = r.show(f)
                    if len(data) <= 300 and (other := re.search(rb"include\s*\(\s*['\"]([\w./-]+)", data)):  # many only name another file
                        f = min((g for g in r.files if g.endswith("/"+Path(other[1].decode()).name)), key=lambda g: (Path(g).parent != Path(f).parent, len(g)), default=f)
                        data = r.show(f)
                    kind = "fragment" if re.search("fragment|Control|jobOptions", f) else "card"
                    if kind not in kinds and len(data) > 300:
                        kinds.add(kind)
                        full[f] = data
                for f, data in list(full.items()):  # what this file reads in every case: the settings that all signals share, and the cards of the package that made its events
                    kind = re.search(rb"(?m)^process\s*=\s*['\"](\w+)", data)  # SMS-%s: the file fills this in
                    pack = [x.replace(b"%s", kind[1] if kind else b"...")+end for x in dict.fromkeys(re.findall(rb"gridpacks/[^'\"\s]*/([^/'\"\s]+?)_(?:m[A-Z]|slc|tarball)", data)) for end in (b"_proc_card.dat", b"_run_card.dat")]
                    for other in re.findall(rb"(?m)^include\s*\(\s*['\"]([\w./-]+)", data)+pack:
                        g = min((g for g in r.files if g.endswith("/"+Path(other.decode()).name)), key=lambda g: (Path(g).parent != Path(f).parent, len(g)), default="")
                        if not g:
                            beyond.append(other.decode())
                        elif g not in full and len(full) < 5 and listed("", more := r.show(g)):
                            full[g] = more
                here = next(iter(full), own[0])
                since = began(place, here)
                sample = next(filter(None, (re.search(rf"\.([A-Za-z0-9]+)_([A-Za-z0-9]+)_{re.escape(name)}", Path(f).name) for f in own)), None)
                left = [*guess(name).values(), *([f"The file also reads {', '.join(dict.fromkeys(beyond))}, which is not in this project: what that sets is not listed here"] if beyond else [])]
                rows.append(dict(kind="generator", signal=name, open=". ".join(left), says="declares", since=since, sample=sample and (sample[1], sample[2], sample.string), dated=f"kept by the experiment for this signal, {f'there since {since}' if since else f'state of {r.date}'}"+(f", after the paper of {found['date'][:10]}: its sample came from an earlier one" if since > found["date"][:10] else "; the sample of the paper can come from an earlier one"*(not since)),
                                 what=f"{group}, {len(own)} files for {name}, such as {', '.join([*dict.fromkeys([*full, *own])][:2])}", at=r.link(here),
                                 content={re.sub(r"[^\w.-]", "-", Path(f).name if name in Path(f).name else f"{name}-{Path(f).name}"): data for f, data in full.items()}))
        said.append(f"{place.removesuffix('.git')}: {len(r.files)} files, with settings for {', '.join(met) or 'none'} of {', '.join(names) or 'no name of a signal'}")
    return sorted(rows, key=lambda r: r.get("since", "") > found["date"][:10])


def began(place, file):
    """The day a file came into a public project, where the site tells it without a sign-in: a file from after the paper did not make its sample."""
    if "gitlab.cern.ch" not in place:
        return ""
    project = urllib.parse.quote(urllib.parse.urlparse(place).path.strip("/").removesuffix(".git"), safe="")
    with suppress(OSError, ValueError, KeyError, IndexError):
        return min(c["committed_date"][:10] for c in json.loads(papers._get(f"https://gitlab.cern.ch/api/v4/projects/{project}/repository/commits?per_page=100&path={urllib.parse.quote(file)}", "application/json")))
    return ""


def simulated(found, text, rows):
    """Whether the experiment passed its signal through its fast or its full simulation: a factor of the detector step depends on it. From the half of the paper's sentence that names the signal, since the
    other half is often about the background, and from the names of its samples. A sentence that can be read in two ways is quoted and not decided."""
    ours = r"\bsignals?\b(?! region)|simplified.model|\bSUSY|supersymmetr|new.physics|\bBSM"
    every = r"\ball\b(?![^.;,]{0,30}\b(?:SM|standard|background))[^.;,]{0,40}\b(?:samples|processes|events)"
    named, general, unclear, other, held = {}, {}, "", "", "differ|consisten|compar|correct|respect|validat|verif|agree"  # words with which one is held against the other
    plain = re.sub(r"% (?:End of text|The next lines)[^%]{0,120}?input file", " ", re.sub(r"\s+", " ", papers._readable(text)))
    for s in re.split(r"(?<=[.;])\s+(?=[A-Z])", re.sub(r"\b(?:par|(?:sub)*section|figure|table|center) (?=[A-Z])", "", plain)):
        if len(s) > 700 or re.search("&|delphes", s, re.I) or not re.search(f"{FASTSIM}|{FULLSIM}", s, re.I):
            continue
        for part in re.split(r"[,;]?\s*\b(?:while|whereas|but|although)\b", s, flags=re.I):
            if apart := re.search(r"\bexce\w+ (?:of|for) (?:the )?(?:\w+ )?signal (?:samples|events)\b(?! in| with| where| that)", part, re.I):  # all but the signal
                part = part[apart.start():]
            fast, full = (re.search(form, part, re.I) for form in (FASTSIM, FULLSIM))
            if not (fast or full) or not re.search(f"{ours}|{every}", part, re.I):
                other = s if fast and not re.search(FASTSIM, other, re.I) else other or s*bool(full)
            elif re.search(r"previous|formerly|replac|instead|remaining", part) or fast and full and not apart and (re.search(r"\bor\b|\bexception|\bexcept\b", part) or
                                                                         re.search("differ", part, re.I) and not re.search(r"fast[^,;]{0,60}\bused (?:for|in) (?:the )?(?:\w+ )?signal", part, re.I)):
                unclear = unclear or s
            elif fast or not re.search(held, part, re.I):  # a fast one leaves the rest of the detector to Geant4
                met = named if re.search(ours, part, re.I) else general
                met.setdefault("fast" if fast else "full", s)
                if fast and any(re.search(FULLSIM, x, re.I) and not re.search(FASTSIM, x, re.I) and re.search(ours, x, re.I) and not re.search(f"{held}|background", x, re.I) for x in part.split(", ")):  # one model so, another so
                    met.setdefault("full", s)
    met, paper = named or ({} if unclear else general), f"https://arxiv.org/abs/{found['arxiv']}"
    if list(met) == ["full"] and re.search(FASTSIM, other, re.I):  # one signal so, and somewhere else the paper speaks of a fast one
        met, unclear = {}, f"{met['full']} ... {other}"
    if not met and not unclear and re.search(FASTSIM, other, re.I):  # a fast one is in the paper, and no sentence says for which events
        unclear = other
    kind = "fast for some samples, full for others" if len(met) > 1 else next(iter(met), "not settled" if unclear else "not said")
    out = [dict(simulation=kind, what=f'{kind}. The paper: "{cut(" ... ".join(dict.fromkeys(met.values())), 900)}"', says="declares", at=paper)] if met else []
    quote = f'not settled. Read the sentence of the paper: "{unclear}"' if unclear else "not said for the signal in the paper"+f'. The paper says only: "{other}"'*bool(other)
    out = out or [dict(simulation=kind, at=paper, what=quote)]
    for name, at in {re.sub(r"_mcRun.*|-v\d+$", "", r["processed"]): r["at"] for r in rows if r.get("processed")}.items():
        out.append(dict(simulation=kind, sample=True, what=f"a public sample of this name was made with the {'fast' if 'Fast' in name else 'full'} simulation and need not be the paper's: {name}", says="labels", at=at))
    return [dict(r, kind="simulation", what=r["what"] if r.pop("sample", 0) else "Detector simulation of the signal: "+r["what"]) for r in out]


def made(words, reactions=()):
    """What was made in pairs for a map of limits, from the map's own words only: the reaction on record, the short name of the model, the caption. All that speak of it have to name the same."""
    every = set()
    for r in reactions:  # P P --> GLUINO GLUINO --> ... Only what the protons make
        if re.match(r"(?i)\s*p\s*p\s*(?:--?>|→)", r):
            first = re.sub(r"(TOP|BOTTOM)[ _]SQUARK", "STOP", re.split("--?>|→", r)[1].upper())
            every |= {n for n, m in enumerate(MADE) if re.search(rf"\b(?:{m[3]})", first)}
    every |= {n for n, m in enumerate(MADE) if re.search(rf"(?<![A-Za-z0-9])(?:{m[4]})(?![A-Za-z0-9])", words)}
    said, met = papers._readable(words), set()
    for n, m in enumerate(MADE):
        own = re.sub(r"(?i)(?:top|bottom|charm) squarks?|stops?\b|sbottoms?", " ", said) if n == 2 else said
        if re.search(rf"(?<![A-Za-z])(?:{m[5]})(?: |-|–|−)?(?:pairs?|pair[ -]production|{m[5]}|production|anti\w+)\b|\bpairs? of (?:[\w-]+ ){{0,3}}(?:{m[5]})(?![A-Za-z])|pair[ -]produced (?:[\w-]+ ){{0,2}}(?:{m[5]})(?![A-Za-z])|production of (?:[\w-]+ ){{0,3}}(?:{m[5]})(?![A-Za-z])", own, re.I):
            met.add(n)
    if re.search(r"gluinos?\W{1,3}(?:light |top |bottom )?squarks?\W", said, re.I):  # both together, whatever else is said
        return None
    if re.search(r"gluino\W{0,3}mediated", said, re.I):  # gluino-mediated top squark production
        met = {0}
    every |= met-({4} if 5 in met else set())
    return MADE[every.pop()] if len(every) == 1 else None


def once(address, folder):
    """A page or an archive of the web as a file, fetched once for the whole installation, or for this look-up if nobody may write there."""
    file = store()/"pages"/hashlib.sha256(address.encode()).hexdigest()[:20]
    with suppress(OSError):
        if file.is_file() and time.time()-file.stat().st_mtime < 30*86400:
            return file
    data = papers._get(address)
    for file in (file, folder/file.name):
        with suppress(OSError):
            file.parent.mkdir(parents=True, exist_ok=True)
            new = file.with_suffix(f".{os.getpid()}")
            new.write_bytes(data)
            return new.replace(file)
    raise OSError(f"no place to keep {address}")


def published(energy, family, day, folder, said):
    """The tables of one page of the LHC cross section group, in pb: as the page stood nearest to the middle of a paper's year, and as it stands."""
    out, page = {}, RATE_PAGE.format(energy=energy, family=family)  # (page, edition, title) -> rates in pb, and the number of states they count
    for address in (ARCHIVE.format(day=f"{day[:4]}0701")+page, page):
        try:
            file = once(address, folder)
        except OSError as err:
            said.append(f"{address}: {str(err)[:80]}")
            continue
        plain = " ".join(html.unescape(re.sub(r"<!--.*?-->|<(script|style)\b.*?</\1>|<[^>]*>", " ", file.read_text(errors="replace"), flags=re.S | re.I)).split())
        edition = (re.findall(r"\((20\d\d-\d\d-\d\d)", plain) or [""])[0]
        if out and edition[:4] > day[:4]:  # numbers of today's page that the authors did not have
            continue
        fold = re.search(r"(\d+)-fold", plain)
        for title, part in checks.parts(file):
            unit = .001 if re.search(r"[\[(]\s*fb\s*[\])]", " ".join(part[:2])) else 1  # each table names its own
            with suppress(ValueError):
                if len(table := {m: x*unit for m, x in checks.table(str(file), 1, 2, part).items() if x > 0}) > 8:
                    order = re.search(r"N+LO[^()]{0,12}N+LL", " ".join(part[:2]))  # the heads of the strong tables say how they were calculated, the titles of the weak ones
                    title = order[0] if order else re.split(r"\.\s+", re.sub(r"\S*www\.\S+|https?://\S+|(?:Show|Hide) table", "", title).strip())[-1]
                    out.setdefault((page, edition, title or "the table"), (table, int(fold[1]) if fold else 0 if family == "squarkantisquark" else 1))
    for (page, edition, title), (table, count) in list(out.items()):  # left and right one by one: both are made
        if (other := out.get((page, edition, re.sub("left", "right", re.sub(r"\bL\b", "R", title))))) and other[0] is not table:
            out[page, edition, title+" and right-handed"] = ({m: x+other[0][m] for m, x in table.items() if m in other[0]}, count)
    return out


def steady(maps, line, tables):
    """The share of a published table that the limit follows on the authors' own exclusion line: at half of its points or more within five percent, over masses between which the rate at least halves.
    None if a second share comes near it as well."""
    for m in maps:
        try:
            for x in checks.authors(m, line, tables, math.inf):
                near, count = {name: v for name, v in x["follow_within_5_percent"].items() if v[0] >= .25}, x["points"]
                if len({name[-2] for name in near}) != 1:
                    continue
                table, (part, first, last) = max(near.items(), key=lambda i: (i[1][0], -abs(math.log(x["their_rate_over_table"][i[0]]))))
                ends = [_between(min(max(m_, min(tables[table])), max(tables[table])), sorted(tables[table]), tables[table]) for m_ in (first, last)]
                if part >= .5 and part*count > 7 and abs(ends[0]-ends[1]) > math.log(2):
                    return dict(table=table, part=part, off=abs(math.log(x["their_rate_over_table"][table])), line=x["line"], points=count, low=x["low"], high=x["high"])
        except Exception:  # two things that do not belong together
            continue
    return None


def _numeric(cells):
    try:
        return all(math.isfinite(float(x.get("value", x.get("low")))) for x in cells)
    except (TypeError, ValueError):
        return False


def on_record(found, name, folder):
    """A table of the HEPData record as rows of numbers, with the names of its columns, its values and its keywords. The whole record comes as one archive: table by table it takes thirty calls,
    and HEPData allows a thousand an hour for all studies behind one address."""
    load = lambda file: list(yaml.load_all(tar.extractfile(file).read(), getattr(yaml, "CSafeLoader", yaml.SafeLoader)))
    if found.get("away"):  # it is asked once for each look-up, since a refusal takes a minute
        raise OSError(found["away"])
    try:
        archive = once(f"https://www.hepdata.net/download/submission/ins{found['record']}/{found['version']}/yaml", folder)
        if not tarfile.is_tarfile(archive):
            archive.unlink()
            raise OSError("no archive came")
    except OSError as err:
        found["away"] = str(err)[:120]
        raise
    with tarfile.open(archive) as tar:
        [front] = [n for n in tar.getnames() if Path(n).name == "submission.yaml"]
        [about] = [d for d in load(front) if d and d.get("name") == name]
        [d] = load(str(Path(front).parent/about["data_file"]))
    known = [d.get("independent_variables") or [], d.get("dependent_variables") or []]
    columns = [f"{c['header'].get('name', '')} [{c['header'].get('units') or ''}]".replace(" []", "") for some in known for c in some]
    values = [dict(x=[c["values"][n] for c in known[0]], y=[c["values"][n] for c in known[1]]) for n in range(min((len(c["values"]) for some in known for c in some), default=0))]
    mid = lambda x: x.get("value", x.get("low") if x.get("high") is None else (float(x["low"])+float(x["high"]))/2)
    file, wide = folder/(re.sub(r"\W+", "_", name)+".csv"), len(known[0])
    # One column of numbers beside the masses: a map also names the best region of each point, before or after the limit.
    y = next((n for n in range(len(known[1])) if sum(_numeric([v["y"][n]]) for v in values) > len(values)/2), 0)
    femto = bool(re.search(r"\bfb\b", columns[wide+y] if len(columns) > wide+y else "", re.I))
    file.write_text("\n".join(",".join(str(float(x)/(1000 if femto and n == wide else 1)) for n, x in enumerate(map(mid, [*v["x"], *v["y"][y:y+1]]))) for v in values if _numeric([*v["x"], *v["y"][y:y+1]])))
    return file, columns, values, {k["name"]: k.get("values") for k in about.get("keywords") or ()}


def planes(found, folder, end, said):
    """The public planes of two masses: what is made in pairs there, in words, the address, the maps of limits, the observed lines and the energy. And what did not answer."""
    energy = next((e.replace(".", "x") for e in ("13.6", "14", "13", "8", "7") if re.search(rf"(?<![\d.]){re.escape(e)}\D{{0,12}}TeV", papers._readable(f"{found['title']} {found['abstract']}"))), "13")
    out, lost, split = [], [], lambda text: {*re.findall(r"[a-z]{4,}|\w*\d\w*", text.lower().replace("_", " "))}
    roots = [r for r in found["rows"] if r["kind"] == "limit" and r["at"].endswith(".root")]
    if len(roots) > 10:
        said.append(f"{len(roots)-10} more ROOT limit files of this record were not read: {some((r['at'] for r in roots[10:]), 12)}")
    for n, r in enumerate(roots[:10]):
        try:
            import uproot
            file = folder/f"plane{n}.root"
            file.write_bytes(papers._get(r["at"], limit=20_000_000))
            kinds = {k: c for k, c in uproot.open(file).classnames(cycle=False).items() if not re.search("exp", k, re.I)}
            out.append((made(f"{r['what']} {r['at'].rsplit('/', 1)[-1]}"), r["what"], r["at"], [f"{file}:{k}" for k, c in kinds.items() if c.startswith(("TH2", "TGraph2D"))],
                        [f"{file}:{k}" for k, c in kinds.items() if re.fullmatch(r"TGraph(?:Errors|AsymmErrors)?|TCutG|TSpline3", c) and not SIDE.search(k)], energy))
        except Exception as err:  # a file that a page offers can hold anything
            said.append(f"{r['at']} could not be read: {str(err)[:80]}")
    if any(maps and lines for *_, maps, lines, _ in out):
        return out, lost

    def load(name):
        try:
            return on_record(found, name, folder) if time.time() < end else None
        except OSError as err:
            lost.append(f"HEPData, {name}: {str(err)[:80]}")
        except (ValueError, KeyError, TypeError, IndexError) as err:  # a table of another form
            said.append(f"HEPData, {name}: {str(err)[:80]}")
    held = [(n, a) for n, a in found["tables"] if "limit" in (papers._kind(n), papers._kind(a)) and not SIDE.search(n) and not re.search("exp(?!l|erim)|exp$", n, re.I)
            and (not re.search("expected", a, re.I) or re.search("observed", a, re.I))]
    all_limits = [t for t in held if re.search(r"cross.?section|x-?sec|upper.?limit|\bU\.?L\b", t[0].replace("_", " ")+(t[1] if not re.search("contour|excl", t[0], re.I) else ""), re.I)]
    if len(all_limits) > 12:
        said.append(f"{len(all_limits)-12} more limit tables of this record were not read: {some((n for n, _ in all_limits[12:]), 12)}")
    limits = all_limits[:12]
    read = {t: got for t in limits if (got := load(t[0])) and got[2]}
    wide = lambda t: len(read[t][2][0]["x"])+bool(read[t][2][0]["y"])  # a line has two columns, a map three
    maps = [t for t in read if wide(t) == 3]
    if len(maps) > 6:
        said.append(f"{len(maps)-6} more maps of this record were not read: {some((n for n, _ in maps[6:]), 12)}")
    for name, about in maps[:6]:
        file, _, _, known = read[name, about]
        what, near = made(f"{name} {about}", known.get("reactions") or ()), lambda t: -len(split(t[0]) & split(name))-len(split(t[1]) & split(about))/100
        lines = sorted([t for t in held if t not in limits]+[t for t in read if wide(t) == 2], key=near)[:2] if what else []
        out.append((what, f"{name}: {about}", f"https://www.hepdata.net/record/ins{found['record']}, table '{name}'", [str(file)], [str(got[0]) for t in lines if (got := read.get(t) or load(t[0]))],
                    next((f"{float(e)/1000:g}".replace(".", "x") for e in known.get("cmenergies") or () if _numeric([dict(value=e)])), energy)))
    return out, lost


def rates(found, text, folder, end, said):
    """The production rate the authors used, for each public plane of two masses: on their exclusion line the excluded rate equals it. Map, line and table are published. It is given only where the map's
    own words name the particle, and where the limit follows a known share of a published table at most points of the line. Everything else is not found."""
    (all_, lost), rows, why = planes(found, folder, end, said), [], Counter()
    fits = {}  # calculation -> plane -> share of the table -> the line that follows it. One paper uses one calculation for squarks and gluinos: a line of a theory error can follow another one by chance
    plain = papers._readable(text)
    late = bool(re.search(r"approx\w*[^.]{0,80}(?:NNLO|next-to-next-to-leading)|NNLO\W{0,30}approx", plain, re.I))
    told = late or found["date"] < "2018-07" or bool(re.search(r"\bNLO\W{0,4}(?:plus |and |with )?\W{0,2}(?:NLL|next-to-leading.log)", plain))  # the paper's own words decide between two calculations, or its date
    for n, (what, _, _, maps, lines, energy) in enumerate(all_):
        if not (what and maps and lines) or time.time() > end:
            why["whose own words do not name one pair of particles" if not what else "without a map or a line" if time.time() < end else "for which the time did not last"] += 1
            continue
        tables = {}
        for family in what[1]:
            for key, (table, count) in published(energy, family, found["date"], folder, said).items():
                if "n2x1" not in family or re.search(r"\+.* and .*-", key[2]):  # a map counts both charges
                    tables.setdefault(key[2] if len(what[1]) == 1 and "slep" not in family else "", {}).update({(*key, share, count): {m: x*share for m, x in table.items()} for share in what[2] if count})
        if not tables:
            lost.append(f"the page on {what[0]}")
        for calculation, some in tables.items():
            if told and any("NNLO" in c for c in tables) and ("NNLO" in calculation) != late:
                continue
            for b in filter(None, (steady(maps, line, some) for line in lines)):
                here = fits.setdefault(calculation, {}).setdefault(n, {})
                if b["table"][-2] not in here or b["off"]-b["part"] < here[b["table"][-2]]["off"]-here[b["table"][-2]]["part"]:
                    here[b["table"][-2]] = dict(b, what=what, grid=some[b["table"]], beside={c: next((x for key, x in others.items() if key[-2] == b["table"][-2]), {}) for c, others in tables.items() if c != calculation})
    best = max((c for c in fits if c), key=lambda c: (len(fits[c]), -sum(b["off"] for x in fits[c].values() for b in x.values())), default="")
    for n, here in sorted((n, here) for c in {best, ""} for n, here in fits.get(c, {}).items()):
        _, words_, at = all_[n][:3]
        for share, b in here.items():  # a plane can hold two lines, such as one squark and eight
            page, edition, title, _, count = b["table"]
            ends = b["low"], b["high"]
            off = lambda x, m: f"{100*math.expm1(_between(m, sorted(x), x)-_between(m, sorted(b['grid']), b['grid'])):+.0f}% at {m:g}"
            other = [f"{c} on the same page lies {' and '.join(off(x, m) for m in ends if min(x) <= m <= max(x))} from it" for c, x in b["beside"].items() if x]
            rows.append((dict(kind="rate", signal=next(iter(re.findall(SIGNAL.get(found["group"].split("/")[0], "$^"), words_)), "") or b["what"][0], what=papers._readable(words_)[:200], at=at, table=page, section=title, says="follows",
                              dated=f"the page of the table as it stood on {edition or 'an unknown date'}, the paper is of {found['date']}. Whoever reproduces a table or limit of this paper scales with this rate, also where a newer public one differs", counts=SHARES[share].format(count) if count > 1 else
                              ("the table for one generation" if share == 1 else "twice the table for one generation, which is two generations") if len(b["what"][2]) > 1 else "the table as it is",
                              steady=f"{b['part']:.0%}", line=b["line"], low=b["low"], high=b["high"], beside="; ".join(other), grid={f"{m:g}": x for m, x in sorted(b["grid"].items())}), round(b["part"]*100)*b["points"]))
    why["that follow no share of a published table that is known"] = len(all_)-sum(why.values())-(given := len({r["at"] for r, _ in rows}))
    same = {}
    for r, score in rows:
        same.setdefault((r["table"], r["section"], r["dated"], r["counts"]), []).append((r, score))
    rows = []
    for some in same.values():  # one table is one row, however many planes follow it
        r = max(some, key=lambda x: x[1])[0]
        others = [x["what"].split(":")[0][:60] for x, _ in some if x is not r]
        rows.append(dict(r, signal=", ".join(dict.fromkeys(x["signal"] for x, _ in some)), what=r["what"]+f". The same table on {len(others)} more planes: {', '.join(others)}"*bool(others)))
    if lost:
        said.append(f"{CUT} {'; '.join(lost)[:160]}")
    said.append(f"Production rate: {len(all_)} public planes of limits, {given} give it"+"".join(f", {n} {x}" for x, n in why.items() if n > 0))
    return rows


def cuts(found, folder, end, said):
    """The lines of the published cut tables, in their order and without the numbers: no cut or veto of the authors is left out in silence."""
    rows, held = [], [(n, a) for n, a in found["tables"] if (papers._kind(n) or papers._kind(a)) == "cutflow"]
    if len(held) > 6:
        rows.append(dict(kind="cutflow", what=f"{len(held)-6} more on HEPData: {some((n for n, _ in held[6:]), 20)}", at=""))
    for name, about in held[:6]:
        try:
            _, columns, values, _ = on_record(found, name, folder) if time.time() < end else ("", [], [], {})
            text = [[x if re.search("[A-Za-z]{2}", x := str(c.get("value", "")).strip()) else "" for c in [*v["x"], *v["y"]]] for v in values]
            main = next((n for n, c in enumerate(zip(*text)) if sum(map(bool, c)) > len(c)/2), None)
            lines = [] if main is None else [x[main] or next(filter(None, x), "") for x in text]  # a second column can hold the first lines
        except (OSError, ValueError, KeyError, TypeError, IndexError) as err:
            said.append(f"HEPData, {name}: {str(err)[:80]}")
            continue
        rows.append(dict(kind="cutflow", what=f"{name}: {about}", at=f"https://www.hepdata.net/record/ins{found['record']}, table '{name}'", says="labels", dated=f"version {found['version']} of the HEPData record", cuts=lines, first=begins(columns, values, lines)))
    return rows


def begins(columns, values, lines):
    """The first count of a cut table and after what it is taken. Held against rate, luminosity and branching it shows what the table was normalised to."""
    out, raw = {}, r"\b(?:raw|unweighted|generated|simulated|MC)\b"
    for n, v in enumerate(values):
        about, counts = lines[n] if n < len(lines) else "", {c[:120]: float(x["value"]) for c, x in zip(columns[len(v["x"]):], v["y"]) if _numeric([x]) and x.get("value") is not None}
        whole = re.match(r"\W*(?:total|initial|all|generated|inclusive|produced|before|no (?:cut|selection|requirement))\b|.*(?:cross.section|\bluminosity)", about, re.I) and not re.search("skim|filter", about, re.I)
        if not counts or out and not whole:
            if out:
                break
            continue
        made = {c: x for c, x in counts.items() if re.search(raw, f"{c} {about}", re.I) and not re.search(r"(?<!un)weighted", f"{c} {about}", re.I)}
        rest = {c: x for c, x in counts.items() if c not in made}
        out.setdefault("generated", {}).update(made)
        if rest and "counts" not in out:
            out.update(line=about, of="all events" if whole else "after a filter" if re.search("filter", about, re.I) else "after a preselection" if about else "not said", counts=rest)
            if all(x in (1, 100) for x in rest.values()):
                out["share"] = True  # of the first line itself, so no number of events
    return out


def _ordered(values):
    """Each once, numbers by their size."""
    values = list(dict.fromkeys(values))
    with suppress(ValueError):
        values.sort(key=float)
    return values


def bins(found, words, folder, end, said):
    """The edges of the bins of the published tables that the request is about, never what stands in them."""
    rows, share = [], lambda t: len(words & {*re.findall(r"[a-z]{4,}|\d+", " ".join(t).lower())})
    laid = " ".join(r["at"] for r in found["rows"] if r["kind"] == "cutflow")  # a cut table stands there with its lines
    found_held = sorted((t for t in found["tables"] if (papers._kind(t[0]) or papers._kind(t[1])) in (None, "cutflow") and share(t) > 1 and f"table '{t[0]}'" not in laid), key=share, reverse=True)
    held = found_held[:3]
    for name, about in held:
        if time.time() > end:
            break
        try:
            _, columns, values, _ = on_record(found, name, folder)
        except (OSError, ValueError, KeyError, TypeError, IndexError) as err:
            said.append(f"HEPData, {name}: {str(err)[:80]}")
            continue
        axes = [[f"{x['low']}-{x['high']}" if x.get("high") is not None else str(x.get("value", ""))[:40] for x in column] for column in zip(*(v["x"] for v in values))]
        rows.append(dict(kind="bins", says="executes", dated=f"version {found['version']} of the HEPData record", at=f"https://www.hepdata.net/record/ins{found['record']}, table '{name}'",
                         what=f"{name}, {'; '.join(f'{c}: {some(_ordered(a), 400, by=chr(44))}' for c, a in zip(columns, axes))}"))
    if len(found_held) > 3:
        rows.append(dict(kind="bins", says="executes", at=f"https://www.hepdata.net/record/ins{found['record']}", what=f"{len(found_held)-3} more tables on HEPData speak of this: {some((n for n, _ in found_held[3:]), 20)}"))
    return rows


def look(number, hosts=(), far=True, limit=papers.LONGEST, kept=None):
    """What is public beside one paper, whatever a study asks of it: rows with their files, what was searched, and what was left out with the reason."""
    found, end, missed = papers.offered(number), time.time()+SECONDS, {}
    said, rows = found["said"], found["rows"]
    if not rows and not found["page"]:
        if any(x.startswith(papers.SILENT["HEPData"]) for x in said):
            return dict(found, missed=dict.fromkeys(KINDS, "HEPData did not answer"), far=far)
        return None  # a paper on theory
    with tempfile.TemporaryDirectory(prefix="ravel-lookup-", ignore_cleanup_errors=True) as folder:
        folder = Path(folder)
        linked = programs(found, folder, hosts, limit)
        same = [x for n, x in enumerate(found["rows"]) if x.get("content") and any(x["content"] == y.get("content") for y in found["rows"][:n])]  # a page and its record can list one program twice
        found["rows"] = [r for r in found["rows"] if not any(r is x for x in same)]
        efficiencies(found)
        lines, drawn = cuts(found, folder, end, said), [r for r in found["rows"] if r["kind"] == "cutflow" and r["at"]]
        if sum(1+int((re.search(r"\(and (\d+) alike\)", r["what"]) or (0, 0))[1]) for r in drawn) <= sum(bool(r.get("cuts")) for r in lines):
            drawn = []  # the page shows as a picture what the record holds as a table
        rows = [r for r in found["rows"] if r["kind"] != "cutflow"]+lines+drawn
        if not far:
            missed = dict.fromkeys(("generator", "rate", "simulation", "repository"), "only the page and the HEPData record of this paper were read")
        else:
            text = " ".join([found["title"], found["abstract"], *(r["what"] for r in rows), *(f"{n} {a}" for n, a in found["tables"])])
            source = f"https://arxiv.org/e-print/{found['arxiv']}"
            try:
                text += "\n".join(papers._texts((kept or {}).get(source) or papers._get(source)).values()) if found["arxiv"] else ""
            except (OSError, ValueError, EOFError, subprocess.SubprocessError) as err:
                missed["simulation"] = "the text of the paper did not open"
                said.append(f"The text of the paper did not open: {str(err)[:80]}")
            rows += settings(found, text, folder, hosts, end, said)
            rows += [r for r in simulated(found, text, rows) if r["simulation"] != "not said" or "simulation" not in missed]
            rows += (met := rates(found, text, folder, end, said))
            if not met and any(r["kind"] == "limit" for r in rows):
                missed["rate"] = next((x for x in said if x.startswith(CUT)), "read")
            count, wrote = theses(found)
            said.append(f"INSPIRE, theses that cite the paper: {count}")
            rows += wrote
            hub = Hub(end)
            try:
                papers.locate("https://api.github.com", hosts)
            except ValueError:
                missed["repository"] = "GitHub is not among the sites of this installation"
            else:
                for n, (name, r) in enumerate(candidates(found, [t["author"] for t in wrote], linked, hub, said)[:8]):
                    row = dict(kind="repository", what=f"{r['about'] or name}, {r['why']}", at=f"https://github.com/{name}", says="labels", open="Whether it belongs to this analysis is not decided. Say why before you use it")
                    try:
                        here = Repository(f"https://github.com/{name}.git", folder/f"near{n}", found["date"])
                        row.update(state=f"{here.state[:10]} of {here.date}", dated=dated(here.date, found["date"]), count=len(here.files), names=[f for f in here.files if TELLING.search(Path(f).name) and PROGRAM.search(f)][:60])
                    except (OSError, IndexError, subprocess.SubprocessError) as err:
                        row["open"] += f". It {UNOPENED}: {str(err)[:80]}"
                    rows.append(row)
                missed |= {"repository": f"GitHub was cut off by {next(iter(hub.cut.values()))}"} if hub.cut else {}
    if away := [name for name, start in papers.SILENT.items() if any(x.startswith(start) for x in said)]:
        missed = {kind: f"{' and '.join(away)} did not answer" for kind in KINDS if not any(r["kind"] == kind for r in rows)} | missed
    for r in rows:
        r["at"] = r["at"] or f"https://www.hepdata.net/record/ins{found['record']}"
        if r["kind"] in ("cutflow", "yields", "limit"):  # a published result, for whoever compares with it or fills a map in
            holds, silent = inside(r["kind"], " | ".join([r["what"], *r.get("cuts", ())]))
            r.update(contains=holds, open="; ".join(filter(None, (r.get("open"), silent))))
    for kind in {r["kind"] for r in rows}:
        for n, r in enumerate((r for r in rows if r["kind"] == kind), 1):
            r.update(name=f"{found['numbers'][0]}/{kind}-{n}", paper=found["numbers"][0])
    return dict(found, rows=rows, missed=missed, far=far)


def store():
    return Path(os.environ.get("XDG_CACHE_HOME") or Path.home()/".cache")/"ravel"/"public"


def stored(number, make, far):
    """One store for the whole installation: studies side by side see the same, and GitHub is asked once. Whoever comes second waits for the first. An entry of another version of this
    program or older than a month is made anew, and after an hour one that was cut off."""
    place, mark = store(), hashlib.sha256(Path(__file__).read_bytes()).hexdigest()[:12]
    file = place/(re.sub(r"[^\w.-]", "-", number)+".json")
    try:
        place.mkdir(parents=True, exist_ok=True)
        lock = file.with_suffix(".lock").open("a")
    except OSError:  # a home that nobody may write to
        return make()
    with lock:
        for _ in range(SECONDS+60):
            with suppress(BlockingIOError):
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            time.sleep(1)
        with suppress(OSError, ValueError, KeyError):
            held = json.loads(file.read_text())
            if held["mark"] == mark and time.time()-held["at"] < (3600 if held["cut"] else 30*86400) and (held["far"] or not far):
                for r in (held["found"] or {}).get("rows", ()):
                    r["content"] = {n: base64.b64decode(x) for n, x in r.get("content", {}).items()}
                return held["found"]
        found = make()
        rows = [dict(r, content={n: base64.b64encode(x).decode() for n, x in r.get("content", {}).items()}) for r in (found or {}).get("rows", ())]
        with suppress(OSError):
            new = file.with_suffix(f".{os.getpid()}")
            new.write_text(json.dumps(dict(mark=mark, at=time.time(), far=far, cut=bool((found or {}).get("away") or re.search(f"GitHub was|did not answer|{CUT}", str((found or {}).get("missed")))), found=found and dict(found, rows=rows))))
            new.replace(file)
        return found


def clashes(rows):
    """Where two public sources of one signal give a setting differently. Both go on: the one that was run counts, the other is a comparison on the same events."""
    out = []
    for signal in dict.fromkeys(r["signal"] for r in rows if r["kind"] == "generator"):
        for key in KEYS:
            met = [r for r in rows if r["kind"] == "generator" and r["signal"] == signal and r["keys"].get(key)]
            if len({tuple(r["keys"][key]) for r in met}) > 1:
                out.append(f"{signal}, {key}: "+", ".join(f"{' or '.join(r['keys'][key])} in {r['name'].rpartition('/')[2]}" for r in met))
                for r in met:
                    r["open"] = "; ".join(filter(None, [r.get("open"), f"{key} differs between {' and '.join(x['name'].rpartition('/')[2] for x in met)}"]))
    return out


def fit(found, question, asks, folder, end):
    """What belongs to this request: the rates at its masses, the bins of its tables, the rows about its signal first. Inputs, not answers: a rate that is itself asked for is only pointed at."""
    words = {*re.findall(r"[a-z]{4,}|\d+(?:\.\d+)?\s*[gt]ev|\d+", f"{question} {' '.join(asks)}".lower())}-PLAIN
    masses = {float(x[1])*(1000 if x[2] == "t" else 1) for w in words if (x := re.fullmatch(r"(\d+(?:\.\d+)?)\s*([gt])ev", w))}
    hidden = any(re.search(r"cross.section|production rate", a, re.I) and not re.search(r"limit|events?\b|yield|exclu|efficienc|accept|distribution|histogram|shape", a, re.I) for a in asks)
    for r in found["rows"]:
        if r["kind"] != "rate":
            continue
        grid = {float(m): x for m, x in r.pop("grid").items()}
        first, last = r["low"], r["high"]
        inside = [m for m in grid if first <= m <= last]
        even = [m for m in inside if not m % (50 if last-first < 900 else 100)]
        r["asked"] = [f"{m:g}" for m in sorted(masses) if .7*first < m < 1.3*last and min(grid) <= m <= max(grid)]
        at = lambda m: math.exp(_between(m, sorted(grid), grid))
        r["fb"] = {f"{m:g}": float(f"{1000*at(m):.4g}") for m in sorted({*(even if len(even) > 3 else inside[::max(1, len(inside)//12)]), *map(float, r["asked"])})}
        if hidden:
            r.update(what=r["what"]+". The request asks for a rate, so its value is not given here", steady=None, fb=None)
    near = lambda r: -len(words & {*re.findall(r"[a-z]{4,}|\d+", f"{r['what']} {r.get('signal', '')}".lower())})
    found["rows"].sort(key=lambda r: (r.get("since", "") > found["date"][:10], near(r)) if r["kind"] in ("rate", "limit", "generator", "efficiency") else (False, 0))
    if found["far"]:
        for n, r in enumerate(bins(found, words, folder, end, found["said"]), 1):
            found["rows"].append(dict(r, name=f"{found['numbers'][0]}/bins-{n}", paper=found["numbers"][0]))
    return found


def _between(m, masses, grid):
    """The logarithm of a rate between two masses of the table."""
    n = next(n for n, x in enumerate(masses) if x >= m)
    if masses[n] == m:
        return math.log(grid[m])
    low, high = masses[n-1], masses[n]
    return math.log(grid[low])+(m-low)/(high-low)*math.log(grid[high]/grid[low])


def used(r, brief=False):
    """The production rate behind a plane, in words."""
    if not r.get("fb"):
        return ""
    asked = r.get("asked", ())  # a study keeps no empty field of an entry
    values = ", ".join(f"{m} GeV {x:g}" for n, (m, x) in enumerate(r["fb"].items()) if not brief or m in asked or not asked and not n % max(1, len(r["fb"])//3))
    return f"in fb: {values}. The authors' line follows {r['counts']} ({r['table'].rpartition('/')[2] if brief else r['table']}, {r['section'][-90:]})"+("" if brief else
        f". At {r['steady']} of the {r['line']} on this line the limit lies within 5% of this rate{'. '+r['beside'] if r.get('beside') else ''}. It is the rate of the pair alone: no branching fraction, no filter, no efficiency is in it")


cut = lambda x, most: (y := re.sub(r"\s+", " ", x).strip())[:most]+("..." if len(y) > most else "")


def words(r, brief=False):
    """One row as everybody reads it: its name, for what it holds, what stands behind it, and what is open."""
    about = HELD.sub("(number)", r["what"]) if r["kind"] in ("cutflow", "yields") else r["what"]
    about = re.sub(r"(?i)^(?:additional )?(?:(?:figure|table)\s*[\w.-]*:?\s*)?(?:(?:the|observed|expected|and|auxiliary)\s+)*exclusion (?:limits?|regions?|contours?) (?:at (?:the )?95% ?C\.?L\.? )?(?:for|on|in) (?:the )?", "", about) if brief else about
    out = [cut(about, 90 if brief else 500)]
    if r["kind"] == "rate" and r.get("fb"):
        out.append(used(r, brief))
    if r.get("contains"):
        out.append(f"contains already: {', '.join(r['contains'])}"+(f". Do not apply that again. Measured for: {cut(r['measured_for'], 80 if brief else 300)}" if r.get("measured_for") else ""))
    if r.get("level"):
        out.append(f"works on: {r['level']}")
    if brief and (all_ := r.get("settings")):
        out.append(cut("; ".join(f"{x['name']} {x['value'].rpartition(' | ')[2] if x['name'] == 'process' else x['value']}" for x in all_ if re.search("process|qcut|jetmax|ktdurham|merging|decay", x["name"], re.I)), 200))
    if r.get("cuts") and not brief:
        out.append(f"its lines: {some(r['cuts'], 200, by=' | ')}")
    if (first := r.get("first") or {}).get("counts") and not brief:
        out.append(f"it begins with \"{first['line']}\" ({first['of']}{', a share and no number of events' if first.get('share') else ''}): {', '.join(f'{x:g} in {c}' for c, x in first['counts'].items())}")
    if first.get("generated") and not brief:
        out.append(f"simulated events behind it: {', '.join(f'{x:g} in {c}' for c, x in first['generated'].items())}")
    if r.get("names") and not brief:
        out.append(f"{r['count']} files, such as {', '.join(r['names'][:8])}")
    if r.get("files"):
        out.append(f"in this study: {', '.join(r['files'][:3 if brief else 40])}{' and more' if brief and len(r['files']) > 3 else ''}")
    if not brief:
        out += [*([f"what stands behind it: {SAYS[r['says']]}"] if r.get("says") else []), *([r["dated"]] if r.get("dated") else []), r["at"]]
    if r.get("open"):
        out.append(f"OPEN: {cut(r['open'], 170 if brief else 400)}")
    return f"[{r['name'].rpartition('/')[2]}] {r['signal']+': ' if r.get('signal') else ''}"+"; ".join(x for x in out if x)+("" if brief else "".join(f"\n    {x['name']}: {x['value']} [{x['at']}]" for x in r.get("settings", ())))


def state(found):
    """What is there, not there, there but not read, and not looked up. The four are different things."""
    out = dict(there=[], unread=[], nothing=[], left=[])
    for kind, name in KINDS.items():
        rows, why = [r for r in found["rows"] if r["kind"] == kind], found["missed"].get(kind)
        read = [r for r in rows if UNOPENED not in r.get("open", "")]
        if rows and all(r.get("simulation") == "not said" for r in rows):
            out["nothing"].append(name)
        elif read:
            out["there"].append(f"{name} ({len(read)})")
        elif rows or why == "read":
            out["unread"].append(name+(" (limits are there, and RAVEL found no rate that surely stands behind them: python3 -m ravel.checks rate -h)" if why == "read" else ""))
        elif why:
            out["left"].append(f"{name} ({why})")
        elif kind != "bins":
            out["nothing"].append(name)
    if why := found["missed"].get("repository"):
        out["left"].append(f"repositories of the authors ({why})")
    heads = dict(there="There", nothing="Not there", unread="There but not read, do it by hand", left="Not looked up")
    return [f"{heads[k]}: {', '.join(out[k])}." for k in heads if out[k]]


def text(found, brief=False):
    """The page that everybody reads, or its short form: ten lines for the one or two papers a study rests on, one line for each other."""
    title, whole = f"\"{papers._readable(found['title'])[:110]}\" ({', '.join(found['numbers'][:2])}, {found['date'][:10]})", page(found)
    of = lambda *kinds: sorted((r for r in found["rows"] if r["kind"] in kinds), key=lambda r: UNOPENED in r.get("open", ""))
    if brief and not found["lead"]:
        return f"What is public beside {title}. {' '.join(state(found))} All of it: {whole}"
    first = [r for n in range(3) for kind in ("code", "rate", "generator", "simulation", "efficiency", "bins") for r in of(kind)[n:n+1] if r.get("simulation") != "not said"][:7]
    if brief:
        return "\n".join([f"What is public beside {title}. RAVEL looked it up and lays inputs, not results. All rows, with addresses and what was searched: {whole}. Name a row in a plan or an account as {found['numbers'][0]}/rate-1.",
                          " ".join([*state(found), *([f"May belong to it, undecided: {len(own)} repositories and theses."] if (own := of("repository", "thesis")) else [])]), *(words(r, True) for r in found["rows"] if r in first), *([f"Two sources differ, the one that was run counts and the other is a comparison on the same events. {'; '.join(found['differ'])}"[:300]] if found["differ"] else [])])
    out = [f"What is public beside {title}. RAVEL looked by itself on {time.strftime('%d %B %Y')}. It lays inputs, not results. What stands here settles what a sentence of the paper leaves open: name the row, and file and line of a definition you take from it.",
           "", *state(found)]

    def part(title, rows, most):
        if rows:
            out.extend(["", title, *rows[:most], *([f"  and {len(rows)-most} more"] if len(rows) > most else [])])
    each = lambda *kinds: [words(r) for r in sorted(of(*kinds), key=lambda r: r["kind"] == "limit" and not re.search(r"\.root$|HEPData", r["what"]+r["at"]))]  # the numbers before the pictures
    part("PROGRAMS. Read them whole, first the example that calls them.", each("code"), 20)
    part("HOW THE EXPERIMENT MADE THE SIGNAL. Set your own settings beside these, line by line: what differs is a choice that needs its reason.", each("generator", "simulation"), 12)
    part("TWO SOURCES DIFFER. The one that was run counts, the other goes along as a comparison on the same events. A matching scale can also depend on the masses.", [f"- {x}" for x in found["differ"]], 12)
    part("THE PRODUCTION RATE THE AUTHORS USED, from their limit map, their exclusion line and a published table.", each("rate"), 12)
    part("EFFICIENCIES OF OBJECTS", each("efficiency"), 10)
    part("BINS of the published tables this request is about.", each("bins"), 4)
    part("LIKELIHOODS, MODELS AND LIMITS", each("covariance", "model", "limit"), 12)
    part("TO COMPARE WITH, once your own number stands. Published results, so no value is shown. Ask of each: which program made it, on which events, with which selection and weights?", each("cutflow", "yields"), 12)
    part("MAY BELONG TO THIS ANALYSIS. Decide it before you use one, and say why.", each("repository", "thesis"), 14)
    part("SEARCHED", [f"- {x[:200]}" for x in found["said"]], 40)
    return "\n".join(out)


def page(found):
    return f"public-{found['numbers'][0].replace('/', '-')}.md"


def lay(number, question="", asks=(), hosts=(), rank=0, limit=papers.LONGEST, kept=None):
    """What the study keeps of it: the typed rows, and files with the words that introduce each. The first four papers get the long search, the first two ten lines."""
    found = stored(number, lambda: look(number, hosts, rank < 4, limit, kept), rank < 4)
    if not found:
        return None
    found["lead"] = rank < 2
    with tempfile.TemporaryDirectory(prefix="ravel-lookup-", ignore_cleanup_errors=True) as folder:
        fit(found, question, asks, Path(folder), time.time()+30)
    files = {}
    for row in found["rows"]:
        row["files"], row["settings"], known, held = [], [], {}, b"\n".join(row.get("content", {}).values()).decode(errors="replace") if row["kind"] == "generator" else ""
        row["keys"] = {key: found_ for key, form in KEYS.items() if (found_ := sorted(set(re.findall(form, held))))}
        for n, data in row.pop("content", {}).items():
            label = re.sub(r"[^A-Za-z0-9._-]", "-", f"{'authors' if row['kind'] == 'code' else 'made'}-{found['numbers'][0]}-{n}")  # two papers can have a file of one name
            if len(label) > 100 or files.get(label, (data,))[0] != data:  # the contract takes no longer name and no other sign
                label = f"{label[:80]}-{hashlib.sha256(n.encode()+data).hexdigest()[:8]}{Path(label).suffix[:9]}"
            files[label] = (data, f"{row['name']}: {row['what'][:120]}. {row['at']}")
            row["files"].append(label)
            row["settings"] += listed(label, data, known) if row["kind"] == "generator" else []
        if m := re.search(r"Tune([A-Za-z0-9]+)_(\d+(?:p\d)?)TeV[-_]([\w-]+)", row["what"]) if row["files"] else None:
            row["settings"] += [dict(name=name, value=value, at="the name of the dataset") for name, value in (("tune", m[1]), ("energy in TeV", m[2].replace("p", ".")), ("programs", m[3]))]
        if row.get("sample") and row["files"]:
            row["settings"] += [dict(name=name, value=value, at=row["sample"][2]) for name, value in zip(("programs", "tune"), row["sample"])]
    found["differ"] = clashes(found["rows"])
    files[page(found)] = (text(found).encode(), text(found, brief=True))
    keep = ("name", "paper", "kind", "signal", "what", "at", "files", "says", "dated", "level", "contains", "measured_for", "settings", "table", "section", "counts", "steady", "line", "beside", "asked", "fb", "cuts", "first", "simulation", "names", "count", "same", "state", "open")
    return dict(rows=[{k: HELD.sub("(number)", r[k]) if k == "what" and r["kind"] in ("cutflow", "yields") else r[k] for k in keep if r.get(k)} for r in found["rows"]], files=files, said=found["said"])


# A worker says that a publication leaves something open.
OPEN = re.compile(r"[^.;\n]{0,200}(?:\b(?:papers?|publication|article|text|page|record|HEPData|CMS|ATLAS|LHCb|authors?|collaboration|note|thesis|code)\b[^.;\n]{0,50}\b(?:does|do|did)(?: not|n't) "
                  r"(?:state|give|say|specify|name|publish|quote|define|describe|list|tell|mention|report|document|provide|disclose)|\b(?:papers?|publication|article|page|record|HEPData|CMS|ATLAS|LHCb|note)\b[^.;\n]{0,30}"
                  r"\b(?:gives?|states?|names?|quotes?|says) (?:no|nothing|neither)\b|\b(?:not|nowhere|never) (?:stated|specified|quoted|said|documented|public)\b|\b(?:unstated|unspecified|undocumented)\b)[^.;\n]{0,240}", re.I)
# Words of such a sentence that say nothing about what is sought.
TALK = PLAIN | frozenset("""paper papers publication published article text page record hepdata authors author collaboration note thesis code public stated states state said says say give given gives specify specified specifies quoted
none plan document documented unstated unspecified undocumented not no nothing neither nowhere never does did only which what whether how when where this that these those here there there's taken take took chosen choose choice
assumed assume assumption adopted adopt therefore because since our own ours we i me my value values number numbers definition defined define setting settings step file files line lines table tables figure section
one other others same both each per with without also but if then than so such used uses using applied apply before after along during while between under over up down out into onto off enter enters entering
contain contains containing include includes including whole first last more most less least any every must should would could can may might has have had been being were was are""".split())


def shelve(library, rows, laid, folder, hosts, end):
    """Bring what is public beside the papers into the library, each once: what the study holds, the repositories, the theses. Returns what it holds and what did not open."""
    have, lost = {row[0] for row in library.contents()}, []

    def keep(name, source, read):
        if name in have or time.time() > end:
            return
        try:
            library.keep(name, source, read(), name)
        except Exception as err:  # what the web gives can be anything
            lost.append(f"{source}: {str(err)[:80]}")
    def inside(name, path):
        raw = Path(path).read_bytes()
        return papers._texts(raw) if raw[:4] == b"%PDF" else {n: x.decode(errors="replace") for n, x in packed(raw, name).items()} if b"\0" in raw[:4096] else {name: raw.decode(errors="replace")}
    for name, path in laid.items():
        if not name.endswith((".root", ".png")) and not name.startswith("public-"):
            keep(name, name, lambda: inside(name, path))
    for row in rows:  # what the publisher says beside a file
        if row["kind"] in ("code", "generator", "rate", "efficiency", "covariance", "model", "bins"):
            keep(row["name"], row["at"], lambda: {"its description": ("The production rate, or cross section, that the authors used. " if row["kind"] == "rate" else "")+words(row)})
    for n, row in enumerate(r for r in rows if r["kind"] in ("code", "repository") and re.match(rf"https://{FORGE}/", r["at"]) and not r.get("files")):
        def read():
            papers.locate(row["at"], hosts)
            r = Repository(row["at"].removesuffix(".git").rstrip("/")+".git", folder/f"shelf{n}", (row.get("state", "").split(" of ")+[""])[1] or None)
            files = [f for f in r.files if PROGRAM.search(f) and not re.search(r"\.(?:json|dat)$", f)]
            files.sort(key=lambda f: not TELLING.search(Path(f).name))
            return r.texts(files[:1500])
        if n < 4:
            keep(row["at"], row["at"], read)
    for row in [r for r in rows if r["kind"] == "thesis" and "/files/" in r["at"] and r.get("same")][:3]:  # one on another subject would answer for another analysis
        keep(row["what"], row["at"], lambda: papers._texts(papers._get(row["at"])))
    return library.contents(), lost


def answer(question, library, n=6):
    """The passages that speak of it, each with its place, the best first. A word that few passages hold counts most. A passage that shares only common words is none."""
    asked = [w for w in dict.fromkeys(re.findall(r"[A-Za-z][A-Za-z0-9]+|\d{2,}", papers._plain(question))) if w.lower() not in TALK]
    where, worth, rare, all_ = {}, {}, set(), library.size()
    for w in asked:
        if rows := library.having(w):
            worth[w] = math.log(1+all_/len(rows))
            rare |= {w} if len(rows) <= max(3, all_/50) else set()
            for row in rows:
                where.setdefault(row, []).append(w)
    if not worth:
        return []
    own = lambda row: row[1].startswith(("authors-", "other_authors-", "made-", "other_made-")) or row[0].startswith("https://") or "/" in row[0] and row[1] == "its description"
    value = {row: sum(worth[w] for w in words)*(1.5 if own(row) else 1) for row, words in where.items() if len(words) > 1 or own(row) and words[0] in rare}
    hits, places = [], {}
    for row in sorted(value, key=value.get, reverse=True):
        paper, file, first, last, title = row
        if places.get(paper, 0) > 1 or value[row] < (.25 if own(row) else .4)*sum(worth.values()):
            continue
        places[paper] = places.get(paper, 0)+1
        text = library.show(paper, file, first, last).split("\n")
        score = [sum(worth[w] for w in where[row] if re.search(re.escape(re.sub(r"(?:ing|ed|es|s|y)$", "", w)), line, re.I)) for line in text]
        near = [sum(score[max(0, i-1):i+3]) for i in range(len(text))]
        best = max(0, max(range(len(text)), key=near.__getitem__)-1)
        hits.append(dict(at=title if file.startswith("page ") else paper, file=file, line=first+best, words=where[row], text="\n".join(x[:300] for x in text[best:best+6])))
        if len(hits) == n:
            break
    return hits


def claims(reply):
    """Where a reply says that something is open or not public: the claim, what holds it in the reply, and the field there. Those were wrong most often."""
    for p in reply.get("premises") or ():
        for key in ("evidence", "assumption"):
            yield from ((m[0].strip(), p, "evidence") for m in OPEN.finditer(p.get(key) or ""))
    if "premises" not in reply:
        yield from ((m[0].strip(), reply, "limits") for m in OPEN.finditer(str(reply.get("limits", ""))))
    for r in (r for step in (reply.get("steps") or {}).values() for r in (step.get("account") or {}).get("rows") or ()):
        if (r.get("open") or "").strip():
            yield f"{r['name']}: {r['open'].strip()}", r, "open"
        elif r.get("program") == "looked, none public":
            yield f"{r['name']}: nothing public, by the plan. {r.get('paper_says') or r.get('own') or ''}"[:400], r, "code_does"
    for x in (x for ruling in (reply.get("rulings") or {}).values() if isinstance(ruling, dict) for x in ruling.get("open") or ()):
        if isinstance(x, dict) and x.get("cannot"):
            yield f"{x.get('number', '')}: {x['cannot']}", x, "cannot"


def opened(reply, still=()):
    """What a reply calls open, each claim once, and what its author lists."""
    return list(dict.fromkeys([str(x).strip() for x in still if str(x).strip()]+[claim for claim, _, _ in claims(reply)]))


def near(idea, files, library, end):
    """Lay the published work beside an idea, in its own fields: title and abstract of every work that it names, whether the words stand at the places where the known method is said to end, and what its
    searches and the citations bring up besides. Returns what does not hold, for its author. A site that does not answer leaves the rest as it is, and says so: a search that failed finds nothing new."""
    from .proof import squeezed  # RAVEL's own side: a worker's copy of these modules has no proof
    named, wrong, silent = idea.get("nearest") or [], [], []
    try:
        known = papers.records([x["paper"] for x in named], silent)
        for x in named:
            x["record"] = papers.entry(known[x["paper"]]) if x["paper"] in known else "arXiv did not answer, so nobody has looked for this number." if x["paper"] in silent else "Neither INSPIRE nor arXiv knows this number."
        wrong += [f"{x['paper']}: neither INSPIRE nor arXiv knows this number" for x in named if x["paper"] not in {*known, *silent}]
        there = [m for m in known.values() if m.get("control_number")]
        found = papers.nearest(idea.get("title") or idea.get("assumption", "")[:200], idea.get("searches") or [], there, 8+len(there), end-60)
        idea["found"] = [papers.entry(m) for m in found if m["control_number"] not in {k["control_number"] for k in there}][:8]
    except (LookupError, OSError, ValueError) as err:
        idea["found"] = [f"RAVEL's search did not work ({type(err).__name__}: {str(err)[:200]}). So nobody has searched yet."]
    for x in idea.get("ends") or []:
        texts = [t for t in files.find(x["paper"]).values() if t]
        with suppress(OSError, ValueError, SystemExit):
            if not texts and (m := papers._SAID.search(x["paper"])) and time.time() < end:  # read on the web, so not on this desk
                library.add(m[0])
                texts = [text for text, in library.db.execute("select text from files where paper=?", (m[0],))]
        raw, numbers = "\n".join(texts), re.findall(r"\d+\.\d\d+", x["words"])  # a file of the study gives numbers, a paper sentences
        text, pieces = squeezed(raw), [s for w in re.split(r"\d+\.\d\d+|\.{3}|[\u2026;,.=\n$]", x["words"]) if len(s := squeezed(w)) > 11]
        held = sum(s in text for s in pieces)+sum(n in raw for n in numbers) >= max(1, (len(pieces)+len(numbers))/2)
        x["stands"] = "RAVEL found these words there." if held else "RAVEL did not find these words there." if text else "RAVEL could not open it."
        wrong += [] if held or not text else [f"{x['paper']}: these words do not stand there: {x['words'][:200]!r}"]
    return wrong


def note(reply, claim, hits, places, lost=()):
    """What RAVEL found on a claim stays beside it in the reply, for the reviewers and the final page."""
    said = f"RAVEL looked for \"{claim[:160]}\" in {places} public places: "+("; ".join(f"{h['at']} {h['file']}:{h['line']}" for h in hits) or "nothing speaks of it")+(f". Not opened: {'; '.join(lost)}" if lost else "")
    _, held, key = next((c for c in list(claims(reply)) if c[0] == claim), (claim, reply, "limits"))
    key = "open" if key == "code_does" and hits else key  # the plan says that nothing is public, and something is
    if key in held or held is not reply:
        held[key] = "\n".join(filter(None, (held.get(key) or "", said)))


def further(number, far=False, folder="/work/public"):
    """What is public beside a paper that somebody meets on the way: its page, its HEPData record and its programs, and with far the long search."""
    if not (got := lay(number, rank=0 if far else 9)):
        return f"Nothing is public beside {number}: neither a page of an experiment nor a record on HEPData."
    laid = Path(folder)
    with suppress(OSError):  # outside of a session nothing is written
        laid.parent.is_dir() and laid.mkdir(exist_ok=True)
        for name, (data, _) in got["files"].items():
            (laid/name).write_bytes(data)
    return next(data for name, (data, _) in got["files"].items() if name.startswith("public-")).decode()+(f"\n\nThe files lie in {folder}." if laid.is_dir() else "")


def main(argv=None):
    """In a session: a question to everything that is public beside the papers of this study, or what is public beside a further paper."""
    import argparse
    p = argparse.ArgumentParser(prog="lookup", description="WORDS: looks for a definition in the authors' programs, the experiment's settings, the tables, theses and repositories beside the papers of this study. Gives file and line. "
                                "NUMBER of a further paper: what is public beside it, its files into /work/public. --far: also how the experiment made its signal, the production rate, theses and repositories, in two minutes.")
    p.add_argument("question", nargs="+")
    p.add_argument("--far", action="store_true")
    a = p.parse_args(argv)
    asked = " ".join(a.question)
    if len(a.question) == 1 and NUMBER.fullmatch(asked):
        return print(further(asked, a.far))
    here = Path("/work/brief/public.json")
    rows = json.loads(here.read_text()) if here.is_file() else []
    laid = {str(f.relative_to("/evidence")): f for f in Path("/evidence").rglob("*") if f.is_file() and (PROGRAM.search(f.name) or f.suffix in (".tex", ".tar", ".tgz", ".zip")) and f.stat().st_size < 5_000_000} if rows else {}
    library = papers.Library("/work/.library")
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        held, lost = shelve(library, rows, laid, Path(folder), papers.HOSTS, time.time()+240)
    for h in (hits := answer(asked, library)):
        print(f"{h['at']}, {h['file']}, line {h['line']}:\n    "+h["text"].replace("\n", "\n    ")+"\n")
    print(f"Searched: {len(held)} files, theses and repositories."+("" if hits else " Nothing there speaks of it.")+(f" Not opened: {'; '.join(lost)}" if lost else ""))


if __name__ == "__main__":
    main()

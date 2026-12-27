"""Assemble one agent's brief: packaged role duties and the method guides that intake and the plan name.

Pure and deterministic. It reads only the packaged `roles/*.md` and `methods/*.md`: no caller paths, network,
model calls or saved state. Access comes from the arguments alone.
`wording(name)` returns one fixed text of `wording.md`: the instructions RAVEL gives its workers, one heading each.

    brief("critic", ["inference"])["methods"]  # {"inference": ...}
    index()                                    # every guide with one line, for a worker to choose from
"""

import functools
import json
import re
from pathlib import Path

_ROOT = Path(__file__).parent  # the installed program, or the changed copy that a study runs on. Tests repoint this at a fixture tree


@functools.cache
def _texts():
    parts = re.split(r"^## (.+)\n", Path(__file__).with_name("wording.md").read_text(encoding="utf-8"), flags=re.M)
    return {name: text.strip() for name, text in zip(parts[1::2], parts[2::2])}


def wording(name, /, **values):
    """A fixed instruction for a worker, found by its heading in wording.md. A name that is not there fails at once."""
    return _texts()[name].format(**values) if values else _texts()[name]


def brief(role: str, methods: list[str]) -> dict:
    """Return a role's duties and the named method guides for one turn. Raises ValueError for an unknown guide."""
    roles, guides = _packaged("roles"), _packaged("methods")
    if unknown := [m for m in methods if m not in guides]:
        raise ValueError(f"unknown methods {unknown}; available: {sorted(guides)}")
    cards = [role, "adjudicator"] if role == "meta" else [role]  # who decides on tested ideas decides as every judge does, and looks at the ideas first
    return {
        "role": role,
        "instructions": "\n".join(roles[r].read_text(encoding="utf-8") for r in cards),
        "methods": {n: guides[n].read_text(encoding="utf-8") for n in methods},
        "trace": {"ask_more": wording("every worker: asking for more of a source or a guide")},
    }


def index():
    """Every guide by name: its title, and what the table in methods/README.md says it is for."""
    rows = re.findall(r"^\|(.+)\|(.+)\|$", (_ROOT / "methods" / "README.md").read_text(encoding="utf-8"), re.M)
    use = {n: (a if ".md" in b else b).strip() for a, b in rows for n in re.findall(r"([\w-]+)\.md", a + b)}
    return {n: f.read_text(encoding="utf-8").partition("\n")[0].strip("# ") + ". " + use.get(n, "")
            for n, f in sorted(_packaged("methods").items())}


# Which of a study's guides a role reads before it begins: those that shape its own step. The others stand in its task, each with what it
# holds and its headings, and it opens one when the subject comes up. A list of five or fewer is read whole. Of a longer one, a role
# that is not named here reads none ahead. The critic reads them all: with a short list it thought half as long about the evidence.
FIRST = dict(
    planner="recast scans search systematics combination tagger anomaly backgrounds resonance measurement unfolding extraction interference eft higgs flavour darkmatter darkshowers longlived",
    producer="recastrun toolchain selection detector generation normalization inference search tagger response calibration rivet unfolding extraction package",
    independent="recastrun toolchain selection detector generation normalization inference search tagger response calibration rivet unfolding extraction package crosscheck",
    adjudicator="reporting reference", writer="reporting plots", illustrator="plots gallery")


def reading(role, step, listed, always=()):
    """What a role reads first, chosen from the guides of its step, and what every other listed guide holds."""
    table = FIRST.get("adjudicator" if role == "meta" else role, "").split()
    own = listed if role == "critic" else [n for n in dict.fromkeys(step) if n in table or len({*step}-{*always}) <= 5]
    first = list(dict.fromkeys([*always, *own]))
    lines = index()
    heads = lambda n: [h for h in re.findall(r"^##+ (.+)$", _packaged("methods")[n].read_text(encoding="utf-8"), re.M)
                       if not re.fullmatch(r"Scope|Definitions|Actions|Inputs|Consult|Licence|Adverse examples?|(Stop or d|D)ecline .*when|.*[Ee]vidence( and .*)?", h)]
    return dict(first=first, later={n: lines[n]+((" Sections: "+"; ".join(heads(n))) if heads(n) else "") for n in listed if n not in first})


def routes(question, tools, guides=()):
    """The notes on programs that a profile, a word of the question or a named guide calls for. A name infers no installation and no authority."""
    index = json.loads((_ROOT / "tools" / "routes.json").read_bytes())
    named = lambda term: re.search(r"(?<!\w)" + r"[\s-]+".join(map(re.escape, re.split(r"[\s-]+", term))) + r"s?(?!\w)", question.lower())  # whole words; a space or a hyphen
    return {key: {k: v for k, v in row.items() if k not in ("match", "guides")} for key, row in index.items()
            if key in tools or set(guides) & set(row.get("guides", ())) or any(map(named, row["match"]))}


def _packaged(kind: str) -> dict[str, Path]:
    """Name -> packaged markdown. README.md documents the folder and is never a role or guide."""
    return {f.name[:-3]: f for f in (_ROOT / kind).iterdir() if f.name.endswith(".md") and f.name != "README.md"}


def guide(name):
    """The name of a guide however a worker writes it: /guides/recast.md, recast.md or Recast. Any other name stays as it is."""
    plain = re.sub(r"^/?guides/|\.md$", "", str(name).strip().lower())
    return plain if plain in _packaged("methods") else name

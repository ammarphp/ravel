"""The account of the requested numbers of a step: what enters them, row by row. The plan holds the rows, both calculators report a number for each, and RAVEL
compares them and marks what nobody has settled. It judges nothing: a mark is an order to the calculator, then an item for the judge."""

import csv
import gzip
import json
import math
import re
import zlib
from itertools import combinations

from . import bindings, board, lookup
from .archive import digest
from .comparison import _MISSING, _finite, _get, _read, _unit, some, spread
from .knowledge import wording
from .spec import EVENTS, KINDS, SELECTED

SAYS = dict(request="request_says", paper="paper_says", code="code_does", better="better", own="own")  # what a row can go by, and where that stands
DEFINES = ("object", "isolation", "failed candidate", "tag", "missing momentum", "compound variable")  # rows about what an event holds
FACTORS = {"rate", "exposure", "branching or filter", "generation"}  # rows that act on every entry of a list alike
CODE = {"weights", "trigger", *DEFINES, "cut", "binning", "combination", "published number"}  # what the authors' own program settles, whatever the paper says
HOLD = {"rate", "branching or filter", "trigger", "object", "isolation", "tag", "map"}  # numbers that can have another loss in them already
LOSSES = {"trigger", "object", "isolation", "tag", "missing momentum"}  # what a detector loses, and a routine on true particles does not
PUBLIC = dict(code=CODE, generator={"generation", "branching or filter", "weights"}, efficiency={"trigger", *DEFINES, "map"}, rate={"rate"}, yields={"published number"}, cutflow={"published number"},
              bins={"binning", "data"}, covariance={"covariance", "correlation"}, likelihood={"likelihood"})  # what RAVEL found public (frame.public), and the rows it settles
BESIDE = ("rate", "efficiency", "generator", "code", "cutflow")  # each of these is used or set aside
WITHOUT = {"data": "the expected limit", "background": "with the study's own prediction in its place", "background uncertainty": "with the known rate exact", "correlation": "with independent errors",
           "signal uncertainty": "with the signal exact", "likelihood": "from the strongest single region or bin", "edge between points": "the nearest excluded point itself",
           "published prediction": "with the study's own calculation in its place", "interference": "from the new state alone", "width": "for a narrow state", "coupling": "with the rate scaled by the square of the coupling",
           "correction factor": "with every factor at 1", "routine normalisation": "with the routine's numbers as it prints them", "covariance": "with its diagonal alone"}  # what the limit without a row is
MAKES = {"eventgeneration", "generation", "recastrun"}  # guides of a step that makes events of its own
FAR = .01  # nobody looks for the cause of less
HIDDEN = "[a published result; you get it after your own]"
# What in a sentence only names a place. Then a number as it is written, 7.889, 7e-4 or 7×10^-4, and what is behind it: per cent, also of a list such as 1.47/1.05/0.38%, or a unit.
PLACES = re.compile(r"https?://\S+|\[[\d\s,;–-]+\]|[\w./-]+\.[A-Za-z]\w*(?::\d+(?:-\d+)?)?|(?i:\b(?:pp?|pages?|lines?|sect?|sections?|figs?|figures?|tab|tables?|eqs?|equations?|refs?|appendix|v|version|run))\b[.\s]*[(\[]?\d[\d.]*(?:\s*(?:-|–|to|and|,)\s*\d[\d.]*)*")
WRITTEN = re.compile(r"(?<![\w.])(\d+(?:\.\d+)?|\.\d+)(?:[eE]([-+]?\d+)|\s*(?:×|\\times|x|·|\*)\s*10\s*\^?\s*\{?([-−]?\d+)\}?)?(?![\w.]*\d)")
BEHIND = re.compile(r"(?P<percent>(?:/\d+(?:\.\d+)?)*\s*\\?(?:%|per ?cent\b|percent\b))|(?P<list>(?:\s*(?:-|–|,|±|and|to)\s*\d+(?:\.\d+)?)+\s*\\?(?:%|per ?cent\b|percent\b))"
                    r"|\s*(?P<unit>(?:/\s*)?(?:[afpnuµμ]b|[kMGT]?eV)(?:\s*\$?\^?\{?\s*[-−⁻]\s*[1¹]\}?\$?)?)(?!\w)|\s*(?P<events>events?)\b")
PLAIN = {"one quarter": 1/4, "one third": 1/3, "one half": 1/2, "two thirds": 2/3, "two": 2., "three": 3., "four": 4.}
COLUMNS = ("event", "repeat", "region", "bin")  # of the table of selected events, before its weights
WHO = dict(producer="first", independent="second")
PLANNED, MEASURED = "account-plan", "account"  # who found an open item: RAVEL in the plan alone, or in the numbers and events of a run
FORMED = dict(combined="how its samples are put together", edges="the edges of its bins", closed="which side of a bin belongs to it", last_open="whether its last bin is open")
OPEN_IN = "Open in "


def _said(row, use=None):
    return row.get(SAYS[use or row["use"]], "").strip()


def _counts(account, row):
    """Whether what is left after a row is a part of the number. A row of a limit has the limit without it. A correction factor, a width or an interference acts on
    the count where no limit is asked for, or where the row names a count."""
    family, limits = KINDS[row["kind"]], account.get("limits") or {}
    return family in {"count", "map"} or family == "measurement" and (not limits or bool(row.get("only")) and not {*row["only"]} & {*limits})


def _means(account):
    """The rows that keep no part of the events: their number is a mean per event. One that a line of the published cutflow does, or that has a published count, is a
    selection of events by its objects, and its number is what is left."""
    does = {*account.get("cutflow", {}).values(), *account.get("left", ())}
    return {r["name"] for r in account["rows"] if r["kind"] in DEFINES and r["name"] not in does and not r.get("published")}


def _sure(text):
    """Whether a sentence on what settled a doubt has a source in it: a file, a page, an address or a number that shows it. A number that is assumed shows nothing."""
    text = text or ""
    return bool(re.search(r"://|[A-Za-z_]\w*\.[A-Za-z]|\w\w/\w\w|(?i:\b(?:pp?|pages?|lines?|sect?|sections?|figs?|figures?|tab|tables?|eqs?|equations?|refs?|step)\b)[.\s]*[(\[]?\w*\d", text)
                or re.search(r"\d", text) and not re.search(r"(?i)\b(?:assum|guess|believ|think|presum|probabl|likely|expect)", text))


def _of(x):
    """What a row or an entry is about. A particle and its antiparticle decay alike."""
    return str(x.get("of") or "events").lstrip("+-")


def _alike(a, b):
    return _of(a) == _of(b) or "events" in (_of(a), _of(b)) or "lepton" in (_of(a), _of(b)) and {_of(a), _of(b)} <= {"lepton", "electron", "muon", "tau"}


def _together(a, b):
    """Whether two rows act on the same number."""
    return not a.get("only") or not b.get("only") or bool({*a["only"]} & {*b["only"]})


def _near(a, b):
    return _finite(a) and _finite(b) and abs(a-b) <= FAR*max(abs(a), abs(b))


def _by(entries, key):
    out = {}
    for x in entries:
        out.setdefault(key(x), []).append(x)
    return out


# What the plan leaves open

def public(s):
    """What RAVEL found of the authors' own, of all papers."""
    there = (s.get("frame") or {}).get("public") or ()
    return [r for x in there.values() for r in x["rows"]] if isinstance(there, dict) else [*there]


def _place(x):
    return next(iter(x.get("files") or ()), x.get("file")) or x["at"]


def _stands(account, x, use):
    """Whether an account uses what RAVEL found, or sets it aside: by its name or the number of its paper, and a used one also by its file or address in a row."""
    names = {n for f in account.get("public", ()) if f["use"] == use for n in f["names"]}
    texts = " ".join(r.get(k, "") for r in account["rows"] for k in SAYS.values()) if use == "used" else ""
    return bool(names & {x.get("name"), x.get("paper") or (x.get("name") or "").partition("/")[0] or None}) or any(at and at in texts for at in (x.get("name"), x["at"], *(x.get("files") or ())))


def settings(s):
    """The settings of the experiment's own samples that the plan goes by, in any account."""
    accounts = [a for x in (s.get("plan") or {}).get("steps", {}).values() if (a := x.get("account"))]
    return [{k: x.get(k) for k in ("name", "signal", "settings")} for x in public(s) if x["kind"] == "generator" and x.get("settings") and any(_stands(a, x, "used") for a in accounts)]


def _found(row, public):
    """What RAVEL found public and this row rests on: it names it, its file or its address."""
    text = " ".join(row.get(k, "") for k in SAYS.values())
    return [x for x in public if any(at and at in text for at in (x.get("name"), x["at"], *(x.get("files") or ())))]


def _rates(x):
    """The authors' rate by mass, in barn."""
    return {m: v*1e-15 for m, v in (x.get("fb") or {}).items()}


def _defines(row):
    """Whether the words of the request define this themselves. That it should be as in the published analysis only points there."""
    said = _said(row, "request")
    return bool(said) and bool(re.search(r"\d", said) or not re.search(r"\b(?:as|like|same|follow\w*|per)\b.*\b(?:publi\w+|paper|analysis|experiment\w*|authors?|collaboration)\b|\breproduc", said, re.I))


def _voices(row):
    """The sources that say something about a row."""
    return [use for use in ("request", "paper", "code", "own") if _said(row, use) and not (use == "code" and row.get("program") == "looked, none public") and not (use == "request" and not _defines(row))]


def _figures(text):
    """The numbers in what a source says, without those that only name its place."""
    text = PLACES.sub(" ", text)
    return {float(x) for x in re.findall(r"(?<![\w.])\d+(?:\.\d+)?(?:[eE][-+]?\d+)?(?![\w.]*\d)", text)}-{0., 1., 2.}


def _unlike(row):
    """Two sources of a row that are called the same and share no number, though both give some: "above 100" and "above 80"."""
    there = [x for use in _voices(row) if (x := _figures(_said(row, use)))]
    return row.get("same") == "yes" and row["kind"] in {"exposure", "trigger", *DEFINES, "cut", "binning"} and any(
        not any(_near(a*f, b) for a in one for b in two for f in (1, .01, 100, 1e-3, 1e3)) for one, two in combinations(there, 2))


def _in(row):
    """The kinds that a number has in it already, by their name or in the usual words, such as the trigger efficiency. What has no kind, such as which states a cross
    section counts, is for the readers of the table. A share of one takes nothing away."""
    out = {}
    for x in row.get("holds", ()):
        if (k := re.split(r"\s*[(:,]", x.strip(), maxsplit=1)[0].lower()) in KINDS:
            out[k] = None
        for part in re.split(r"[,;]|\bbut\b", re.sub(r"\([^)]*\)|:.*", "", x)):
            if not re.search(r"\b(?:no|not|nothing|without|never|except|excl\w*)\b|=\s*1(?:\.0*)?(?![\d.])", part, re.I):
                out |= {k: None for k, words in lookup.CONTAINS.items() if k != "object" and re.search(words, part, re.I)}  # everything identifies something
    return [*out]


def _twice(r, o, x, after):
    """Whether o applies the loss x that r has in it already. Two rows of one kind apply one each, as two cuts or two branching fractions do. Of these only what a
    detector loses is asked about."""
    if x in (o["name"], o["kind"]):
        return x != r["kind"] or after and x in LOSSES and x in _in(o)
    return after and x != r["kind"] and x in _in(o)


def _split(row, closed=False):
    """Whether this row can be read in two ways, so that the same events are counted with both. A doubt of more than one percent is counted also when a source settles
    it: its size then stands beside that source. closed: also one that a source settles and that names no size. The first calculator is asked, and a null answers it."""
    sizes = [float(x) for x in re.findall(r"(\d+(?:\.\d+)?)\s*(?:%|per ?cent)", row.get("open", ""))]
    return _open(row) or row.get("same") in {"no", "cannot tell"} or any(x > 100*FAR for x in sizes) or closed and bool(row.get("open", "").strip()) and not sizes


def _open(row):
    """Whether a doubt stands. One that has beside it what settled it, with the source, does not. Its readers see both."""
    return bool(row.get("open", "").strip()) and not _sure(row.get("settled"))


def _crowds(row):
    """Whether its number was measured on objects of another surrounding than those of a busy signal may have."""
    return row["kind"] in {"object", "isolation", "tag"} and bool(row.get("measured_for", "").strip())


class _Mark(str):
    """A mark on several rows with the same gap. Each has its number in the text, under which the judge settles it (order)."""
    entries = 0


def _marked(text, names, after=""):
    out = _Mark(f"{text}: "+(", ".join(f"({i}) {x}" for i, x in enumerate(names, 1)) if len(names) > 1 else names[0])+after)
    out.entries = len(names)*(len(names) > 1)
    return out


def _key(row):
    """A row as a step can take it over from another one, word for word."""
    return json.dumps({k: x for k, x in row.items() if k not in {"taken", "only", "published", "errors"}}, sort_keys=True)


def marks(account, public=(), known=(), plan=None):
    """What the plan leaves open in its rows. Rows with the same gap share one sentence. public: what RAVEL found of the authors'. known: rows that stand word for
    word in the account of another step, where they are asked about. plan: what the accounts of all steps say together, as one can count what another sets limits with."""
    whole, out, plan = account["rows"], [], plan or {}
    data, signal = (account.get(n) or plan.get(n) for n in ("data", "signal"))
    counting = bool(account.get("numbers")) or not plan.get("counted")  # here, or nowhere in the plan
    rows = [r for r in whole if _key(r) not in known]
    say = lambda text, found, after="": out.append(_marked(text, [r["name"] for r in found], after)) if found else None
    have, state = {r["kind"] for r in whole}, lambda r: r.get("program", "not looked")
    asked = {KINDS[r["kind"]] for r in whole if KINDS[r["kind"]] != "measurement" or not _counts(account, r)} | {family for family, there in (("limit", account.get("limits")), ("measurement", account.get("limits") and data == "a measured distribution"),
                                                                    ("map", counting and signal == "a published map"), ("count", counting and account.get("limits") and data == "counts in regions")) if there}
    held = {x for r in whole for x in _in(r)}
    if gone := [k for k, family in KINDS.items() if family in asked and k not in have | held and k not in account.get("absent", {})]:
        out.append(f"Nothing says what becomes of: {', '.join(gone)}. Each needs a row, or its reason in absent")
    if "count" in asked and "trigger" not in have | held and (why := account.get("absent", {}).get("trigger")) and not _sure(why):
        out.append(f"No source says that the trigger takes nothing away: {why.rstrip('.')}. Every recorded event has passed one. Name the place that says so, or the number that has it in it already")
    if account.get("limits") and (empty := [k for k in ("data", "signal") if not account.get(k)]):
        out.append(f"A limit is asked for, and {' and '.join(empty)} of the account {'is' if len(empty) == 1 else 'are'} empty: what it is set against, and what turns the new state into events or a distribution")
    if not account.get("limits") and (alone := [r for r in rows if KINDS[r["kind"]] == "limit"]):
        say("These rows belong to a limit, and limits names none", alone, ". Put each requested limit, CLs value and mass edge there with its place in the report, and not in numbers: what is left after each row is asked of what is counted")
    if signal == "a routine written here" and counting and not any(r.get("published") for r in whole):
        out.append("The routine is written in this study, and nothing shows that it does what the authors did. Make the authors' own benchmark a number of this account, with what their cutflow or efficiency table has left after each row in published. It is measured before any limit")
    if account.get("limits") and signal == "a published map" and plan.get("made") is False and "generation" not in have | {*account.get("absent", {})}:
        out.append("This limit rests on published numbers alone: no step of this study makes events of its own. Plan the step that does, and hold the published limit against its result. If the published numbers are the answer that was asked for, say so with the words of the request under generation in absent")
    corrected = data == "a measured distribution"  # for the detector
    say("A routine works on true particles and loses none of them by itself. Nothing says where these losses act, or they act nowhere",
        [r for r in rows if r["kind"] in LOSSES and r.get("acts", "") in ({""} if corrected else {"", "nowhere"})] if signal in {"an existing routine", "a routine written here"} else (), ". Where nothing is lost, absent says so with its source")
    if bare := [(r, why) for r in rows if (why := "is empty" if not _said(r) else "names no file, line or address" if r["use"] == "code" and not _sure(_said(r)) else "")]:
        out.append(_marked("What is used has no source and no measurement", [f"{r['name']} ({SAYS[r['use']]} {why})" for r, why in bare]))
    say("The request only points to the published analysis here and defines nothing itself, so its paper and its program count", [r for r in rows if r["use"] == "request" and _said(r) and not _defines(r)])
    there = {r["name"]: [_place(x) for x in public if r["kind"] in PUBLIC.get(x["kind"], ()) and not _stands(account, x, "aside")] for r in rows}
    places = lambda found: "; ".join([*dict.fromkeys(p for r in found for p in there[r["name"]])][:6])
    unread = [r for r in rows if state(r) == "not looked" and not (r["use"] == "request" and _defines(r)) and (there[r["name"]] or r["kind"] in CODE)]
    say("code_does tells what the authors' own program, card, map or table does, and program does not say what it is worth, for", [r for r in unread if _said(r, "code")], ". Look, and say plausible, confirmed, or that none is public")
    unread = [r for r in unread if not _said(r, "code")]
    say("Nobody has looked what the authors' own program, card, map or table does for", unread, ". "+f"RAVEL found public: {places(unread)}. "*bool(places(unread))+"Look it up, write it in code_does with file and line, and say in program what it is worth, or that none is public")
    denied = [r for r in rows if state(r) == "looked, none public" and there[r["name"]]]
    say("The plan says that nothing of the authors is public for", denied, f", and RAVEL found: {places(denied)}")
    say("By the plan the authors' own program is used here, and none is public. What acts is then what this study does itself", [r for r in rows if r["use"] == "code" and state(r) == "looked, none public"])
    files = lambda r: {*re.findall(r"[\w-]+\.[A-Za-z]\w{0,4}\b", r.get("code_does", ""))}
    shown = set().union(*(files(r) for r in whole if r.get("confirmed_by", "").strip()))  # what confirms a program for one row does so for the others
    say("Nothing shows that this program made the published number, though the plan calls it confirmed", [r for r in rows if state(r) == "confirmed" and not r.get("confirmed_by", "").strip() and not files(r) & shown])
    say("The program that made the published number is at hand, and the paper is followed", [r for r in rows if r["use"] == "paper" and state(r) == "confirmed" and _said(r, "code") and r.get("same") != "yes" and r["kind"] != "published number"], ". If the two say the same, use the code")
    say("The request defines this itself, and the plan goes by something else", [r for r in rows if r["use"] != "request" and _defines(r)], ". The definition of the request is the answer, and the other reading runs beside it on the same events")
    say("Nobody says whether paper, program and what this study does itself are the same for", [r for r in rows if len(_voices(r)) > 1 and not r.get("same")], ". Compare them, and answer in same")
    say("The plan calls the sources the same, and they share no number, for", [r for r in rows if _unlike(r)], ". Read both places again, and answer in same")
    say("The sources do not say the same for", [r for r in rows if r.get("same") == "no"], ". The first calculator counts the same events with each reading")
    say("Nobody can tell yet whether the sources say the same for", [r for r in rows if r.get("same") == "cannot tell"], ". Read both places first. Where they differ, the first calculator counts the same events with each reading")
    say("Better than the experiment's own", [r for r in rows if r["use"] == "better"] if account["asks"] == "what the experiment did" or "published number" in have else (), ". The published number does not contain it, so a comparison with that number needs it both ways")
    say("Nobody has said what the number has in it already, or nothing", [r for r in rows if r["kind"] in HOLD and not r.get("holds") and r.get("acts") != "nowhere" and (r["kind"] != "branching or filter" or r.get("value") is not None)], ". If a loss is in it, it must not act again")
    for i, r in enumerate(whole):
        for x in _in(r) if r["kind"] in HOLD | {"weights", "published number"} else ():  # a cut on events is no number that could hold a loss
            if again := [o["name"] for j, o in enumerate(whole) if o is not r and _alike(r, o) and _together(r, o) and _twice(r, o, x, j > i) and not {_key(r), _key(o)} <= {*known}]:
                out.append(f"Counted twice? {r['name']} holds {x} already, and {', '.join(again)} applies it as well")
    for r in rows:
        for x in _found(r, public):
            if (inside := [k for k in x.get("contains", ()) if k not in (r["kind"], *_in(r))]) and r["kind"] in HOLD:
                out.append(f"By the words of its publisher the number behind {r['name']} has this in it already, and holds does not say so: {', '.join(inside)} ({_place(x)})")
            if x.get("open"):
                out.append(f"What RAVEL found is not settled itself, and {r['name']} rests on it: {x['open']} ({_place(x)})")
        ours = _number(dict(value=r.get("value"), unit=r.get("unit", "")))
        for x in public if r["kind"] == "rate" and ours and ours[2] == "b" else ():
            if (theirs := _rates(x)) and _stands(account, x, "used") and not _stands(account, x, "aside") and (y := _against(ours[0], theirs)):
                out.append(f"{r['name']} is {_value(r)}, and {y} ({_place(x)})")
        # What was set aside and is close to it at the same mass may be the same rate in another order, or for another number of states.
        masses = {float(m) for n, p in account["numbers"].items() if not r.get("only") or n in r["only"] for m in re.findall(r"(?<![\d.])\d{2,5}(?![\d.])", f"{n} {p}")}
        near = [(abs(math.log(v)-math.log(ours[0])), v, m, x) for x in public for m, v in _rates(x).items() if v > 0 and _stands(account, x, "aside") and (len(_rates(x)) == 1 or float(m) in masses)] if r["kind"] == "rate" and ours and ours[2] == "b" and ours[0] > 0 else []
        if near and FAR < (best := min(near, key=lambda y: y[0]))[0] < math.log(2):
            why = "; ".join(f["why"] for f in account["public"] if f["use"] == "aside" and _stands(dict(account, public=[f]), best[3], "aside"))
            out.append(f"{r['name']} is {_value(r)}, and the authors' own rate at {best[2]} is {best[1]*1e15:.4g} fb ({_place(best[3])}). The plan sets that aside: {why}")
        if r["kind"] == "published number" and not r.get("corrections"):
            out.append(f"Nobody has said which of the corrections that the paper or its program names are in {r['name']}, and which are not")
        if unsure := [x for x, there in r.get("corrections", {}).items() if there["in_it"] == "unknown"]:
            out.append(f"Nobody knows whether {r['name']} has this in it: {', '.join(unsure)}. Calculate it with and without")
    lines, flows = account.get("cutflow", {}), [x for x in public if x["kind"] == "cutflow" and not _stands(account, x, "aside")]
    if flows and not lines and any(r["kind"] in {"cut", "trigger", "binning"} for r in rows):
        out.append(f"A cutflow is published, and the rows are not held against its lines: {'; '.join(map(_place, flows[:3]))}. Write its lines in cutflow with the row that does each, or set it aside in public with the reason")
    if lines and not any(r.get("published") for r in whole if r["kind"] != "published number") and account.get("numbers"):
        out.append(f"The lines of the published cutflow have their rows, and none of these rows has the number of its line: {'; '.join(f'{x} ({name})' for x, name in lines.items() if name)}. So nothing holds this study's count against the authors' line by line. Each number belongs into published of its row. Where the plan leaves it out, the first calculator sets it beside its own count")
    if alone := [x for x, name in lines.items() if name not in {r["name"] for r in whole}] + [x for t in flows for x in t.get("cuts", ()) if lines and x not in lines]:
        out.append(f"The published cutflow has lines that no row here does: {'; '.join(dict.fromkeys(alone))}")
    out += [x for kind, x in _precision(account) if kind == "divisor"]+[x for x in _starts(account, public) if not {_key(r) for r in whole} <= {*known}]
    return out + [f"{OPEN_IN}{r['name']}: {r['open'].strip()}" for r in rows if _open(r)]


def _events(account, n):
    """The rows and numbers whose product is how many events of this signal were made in the data. A sample size is none of them."""
    given = [(r, x) for r in account["rows"] if r["kind"] in FACTORS and r.get("value") is not None and (not r.get("only") or n in r["only"]) and (x := _number(dict(value=r["value"], unit=r.get("unit", ""))))]
    given = [(r, x) for r, x in given if r["kind"] in {"rate", "exposure"} or 0 < x[0] <= 1]
    return given if sorted(x[2] for _, x in given if x[2]) == ["/b", "b"] else []


def _precision(account):
    """How many simulated events stand behind each published number, from its printed error, and how many were generated if the rate and the exposure are given. It
    says how precise a comparison can be, before anything runs. Two numbers of one sample with very different ones: a column was divided by a wrong number."""
    made, rates = {}, {}
    for r in account["rows"]:
        for n, e in r.get("errors", {}).items() if r["kind"] == "published number" else ():
            if e > 0 and (v := r.get("published", {}).get(n)):
                behind = (v/e)*(v/e)
                if not _finite(behind) or not behind:
                    yield "precision", f"{n} is published as {v:g} ± {e:g}. The event count is outside numerical range"
                    continue
                made.pop(n, None)
                if (expected := _events(account, n)) and _finite(total := behind*math.prod(x[0] for _, x in expected)/abs(v)) and total > 0:
                    made[n], rates[n] = total, [r["name"] for r, _ in expected if r["kind"] == "rate"]
                yield "precision", f"{n} is published as {v:g} ± {e:g}. About {behind:.0f} simulated events stand behind it"+(f", of about {made[n]:.2g} generated" if n in made else "")+f", so no comparison with it can decide less than {e/abs(v)*100:.1f}%"
    if made and max(made.values()) > 2*min(made.values()):
        few, many = min(made, key=made.get), max(made, key=made.get)
        if not rates[few] or rates[few] != rates[many]:
            return
        yield "divisor", f"By their printed errors {few} rests on {made[few]:.2g} generated events and {many} on {made[many]:.2g}, though both have one rate. One of the published columns has another divisor, or other weights"


def _starts(account, public=()):
    """A published step table that does not start with the events that the rows of this account give. Its first line then counts another part of the signal, or a row
    holds what another one applies too. A table that starts with a cut shows nothing yet. One question for all numbers of a table."""
    out = {}
    for n in account["numbers"]:
        given = _events(account, n)
        there = [r for r in account["rows"] if n in r.get("published", {}) and r["kind"] != "published number" and (not r.get("only") or n in r["only"])]
        if len(there) < 2 or not given or _sure((first := there[0]).get("settled")):
            continue
        made, at = math.prod(x[0] for _, x in given), first["published"][n]
        close = max(3*FAR, 2*abs(first.get("errors", {}).get(n, 0.)/at), (.5 if at == int(at) else .05)/abs(at)) if at else 0.
        line = next((f for x in public if x["kind"] == "cutflow" and (f := x.get("first")) and any(_near(at, v) for v in f.get("counts", {}).values())), {})
        late = first["kind"] not in {*FACTORS, "weights"} or line.get("of", "").startswith("after")  # its first line is no longer all events
        if not _finite(made) or made <= 0 or at in (0, 1, 100) or at < 1 < made or not _finite(ratio := at/made) or not ratio or abs(ratio-1) <= close or late and ratio < 1:
            continue
        if any(_near(r["value"]*ratio, y) for r, _ in given for y in _figures(" ".join(r.get(k, "") for k in (*SAYS.values(), "settled")))):
            continue  # the row itself names the other value, such as the rate at the mass of that table
        known = PLAIN | {name: y for r, x in given if not x[2] and x[0] not in (0, 1) for name, y in ((r["name"], x[0]), (f"one over {r['name']}", 1/x[0]), (f"the square of {r['name']}", x[0]*x[0]), (f"one minus {r['name']}", 1-x[0]))}
        near = min(known, key=lambda k: abs(known[k]/ratio-1))
        out.setdefault((f" starts at {at:g} ({first['name']}), and {' times '.join(r['name'] for r, _ in given)} gives {made:.4g}: a factor {ratio:.3g}"+f", close to {near}"*(abs(known[near]/ratio-1) < .1)
               +f". Which part of the signal does the table count, or for which other mass or model is it? Say it in settled of {first['name']}, with its source"), []).append(n)
    return [f"The published table of {' and '.join(names)}{text}" for text, names in out.items()]


def left_open(plan, s):
    """The marks of each step whose number is not there yet. A row that stands word for word in several accounts is asked about once."""
    known, out, found = set(), {}, public(s)
    accounts = {k: plan["steps"][k]["account"] for k in sorted(plan["steps"], key=lambda k: (bool((plan["steps"][k].get("account") or {}).get("like")), k)) if plan["steps"][k].get("account")}
    wide = {n: next((a[n] for a in accounts.values() if a.get(n)), None) for n in ("data", "signal")} | dict(counted=any(a.get("numbers") for a in accounts.values()),
                                                                                                             made=any(MAKES & {*x.get("methods", ())} for x in plan["steps"].values()))
    for k, account in accounts.items():
        if s.get("work", {}).get(k, {}).get("status") != "applied":
            out[k] = marks(account, found, known, wide)
        known |= {_key(r) for r in account["rows"]}
    if out and (silent := [x["name"] for x in found if x["kind"] in BESIDE and x.get("name") and not any(_stands(a, x, use) for a in accounts.values() for use in ("used", "aside"))]):
        next(iter(out.values())).append(f"RAVEL found this public, and no account uses it or sets it aside: {', '.join(silent[:12])}"+f" and {len(silent)-12} more"*(len(silent) > 12)+". Name each in public, with the reason. Several names can share one")
    return out


def _doubt(text, account):
    """The row whose doubt this order repeats, and what settled it by this account. A sentence without a source settles nothing."""
    if name := re.search(rf"{re.escape(OPEN_IN)}([\w.-]+): ", text):
        said = next((r.get("settled", "") for r in account["rows"] if r["name"] == name[1]), "")
        return name[1], said if _sure(said) else ""


def dropped(plan, s):
    """The doubts of earlier plans that this one leaves out without a word on what settled them."""
    there = left_open(plan, s)
    return {k: gone for k in there if (gone := [d["request"] for d in s.get("duties", {}).values() if d["target"] == k and PLANNED in d["sources"] and d["status"] in {"open", "answered"}
            and (x := _doubt(d["request"], plan["steps"][k]["account"])) and not x[1] and not any(t in d["request"] for texts in there.values() for t in texts)])}


def left_behind(plan, s):
    """What was measured in a step that this plan no longer has, and nobody has ruled on it."""
    return [f"Measured in {d['target']}, which this plan no longer has: {d['request']}" for d in s.get("duties", {}).values() if MEASURED in d["sources"] and d["status"] in {"open", "answered"} and d["target"] in s.get("work", {}) and d["target"] not in plan["steps"]]


def aside(step):
    """The numbers of a step that both calculators give and that no account follows, though it follows one of their kind: beside it, or behind a star."""
    paths = [p for _, p, _ in followed(step["account"])]
    alike = lambda f, p: "/" in f and f.rpartition("/")[0] == p.rpartition("/")[0] or "*" in f and re.fullmatch(".*".join(map(re.escape, f.split("*"))), p)
    return [f for f in (step["repeat"] or {}).get("fields", ()) if any(alike(f, p) for p in paths) and not any(p == f or "*" in p and re.fullmatch(".*".join(map(re.escape, p.split("*"))), f) for p in paths)
            and not ("*" in f and sum(bool(re.fullmatch(".*".join(map(re.escape, f.split("*"))), p)) for p in paths) > 1)]  # several behind the star have names already


def advice(plan, s, shown=False):
    """The same for who drafts the plan, with its own open points in one line, and which steps lack an account. shown: for its critic, whose tables have the marks."""
    before = lambda k: {k}.union(*(before(ref.split("/")[0]) for ref in plan["steps"][k]["inputs"].values() if "/" in ref))
    asked = set().union(*(before(ref.split("/")[0]) for ref in [ref for _, ref in bindings.asked(plan)]+[ref for files in plan.get("staged_products", {}).values() for ref in files.values()]))
    covered = set().union(*(before(k) for k, x in plan["steps"].items() if x.get("account")))  # the account of a step reaches back to what it counts
    bare = [k for k, x in plan["steps"].items() if k in asked-covered and x["repeat"] and EVENTS.intersection(x["methods"]) and s.get("work", {}).get(k, {}).get("status") != "applied"]
    own = lambda there: [name for x in there if (name := _doubt(x, dict(rows=())))]
    return ([] if shown else [f"The account of {k}: {x}" for k, there in left_open(plan, s).items() for x in [y for y in there if not _doubt(y, dict(rows=()))]+[
            f"open by your own words: {', '.join(x[0] for x in own(there))}. Settle now what a look into the source can settle. What stays open is work for the calculators and an item for the judge"]*bool(own(there))]) + ([] if shown else [
        f"The account of {k} no longer has a doubt, and settled does not say what settled it: {x}" for k, there in dropped(plan, s).items() for x in there]) + [
        f"{x}. Say in the account that takes its place what settled it" for x in left_behind(plan, s)] + [
        f"The account of {k} follows {some([*x['account']['numbers'], *x['account'].get('limits', {})], 6)}. Both calculators give {some(rest, 6)} as well, and no account says what enters that. Follow each number that is asked for: a star in a path stands for every name" for k, x in plan["steps"].items()
        if x.get("account") and k in asked and (rest := aside(x))] + [
        wording("planner: no account of the numbers", steps=", ".join(bare))]*bool(bare)


def order(s):
    """What the plan in force leaves open is work for the calculator of that step, and the judge rules on it. A reminder that came from the plan alone, and that
    nobody has answered, closes with a plan that settles it. A doubt that this plan only leaves out stays, and so does everything that was measured."""
    now = {(k, wording("calculator: a gap in the account", gap=x)): getattr(x, "entries", 0) for k, there in left_open(s["plan"], s).items() for x in there}
    for d in s["duties"].values():
        if d["sources"] == [PLANNED] and d["status"] == "open" and not d["answers"] and (d["target"], d["request"]) not in now and s["work"].get(d["target"], {}).get("status") != "applied":
            account = (s["plan"]["steps"].get(d["target"]) or {}).get("account")
            if d["request"] in {text for _, text in now}:
                x = None, "The same row stands in the account of another step, and there it is asked about."
            elif account and (x := _doubt(d["request"], account)) and not x[1]:
                continue
            d.update(status="resolved", owner="planner", reason=account and x and x[1] or "The plan in force settles it.")
    for k, text in sorted(now):
        key = board.ask(s, "producer", k, text, basis=s["work"][k]["basis"], source=PLANNED)
        if now[k, text]:
            s["duties"][key]["entries"] = now[k, text]


def measured(s, k, texts):
    """What a measurement of this step shows is an item for the judge each, and only he closes it. The same words in a new measurement are the same item, and any
    other value, row or bin is another one."""
    basis = s["work"][k]["basis"]
    for x in texts:
        d = s["duties"][board.ask(s, "producer", k, x, basis=basis, source=MEASURED)]
        if d["basis"] != basis and basis not in d.get("again", ()):
            d.setdefault("again", []).append(basis)


# What each calculator is given

def acts(account):
    """What the calculators do by it: the rows as the second one gets them, and what only the first is told. A doubt that was added, or a reading that is not
    used, makes no finished step run again."""
    return account and dict({k: x for k, x in blind(account, whole=True).items() if k != "asks"},
                            told=[[r.get("value"), r.get("unit", ""), sorted({*r.get("holds", ())}-{"nothing"}), r.get("measured_for", "")] for r in account["rows"]])


def told(what, role):
    """Of that, the part that this calculator was given."""
    return what and (what if role == "producer" else {k: x for k, x in what.items() if k != "told"})


def _results(account):
    """The published results of what is asked, as the plan marks them: a row of a published number has them, and for each name the last row that has one, where its
    cutflow ends. Each with its unit and whether it is a limit."""
    rows, limits, out = account["rows"], {*account.get("limits", ())}, []
    names = {*account.get("numbers", ()), *limits, *(m for there in account.get("beside", {}).values() for m in there)}
    last = {n: max((i for i, r in enumerate(rows) if n in r.get("published", ()) and r["kind"] != "published number"), default=None) for n in names}
    for i, r in enumerate(rows):
        answer, unit = r["kind"] == "published number", r.get("unit", "")
        out += [(v, unit, n in limits) for n, v in r.get("published", {}).items() if answer or last.get(n) == i]
        if answer and r.get("value") is not None:
            out.append((r["value"], unit, bool(limits and (not r.get("only") or limits & {*r["only"]}))))
    return [(abs(v), u, limit) for v, u, limit in out if v]


def _shows(text, found, value, unit, limit):
    """Whether this number in a sentence is that published result: as it stands, in per cent, in another unit of its kind, or rounded. A short bare number can be
    anything, one behind < or > is a cut, and a mass is a result only where the sentence speaks of a limit."""
    mantissa, power = found[1], (found[2] or found[3] or "0").replace("−", "-")
    if not _finite(w := float(mantissa+"e"+power)) or not w:
        return False
    power = int(power) if len(power) < 4300 else 0
    digits, half = mantissa.replace(".", "").lstrip("0"), .5*float("1e"+str(power-len(mantissa.partition(".")[2])))
    digits = len(digits if "." in mantissa else digits.rstrip("0"))
    behind, theirs = BEHIND.match(text, found.end()), _unit(unit)
    got = behind.groupdict() if behind else {}
    kind, size = (_unit(got["unit"].replace(" ", "")) or ("", 0)) if got.get("unit") else (theirs[0] if theirs else "", 1)
    if not size or kind.startswith("/") and got.get("unit"):  # a luminosity is no result
        return False
    if kind != "b" and re.search(r"[<>≤≥]\s*=?\s*$", text[:found.start()]):
        return False
    if kind == "eV" and not re.search(r"(?i)exclu|limit|ruled out|up to|reach|edge", re.split(r"(?<=[.;!?])\s", text[:found.start()])[-1]+re.split(r"(?<=[.;!?])\s", text[found.start():])[0]):
        return False
    percent = [(value*theirs[1]/.01, 2, 2)] if theirs and not theirs[0] else []
    if got.get("percent"):
        there = percent
    elif got.get("unit"):  # one digit is enough for a cross section
        here = [value*theirs[1]/size] if theirs and theirs[0] == kind else [value*f/size for f in ((1e-12, 1e-15) if kind == "b" else (1e9, 1e12) if value >= 1 else ())] if limit and not (theirs and theirs[0]) else []
        there = [(x, 2, 1 if kind == "b" else 2) for x in here]
    elif got.get("events"):
        there = [(value, 2, 2)] if not theirs or theirs == ("", 1.) else []
    elif "." not in mantissa and not power and digits < 3:
        return False
    else:
        bare = [value]+([value*.01] if theirs == ("", .01) else [value*100] if theirs == ("", 1.) and value < 1 else [])
        there = [(x, 2 if value < .01 else 3, 2) for x in bare] + (percent if got.get("list") else [])
    return any((digits >= exact or w < .01) if math.isclose(w, x, rel_tol=1e-9) else digits >= need and abs(w-x) <= half*(1+1e-9) for x, need, exact in there)


def withheld(text, account):
    """A sentence for the second calculator. Each published result of what it is asked for is taken out of it, and where that stands stays."""
    results, places = _results(account), [x.span() for x in PLACES.finditer(text)]
    answer = lambda x: not any(a < x.end() and x.start() < b for a, b in places) and any(_shows(text, x, *result) for result in results)
    return WRITTEN.sub(lambda x: HIDDEN if answer(x) else x[0], text)


def blind(account, whole=False):
    """The rows for the second calculator: what is used and where that stands, without a number, a doubt, another reading, or what the planner thinks it holds. A
    published result of what is asked is taken out of its sentences too. whole: with them, to see whether a source has changed."""
    said = lambda r, use: _said(r, use) if use == "request" or whole else withheld(_said(r, use), account)
    row = lambda r: {k: r[k] for k in ("name", "kind", "of", "only", "collection", "acts", "use") if r.get(k) not in (None, "", []) and (k, r[k]) != ("of", "events")} | {SAYS[use]: said(r, use) for use in ("own", r["use"]) if _said(r, use)}
    left = [r["name"] for r in account["rows"] if r["kind"] in DEFINES and r["name"] not in _means(account)]  # both calculators give the same thing for a row
    return dict({k: account[k] for k in ("numbers", "beside", "limits", "data", "signal", "asks") if account.get(k) or k == "numbers"} | (dict(left=left) if left else {}), rows=[row(r) for r in account["rows"]])


def to_read(account):
    """What the second calculator looks up itself: each row that goes by a source, with its place. The request stands in its brief."""
    return {r["name"]: f"{r['name']}: {_said(r)}" for r in account["rows"] if r["use"] not in {"own", "request"} and _said(r)}


def followed(account):
    """Each number with its path and the rows that act on it, and after the requested ones the regions beside them. A limit has the rows of a limit, a count those of a count."""
    mine = lambda names, count: [r for r in account["rows"] if _counts(account, r) == count and (not r.get("only") or names & {*r["only"]})]
    beside = {m: (p, mine({n, m}, True)) for n, there in account.get("beside", {}).items() for m, p in there.items() if m not in account["numbers"]}
    return [(n, p, mine({n}, True)) for n, p in account["numbers"].items()] + [(m, *x) for m, x in beside.items()] + [(n, p, mine({n}, False)) for n, p in account.get("limits", {}).items()]


def missing(account, report, role="producer"):
    """What a report leaves out: rows without an entry (a null was thought of), how a number was formed, and the other reading of a row that can be read in two ways
    or rests on this study's own word."""
    out, tables = {}, _tables(report)
    for n, path, rows in followed(account):
        mine = tables.get(n, {})
        given = {r["name"]: x for r in rows if (x := mine.get(r["name"])) is not None}
        gone = [r["name"] for r in rows if r["name"] not in mine] + [f"{k} (there is no number in it)" for k, x in given.items() if _unnumbered(x)]
        gone += ["formed"]*(n in account["numbers"] and not isinstance(_get(mine, ["formed", "samples"]), dict))
        gone += [f"{r['name']}/other" for r in rows if role == "producer" and (_split(r, True) or r["use"] == "own") and r["name"] in given and not (isinstance(x := given[r["name"]], dict) and "other" in x)]
        gone += [f"{r['name']}/kept" for r in rows if role == "producer" and _crowds(r) and isinstance(x := given.get(r["name"]), dict) and ("kept" not in x or x["kept"] is not None and not _shares(x["kept"]))]
        gone += [f"{n} itself (no number stands at {path})"]*(n in account["numbers"] and all(_unnumbered(x) for q in spread(path, report) if (x := _get(report, q)) is not _MISSING))
        out |= {n: gone} if gone else {}
    return out


def unkept(report, folder, outputs):
    """What the table of selected events lacks, held against the report that was made with it: a column, every event, or repeats of the detector step."""
    name = next((n for n in outputs if n.startswith(SELECTED) and (folder/n).is_file()), None)
    if not name:  # the rehearsal itself says that a file is missing
        return []
    lines, seen = 0, set()
    try:
        with (gzip.open if name.endswith(".gz") else open)(folder/name, "rt", newline="") as f:
            rows = csv.reader(f)
            head = [x.strip() for x in next(rows, [])]
            if lost := [x for x in COLUMNS if x not in head]:
                return [f"{name} has no column {', '.join(lost)}"]
            for row in filter(None, rows):
                lines += 1
                seen.add(row[head.index("repeat")])
    except (OSError, EOFError, UnicodeDecodeError, csv.Error, IndexError, zlib.error) as err:
        return [f"{name} cannot be read as a table: {str(err)[:200]}"]
    held = lambda x, key: y if isinstance(x, dict) and isinstance(y := x.get(key), dict) else {}  # a text can stand in any of these places
    formed = [held(x, "formed") for x in _tables(report).values()]
    told = max([int(n[0]) for x in formed if (n := _number(x.get("repeats")))], default=1)
    if not lines and any(v and v[0] for x in formed for y in held(x, "samples").values() if isinstance(y, dict) for v in _entries(y.get("sum")).values()):
        return [f"{name} holds no event, and the report counts some"]
    return [f"{name} holds {len(seen)} of the {told} repeats of the detector step"] if len(seen) < told and lines >= 5*told else []


# The numbers of the reports, row by row

def _number(x, base=True):
    """[value, its uncertainty or None if nobody gave one, kind of unit, relative error of the change in this row, whether it rests on random numbers], in base
    units. None for anything that is no number."""
    x = _read(x)
    x = x if isinstance(x, dict) else dict(value=x)
    if (v := _real(x.get("value"))) is not None:
        kind, size = _unit(u := str(x.get("unit") or "")) or ("per event" if u.endswith("per event") else "", 1.)  # "events" is no unit, nor is another word: two calculators seldom write the same one
        e, step = x.get("uncertainty", x.get("unc")), _real(x.get("step_uncertainty"))
        sides = e if isinstance(e, list) else [*e.values()] if isinstance(e, dict) else [e] if e is not None else [x.get("uncertainty_up"), x.get("uncertainty_down")]
        e = max((abs(y) for y in map(_real, sides) if y is not None), default=None)  # of two sides the larger one
        size = size if base else 1.
        if _finite(v*size) and (not v or v*size) and (e is None or _finite(e*size)):
            return [v*size, None if e is None else e*size, kind, None if step is None else abs(step), x.get("random") in (True, "true", "yes")]


def _real(y):
    """A number, also one that a program wrote as a text, or None."""
    y = _read(y)
    return y if _finite(y) else None


def _entries(x, base=True):
    """The single numbers of a record, a list or a table of them, by their place: {"": number} for one."""
    if isinstance(x, dict) and "value" in x and not isinstance(x["value"], (list, dict)):
        return {"": _number(x, base)}
    if isinstance(x, dict) and "value" in x:  # one record for a whole list
        at = lambda y, k: y[k] if isinstance(y, dict) and k in y or isinstance(y, list) and isinstance(k, int) and k < len(y) else None
        keys = [*x["value"]] if isinstance(x["value"], dict) else range(len(x["value"]))
        parts = {k: {n: at(y, k) if isinstance(y, (list, dict)) else y for n, y in x.items()} for k in keys}
    else:
        parts = x if isinstance(x, dict) else dict(enumerate(x)) if isinstance(x, list) else None
    if parts is None:
        return {} if x is _MISSING else {"": _number(x, base)}
    return {"/".join(filter(None, [str(k), place])): n for k, y in parts.items() for place, n in _entries(y, base).items()}


def _tables(report):
    """What a report says of its numbers, row by row, in one shape. An entry with a record of its own for each bin becomes one record with a table in each field, so
    that what stands beside the value is read there as well."""
    there = report.get("account") if isinstance(report, dict) else None
    return {n: {r: (_joined if r == "formed" else _turned)(x) for r, x in rows.items()} for n, rows in there.items() if isinstance(rows, dict)} if isinstance(there, dict) else {}


def _joined(x):
    """The same for how a number is formed. A sample that one bin does not name adds nothing there."""
    parts = {str(k): y for k, y in (enumerate(x) if isinstance(x, list) else x.items())} if isinstance(x, list) or isinstance(x, dict) and "samples" not in x else {}
    if not parts or not all(isinstance(y, dict) and isinstance(y.get("samples"), dict) and all(isinstance(z, dict) for z in y["samples"].values()) for y in parts.values()):
        return x
    names, first = dict.fromkeys(name for y in parts.values() for name in y["samples"]), next(iter(parts.values()))
    ways = {k: v if all(y.get(k) == v for y in parts.values()) else {at: y.get(k) for at, y in parts.items()} for k, v in first.items() if k != "samples"}
    return dict(ways, samples={name: {k: {at: y["samples"].get(name, dict(sum=0., factor=1.)).get(k) for at, y in parts.items()} for k in ("sum", "factor")} for name in names})


def _turned(x):
    parts = {str(k): _turned(y) for k, y in (enumerate(x) if isinstance(x, list) else x.items())} if isinstance(x, list) or isinstance(x, dict) and "value" not in x else {}
    if not parts or not all(isinstance(y, dict) and "value" in y for y in parts.values()):
        return x
    same = {k: next((y[k] for y in parts.values() if y.get(k) is not None), None) for k in ("kept", "collection", "random") if any(k in y for y in parts.values())}
    out = same | {k: {at: y.get(k) for at, y in parts.items()} for k in dict.fromkeys(k for y in parts.values() for k in y) if k not in {"other", *same}}
    if any("other" in y for y in parts.values()):
        read = {at: _others(y) for at, y in parts.items()}
        out["other"] = {name: {k: {at: y[name][k] for at, y in read.items() if k in y.get(name, {})} for k in dict.fromkeys(k for y in read.values() for k in y.get(name, {}))}
                        for name in dict.fromkeys(name for y in read.values() for name in y)}
    return out


def _others(x):
    """The other readings of an entry by their names. Also one without a name, and one that gives only what is left with it."""
    there = x.get("other") if isinstance(x, dict) else None
    if isinstance(there, list):
        items, there = there, {}
        for i, y in enumerate(items, 1):
            if isinstance(y, dict):
                name = str(y.get("name") or y.get("reading") or i)
                while name in there:
                    name += f" ({i})"
                there[name] = y
    fields = {"gained", "lost", "value"}
    there = {} if not isinstance(there, dict) else {"the other reading": there} if fields & there.keys() else there
    return {str(k): y if isinstance(y, dict) and fields & y.keys() else dict(value=y) for k, y in there.items() if y not in (None, {})}


def _unnumbered(x):
    """Whether something stands there and no number. A null was thought of."""
    def raw(x):
        x = x["value"] if isinstance(x, dict) and "value" in x else x
        return [z for y in (x.values() if isinstance(x, dict) else x) for z in raw(y)] if isinstance(x, (dict, list)) else [x]
    there = raw(x)
    return all(_number(y) is None for y in there) and (not there or any(y is not None for y in there))


def _there(report, path, base=True):
    """Each number under a path by its place: the names that a star stands for, then the place in a list."""
    keys, out = path.removeprefix("=").split("/"), {}
    for q in spread(path, report):
        at = [k for k, p in zip(q, keys if len(keys) == len(q) else path.replace(".", "/").split("/")) if "*" in p]
        if q[-1] == "value" and isinstance(there := _get(report, q[:-1]), dict) and "unit" in there:
            q = q[:-1]  # the unit stands beside it
        out |= {"/".join(filter(None, [*at, place])): x for place, x in _entries(_get(report, q), base).items()}
    return out


def _error(x, y, exact):
    """The relative error of the change from y to x in one calculation, and an upper bound where nobody can know it. The squares may be subtracted only for a part
    of the same events with equal weights."""
    share = lambda n: 0. if not n[1] else n[1]/abs(n[0]) if n[0] else math.inf
    if exact and not x[4]:
        return 0., 0.
    if x[3] is not None and (x[1] is None or y and y[1] is None or not (most := math.hypot(share(x), share(y) if y else 0.)) or x[3] <= 1.1*most):  # one in percent is larger than both errors allow
        return x[3], x[3]
    if x[1] is None or y and y[1] is None:
        return None, 0.
    if not y:
        return share(x), share(x)
    one, two = share(x), share(y)
    if math.isclose(one, two, rel_tol=1e-4) or x[0] and x[1] and y[1] and abs(x[0]) <= abs(y[0]) and math.isclose(x[1]*one, y[1]*two, rel_tol=.02):
        error = math.sqrt(abs(one**2-two**2)) if max(one, two) < 1e154 else math.sqrt(abs(one-two))*math.sqrt(one+two)
        return error, error
    return None, math.hypot(one, two)


def _apart(rows, here, there, exact=False, means=(), count=True):
    """Row by row, how far the second of two lists of numbers is from the first, and which rows could not be compared. A row answers for the part it keeps, never
    for those above it, so errors that cancel show. Where one of them has no number the next row answers for both."""
    since, before, out, blank = [], (None, None), [], {}
    for r in rows:
        name, both = r["name"], (here.get(r["name"]), there.get(r["name"]))
        acts = count and name not in means
        since = [*since, name] if acts else since
        if not all(both):
            blank[name] = "no number in either" if not any(both) else f"no number in the {'first' if both[1] else 'second'}"
            continue
        if both[0][2] != both[1][2]:
            blank[name] = "in two units, "+" and ".join(x[2] or "a plain number" for x in both)
            continue
        at, last = (since, before) if acts else ([name], (None, None))
        if acts:
            since, before = [], both
        if any(y and not y[0] for y in last):
            blank[name] = "nothing was left before it"
            continue
        one, two = (x[0]/y[0] if y else x[0] for x, y in zip(both, last))
        if not all(map(_finite, (one, two))) or any(not v and x[0] for v, x in zip((one, two), both)):
            blank[name] = "outside numerical range"
            continue
        if one == two or abs(two-one) <= FAR*max(abs(one), abs(two)):
            continue
        errors = [_error(x, y, exact) for x, y in zip(both, last)]
        if one and two:
            by, known, bound = (two/one-1)*(1 if one > 0 else -1), None if any(e is None for e, _ in errors) else math.hypot(*(e for e, _ in errors)), math.hypot(*(b for _, b in errors))
        else:  # zero on one side: is the other more than a chance of a few events?
            x = both[0] if one else both[1]
            by, known, bound = -math.copysign(1., one) if one else None, x[1]/abs(x[0]) if x[1] is not None else None, x[1]/abs(x[0]) if x[1] else 0.
        if by is not None and not _finite(100*by) or known is not None and not _finite(100*known):
            blank[name] = "outside numerical range"
            continue
        out.append(dict(row=" and ".join(at), first=one, second=two, by=by, error=known, sure=abs(by or 1.) > 3*(bound if known is None else known), acts=acts))
    return out, blank


def _formed(there, ends):
    """The entries of a number that the sums of its samples do not give, by what stands in the report, and those for which it does not say how they were formed."""
    samples = there.get("samples") if isinstance(there, dict) else None
    parts, off, silent = [], {}, []
    for y in samples.values() if isinstance(samples, dict) else ():
        sums, factor = (_entries(_get(y, [name]), False) if isinstance(y, dict) else {} for name in ("sum", "factor"))
        parts.append({k: n[0]*f[0] for k, n in sums.items() if n and (f := factor.get(k, factor.get("")))})
    way = _way(there.get("combined")) if parts else None
    for k, end in ends.items():
        if end and parts and all(k in p for p in parts):
            total = sum(p[k] for p in parts)/(len(parts) if (way.get(k) if isinstance(way, dict) else way) == "mean" else 1)
            if not _finite(total):
                silent.append(k)
                continue
            off |= {} if abs(total-end[0]) <= FAR/10*max(abs(total), abs(end[0])) else {k: (end[0], total)}
        elif end:
            silent.append(k)
    return off, silent


def _way(x):
    """How a number was formed, in one spelling. A table that gives each entry the same way is that way."""
    if isinstance(x, dict) and x:
        ways = {k: _way(v) for k, v in x.items()}
        first = next(iter(ways.values()))
        return first if all(v == first for v in ways.values()) else ways
    return {"average": "mean", "true": True, "yes": True, "false": False, "no": False}.get(y := x.strip().lower(), y) if isinstance(x, str) else _edges(x)


def drawn(s, k, *reports):
    """Whether a program of this step draws random numbers and no report says in which row. The same events then do not make the same numbers."""
    text = "\n".join(x.get("program", "") for x in s["work"][k].get("code", {}).values())
    said = [r for x in reports for there in _tables(x).values() for r in there.values() if isinstance(r, dict) and "random" in r]
    return not said and bool(re.search(r"\brandom\b|\brng\b|TRandom|RandomState|mt19937|\bgauss\(", text))


def compare(account, left, right=None, same_events=False, drawn=False):
    """What both reports have for each row and each number, how far the two are apart, how far the first is from the authors' own table, what no row accounts for,
    and what could not be compared. Of the numbers that agree in every row only the first few are kept."""
    reports = [left] if right is None else [left, right]
    tables = [_tables(x) for x in reports]
    found = dict(rows={r["name"]: {} for r in account["rows"]}, apart={}, published={}, unexplained=[], blank={}, whole=[], loose=[], unformed=[], nowhere=[], added=[], other=[], kept={}, lists={}, more=0, drawn=same_events and drawn)
    agree, exact, kinds, means = [], same_events and not drawn, {r["name"]: r["kind"] for r in account["rows"]}, _means(account)
    for n, path, rows in followed(account):
        seen = [{r["name"]: _entries(_get(x, [n, r["name"]])) for r in rows} for x in tables]
        ends = [_there(x, path) for x in reports]
        places = [*dict.fromkeys(k for x in ends for k in x)] or [""]
        theirs = [(r["name"], v) for r in rows if r["kind"] != "published number" and (v := _number(dict(value=r.get("published", {}).get(n), uncertainty=r.get("errors", {}).get(n, 0))))] if len(places) == 1 else []
        table = {name: v for (name, v), (_, after) in zip(theirs, [*theirs[1:], ("", [None])]) if v[0] != after[0]}  # one printed number at several rows is what is left after the last of them
        single = [r["name"] for r in rows if r["name"] not in means and r["kind"] not in {*FACTORS, "weights"} and len(places) > 1 and any({*x[r["name"]]} == {""} for x in seen)]
        found["whole"] += [f"{n}: {', '.join(single)}"] if single else []
        for who, x, mine, own, end in zip(WHO.values(), reports, tables, seen, ends):
            wanted = n in account["numbers"] or n in account.get("limits", {})
            found["nowhere"] += [f"{n} ({path}) in the {who} calculation"]*(wanted and not any(end.values()))
            found["added"] += [f"{k} ({n}) in the {who} calculation" for k in mine.get(n, {}) if wanted and k != "formed" and k not in own]
            raw = _there(x, path, False)
            formed, silent = _formed(_get(mine, [n, "formed"]), raw) if n in account["numbers"] else ({}, [])
            found["unformed"] += [f"{_names([_name(n, k) for k in silent])} in the {who} calculation"] if silent else []
            if formed:
                k, (is_, total) = max(formed.items(), key=lambda y: abs(y[1][0]-y[1][1])/max(map(abs, y[1])))
                found["unexplained"].append(f"{_name(n, k)} in the {who} calculation is {is_:.5g}, and its samples give {total:.5g}"+_all(formed, n))
            count = n not in account.get("limits", {})
            last = next((r["name"] for r in reversed(rows) if count and r["name"] not in means and r["kind"] != "published number"), None)
            left_, plain = ({k: v.get(k, v.get("") if len(places) == 1 else None) for k in end} for base in (True, False) for v in [_entries(_get(mine, [n, last or ""]), base)])
            one = _entries(_get(mine, [n, last or ""])).get("") if len(places) > 1 else None  # the same number for every entry
            if last and n in account["numbers"] and (bare := [k for k, e in end.items() if e and not left_[k]]) and not (one and kinds[last] in {*FACTORS, "weights"}):
                found["loose"].append(f"{_names([_name(n, k) for k in bare])} in the {who} calculation, where {last} has {'one number for all' if one else 'no number'}")
            off = [(k, e, y) for k, e in end.items() if e and (y := plain[k] if not e[2] and left_[k] and left_[k][2] else left_[k]) and (not e[2] or y[2] == e[2]) and abs(e[0]-y[0]) > FAR/10*max(abs(e[0]), abs(y[0]))]
            for k, e, y in sorted(off, key=lambda y: -abs(y[1][0]-y[2][0])/max(abs(y[1][0]), abs(y[2][0])))[:1]:
                found["unexplained"].append(f"{_name(n, k)} in the {who} calculation is {e[0]:.5g}, and {y[0]:.5g} is left after the last row: "+(f"a factor of {e[0]/y[0]:.4g}" if y[0] else "the difference")+" stands in no row"+_all({k: (e[0], y[0]) for k, e, y in off}, n))
            for r in rows:
                there = _get(mine, [n, r["name"]])
                if isinstance(there, dict) and isinstance(there.get("collection"), str):
                    found["lists"].setdefault(r["name"], {})[who] = there["collection"]
                found["other"] += _second(n, r["name"], who, there, raw, "*" not in path) if isinstance(there, dict) else []
                if isinstance(there, dict) and (shares := _shares(there.get("kept"))) and abs(shares["ratio"]-1) >= abs(found["kept"].get(r["name"], dict(ratio=1))["ratio"]-1):
                    found["kept"][r["name"]] = shares
        ways = [_get(x, [n, "formed"]) for x in tables]
        alike = len(ends) == 2 and all(a and b and abs(a[0]-b[0]) <= FAR/10*max(abs(a[0]), abs(b[0])) for k in places for a, b in [[x.get(k) for x in ends]])  # what moves no number is no question
        for key, what in FORMED.items() if len(ways) == 2 and all(isinstance(x, dict) for x in ways) and n in account["numbers"] and not alike else ():
            one, two = (_way(x.get(key)) for x in ways)
            if None not in (one, two) and one != two and not (isinstance(one, list) and isinstance(two, list) and len(one) == len(two) and all(map(_finite, one+two)) and all(_near(a, b) for a, b in zip(one, two))):
                found["unexplained"].append(f"The two calculations differ in {n} by {what}: {_brief(one)} and {_brief(two)}")
        acting = [r for r in rows if r["kind"] != "published number"]
        steps = {r["name"] for r in acting if not count or r["name"] not in means}
        for k in places:
            name, both = _name(n, k), [{r: v.get(k, v.get("") if r not in single else None) for r, v in x.items()} for x in seen]
            apart, blank = _apart(acting, *both, exact, means, count) if len(both) == 2 else ([], {})
            authors, _ = _apart(acting, both[0], table, means=means, count=count) if both and table else ([], {})
            found["apart"] |= {name: apart} if apart else {}
            found["published"] |= {name: authors} if authors else {}
            left = len(steps-blank.keys())
            found["blank"] |= {name: dict(rows=blank, only=len(steps) > 1 and left == 1, **({"none": True} if steps and not left else {}), units=[r for r, why in blank.items() if why.startswith("in two")])} if blank and (n in account["numbers"] or n in account.get("limits", {})) else {}
            if apart or authors or len(agree) < 3:
                agree += [] if apart or authors else [name]
                for r in rows:
                    found["rows"][r["name"]][name] = [x.get(r["name"]) for x in both]
            else:
                found["more"] += 1
    return found | dict(other=_across(account, found["other"]))


def _edges(x):
    """The edges of the bins without an upper end that stands for none, such as null or a billion."""
    return x[:-1] if isinstance(x, list) and len(x) > 1 and (x[-1] is None or all(isinstance(v, (int, float)) for v in x[-2:]) and abs(x[-1]) > 100*max(abs(x[-2]), 1)) else x


def _shares(x):
    """What a chain keeps of the objects with nothing beside them and of all, each as a share or as [kept, of how many]."""
    x, out = x if isinstance(x, dict) else {}, []
    for k in ("quiet", "all"):
        v = x.get(k)
        kept, of = v if isinstance(v, list) and len(v) == 2 else (v, None)
        percent = isinstance(raw := _read(kept), dict) and _unit(raw.get("unit")) == ("", .01)
        if not (kept := _number(kept)) or of is not None and not ((of := _number(of)) and of[0] > 0):
            return None
        share = kept[0]/of[0] if of else kept[0]/100 if not percent and 1 < kept[0] <= 100 else kept[0]
        if not 0 <= share <= 1:  # nobody keeps more than there is
            return None
        out.append((share, math.sqrt(max(share*(1-share), 0.)/of[0]) if of else 0.))
    (quiet, one), (every, two) = out
    if quiet > 0 and _finite(every/quiet) and _finite(math.hypot(one, two)/quiet):
        return dict(quiet=quiet, all=every, ratio=every/quiet, error=math.hypot(one, two)/quiet, loss=str(x.get("loss") or "")[:60])


def _busy(x):
    return f"{100*x['quiet']:.1f}% are kept of those with nothing beside them, {100*x['all']:.1f}% of all, that is {x['ratio']:.3f} of it. This loss acts: {x['loss'] or 'nobody has said where'}"


def _names(names, most=8):
    """Names in one breath: bins that follow each other as one range."""
    out = []
    for n in names:
        head, _, k = n.rpartition("/")
        index = int(k) if k.isascii() and k.isdecimal() and len(k) < 4300 and (k == "0" or k[0] != "0") else None
        if out and index is not None and out[-1][0] == head and out[-1][2] == index-1:
            out[-1][2] = index
        else:
            out.append([head if index is not None else n, index, index])
    told = [n if a is None else f"{n}/{a}"[0 if n else 1:]+f" to {b}"*(b > a) for n, a, b in out]
    return ", ".join(told[:most])+f" and {len(told)-most} more"*(len(told) > most)


def _all(entries, n=None):
    """The other entries of the same finding. The mark at the end stands for all of their values, so that a finding with other values is another one."""
    names = [_name(n, k) if n else k for k in entries]
    rounded = lambda y: x if _finite(x := float(f"{y:.4g}")) else y
    return f". So it is in {len(names)} entries: {_names(names)} [{digest([[k, [rounded(y) for y in v if y is not None]] for k, v in entries.items()])[:4]}]" if len(names) > 1 else ""


def _brief(x):
    if isinstance(x, dict):  # a way for each entry of its own
        return ", ".join(f"{k}: {_brief(v)}" for k, v in x.items())[:120]
    if isinstance(x, list):
        return ", ".join(map(_brief, x))[:120] or "none"
    return ("no", "yes")[x] if isinstance(x, bool) else f"{x:g}" if _finite(x) else str(x)[:120]


def _name(n, k):
    return f"{n}/{k}" if k else n


def _second(n, row, who, there, end, bins=True):
    """What the other reading of a row does to the number on the same events, entry by entry and in the number's own unit: what comes in, what goes out, the error of
    the difference and what is there without it. For a limit, the limit with it. bins: whether the entries are parts of one number, so that they can be added."""
    out = []
    for reading, x in _others(there).items():
        gain, loss, err, new = (_entries(x.get(k, _MISSING), False) for k in ("gained", "lost", "uncertainty", "value"))
        if new:
            gain, loss = ({k: max(sign*(v[0]-e[0]), 0.) for k, e in end.items() if e and (v := new.get(k))} for sign in (1, -1))
        else:
            gain, loss = ({k: v[0] for k, v in y.items() if v} for y in (gain, loss))
            loss = {k: abs(v) for k, v in loss.items()}  # some bins give a loss with its sign
        known = [k for k, e in end.items() if e and (k in gain or k in loss) and _finite(gain.get(k, 0.)-loss.get(k, 0.))]
        by = {k: dict(gained=gain.get(k, 0.), lost=loss.get(k, 0.), uncertainty=abs(e[0]) if (e := err.get(k, err.get(""))) else None, was=end[k][0]) for k in known}
        out += [dict(row=row, of=n, who=who, reading=str(reading), bins=bins, by={k: v for k, v in by.items() if v["gained"] or v["lost"]}, known=len(known), entries=sum(map(bool, end.values())))] if known else []
    return out


def _net(v):
    return v["gained"]-v["lost"]


def _far(v):
    """Whether an entry moves by more than one percent and by more than its error. Where nothing was before, anything is more."""
    return abs(_net(v)) > max(FAR*abs(v["was"]), 2*(v["uncertainty"] or 0.))


def _across(account, other):
    """The other readings of the requested numbers, each with the entry that it moves most and with what it does in the regions on the other side of a cut."""
    there = {(x["of"], x["row"], x["who"], x["reading"]): x for x in other}
    out = []
    for x in other:
        if x["of"] in account["numbers"] or x["of"] in account.get("limits", {}):
            at = max(x["by"], key=lambda k: (_far(v := x["by"][k]), abs(_net(v)/v["was"]) if v["was"] else math.inf if _net(v) else 0., v["gained"]+v["lost"]), default="")
            beside = {m: {k: y[k] for k in ("by", "known", "entries")} if (y := there.get((m, x["row"], x["who"], x["reading"]))) else None for m in account.get("beside", {}).get(x["of"], ())}
            out.append(x | dict(number=_name(x["of"], at), at=at) | (dict(beside=beside) if beside else {}))
    return out


NONE = dict(gained=0., lost=0.)
PAIRS = dict(apart=("the first calculation", "the second"), published=("this calculation", "the authors' own table"))


def _both(texts):
    """What is said of the first and of the second calculation in the same words, said once."""
    one, two = (f" in the {who} calculation" for who in WHO.values())
    texts = [*dict.fromkeys(texts)]
    return [x.replace(one, " in both calculations") if one in x and x.replace(one, two) in texts else x for x in texts if not (two in x and x.replace(two, one) in texts)]


def parted(found, small=False):
    """Each row in which two of them part by more than chance, and each factor in no row. After the large runs also each reading that moves a number, and what
    could not be compared."""
    for pair, (one, two) in PAIRS.items():
        there = [(n, x) for n, rows in found[pair].items() for x in rows if x["sure"]]
        for at in dict.fromkeys(x["row"] for _, x in there):
            mine = {n: x for n, x in there if x["row"] == at}
            n, x = max(mine.items(), key=lambda y: abs(y[1]["by"] or 1.))
            yield f"{one[0].upper()+one[1:]} and {two} part in {at}: {x['first']:.4g} and {x['second']:.4g}, that is {_percent(x)} ({n})"+_all({m: (y["first"], y["second"]) for m, y in mine.items()})
    yield from found["unexplained"]
    if found.get("added"):
        yield f"Something acts that has no row in the account: {', '.join(_both(found['added']))}. Say what it is and whether it belongs there"
    if small:
        return
    if found.get("nowhere"):
        yield f"No number stands where the account expects a requested one: {', '.join(_both(found['nowhere']))}. "+("The final number could not be compared" if found["apart"] or found["published"] else "So nothing about it was compared")
    for r, x in found["kept"].items():
        if abs(x["ratio"]-1) > max(FAR, 2*x["error"]) and not re.match(r"(in the map|once)\b", x["loss"].strip().lower()):
            yield f"In {r} {_busy(x)}. An efficiency that was measured on objects with nothing beside them does not hold it. It acts once: in the efficiency or in the events"
    if gaps := [*found["loose"], *(f"{x}, whose sums and factors by sample are not given" for x in found["unformed"])]:
        yield f"Nothing ties these to their rows: {'; '.join(_both(gaps))}. Say what is left there after the last row and which sums and factors make it, or why nobody can"
    there = [y for y in _readings(found) if any(_far(v) for x in y["moves"].values() for v in x["by"].values())]
    while there:  # rows that share a reading are one question
        rows, mine = {*there[0]["rows"]}, []
        while more := [y for y in there if rows & {*y["rows"]}]:
            mine, there, rows = mine+more, [y for y in there if y not in more], rows.union(*(y["rows"] for y in more))
        yield f"{' and '.join(dict.fromkeys(r for y in mine for r in y['rows']))} can be read in another way, and that moves the numbers. {'. '.join(_told(y) for y in mine)}"
    if units := {r: n for n, x in found["blank"].items() for r in x["units"]}:
        yield f"The two calculations give {', '.join(units)} in different units, so they are not compared"
    for n, x in found["blank"].items():
        if x.get("none") and not x["units"]:
            yield f"No row could be compared for {n}: {', '.join(x['rows'])}"
    if only := [n for n, x in found["blank"].items() if x["only"]]:
        yield f"Nothing but one row could be compared for {', '.join(only[:4])}, and errors that cancel would not show. Without a number: {', '.join(found['blank'][only[0]]['rows'])}"


def _readings(found):
    """The other readings, each once: what it does to every number, which rows name it and in which calculation. One that moves every number alike under two rows, or
    in both calculations, is one reading, whatever its names."""
    out = []
    def near(a, b):
        return a["known"] == b["known"] and a["by"].keys() == b["by"].keys() and all(
            abs(v[k]-b["by"][p][k]) <= FAR/10*abs(v["was"]) for p, v in a["by"].items() for k in NONE)
    for (row, who, reading), there in _by(found["other"], lambda x: (x["row"], x["who"], x["reading"])).items():
        moves = {x["number"]: x for x in there}
        if same := next((y for y in out if (both := y["moves"].keys() & moves.keys()) and any(moves[n]["by"] for n in both) and all(near(moves[n], y["moves"][n]) for n in both)
                         and (who not in y["who"] or y["moves"].keys() == moves.keys())), None):
            same.update(rows=[*dict.fromkeys([*same["rows"], row])], who=[*dict.fromkeys([*same["who"], who])], moves=moves | same["moves"])
        else:
            same = dict(rows=[row], who=[who], reading=reading, moves=moves, given={})
            out.append(same)
        for n in moves:
            same["given"].setdefault(n, set()).add(who)
    return out


def _told(y, most=1):
    """A reading with the numbers that it moves most, and the range of the rest."""
    size = lambda x: abs(_net(v)/v["was"]) if (v := x["by"].get(x["at"])) and v["was"] else math.inf if v else 0.
    there = sorted(y["moves"].items(), key=lambda m: -size(m[1]))
    rest = [_net(v)/abs(v["was"])*100 for _, x in there[most:] if (v := x["by"].get(x["at"], NONE | dict(was=1.)))["was"]]
    who = "both calculations" if len(y["who"]) > 1 else f"{y['who'][0]} calculation"
    if not any(x["by"] or any((b or {}).get("by") for b in x.get("beside", {}).values()) for x in y["moves"].values()):
        partial = any(x["known"] < x["entries"] for _, x in there)
        return f"{y['reading']} ({who}): nothing moves"+(" in the entries counted, others not compared" if partial else "")
    only = lambda n: f" (only the {[*y['given'][n]][0]} calculation)" if len(y["given"][n]) < len(y["who"]) else ""
    return f"{y['reading']} ({who}): {'; '.join(f'{n}{only(n)} {_moves(x)}' for n, x in there[:most])}"+(f"; {len(rest)} more by {min(rest):+.1f}%"+f" to {max(rest):+.1f}%"*(max(rest)-min(rest) >= .05) if rest else "")


def _swapped(found, most=3, last=()):
    """What the other readings do to a number, those that raise it apart from those that lower it. One that stands at two rows is one change. last: numbers that
    come behind the rest."""
    there = _by(found["other"], lambda x: (x["number"], x["who"]))
    size = lambda x: abs(_net(v)/v["was"]) if (v := x["by"].get(x["at"])) and v["was"] else float(bool(v))
    for (n, who), rows in sorted(there.items(), key=lambda y: (y[0][0].partition("/")[0] in last, -sum(map(size, y[1]))))[:most]:
        once = _by([x for x in rows if x["by"] and _net(x["by"][x["at"]])], lambda x: (x["reading"], _share(x["by"][x["at"]]), _net(x["by"][x["at"]]) > 0))
        up, down = ([f"{' and '.join(x['row'] for x in same)} ({reading}) {share}" for (reading, share, more), same in once.items() if more == sign] for sign in (True, False))
        part = " (only entries counted)" if any(x["known"] < x["entries"] for x in rows) else ""
        yield f"With the other readings, {n} in the {who} calculation{part}. Up: {', '.join(up) or 'nothing'}. Down: {', '.join(down) or 'nothing'}"


def _share(v):
    return f"{_net(v)/abs(v['was'])*100:+.1f}%" if v["was"] else f"{_net(v):+.4g} where nothing was"


def _moves(x, most=6):
    """What a reading moves in the entry where it moves most. Then every other entry and the regions over a cut, with what comes in and what goes out in each: a
    sum that stays the same can hide a large exchange, and what one bin loses may be in another bin of the neighbour."""
    partial = f" (counted for {x['known']} of {x['entries']} entries only)" if x["known"] < x["entries"] else ""
    if not x["by"] and not any((y or {}).get("by") for y in x.get("beside", {}).values()):
        return "nothing"+partial
    v = x["by"].get(x["at"])
    text = "nothing in the number itself" if not v else _share(v)+(", error not known" if v["uncertainty"] is None else f" ± {v['uncertainty']/abs(v['was'])*100:.1f}%" if v["was"] else f", ± {v['uncertainty']:.2g}")
    text += f". {v['gained']/abs(v['was'])*100:.1f}% come in and {v['lost']/abs(v['was'])*100:.1f}% go out" if v and v["was"] and v["gained"] and v["lost"] else ""
    sides = {x["of"]: x} | x.get("beside", {})
    touched = [*dict.fromkeys(k for y in sides.values() for k in (y or {}).get("by", ()))]
    if len(sides) == 1 and len(touched) < 2:
        return text+partial
    one = lambda k, y: "not counted" if not y or k not in y["by"] and y["known"] < y["entries"] else f"+{y['by'].get(k, NONE)['gained']:.4g} -{y['by'].get(k, NONE)['lost']:.4g}"
    row = lambda k: ", ".join(f"{n} {one(k, y)}" if len(sides) > 1 else one(k, y) for n, y in sides.items())
    size = lambda k: -sum(y["by"][k]["gained"]+y["by"][k]["lost"] for y in sides.values() if y and k in y["by"])
    parts = [f"{k}: "*bool(k)+row(k) for k in sorted(touched, key=size)[:most]]+[f"{len(touched)-most} more entries"]*(len(touched) > most)
    text += (". Over the cut, in and out: " if len(sides) > 1 else ". In and out by entry: ")+"; ".join(parts)
    if all(sides.values()) and x["bins"]:
        every = [v for y in sides.values() for v in y["by"].values()]
        errors = [v["uncertainty"] for v in every]
        part = [f"{n} in {y['known']} of {y['entries']} entries only" for n, y in sides.items() if y["known"] < y["entries"]]
        sums = ", ".join(f"{n} +{sum(v['gained'] for v in y['by'].values()):.4g} -{sum(v['lost'] for v in y['by'].values()):.4g}" for n, y in sides.items())
        text += f". In all: {sums}"*(len(touched) > 1)+f", together {sum(map(_net, every)):+.4g}"+(f" ± {math.hypot(*errors):.2g}" if None not in errors else ", error not known")+f" (counted for {', '.join(part)})"*bool(part)
    return text


def _percent(x):
    size = "something out of nothing" if x["by"] is None else f"{100*x['by']:+.1f}%"
    return size + (", error not known" if x["error"] is None else f" ± {100*x['error']:.1f}%"*bool(x["error"]))


def balance(found, most=3):
    """For the numbers that move most: the rows that raise the second above the first, and apart from them those that lower it. A sum can look good and hide both."""
    for pair, (one, two) in PAIRS.items():
        size = lambda n: -sum(abs(x["by"] or 1.) for x in found[pair][n] if x["acts"])
        for n in sorted(found[pair], key=size)[:most]:
            if rows := [x for x in found[pair][n] if x["acts"]]:
                up, down = ([f"{x['row']} {_percent(x)}" for x in rows if (x["second"] > x["first"]) == sign] for sign in (True, False))
                yield f"From {one} to {two}, {n}. Up: {', '.join(up) or 'nothing'}. Down: {', '.join(down) or 'nothing'}."+(f" Together {100*(math.prod(1+x['by'] for x in rows)-1):+.1f}%" if all(x["by"] is not None and x["first"] > 0 for x in rows) else "")


# What was meant and what was loaded

def _loaded(s, k, work=None):
    """What the runs behind this step left in their event files, logs and cards, as RAVEL has read it: of both calculations of the step, and of the first of each step before it."""
    return [dict(x, step=n, by=role) for n in bindings.lineage(s, k) for role, arm in ((work or s["work"]).get(n) or {}).get("arms", {}).items() if n == k or role == "producer" for x in arm.get("effective", ())]


def _blank(entry):
    return entry["says"].startswith("unknown")


def _reads(program, name):
    """Whether a program's text names this list of an event file. That it uses it for a number, no text shows."""
    return bool(re.search(rf"(?<=['\"/.]){re.escape(name)}(?=['\"/._])|\b{re.escape(name)}\.(?:PT|Eta|Phi|MET)\b", program))


def _fits(row, entry, used=()):
    """Whether something that was found in the events belongs under this row: its kind, its object, and the list from which this calculation takes it."""
    return row["kind"] == entry["kind"] and _alike(row, entry) and (not entry.get("list") or not used or entry["list"] in used)


def _used(s, k, row, found, role, work=None):
    """The lists from which one calculation takes the object of a row: the one its report states, else those that its program names. And whether it stated it."""
    if stated := (found or {}).get("lists", {}).get(row["name"], {}).get(WHO[role]):
        return [stated], True
    text = ((work or s["work"]).get(k, {}).get("code", {}).get(role) or {}).get("program", "")
    return [*dict.fromkeys(x["list"] for x in _loaded(s, k, work) if x.get("list") and row["kind"] == x["kind"] and _alike(row, x) and _reads(text, x["list"]))], False


def contradictions(s, name):
    """What the events of a run that has just come back say against the rows that build on them, each once: what was meant is not always what was loaded. The rate of
    a generator is only shown. It is leading order and divided over samples, so it is never the one of the table."""
    mine = [x for arm in s["work"][name]["arms"].values() for x in arm.get("effective", ())]
    out = {x["mark"]: None for x in mine if x.get("mark")}
    if gone := [x for x in mine if _blank(x)]:
        reasons = dict.fromkeys(x["says"].partition(":")[2].strip(" .") for x in gone)
        out[f"Nobody can say what the events of {name} really hold ({', '.join(dict.fromkeys(x['kind'] for x in gone))}): {'. '.join(reasons)}. Keep the log, the card and an event file, or say what else shows it"] = None
    for k, step in s["plan"]["steps"].items():
        if not step.get("account") or name not in bindings.lineage(s, k):
            continue
        rows, closed = step["account"]["rows"], {}
        share = {r["name"]: v[0] for r in rows if r["kind"] == "branching or filter" and r.get("value") is not None and (v := _number(r))}
        for x in _loaded(s, k):
            if x["step"] != name or x["kind"] != "branching or filter" or not _finite(x.get("value")):
                continue
            powers = [x["value"], x["value"]*x["value"]]  # one or two of these particles in an event
            if mine := [r["name"] for r in rows if r["name"] in share and _of(r) == _of(x) != "events"]:
                out |= {f"{n} is {share[n]:.4g} in the account, and {x['value']:.4g} in what the run loaded: {x['says']} ({x.get('source') or 'no source'})": None for n in mine if not any(_near(p, share[n]) for p in powers)}
            elif x["value"] < 1-FAR/2 and not any(_near(p, y) for p in powers for y in [*share.values(), math.prod(share.values())]) and not any("branching or filter" in _in(r) for r in rows):
                closed[_of(x)] = f"{x['value']:.3g} of {'them' if _of(x) == 'events' else _of(x)}"
        if closed:
            out[f"What the run loaded holds only a part of all decays, and no row says so: {', '.join(closed.values())}"] = None
    return [*out] + [x for x in unnamed(s, name) if x not in out]


def unnamed(s, k):
    """What the detector card did to a list that a program of this step reads, where no row says so."""
    if not (account := s["plan"]["steps"][k].get("account")):
        return
    text = "\n".join(x.get("program", "") for x in s["work"][k].get("code", {}).values())
    left = [x for x in _loaded(s, k) if x.get("list") and x["kind"] in DEFINES and not _blank(x) and _reads(text, x["list"]) and (x["kind"] != "tag" or "Tag" in text) and not any(_fits(r, x) for r in account["rows"])]
    for name, there in _by(left, lambda x: x["list"]).items():
        denied = [f"{k} ({reason})" for k in dict.fromkeys(x["kind"] for x in there) if (reason := account.get("absent", {}).get(k))]
        yield f"The program reads the list {name}, and no row names what was done to it: {' '.join(dict.fromkeys(x['says'] for x in there))}"+f" By the plan this plays no part: {', '.join(denied)}"*bool(denied)


def _listed(text):
    """The names in what a worker wrote about a list, without its file, what stands in brackets and words that name none."""
    bare = re.sub(r"\([^)]*\)|[\w./-]+\.(?:csv|root|txt|json|hepmc|lhe|h5|parquet)(?:\.gz)?\b", " ", text)
    return {x.lower() for x in re.findall(r"[A-Za-z_]\w*", bare)}-{"a", "of", "the", "from", "in", "and", "with", "column", "columns", "list", "file", "branch", "tree", "events", "delphes"}


def lists(s, k, found=None):
    """The objects that the two calculations take from different lists of the same event files, or from another list than the account names. A list that a program
    names is not always the one it uses, so where the report does not state it, this says that nobody can tell."""
    entries = [x for x in _loaded(s, k) if x.get("list") and x["by"] == "producer"]
    own, code = any(x["step"] == k for x in entries), s["work"][k].get("code", {})  # each made its own events: then the names of the two say nothing
    unsure = {}
    for r in s["plan"]["steps"][k]["account"]["rows"]:
        if r["kind"] not in DEFINES:
            continue
        there = [*dict.fromkeys(x["list"] for x in entries if x["kind"] == r["kind"] and _alike(r, x))]
        used = {role: _used(s, k, r, found, role) for role in WHO if role in code}
        one, two = (used.get(role, ([], False)) for role in WHO)
        want = r.get("collection") if re.fullmatch(r"[\w.-]+", r.get("collection") or "") else ""  # a sentence is no name
        if there and want and want not in there:
            yield f"{r['name']}: the detector card fills no list {want} with this, only {', '.join(there)}"
        elif want and one[0] and not any(_listed(want) & _listed(x) for x in one[0]):
            yield f"{r['name']}: the account names the list {want}, and the first program reads {', '.join(one[0])}"
        if len(one[0]) == len(two[0]) == 1 and not _listed(one[0][0]) & _listed(two[0][0]) and not own:
            yield f"{r['name']}: the two programs read different lists of the event file, {one[0][0]} and {two[0][0]}"
        for role, (names, stated) in used.items():
            if not stated and len(names) > 1:
                unsure.setdefault(f"the {WHO[role]} program names {', '.join(names)}", []).append(r["name"])
    for what, names in unsure.items():
        yield f"From which list of the event file {', '.join(names)} is taken cannot be told: {what}, and its report does not say"


def otherwise(s, k):
    """The rows whose source gives the second calculator another number than the plan took from it, or another content. What both take from the plan, their
    agreement does not test."""
    read = (s["work"][k].get("code", {}).get("independent") or {}).get("orders") or {}
    for r in s["plan"]["steps"][k]["account"]["rows"]:
        x = read.get(r["name"], {})
        there = [float(n) for n in re.findall(r"[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?", x.get("did", "").replace(",", "").replace("−", "-"))] if x.get("file") else []
        there = [x["value"]] if x.get("value") is not None else there if len(there) == 1 else ()  # of several numbers in a sentence nobody knows which it took
        if r.get("value") is not None and there and not any(_near(n*f, r["value"]) for n in there for f in (1, .01, 1e3, 1e-3)):  # in percent, or pb for fb
            yield r["name"], f"{r['name']} is {_value(r)} in the plan, and the second calculator reads {there[0]:g} at its source: {x['did'][:300]} ({x['file']})"
        one, two = ({*_in(y)}-{r["kind"]} for y in (r, x))  # that an isolation holds an isolation says nothing new
        if r["kind"] in HOLD and r.get("holds") and x.get("holds") and one != two:
            yield r["name"], f"{r['name']} has in it already, by the plan: {', '.join(sorted(one)) or 'nothing'}. The second calculator reads at its source: {', '.join(sorted(two)) or 'nothing'}"


def _against(ours, theirs, name=""):
    """How a rate of this study, in barn, stands to the authors' own: at the mass that a name gives, between two of theirs if need be, else at the closest one."""
    ms = {float(m): v for m, v in theirs.items() if v > 0}
    for m in map(float, re.findall(r"(?<![\d.])\d{2,5}(?:\.\d+)?(?![\d.])", name)):
        low, high = max((x for x in ms if x <= m), default=None), min((x for x in ms if x >= m), default=None)
        if None not in (low, high):
            there = ms[low] if low == high else ms[low]*(ms[high]/ms[low])**((m-low)/(high-low))
            exact = low == high  # between two of them their curve is only roughly known
            return None if abs(ours-there) <= FAR*(1 if exact else 5)*max(ours, there) else f"the authors' own rate at {m:g} is {'' if exact else 'about '}{there*1e15:.4g} fb"
    if ms and not any(_near(ours, v) for v in ms.values()):
        m = min(ms, key=lambda m: abs(math.log(ms[m])-math.log(ours)) if ours > 0 else ms[m])
        far = ours <= 0 or not 1/3 < ms[m]/ours < 3
        return f"the authors' own rates are far from that, {ms[m]*1e15:.4g} fb at {m:g} at the nearest. If they are for another signal, set them aside in public" if far else f"the authors' own rate that comes closest is {ms[m]*1e15:.4g} fb at {m:g}"


def rates(s, k, found):
    """The rate that went into a number, held against the authors' own if the account rests on it."""
    account = s["plan"]["steps"][k]["account"]
    for r in account["rows"]:
        for x in public(s) if r["kind"] == "rate" and r.get("value") is None else ():
            if (theirs := _rates(x)) and _stands(account, x, "used") and not _stands(account, x, "aside"):
                off = {n: (both[0][0], y) for n, both in found["rows"].get(r["name"], {}).items() if both and both[0] and both[0][2] == "b" and (y := _against(both[0][0], theirs, n))}
                for n, (ours, y) in [*off.items()][:1]:
                    yield f"{r['name']} is {ours*1e15:.4g} fb for {n}, and {y} ({_place(x)})"+(f". So it is for {_names([*off])}" if len(off) > 1 else "")


def uncounted(s, k, found):
    """The rows that can be read in two ways by the plan, and whose other reading nobody has counted."""
    counted = {x["row"] for x in found["other"]}
    if left := [r["name"] for r in s["plan"]["steps"][k]["account"]["rows"] if _split(r) and r["name"] not in counted]:
        yield f"By the plan these can be read in two ways, and no calculation gives a count with the other one: {', '.join(left)}"


def noticed(s, k, found, small=False):
    """What the two calculations of a step leave to settle: an item of its own for the judge each, whatever the last numbers say. Two that agree with each other
    can both contradict their own rows."""
    return _both([*parted(found, small), *lists(s, k, found), *rates(s, k, found), *(() if small else uncounted(s, k, found)), *(text for _, text in otherwise(s, k))])


# What the readers see

def of(s, k, work=None):
    """The account of a step with all that is known about it: what both calculators found, what the second has read at its source, what the events say, and what is open."""
    w = (work or s["work"]).get(k, {})
    read = (w.get("code", {}).get("independent") or {}).get("orders") or {}
    return dict(account=s["plan"]["steps"][k]["account"], found=w.get("comparison", {}).get("account"), public={r["name"]: x for r in s["plan"]["steps"][k]["account"]["rows"] if (x := [lookup.words(y, True) for y in _found(r, public(s))[:3]])}, read={n: x["did"] for n, x in read.items() if x.get("file")}, loaded=_loaded(s, k, work),
                small={n: x for n, x in w.get("small", {}).items() if n != "found"} if w.get("small", {}).get("rows") else {},
                marks=[d["request"]+" (found before this step was measured again)"*(MEASURED in d["sources"] and w.get("basis") not in (d["basis"], *d.get("again", ()))) for d in s["duties"].values()
                       if {PLANNED, MEASURED}.intersection(d["sources"]) and d["target"] == k and d["status"] in {"open", "answered"}])


def message(subject):
    """The accounts that concern this worker, as the beginning of its assignment."""
    rows, known, out = subject.get("account") or (subject.get("evidence") or {}).get("account") or {}, {}, []
    for k in sorted(rows, key=lambda k: (bool(rows[k]["account"].get("like")), k)):
        out.append(f"Step {k}\n{table(**rows[k], short=len(rows) > 1, seen=known)}")
        known = {_key(r): k for r in rows[k]["account"]["rows"]} | known
    return "\n\n".join(out)


def _value(row):
    return "" if row.get("value") is None else f"{row['value']:g} {row.get('unit', '')}".rstrip()


def _amount(x):
    size, unit = {"b": (1e15, " fb"), "/b": (1e-15, " fb^-1"), "eV": (1e-9, " GeV")}.get(x[2] if x else "", (1., ""))
    if x and (not _finite(x[0]*size) or x[1] and not _finite(x[1]*size)):
        size, unit = 1., " "+x[2]
    return "no number" if not x else f"{x[0]*size:.4g}"+(" (no error given)" if x[1] is None else f" ± {x[1]*size:.2g}"*bool(x[1]))+unit


LABELS = dict(request="The request itself", paper="Paper", code="Program", better="Better", own="This study")


def _shown(account, found, most, last=()):
    """The numbers that a reader sees: first those that part, then others, and how many more there are. last: those that come behind the rest."""
    names = [*dict.fromkeys(n for there in (found or {}).get("rows", {}).values() for n in there)] or [n for n, _, _ in followed(account)]
    first = [n for n in names if found and (n in found["apart"] or n in found["published"])]
    names = sorted([*first, *(n for n in names if n not in first)], key=lambda n: n.partition("/")[0] in last)
    return names[:most], len(names)-len(names[:most])+(found or {}).get("more", 0)


def table(account, found=None, marks=(), read=None, loaded=(), small=None, short=False, most=3, seen=(), public=None):
    """The account as its readers see it. seen: rows that they have read word for word in the account of another step. public: what RAVEL found behind a row."""
    clip = lambda x: x if not short or len(x) < 220 else x[:200].rstrip()+" ..."
    known, means = [x for x in loaded if not _blank(x)], _means(account)
    (numbers, more), readings = _shown(account, found, most), _readings(found) if found else []
    beside = {m: n for n, there in account.get("beside", {}).items() for m in there}
    out = [f"The request asks for {account['asks']}. Followed: "+", ".join(f"{n} ({p}{f', beside {beside[n]}' if n in beside else ''})" for n, p, _ in followed(account))+"."]
    if account.get("data") and account.get("signal"):
        out.append(f"The limit is set against {account['data']}, and the new state enters by {account['signal']}.")
    for i, r in enumerate(account["rows"], 1):
        step, state = dict(seen).get(_key(r)), r.get("program", "not looked")
        words = [f"{LABELS[use]}"+f" ({state})"*(use == "code")+f": {clip(_said(r, use))}"+" (used)"*(r["use"] == use) for use in SAYS if _said(r, use)]
        words += ["Program: none is public"]*(state == "looked, none public" and not _said(r, "code"))
        words += [f"{label}: {clip(x if isinstance(x, str) else ', '.join(x))}" for label, x in (("Confirmed by", r.get("confirmed_by")), ("Do they say the same", r.get("same")),
                  ("List in the event file", r.get("collection")), ("In it already", r.get("holds")), ("Acts", r.get("acts")),
                  ("Corrections in it", [f"{x}: {there['in_it']} ({there['source']})" for x, there in r.get("corrections", {}).items()]),
                  ("Measured for", r.get("measured_for")), ("Was open", r.get("open") if r.get("open") and not _open(r) else ""), ("Settled", r.get("settled")), ("Read there by the second calculator", (read or {}).get(r["name"]))) if x]
        if step and (again := re.fullmatch(rf"(.*)(: word for word as in {re.escape(step)})", out[-1])):
            out[-1] = f"{again[1]}, {i}. {r['name']}{again[2]}"
        elif step:
            out.append(f"{i}. {r['name']}: word for word as in {step}")
        else:
            out.append(f"{i}. {r['name']} [{r['kind']}{', '+_of(r) if _of(r) != 'events' else ''}{', only for '+', '.join(r['only']) if r.get('only') else ''}]"+(f" {_value(r)}" if _value(r) else "")+": "+" | ".join(words))
        out += [f"   What RAVEL found public behind it: {x}" for x in (public or {}).get(r["name"], ()) if not step]
        if not found and not _counts(account, r) and r["kind"] in WITHOUT and not step:
            out.append(f"   The limit without it: {WITHOUT[r['kind']]}")
        if r["name"] in means and not found:
            out.append("   Its number is the mean per event, before any cut")
        if _crowds(r) and not found:
            out.append("   Beside its entry stands kept: what the chain keeps of those with nothing beside them, and of all")
        out += [f"   Of these objects {_busy(x)}"] if (x := (found or {}).get("kept", {}).get(r["name"])) else []
        used = {who: name for who, name in (found or {}).get("lists", {}).get(r["name"], {}).items()}
        out += [f"   Taken from the list: {', '.join(f'{name} ({who})' for who, name in used.items())}"]*bool(used)
        out += [f"   In the events of {where}: {clip(' '.join(x['says'] for x in there))} ({'; '.join(dict.fromkeys(x['source'] for x in there if x.get('source'))) or 'no source'})"
                for where, there in _by([x for x in known if _fits(r, x, {*used.values()} or {r.get("collection") or None}-{None})], lambda x: f"{x['step']}, {WHO[x['by']]} calculation").items()]
        there = (found or {}).get("rows", {}).get(r["name"], {})
        if shown := [f"{n} {' and '.join(map(_amount, there[n]))}"+(f", published {r['published'][n]:.5g}" if n in r.get("published", {}) else "") for n in numbers if any(there.get(n) or ())]:
            out.append(("   Without it" if not _counts(account, r) else "   Mean per event" if r["name"] in means else "   Left")+", first and second calculation: "+"; ".join(shown))
        out += [f"   With another reading, {_told(y)}" if y["rows"][0] == r["name"] else f"   With another reading, {y['reading']}: see {y['rows'][0]}" for y in readings if r["name"] in y["rows"]]
    if gone := {k: x for k, x in account.get("absent", {}).items() if k not in {r["kind"] for r in account["rows"]}}:
        out.append(f"No row, and why: {'; '.join(f'{k} ({clip(x)})' for k, x in gone.items())}")
    out += [f"In the events of {where}, and in no row: {', '.join(dict.fromkeys(x['kind']+f' of {_of(x)}'*(_of(x) != 'events') for x in there))}. The same entry of the evidence has them under loaded"
            for where, there in _by([x for x in known if not any(_fits(r, x) for r in account["rows"])], lambda x: x["step"]).items()]
    out += [f"Of {where} {', '.join(dict.fromkeys(x['kind'] for x in there))}: {says}" for (where, says), there in _by([x for x in loaded if _blank(x)], lambda x: (x["step"], x["says"])).items()]
    out += [x for kind, x in _precision(account) if kind != "divisor"]
    if small:
        changed = [who for r, who in WHO.items() if small.get("looked", {}).get(r)]
        out.append(f"What the two small runs before the large ones showed: {'. '.join(small['rows'])}. "+(f"What held: {' '.join(small['said'])} " if small.get("said") else "")
                   +(f"Changed after that: the {' and the '.join(changed)} program." if changed else "No program was changed after that."))
    if found:
        out += [f"{more} more numbers do not part in any row. found in the same entry of the evidence has the first of them, the reports have all"]*bool(more and len(numbers) and not (found["apart"].keys() | found["published"].keys() | found["blank"].keys())-{*numbers})
        out += balance(found)
        out += [f"Not compared for {n}: {', '.join(f'{r} ({why})' for r, why in x['rows'].items())}" for n, x in [*found["blank"].items()][:most]]
        out += [f"One number for a whole list, so not followed for its entries: {'; '.join(found['whole'][:most])}"]*bool(found["whole"])
        out += ["A program draws random numbers, and no report says in which row. So the errors are those of two samples, although both read the same events"]*found["drawn"]
        out += _swapped(found)
        tried = {x["row"]: ", its other reading is counted above" for x in found["other"]}
        alone = [(r["name"], r["use"] == "own") for r in account["rows"] if r["use"] == "own" or r["name"] in to_read(account) and r["name"] not in (read or ())]
        if alone:
            out.append("Both calculations were told this, so that they agree there proves nothing: "+", ".join(f"{n} ({'this study by itself' if own else 'read by the planner alone'}{tried.get(n, ', and no other reading was counted' if own else '')})" for n, own in alone))
    return "\n".join(out + [f"! {x}" for x in marks])


def page(account, found=None, most=2, seen=()):
    """The same for who reads the report. seen: rows that stand word for word in an earlier account."""
    printed, means = {n for r in account["rows"] for n in r.get("published", {})}, _means(account)  # what the authors printed is the check, and the reader asked for the others
    cell, (numbers, more) = lambda x: str(x).replace("|", "/").replace("\n", " ").strip(), _shown(account, found, most, printed)
    out = ["| What acts | How it is taken here | "+" | ".join(cell(n.replace("_", " ")) for n in numbers)+" |", "|---|---|"+"---|"*len(numbers)]
    for r in account["rows"]:
        there, step = (found or {}).get("rows", {}).get(r["name"], {}), dict(seen).get(_key(r))
        out.append(f"| {cell(r['name'].replace('_', ' '))} | {f'As in {step}' if step else cell(' '.join(filter(None, [_value(r), _said(r)])))} | "+" | ".join(cell(("without it " if not _counts(account, r) else "")+" and ".join(said)+" per event"*(r["name"] in means) if any(there.get(n) or ()) and (said := [_amount(x) for x in there[n]]) else "") for n in numbers)+" |")
    return "\n".join(out + [""]*bool(more or (found or {}).get("other")) + [f"The same was followed for {more} more numbers."]*bool(more) + [f"{x}." for x in _swapped(found or dict(other=[]), last=printed)])


def pages(steps, plan, work):
    """The accounts of these steps for the report, with what both calculators found."""
    seen = {}
    for k in sorted(dict.fromkeys(steps), key=lambda k: bool((plan["steps"].get(k, {}).get("account") or {}).get("like"))):
        if k in work and (x := plan["steps"].get(k, {}).get("account")):
            yield f"## What enters the numbers: {k}\n\nIn the order in which it acts. The cells give what is left after each row, in the first and in the second calculation.\n\n{page(x, work[k].get('comparison', {}).get('account'), seen=seen)}\n"
            seen = {_key(r): k for r in x["rows"]} | seen


def apart(plan, steps):
    """A plan for readers who get the accounts of these steps beside it, so that each row stands in one place."""
    return plan | dict(steps={k: {n: y for n, y in x.items() if n != "account"} if k in steps else x for k, x in plan["steps"].items()})


def light(x):
    """A record for a worker's files. In a plan each account has the rows that were written for it, and names in like the step that has the others."""
    if isinstance(x, list):
        return [light(y) for y in x]
    if not isinstance(x, dict):
        return x
    x = {k: light(y) for k, y in x.items()}
    if isinstance(steps := x.get("steps"), dict):
        x["steps"] = {k: y | dict(account=y["account"] | dict(rows=[r for r in y["account"]["rows"] if not r.get("taken")])) if isinstance(y, dict) and isinstance(a := y.get("account"), dict) and a.get("like") and isinstance(a.get("rows"), list) and all(isinstance(r, dict) for r in a["rows"]) else y for k, y in steps.items()}
    return x

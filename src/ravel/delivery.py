"""The delivery worker. It asks whether the files have the form, the names and the folders that the request asks for, while the reviewers read.
Nothing waits for it. It changes no number, and the record keeps every file as it was calculated."""

import csv
import io
import json
import math
import re
from collections import Counter
from contextlib import suppress
from decimal import Decimal
from os.path import commonprefix
from typing import Annotated

import yaml
from pydantic import Field, StringConstraints

from . import bindings, bridge
from .archive import digest
from .comparison import _MISSING, _get, apart, beside, rows, some, spread
from .knowledge import wording
from .review import DATA, HASH, TEXTS
from .spec import Name, Spec, Text

SECONDS, LARGE = 480, 5*10**6
NUMBER = re.compile(r"(?<![\w.])[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d{1,9})?(?!\w)")
WORD = re.compile(r"[^\W\d]\w*")
NAN = re.compile(r'("(?:[^"\\]|\\.)*")|-?\b(?:NaN|Infinity)\b')  # and any text in quotes, which stays
TABLES = (*DATA, ".dat", ".tsv")
Place = Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9][\w.-]*(/[A-Za-z0-9][\w.-]*){0,7}$", max_length=200)]


class Delivery(Spec):
    asked: Text = Field(description="What the request and its files ask of the delivery, in their own words: file names, folders, form, columns or keys, units, figures, comparisons. Say so if they ask for nothing in particular")
    files: dict[Name, str] = Field({}, description="Only a requested file that does not have the form or the names asked for: its name, and where the file you wrote in its place is under /work. No report in prose, unless its form was supplied")
    folders: dict[Place, str] = Field({}, max_length=200, description="Only if the request names a place: each place, such as limits/table.csv, with the name of the delivered file that goes there. If the request wants a table or a text there and no delivered file is one: where the file you wrote for it is under /work, with numbers of the finished files only")
    missing: list[Text] = Field([], description="What the request asks for and no file has, or what would need another number, unit or picture. One line each")


class Place(Spec):
    file: Name
    old: str = Field(min_length=1, description="The wrong words, copied letter by letter from this file. They stand there exactly once")
    new: str = Field(description="The right words in their place, as short as the old ones, or nothing")
    shown_by: Text = Field(description="The file and the place in it, or the calculation, that shows it")


class Reading(Spec):
    checked: dict[str, Text] = Field(min_length=1, description="Your finding on every entry of sentences, under its number: right, wrong or not shown, with the file and place or the calculation")
    replacements: list[Place] = Field([], description="Only for what you have shown to be wrong. The same mistake in two places is two replacements")


def read(file):
    """The text of a file. None for a picture or an event file, and for one too large to check."""
    try:
        return file.read_text("utf-8") if file.stat().st_size <= LARGE else None
    except UnicodeDecodeError:
        return None


def numbers(text):
    return [Decimal(x) for x in NUMBER.findall(text or "")]


def lost(form, text):
    """The words and numbers of a supplied form that a filled copy no longer has. An empty place is neither."""
    words = lambda x: {w for w in WORD.findall(x) if w.lower() not in {"null", "none", "nan"}}
    return sorted(words(form)-words(text)) + [str(x) for x in Counter(numbers(form))-Counter(numbers(text))]


def leaves(value, at=()):
    """Each number of a data file with its place. A sentence about numbers is a sentence."""
    if isinstance(value, dict | list):
        for k, v in value.items() if isinstance(value, dict) else enumerate(value):
            yield from leaves(v, (*at, str(k)))
    elif not isinstance(value, bool):
        with suppress(TypeError, ValueError):  # an event number has more digits than a float holds
            yield at, int(value) if re.fullmatch(r"\s*[-+]?\d+\s*", str(value)) else float(value)


def measured(value):
    """The numbers of a quantity, a list or a group without their errors, and each yes or no."""
    if isinstance(value, dict | list):
        errors = isinstance(value, dict) and {*beside(value).values()}
        return [x for v in (value if isinstance(value, list) else [value["value"]] if "value" in value else [v for k, v in value.items() if k not in errors]) for x in measured(v)]
    return [(bool, value)] if isinstance(value, bool) else [(type(value) is str, x) for _, x in leaves(value) if x == x]


def table(archive, name, h):
    """What a data file holds."""
    if (text := read(archive.get(h))) is None:
        raise ValueError(f"{name}: only a text of at most {LARGE//10**6} MB can be checked here")
    try:
        return list(csv.DictReader(io.StringIO(text))) if name.endswith(".csv") else json.loads(text) if name.endswith(".json") else list(yaml.safe_load_all(text))
    except (ValueError, yaml.YAMLError, csv.Error) as err:
        raise ValueError(f"{name}: your version cannot be read as such a file: {str(err)[:300]}") from None


STATISTICAL = re.compile(r"(?i)stats?(?![a-z])|statistic")


def quantities(x):
    """A table in the layout of public data: a value with the list of errors beside it is a value with its uncertainty, with the statistical one if the list names it."""
    if isinstance(x, list):
        return [*map(quantities, x)]
    if not isinstance(x, dict):
        return x
    if "value" in x and "uncertainty" not in x and isinstance(x.get("errors"), list):
        sizes = [(str(e.get("label")), max((abs(v) for v in (e.get("symerror"), *(e.get("asymerror") or {}).values()) if isinstance(v, (int, float))), default=0)) for e in x["errors"] if isinstance(e, dict)]
        return x | dict(uncertainty=math.hypot(*([v for name, v in sizes if STATISTICAL.search(name)] or [v for _, v in sizes])))
    return {k: quantities(v) for k, v in x.items()}


def record(archive, name, h, path=""):
    """What a data file holds, as a judge names places in it: the cells of a table as numbers, a value with the list of errors beside it as a value with its uncertainty."""
    x = table(archive, name, h)
    if name.endswith(".csv"):
        number, names = lambda v: next((n for _, n in leaves(v)), v), [str(next(iter(row.values()), None)) for row in x]
        x = [{k: number(v) for k, v in row.items()} for row in x]
        if path and len({*names}) == len(x) > 1 and rows(named := dict(zip(names, x)), path):
            x = named  # a row is told by its first column, as in a file of another order, unless the judge counts the rows
    elif name.endswith((".yaml", ".yml")):  # its documents, one or several, are one table, unless a name stands in two of them
        x = [d for d in x if d is not None]
        if all(isinstance(d, dict) for d in x) and len(one := {k: v for d in x for k, v in d.items()}) == sum(map(len, x)):
            x = one
        x = quantities(x[0] if isinstance(x, list) and len(x) == 1 else x)
    return x


def changed(archive, before, after):
    """Was and is: each number that differs between two sets of files, how far in percent, and in percent the error of that difference where its values have one. The farthest first."""
    out = []
    for n in sorted(before.keys() & after.keys()):
        if n.endswith(DATA) and before[n] != after[n]:
            with suppress(ValueError):  # no table, or another kind of unit: nobody can hold these two against each other
                out += [dict(file=n, at=m["at"], was=m["delivered"], now=m["other"], percent=m["percent"], **{"error_of_the_difference": x for x in [m["spread"]] if x})
                        for m in apart(*(rows(record(archive, n, x[n])) for x in (before, after))) if m["delivered"] != m["other"]]
    return sorted(out, key=lambda m: (m["percent"] is not None, -abs(m["percent"] or 0)))


def stays(archive, name, one, two):
    """Do these two versions of a data file hold the same numbers, none more and none fewer? If nobody can read them, only the same file does."""
    with suppress(ValueError):
        return one == two or rows(record(archive, name, one)) == rows(record(archive, name, two))
    return False


def stale(archive, files, moved):
    """Where a text of these files still gives a number, with three digits or more, that has changed in the data files, and the new one nowhere. One that still stands in a data file is none."""
    out, there = [], []
    for n, h in files.items():
        if n.endswith(DATA):
            with suppress(ValueError):
                there += [x for _, x in leaves(record(archive, n, h))]
    for f, h in files.items():
        said = {x: max(0, -x.as_tuple().exponent) for x in dict.fromkeys(numbers(read(archive.get(h)))) if len(x.as_tuple().digits) > 2} if f.endswith(TEXTS) and moved else {}
        for d in sorted({*said.values()}):
            stand, gone = {round(x, d) for x in there}, {round(m["was"], d): m for m in reversed(moved)}
            out += [f"{f} still says {x}, which is {m['now']:.{d}f} now at {m['at']} of {m['file']}" for x, k in said.items()
                    if k == d and (m := gone.get(float(x))) and float(x) not in stand and round(m["now"], d) not in {*map(float, said)}]
    return out


def altered(archive, name, before, after, fields=(), raw=None, work=None):
    """Why a judge's version of a data file cannot go out, or nothing. A number may be struck or stand under a name that says what it is, and one
    may be added from a data file of a finished calculation of work. None may change, and those that both calculators measured stay. The file
    before is given by its hash or with its content, and raw is the hash of the calculated one: where the delivery worker has renamed a measured
    number, it has to stand under any name."""
    try:
        old, new, first = (table(archive, name, x) if isinstance(x, str) else x for x in (before, after, raw or before))
    except ValueError as err:
        return str(err)
    had, has = dict(leaves(old)), dict(leaves(new))
    found = (float(x) for w in (work or {}).values() if w["status"] == "applied" for a in w["arms"].values() for n, h in a.get("outputs", {}).items() if n.endswith(DATA) for x in numbers(read(archive.get(h))))
    if changed := ["/".join(at) for there in [{*had.values(), *found}] for at, x in has.items() if x == x and (x != had[at] if at in had else x not in there)]:
        return f"{name}: other numbers at {', '.join(changed[:8])}{f' and {len(changed)-8} more places'*(len(changed) > 8)}. You may strike a number (null, or an empty cell){', ' if work else ' or '}put it under another name{', or add one that a finished calculation wrote into a data file, digit by digit as it stands there. Any other belongs in the text, with no empty entry for it here. One that has to change is an order for a calculation' if work else ''}"
    bare = lambda x: Counter((kind is bool, v) for kind, v in measured(x))
    fewer, lost = bare(old)-bare(new), []
    for q, there in ((q, _get(old, q)) for f in fields for q in spread(f, first)):
        if gone := Counter(measured(there))-Counter(measured(_get(new, q))) if there is not _MISSING else bare(_get(first, q)) & fewer:
            lost.append(f"{'/'.join(q)} ({', '.join(str(x) for _, x in gone)})")
    return f"{name}: the answer needs {some(lost, 8)}. If such a number cannot stand, say revise" if lost else ""


def own(edition):
    """The files as they were calculated."""
    return edition.get("measured", edition.get("files", {}))


def outgoing(s, edition):
    """The files of an answer as they go out."""
    return form(s, own(edition)) | edition.get("edited", {})


def address(s, files):
    """One look for one set of contents. A figure that is drawn again keeps its name."""
    return "delivery/"+digest({n: h for n, h in files.items() if n in s["contract"]["deliverables"] and not n.endswith(".png")})


def form(s, files):
    """These files, each in the form the delivery worker gave it. It stands as long as the files that lent it a number."""
    made = s.get("delivery", {}).get("made", {})
    return {n: next((new for new, lent in reversed(made.get(n, {}).get(h, [])) if lent.items() <= files.items()), h) for n, h in files.items()}


def plain(archive, name, h):
    """A JSON file without NaN and Infinity, which many programs refuse. RAVEL reads both as no value."""
    text = name.endswith(".json") and read(archive.get(h)) or ""
    return h if (new := NAN.sub(lambda m: m[1] or "null", text)) == text else archive.put(new.encode())


def told(s, files):
    """What the delivery worker said about these files."""
    return s.get("delivery", {}).get("looks", {}).get(address(s, files), {})


def check(archive, s, files, reply):
    """Refuse what would change the science: a number that stands in no finished file, in no supplied form and not in the request."""
    asked = files.keys() & s["contract"]["deliverables"].keys()
    added = {p: h for p, h in reply.folders.items() if h not in files}
    if odd := sorted((reply.files.keys()-asked) | {h for h in added.values() if not HASH.fullmatch(h)} | {p for p in reply.folders for q in reply.folders if q.startswith(p+"/")}):
        raise ValueError(f"{', '.join(odd)}: the delivery has no such file, or it would have to be a folder as well. It has {', '.join(sorted(files))}")
    known = {x for text in (s["contract"]["question"], *(read(archive.get(h)) for n in asked for h in (files[n], s["ports"].get(n)) if h)) for x in numbers(text)}
    for name, h in [*reply.files.items(), *added.items()]:
        text, old = read(archive.get(h)), read(archive.get(files[name])) if name in files else ""
        if None in (text, old) or name in files and name.endswith(DATA) and table(archive, name, h) is None or name.endswith(TABLES) and numbers(old) and not numbers(text):
            raise ValueError(f"{name}: only a text of at most {LARGE//10**6} MB can be written here, and a table with its numbers. What is wrong with any other file belongs under missing")
        if strange := [str(x) for x in numbers(text) if x not in known]:
            raise ValueError(f"{name} holds numbers that stand in no finished file: {some(strange, 12)}. Copy each number as it stands. What needs another number or unit belongs under missing")


def sentences(archive, before, after):
    """What stands in the changed files and did not stand in the old ones, sentence by sentence, under a number."""
    old = " ".join(" ".join(read(archive.get(h)) or "" for h in before.values()).split())
    new = [" ".join(x.split()) for n, h in after.items() for x in re.split("\n" if n.endswith(DATA) else r"(?<=[.!?])\s+|\n(?=\s*[-*|#\n])", read(archive.get(h)) or "")]
    return {str(n): x for n, x in enumerate((x for x in new if x not in old), 1)}


def mended(archive, s, files, places, again=False):
    """The files with what the last reader put right. Words that do not stand there once, or another number in a data file, go back to it.
    When the end of the report has grown since, its corrections go in as they did before, each of them once."""
    for x in places:
        text = read(archive.get(files[x.file])) if x.file in files else ""
        if text.count(x.old) != 1 and not again:
            raise ValueError(f"{x.file}: these words stand there {text.count(x.old)} times, not once: {x.old[:200]}")
        new = archive.put(text.replace(x.old, x.new, not (x.old in x.new and x.new in text)).encode())
        if x.file.endswith(DATA) and (why := altered(archive, x.file, files[x.file], new, bindings.compared(s, x.file))):
            raise ValueError(why)
        files = files | {x.file: new}
    return files


def put_right(verdict, text, places):
    """Follow the limit and matching sentences of the answer in the reader's report. The record of the judge's reply keeps the judge's own words."""
    from .page import LEFT_OPEN
    decision = verdict["decision"]
    said = decision["limitation"]
    opening = text.rfind(LEFT_OPEN)
    added = text.find("Added by the review when it accepted this answer.", opening)
    start = text.find(said, text.find("\n\n", added)+2 if added >= 0 else opening+len(LEFT_OPEN)) if said and opening >= 0 else -1
    inference = decision.get("inference", {}).copy()
    end = start+len(said)
    for x in places:
        at = text.find(x.old)
        if at < 0 or x.old in x.new and x.new in text:
            continue
        # Leave unchanged words on either side of a correction where they stood.
        lead = len(commonprefix([x.old, x.new]))
        tail = len(commonprefix([x.old[lead:][::-1], x.new[lead:][::-1]]))
        a, b, shift = at+lead, at+len(x.old)-tail, len(x.new)-len(x.old)
        whole = (not text[:at].rstrip() or text[at-1] == "\n" or text[:at].rstrip().endswith((".", "!", "?"))) and (
            x.old.endswith((".", "!", "?")) or text[at+len(x.old):][:1] in ".!?\n")
        for key in ("claim", "because"):
            words = inference.get(key, "")
            if whole and x.old in words:
                inference[key] = words.replace(x.old, x.new, 1)
                continue
            for sentence in re.split(r"(?<=[.!?])\s+|\n", words):
                passage = sentence.strip()
                if not passage or passage not in text:
                    passage = passage.rstrip(".!?")
                if not passage:
                    continue
                if x.old in passage and passage in text:
                    corrected = passage.replace(x.old, x.new, 1)
                elif passage in x.old:
                    offset = at+x.old.index(passage)
                    if not offset <= a <= b <= offset+len(passage):
                        continue
                    corrected = passage[:a-offset]+x.new[lead:len(x.new)-tail]+passage[b-offset:]
                else:
                    continue
                inference[key] = words.replace(passage, corrected, 1)
                break
        text = text.replace(x.old, x.new, 1)
        if start >= 0 and start <= at and at+len(x.old) <= end:
            end += shift
        elif b <= start:
            start, end = start+shift, end+shift
        elif start >= 0 and a < end:
            start, end = min(start, a), max(end, b)+shift
    if inference:
        decision = dict(decision, inference=inference)
    return dict(verdict, decision=dict(decision, limitation=text[start:end] if start >= 0 else said))


BESIDE = ',\n  "further_calculations": '


def further(archive, h, rows):
    """A result file with the numbers of the calculations that the review used beside it, each copied from its own file under its place there. They stand
    at the end under a name of their own, and what the file held stays letter by letter. A file that is no such record stays as it is."""
    text = (read(archive.get(h)) or "").rstrip()
    with suppress(ValueError):
        if rows and BESIDE not in text and isinstance(was := json.loads(text), dict) and was:
            about = "Added by the review when it accepted this answer: numbers of further calculations that it used, each copied from the file named with it, under its place there. None of them replaces a number above."
            return archive.put((text[:-1].rstrip()+BESIDE+json.dumps(dict(about=about, steps=rows), indent=2, ensure_ascii=False).replace("\n", "\n  ")+"\n}\n").encode())
    return h


def look(t, archive, first=False):
    """Ask once for each set of contents, and use what comes back, also when the answer is already out. A fault here is never a fault of the study.
    With first: only ask, so that a refused answer is asked again at the next event and not within this one."""
    s = t["state"]
    files = own(s.get("candidate") or s.get("accepted") or s.get("selected") or {})
    if "delivery" not in s["models"] or not files or not bindings.ordinary(s) or s["stopped"] or told(s, files):
        return
    at, row, room = address(s, files), s["requests"].get(address(s, files), {}), s["room"][0]
    if first and row or len(row.get("turns", [])) > 1 and "waiting" not in row or s["effects"].get(row.get("waiting"), {}).get("status") == "issued":  # one answer and one repair
        return
    s["room"][0] = 1  # its place is its own
    try:
        if got := bridge.solicit(t, archive, at, "delivery", "delivery", at, Delivery, wording("delivery worker: the task"), dict(
                finished=bridge.preview(archive, form(s, files)), supplied=bridge.preview(archive, s["ports"], s["contract"]["sources"])), seconds=SECONDS):
            reply = Delivery.model_validate(got[0])
            # Only a table of numbers or a supplied form is put into another form. A report goes out as the reviewers read it: the judge hears what it lacks.
            reply = reply.model_copy(update=dict(files={n: h for n, h in reply.files.items() if n.endswith(TABLES) or n in s["ports"]}))
            check(archive, s, files, reply)
            held = s.setdefault("delivery", dict(made={}, looks={}))
            for name, h in reply.files.items():
                known, lent = {x for text in (s["contract"]["question"], *(read(archive.get(k)) for k in (files[name], s["ports"].get(name)) if k)) for x in numbers(text)}, {}
                strange = {*numbers(read(archive.get(h)))}-known
                for n in sorted(files.keys() & s["contract"]["deliverables"].keys(), key=lambda n: not n.endswith(TABLES)):
                    if here := strange & {*numbers(read(archive.get(files[n])))}:
                        strange, lent[n] = strange-here, files[n]
                held["made"].setdefault(name, {}).setdefault(files[name], []).append([plain(archive, name, h), lent])
            held["looks"][at] = dict(reply.model_dump(exclude={"files"}), actor=got[1])
            for edition in filter(None, (s.get("selected"), s.get("accepted"), *s["releases"][-1:])):
                before = own(edition)
                if new := {n: h for n, h in form(s, before).items() if h != before[n] and edition["files"].get(n) in (before[n], plain(archive, n, before[n]))}:
                    edition.update(measured=before, files=edition["files"] | new)
    except ValueError as err:
        bindings.reissue(s, at, err)
    finally:
        s["room"][0] = room


def heard(archive, s, files):
    """The same for the judge. A file that it wrote for a place is shown, because no reviewer has seen it."""
    if said := told(s, files):
        return dict(asked=said["asked"], missing=said["missing"], added=bridge.preview(archive, {p: h for p, h in said["folders"].items() if h not in files}))


def lines(s, edition):
    """What a person reads about it on the page of the answer."""
    files = own(edition)
    said, new = told(s, files), [f"`{n}`" for n, h in form(s, files).items() if h != files[n]]
    if new:
        yield f"**In the form you asked for.** {', '.join(new)} had other names or another layout and was put into the form of the request. No number was changed.\n"
    if said.get("folders"):
        yield "**In the folders you named.** " + ", ".join(f"`requested/{p}`" for p in said["folders"]) + "\n"
    if said.get("missing"):
        yield "**Asked for and not in the files**\n\n" + "\n".join(f"- {' '.join(x.split())}" for x in said["missing"]) + "\n"

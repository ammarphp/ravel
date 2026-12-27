"""What a reviewer hands in, held against the files of the study before the judge gets it.

Whether a number stands in a list, a line in a file, or a sentence elsewhere in the study, is no matter of judgment, so a program looks. What it means
stays with the reviewer: it hears one time what was found, and its next reply is taken as it is.
"""

import math
import re
import sqlite3
import unicodedata
from bisect import bisect_left
from contextlib import closing, suppress
from pathlib import Path

from .knowledge import wording
from .papers import _query
from .review import TEXTS

LARGEST = 30_000_000  # bytes. A larger file is taken as read
NUMBER = re.compile(r"(?<![\w.])[-+]?(?:\d+(?:,\d{3})*(?:\.\d+)?|\.\d+)(?:[eE][-+]?\d+)?(?![\w]|\.\d)")
PLACE = re.compile(r"([\w./+-]*\w\.(?:py|cc?|cpp|cxx|hh?|f|f90|sh|json|csv|md|txt|tex|dat|tcl|cmnd|ya?ml|log|slha|lhe|out|in))[`*]*\s*(?::|,|\()?\s*(?:lines?|ll?\.|L)?\s*(\d+)\b")
AT_A_SOURCE = re.compile(r"\b(?:lines?|l\.|table|tab\.|figure|fig\.|section|sec\.|eq\.|equation|page|p\.|row|column|appendix|hepdata|arxiv)\b|§|:\d+", re.I)


def squeezed(text):
    """For a comparison: no spaces, no marks of a layout, one kind of minus."""
    return re.sub(r"[\s*`|$\\{}\"'_~]+", "", unicodedata.normalize("NFKC", text).replace("\u2212", "-").replace("\u2013", "-")).lower()


def values(text):
    return [n.replace(",", "") for n in NUMBER.findall(unicodedata.normalize("NFKC", text).replace("−", "-"))]


def step(number):
    """The size of the last digit given."""
    digits, _, power = number.lower().partition("e")
    power = ("-" if power.startswith("-") else "")+(power.lstrip("+-0") or "0")
    if len(power) > 10:
        return 0. if power.startswith("-") else math.inf
    return float("1e"+str(int(power or 0)-len(digits.partition(".")[2])))


def within(number, there):
    """Is this number in the sorted list, to the digits that one of the two gives?"""
    x = float(number)
    i = bisect_left(there, x)
    return math.isfinite(x) and any(abs(x-y) <= .501*step(number) for y in there[max(0, i-1):i+1])


class Files:
    """What one reviewer has on its desk, by every name that it may use for it."""

    def __init__(self, names, mounts, work):
        self.names, self.work, self.real, self.fetched = names, Path(work).resolve(), {shown: Path(real) for real, shown in mounts.items()}, None

    def papers(self):
        """The papers it has fetched, in whichever folder of its desk: {paper: {file: text}}."""
        if self.fetched is None:
            self.fetched = {}
            for db in sorted(self.work.rglob("library.sqlite3")):
                with suppress(sqlite3.Error, OSError):
                    if db.resolve().is_relative_to(self.work) and db.is_file():
                        for paper, file, text in sqlite3.connect(db.resolve().as_uri()+"?mode=ro", uri=True).execute("select paper, file, text from files"):
                            self.fetched.setdefault(str(paper), {})[str(file)] = text or ""
        return self.fetched

    def text(self, path):
        """None for a picture, a sample or a file of another kind that has no lines."""
        with suppress(OSError):
            if path.is_file() and path.stat().st_size <= LARGEST and b"\0" not in (raw := path.read_bytes())[:8000]:
                return None if raw[:4] == b"%PDF" else raw.decode("utf-8", "replace")

    def find(self, name):
        """{its name: its text, None if a program cannot read it here}. Empty if there is no such file."""
        name = re.sub(r"\s+\(.*$", "", name.strip().strip("`\"'"), flags=re.S)
        name = re.sub(r"[\s,;:(]+(?:lines?|ll?\.|L)?\s*\d[\d\s,\u2013-]*\)?$", "", name).strip()
        if not name:
            return {}
        own = self.work/name.removeprefix("/work/")
        try:
            local = (name.startswith("/work/") or not name.startswith("/")) and own.exists() and own.resolve().is_relative_to(self.work)
        except (OSError, ValueError, RuntimeError):
            local = False
        if local:
            all_ = [own] if own.is_file() else sorted(own.rglob("*"))
            kept = [p for p in all_[:3000] if p.is_file() and p.resolve().is_relative_to(self.work)]
            more = len([p for p in all_[3000:] if p.is_file() and p.resolve().is_relative_to(self.work)])
            return {"/work/"+str(p.relative_to(self.work)): self.text(p) for p in kept} | ({f"/work/{own.relative_to(self.work)}: {more} more files": None} if more else {})
        papers = self.papers()
        if (number := re.search(r"\d{4}\.\d{4,5}|[a-z-]+/\d{7}", name)) and (hits := [p for p in papers if number[0] in p]):
            files = {f"{p}/{f}": t for p in hits for f, t in papers[p].items()}
            return {f: t for f, t in files.items() if Path(f).name in name} or files
        key = name.removeprefix("evidence.")
        shown = {self.names[k] for k in self.names if key == k or key.startswith(k+".")} or {p for p in self.real if p == name or p.startswith(name.rstrip("/")+"/")}
        last = "/"+name.rsplit("/", 1)[-1]
        shown = shown or {p for p in self.real if p.endswith(last)} or {p for k, p in self.names.items() if k.endswith("."+last[1:])}
        if shown:
            return {p: self.text(self.real[p]) for p in sorted(shown) if p in self.real}
        last = name.split()[-1].rsplit("/", 1)[-1]
        if "." in last and (own := [p for p in self.work.rglob("*") if p.name == last and p.is_file() and p.resolve().is_relative_to(self.work)][:5]):
            return {"/work/"+str(p.relative_to(self.work)): self.text(p) for p in own}
        if hits := {f"{p}/{f}": t for p, files in papers.items() for f, t in files.items() if Path(f).name == last}:
            return hits
        if " " in name and (hits := self.find(name.split()[0])):  # a file, and in the same breath a field of it
            return hits
        return {name: None} if name.startswith(("/", "http")) and not name.startswith(("/work/", "/evidence/")) or number else {}  # outside the desk


def statements(value, place=""):
    """The sentences of a study's records, a few together, each with its place."""
    if isinstance(value, (dict, list)):
        for k, v in value.items() if isinstance(value, dict) else enumerate(value):
            yield from statements(v, f"{place}.{k}".lstrip("."))
    elif isinstance(value, str) and len(value) > 60 and " " in value:
        some = ""
        for x in re.split(r"(?<=[.;:!?]) (?=[A-Z('\"])", " ".join(value.split())):
            if some and len(some)+len(x) > 420:
                yield place, some
                some = ""
            some = f"{some} {x}".strip()[:700]
        yield place, some


def beside(texts, records, most=3):
    """For each text the statements in the records whose words come nearest to it, and that do not only repeat it: [(place, statement)]. They can say
    the opposite, the same or nothing about it."""
    with closing(sqlite3.connect(":memory:")) as db:
        db.execute("create virtual table said using fts5(place unindexed, words, tokenize='porter unicode61')")
        db.executemany("insert into said values(?,?)", [(p, x) for x, p in {x: p for p, x in statements(records)}.items()])
        for own, asked in ((squeezed(x), _query(x)) for x in texts):
            found = db.execute("select place, words from said where said match ? order by rank limit 60", (asked,)).fetchall() if asked else []
            yield [(p, x) for p, x in found if not any(squeezed(x)[i:i+60] in own for i in range(0, max(1, len(squeezed(x))-60), 30))][:most]


def remarks(reply, records):
    """What a reviewer finds wrong, numbered, each with the statements that are nearest to it in the study and in its other remarks."""
    rows = [(field, target, x.strip()) for field in ("questions", "wording") for target, entries in (reply.get(field) or {}).items() for x in entries]
    near = beside([x for *_, x in rows], {**records, "other remarks of this reviewer": [x for *_, x in rows]})
    return {str(n): dict(field=field, target=target, remark=x, beside=found) for n, ((field, target, x), found) in enumerate(zip(rows, near), 1)}


def looked(reply, sent):
    """Work the reviewer's second look into its remarks, each in its own place. One that is changed or withdrawn without a reason goes on as it was, and
    so does one without an answer. What the reviewer wrote besides stays."""
    said, reply["second_look"], rows = reply.get("second_look"), {}, dict(questions={}, wording={})
    for n, x in sent.items():
        look = said.get(n) if isinstance(said, dict) and isinstance(said.get(n), dict) else {}
        because, against, now = (str(look.get(k) or "").strip() for k in ("because", "against", "now"))
        outcome = look.get("outcome") if because and look.get("outcome") in ("stands", "changed", "withdrawn") else "none"
        if outcome == "changed" and not now:
            outcome = "none"
        remark = now if outcome == "changed" else x["remark"]
        if outcome != "withdrawn":
            rows[x["field"]].setdefault(x["target"], []).append(remark)
        reply["second_look"][n] = dict(target=x["target"], remark=remark, outcome=outcome, because=f"{because} {against}".strip(), shown=" "+wording(
            "judge: beside a remark", look=f"{because} {against}".strip() or "none.", near=" ".join(f"{p}: \u201c{t}\u201d" for p, t in x["beside"]) or "nothing"))
    known = {x["remark"] for x in (*sent.values(), *reply["second_look"].values())}
    for field, own in rows.items():
        for target, entries in (reply.get(field) or {}).items():
            if new := [x for x in entries if x.strip() not in known]:
                own.setdefault(target, []).extend(new)
        reply[field] = own


def measured(text):
    """The numbers of a text that somebody measured or calculated. Not the names of files and papers, dates, or a figure of one digit."""
    text = unicodedata.normalize("NFKC", text).replace("\u2212", "-").replace("{,}", "").replace("\\,", "")
    text = re.sub(r"https?://\S+|\barXiv:?\s*\S+|\b\d{4}\.\d{4,5}\b|\b\d{4}-\d\d-\d\d\b|\b\d+\.\d+\.\d+\b|[\w./-]+\.(?:py|json|md|csv|cc|dat|txt|tex|png|pdf|root|tcl|ya?ml)\b", " ", text)
    text = re.sub(r"\b(?:19[89]|20[0-4])\d\b(?!\s*(?:[GTMk]eV|fb|pb|%|events))", " ", text)
    size = lambda n: len(re.sub(r"\.|[eE].*", "", n).lstrip("+-0"))
    return [n for n in (m.replace(",", "") for m in NUMBER.findall(text)) if size(n) >= 3 or "." in n and size(n) >= 2]


def passages(text):
    """What holds the numbers of a text: each sentence, and of a table each column, or each row if its columns are the values of a parameter: (its words, its numbers, whether one entry stands for all)."""
    table, block, heading = [], [], ""

    def columns():
        rows = [[c.strip() for c in re.split(r"(?<!\\)[|&]", x.strip().strip("|").rstrip("\\ "))] for x in table if not re.fullmatch(r"[\s|:&\\-]*", x)]
        if len(rows) > 1:
            head = rows[0]
            kinds = [(r[0], r[1:]) for r in rows[1:]] if sum(bool(re.search(r"\d", c)) for c in head[1:]) > len(head[1:])/2 else [
                (c, [r[i] for r in rows[1:] if i < len(r)]) for i, c in enumerate(head)]
            for name, cells in kinds:
                if of := [n for c in cells for n in measured(c)]:
                    yield f"{name} (table: {heading})", of, True
        table.clear()
    for line in [*text.splitlines(), ""]:
        if line.count("|") > 1 or line.count("&") > 1:
            table.append(line)
            continue
        yield from columns()
        if len(values(line)) > 2 and len(re.findall(r"[A-Za-z]", line)) < len(re.findall(r"\d", line)) and len(line) > 40 or block and re.fullmatch(r"[\s\d.,;()eE+-]+", line):
            block.append(line)  # numbers without words: one listing
            continue
        if of := [n for x in block for n in measured(x)]:
            yield f"numbers under {heading or 'no heading'}", of, True
        block.clear()
        if line.startswith(("#", "**")):
            heading = line.strip("#* ")[:80]
        if line.startswith("#"):
            continue  # a title
        for x in re.split(r"(?<=[.;:]) +(?=[A-Z*(\\])", line):
            if of := measured(x):
                yield " ".join(x.split()), of, False


def listed(entries, texts, request, files, supplied=""):
    """What the second reviewer's list of numbers leaves out: {kind: what}. A sentence that stands in a supplied text is not one of the answer."""
    lines = [x for x in entries.splitlines() if re.search(r"\bfits?\b|not checked", x, re.I)]
    if not lines:
        return dict(empty=[""])
    out, words, asked, supplied = {}, squeezed(entries), set(measured(request)), squeezed(supplied)
    given, written = {}, set(values(entries))
    for n in written:
        if math.isfinite(v := float(n)) and step(n):
            for y in {v, abs(v)}:  # a file has -3.2, and a reviewer writes that it is 3.2% lower
                given[y] = max(n, given.get(y, n), key=step)
    there = sorted(given)

    def has(n):
        """As it stands in the text, or rounded in the list."""
        if not math.isfinite(x := float(n)) or not step(n):
            return n in written
        i = bisect_left(there, x)
        return within(n, there) or any(abs(x-y) <= .501*step(given[y]) and abs(x-y) < .06*abs(x) for y in there[max(0, i-2):i+2])
    for text in texts:
        for where, numbers, one in passages(text):
            lacks = [n for n in dict.fromkeys(numbers) if n not in asked and not has(n)]
            head = squeezed(where.partition(" (table:")[0])
            if lacks and not (supplied and not one and squeezed(where) in supplied) and not (one and (len(lacks) < len(set(numbers)) or len(head) > 2 and head in words)):
                out.setdefault("missing", {}).setdefault(where, lacks[:3] if one else lacks)
    for name, line in dict.fromkeys(PLACE.findall(entries)):
        found = files.find(name)
        ends = [t.count("\n")+1 for t in found.values() if t is not None]
        if not found or ends and len(ends) == len(found) and (len(line) > 4300 or int(line) > max(ends)):
            out.setdefault("lost", []).append(f"{name}:{line}"+(f" ends at line {max(ends)}" if found else " is no file here"))
    if bare := [" ".join(x.split())[:70] for x in lines if not re.search("not checked", x, re.I) and not PLACE.search(x) and not AT_A_SOURCE.search(x)]:
        out["bare"] = bare
    return out


def checked(files, request):
    """What the second reviewer hears one time about its list of numbers, and what the judge is told of it if it stays: ([what], text)."""
    path = files.work/"numbers.md"
    texts = {k: [re.sub(r"(?<!\\)%.*", "", t) if n.endswith(".tex") else t for n, p in files.names.items() if n.startswith(k+".") and n.endswith(TEXTS) and (t := files.text(files.real.get(p, Path("/none"))))]
             for k in ("products", "supplied")}
    found = listed(files.text(path) or "", dict.fromkeys(texts["products"]), request, files, "\n".join(texts["supplied"]))
    shown = lambda rows, most: "; ".join(rows[:most])+f"; and {len(rows)-most} more"*(len(rows) > most)
    gaps = [f"{', '.join(lacks)} (\u201c{where[:110]}\u201d)" for where, lacks in found.get("missing", {}).items()]
    lost, bare = found.get("lost", []), found.get("bare", [])
    asks = [text for rows, text in (("empty" in found, wording("second reviewer's list: empty")), (gaps, wording("second reviewer's list: missing", what=shown(gaps, 60))),
                                    (lost, wording("second reviewer's list: lost", what=shown(lost, 30))), (bare, wording("second reviewer's list: bare", what=shown(bare, 40)))) if rows]
    left = [wording("second reviewer's list: empty, for the judge")]*("empty" in found)+[wording("second reviewer's list: missing, for the judge", what=shown(gaps, 25))]*bool(gaps)
    return [wording("second reviewer's list: one look")]*bool(asks)+asks, " ".join(left)

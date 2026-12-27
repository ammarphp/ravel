"""Set a short paper. The writer gives the text. The numbers, the references and the figures are put in from the study.

  python3 -m ravel.press <reply.json> <brief folder> <new folder> [prd|elsevier|epjc|nature|note]
                                                                       set it as the study will and look at the pages. The study's journal is the default

In the text, [[rate.sigma|.2f]] prints the accepted result rate.sigma. [[a.x / b.x * 100|.1f]] calculates from results. Put a
space around every sign. [[published.name|.2f]] prints a published value. [[figure limit.png]] places a figure with its caption
and the label fig:limit. [[comparison]] places the table of published values beside ours. [[files]] says which files come with the paper.
"""
from __future__ import annotations

import json
import math
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.parse
from pathlib import Path

from . import papers

INSERT = re.compile(r"\[\[([^\[\]|]+)\|([^\[\]|]+)\]\]")
FIGURE = re.compile(r"\[\[figure ([^\[\]\s]+)\]\]")
CITE = re.compile(r"\\cite\w*\*?(?:\[[^\]]*\])*\{([^}]*)\}")
UNSAFE = re.compile(r"\\(input|include|openin|openout|read|write\d*|immediate|catcode|csname|usepackage|documentclass|end\{document\}|bibliography)(?![A-Za-z])")
# Numbers that carry no result: layout, labels, links to a place in a document and confidence levels.
PLACE = re.compile(r"\\(?:cite\w*|ref|eqref|label|includegraphics|vspace|hspace|begin\{tabular\})\*?(?:\[[^\]]*\])*\{[^}]*\}|\\\\\[[^\]]*\]|(?<!\\)%.*"
                   r"|\b(?:Tables?|Tabs?|Fig(?:ure)?s?|Sec(?:tion)?s?|Eqs?|Refs?|Appendix|pages?)\b\.?[\s~]*[\d.]+|\d[\d.]*(?:pt|cm|mm|ex|em)\b"
                   r"|\d+\s*\\?%\s*(?:~|\\,)?\s*(?:CL|C\.L\.|confidence)")
POWER = re.compile(r"(\d+(?:\.\d+)?)\s*\$?\s*\{?\s*(?:\\cdot|\\times|\u00d7|\u22c5|x)\s*10\s*\^\s*\{?\s*([+\-\u2212]?\d+)\s*\}?")
TYPED = re.compile(r"(?<![\w.\\])\d+(?:\.\d+)?(?:[eE][+-]?\d+)?(?![\w])")
# The journals differ in class, opening of the front matter, form of the affiliation, its close and bibliography style. Text, record and
# figures are the same. Elsevier's class (Physics Letters B, Nuclear Physics B, Computer Physics Communications) is in the typesetter's bundle.
# A note is no journal's: it has a page of its own for the title, in NOTE, and uses only the bibliography style of its row here.
# The class of Springer Nature, for EPJC and Nature, is not in the bundle. It lies beside the typesetter or is handed in, and setting() uses it like a supplied template.
JOURNALS = dict(
    prd=("[aps,prd,11pt,onecolumn,nofootinbib,superscriptaddress]{revtex4-2}", r"\renewcommand{\baselinestretch}{1.1}\normalsize", "%s", r"\maketitle", ""),
    elsevier=("[preprint,12pt]{elsarticle}", r"\begin{frontmatter}", "organization={%s}", r"\end{frontmatter}", "\\bibliographystyle{elsarticle-num}\n"),
    epjc=("[pdflatex,iicol,sn-mathphys-num]{sn-jnl}",),
    nature=("[pdflatex,sn-nature]{sn-jnl}",),
    note=("[11pt]{article}", "", "%s", "", "\\bibliographystyle{elsarticle-num}\n"))
NOTE = r"""\documentclass%s
\usepackage[margin=2.5cm]{geometry}
\usepackage{amsmath,graphicx,booktabs,longtable,unicode-math}
\usepackage[colorlinks,allcolors=blue]{hyperref}
\begin{document}
\begin{titlepage}\centering\vspace*{3cm}
{\LARGE %s\par}\vspace{1.5em}
Prepared with RAVEL\par\today\par Version %s\par\smallskip No physicist has reviewed this draft\par\vspace{3em}
\begin{abstract}
%s
\end{abstract}
\end{titlepage}
%s"""
# A supplied class or preamble comes first and as it is. After it only what our text needs.
OWN = r"""%s
\usepackage{amsmath,graphicx,booktabs,longtable,unicode-math,hyperref}
\ifdefined\abstract\else\newenvironment{abstract}{\section*{Abstract}}{}\fi
\begin{document}
\title{%s}
\author{Prepared with RAVEL. No physicist has reviewed this draft}
%s"""
MISSING = "There is no class of Springer Nature in {}, so the paper is in RAVEL's own form. Take the LaTeX template from springernature.com (LaTeX author support), put sn-jnl.cls and its .bst files there and ask for the paper again with ravel -w STUDY paper. With a new question you can hand them in with --file."
SUPPLIED = (".cls", ".sty", ".clo", ".def", ".bst", ".tex", ".pdf", ".png", ".jpg", ".eps")  # what a supplied template may bring with it
PAGE = r"""\documentclass%s
\usepackage{amsmath,graphicx,booktabs,longtable,unicode-math}
\usepackage[colorlinks,allcolors=blue]{hyperref}
\begin{document}%s
\title{%s}
\author{Prepared with RAVEL}
\affiliation{%s}
\begin{abstract}
%s
\end{abstract}
%s"""


def _get(address: str, accept: str = "*/*") -> bytes:
    return papers._get(address, accept, 1_000_000)


def value(expression: str, numbers: dict) -> float:
    """Names of accepted numbers, plain numbers and + - * / ( ), with a space between them. Nothing else is evaluated."""
    parts = []
    for p in expression.split():
        if p not in numbers and p not in {"+", "-", "*", "/", "(", ")"} and not re.fullmatch(r"\d+(?:\.\d+)?", p):
            raise ValueError(f"no accepted number is called {p!r}")
        parts.append(repr(float(numbers[p])) if p in numbers else p)
    try:
        return float(eval(" ".join(parts), {"__builtins__": {}}))
    except (ArithmeticError, SyntaxError, TypeError) as err:
        raise ValueError(f"cannot calculate {expression!r}: {err}") from None


def _show(number: float, form: str) -> str:
    if not re.fullmatch(r",?\.\d{1,2}[fge]", form):
        raise ValueError(f"{form!r} is not a number format such as .2f, .3g or .1e")
    text = format(number, form)
    if m := re.fullmatch(r"(.*)e([+-]\d+)", text):
        text = rf"{m[1]}\times10^{{{int(m[2])}}}"
    return r"\ensuremath{"+text.replace(",", "{,}")+"}"


def fill(text: str, numbers: dict) -> str:
    return INSERT.sub(lambda m: _show(value(m[1], numbers), m[2].strip()), text)


def names(text: dict, material: dict) -> dict:
    return material["numbers"] | {"published."+p["name"]: p["value"] for p in text["published"]}


def _numbers(text: str) -> list[str]:
    return TYPED.findall(re.sub(r"(?<=\d)(?:\\,|\{,\}|,|_)(?=\d{3}(?!\d))", "", text))


def strays(text: dict, material: dict) -> list[str]:
    """Numbers typed by the writer that stand neither in the question and the settings of the study, nor in the accepted report or an order of its judge."""
    asked = json.dumps([material["question"], material.get("first_reading"), material["steps"], material.get("report"),
                        [o["order"] for o in (material.get("orders") or {}).values()]], ensure_ascii=False).replace("\\n", " ")
    known = {float(x) for x in _numbers(asked)}
    said = PLACE.sub(" ", INSERT.sub(" ", FIGURE.sub(" ", words(text))))
    # A percent is known only as a percent or a fraction of the question, never from a number of another kind such as 13 TeV.
    percent = {float(x) for x in re.findall(r"(\d+(?:\.\d+)?)\s*\\?%", said)} - {float(x) for x in re.findall(r"(\d+(?:\.\d+)?)\s*\\?%", asked)} - {100*k for k in known}
    known |= {k*f for k in known for f in (1000, 100, .001, .01)}

    def stray(typed):
        n = float(typed)
        ordinary = typed.isdigit() and (n < 10 or n in (10, 100) or 1950 <= n <= 2050)
        return not ordinary and (n in percent or not any(abs(n-k) <= 1e-9*abs(n) for k in known))
    return list(dict.fromkeys(filter(stray, _numbers(said))))


def words(text: dict) -> str:
    return "\n".join((text["title"], text["abstract"], text["body"], *text.get("captions", {}).values()))


COMMENT = re.compile(r"(?m)(^|(?<=\s))%.*")  # of TeX. The % within an address or behind a backslash begins none


def check(text: dict, material: dict) -> None:
    """Everything wrong that can be seen without the network, in one message."""
    whole = words(text)
    wrong = [f"\\{c} is not allowed in the text." for c in dict.fromkeys(UNSAFE.findall(whole))]
    cited = {k.strip() for group in CITE.findall(whole) for k in group.split(",")}
    given = [r["key"] for r in text["references"]]
    wrong += [f"{k} is cited and is not in references." for k in sorted(cited-set(given))]
    wrong += [f"{k} is in references and never cited." for k in sorted(set(given)-cited)]
    if len(set(given)) < len(given):
        wrong.append("Give each reference its own key.")
    body = COMMENT.sub("", text["body"])
    placed = FIGURE.findall(body)
    wrong += [f"There is no accepted figure {n}." for n in sorted({*placed, *text.get("captions", {})}-material["figures"].keys())]
    wrong += [f"Place {n} once, as [[figure {n}]]." for n in material["figures"] if placed.count(n) != 1]
    known = names(text, material)
    for expression, form in INSERT.findall(whole)+[(p["ours"], ".3g") for p in text["published"] if p.get("ours")]:
        try:
            _show(value(expression, known), form.strip())
        except ValueError as err:
            wrong.append(f"{err}.")
    if any(p.get("ours") for p in text["published"]) and "[[comparison]]" not in body:
        wrong.append("Place the table of published values with [[comparison]].")
    if any(material["record"].values()) and not re.search(r"\\label\{sec:record\}[\s%]*[^\s%]", body.partition(r"\appendix")[2]):
        wrong.append(r"End the body with \appendix\section{Assumptions, changes and open points}\label{sec:record}, written from record.")
    if odd := strays(text, material):
        wrong.append(f"These numbers are typed: {', '.join(odd)}. Insert a result as [[name|.2f]]. List a published value in published and "
                     "insert it as [[published.name|.2f]]. A number of the accepted report or of an order can be typed as it stands there. "
                     "Take any other number out, and word the sentence so that it needs none.")
    if wrong:
        raise ValueError(" ".join(wrong))


def confirm(published: list, read) -> None:
    """A published value must stand in the passage, and the passage in the source."""
    flat = lambda x: " ".join(x.split())
    for p in published:
        if flat(p["passage"]) not in flat(read(p["source"])):
            raise ValueError(f"published.{p['name']}: the passage is not in {p['source']}. Copy it exactly.")
        written = [float(x) for x in _numbers(p["passage"])]+[float(m)*10**int(e.replace("\u2212", "-")) for m, e in POWER.findall(p["passage"])]
        for given in (x for x in (p["value"], p.get("uncertainty")) if x is not None):
            if not any(abs(x-abs(given)) <= 1e-9*abs(given) for x in written):
                raise ValueError(f"published.{p['name']}: the passage does not contain {given}.")


def references(wanted: list) -> str:
    """Each record comes from the library, so a reference that does not exist cannot be printed."""
    out, gone = [], []
    for r in wanted:
        kind, _, number = r["id"].partition(":")
        places = [("https://inspirehep.net/api/"+kind.lower()+"/"+urllib.parse.quote(number)+"?format=bibtex", "*/*")]
        if kind.lower() == "doi":
            places.append(("https://doi.org/"+urllib.parse.quote(number), "application/x-bibtex"))
        for address, accept in places:
            try:
                record = _get(address, accept).decode().strip()
            except OSError as err:
                record = str(err)
            if record.startswith("@"):
                out.append(re.sub(r"^@(\w+)\{[^,]*,", lambda m: f"@{m[1]}{{{r['key']},", record))
                break
        else:
            gone.append(f"{r['key']} ({r['id']}): {record[:80]}")
        time.sleep(.35)  # the library allows 15 requests in five seconds
    if gone:
        raise ValueError("No record was found for "+"; ".join(gone)+". Look the paper up again or leave it out.")
    return "\n\n".join(out)+"\n"


def plain(text: str) -> str:
    """Text from the study record, safe to set. Mathematics between dollar signs stays as it is."""
    def safe(part):
        part = re.sub(r"\u221a\s?(\w+)|(\w)\u0303", lambda m: "\0" + (r"\sqrt{"+m[1] if m[1] else r"\tilde{"+m[2]) + "}\1", part)
        return "".join(r"\ensuremath{"+p[1:]+"}" if p[:1] == "\0" else letters(p) for p in re.split("(\0[^\1]*)\1", part))

    def letters(part):
        part = re.sub(r"[\\&%$#_{}~^]", lambda m: {"\\": r"\textbackslash{}", "~": r"\textasciitilde{}", "^": r"\textasciicircum{}"}.get(m[0], "\\"+m[0]), part)
        return re.sub(r"[^\x00-\u024f\u2010-\u203a]", lambda m: r"\ensuremath{"+m[0]+"}", part)
    return "".join(p if n % 2 else safe(p) for n, p in enumerate(re.split(r"(\$[^$]+\$)", " ".join(text.split()))))


def _measured(x: float, error: float | None, like: float) -> str:
    """A number with two figures of its uncertainty. Without one it has three figures, or the decimals of the number it stands beside."""
    if not 1e-4 <= abs(x) < 1e6:
        form = f".{max(3, 2+math.floor(math.log10(abs(x)/error))) if x and error else 3}g"
    else:
        form = f".{max(0, 1-math.floor(math.log10(error)) if error else max(2-math.floor(math.log10(abs(x))), len(repr(like).partition('.')[2])))}f"
    return _show(x, form)+(r"\,\ensuremath{\pm}\,"+_show(error, form) if error else "")


def comparison(published: list, numbers: dict, references: list = ()) -> str:
    """Our numbers beside the published ones. TeX measures the columns of numbers, the names take what is left, and the remark stands under its row."""
    rows, cited = [], {r["id"].lower(): r["key"] for r in references}
    columns = [["This study"], ["Published"], ["Ratio"], ["Unit"]]
    for p in published:
        if p.get("ours"):
            ours, theirs, field = value(p["ours"], numbers), p.get("uncertainty"), p["ours"].strip().removesuffix(".value")
            error = next((numbers[n] for n in (f"{field}.uncertainty", f"{field}.unc") if n in numbers), None)
            ratio = _show(ours/p["value"], ".3f" if .1 <= abs(ours/p["value"]) < 10 else ".3g") if p["value"] else "--"
            source = cited.get(str(p.get("source")).lower())
            cells = (_measured(ours, error, p["value"]), _measured(p["value"], theirs, p["value"]) if theirs else repr(p["value"]).removesuffix(".0"), ratio, plain(p["unit"] if p["unit"] != "1" else ""))
            for column, cell in zip(columns, cells):
                column.append(cell)
            rows.append(" & ".join((plain(p.get("label") or p["name"].replace("_", " "))+rf"\cite{{{source}}}"*bool(source), *cells))
                        + (r" \\*\multicolumn{5}{p{\dimexpr\textwidth-2\tabcolsep\relax}}{\footnotesize "+plain(p["note"])+"}" if p["note"].strip() else "")+r" \\\addlinespace")
    head = r"\toprule Quantity & This study & Published & Ratio & Unit \\\midrule"  # printed again on every page the table reaches
    wide = "".join(rf"\setbox{2*n}\vbox{{"+"".join(rf"\hbox{{{cell}}}" for cell in column)+"}" for n, column in enumerate(columns))
    caption = r"\caption{This study beside the published values. Ratio is this study over published. The line under a row says how far both are the same quantity.\label{tab:comparison}}"
    return "\n".join([r"{\small\setlength{\tabcolsep}{4pt}\setlength{\LTcapwidth}{\textwidth}"+wide+r"\ifdim\wd6>.16\textwidth\wd6=.16\textwidth\fi",
                      r"\dimen0=\dimexpr\textwidth-10\tabcolsep-\wd0-\wd2-\wd4-\wd6\relax\ifdim\dimen0<.15\textwidth\dimen0=.15\textwidth\fi\edef\names{\the\dimen0}\edef\units{\the\wd6}",
                      # A longtable can go over pages, and only in one column. Beside a second column the table stands across both, on one page.
                      r"\ifdim\columnwidth<\textwidth\def\open{\begin{table*}\small"+caption+r"\begin{tabular}{p{\names}rrrp{\units}}"+head+r"}\def\close{\bottomrule\end{tabular}\end{table*}}\else",
                      r"\def\open{\begin{longtable}{p{\names}rrrp{\units}}"+caption+r"\\"+head+r"\endfirsthead"+head+r"\endhead\bottomrule\endfoot}\def\close{\end{longtable}}\fi\open",
                      *rows, r"\close}"])


def journal(site: str, form: dict | None) -> str:
    """A person's own words decide between the forms. The site's stays the default."""
    kind = (form or {}).get("kind")
    return kind if kind in JOURNALS else "prd" if kind == "article" and site == "note" else site


def own(name: str, supplied: dict) -> tuple[str, str, str]:
    """The opening of a supplied class or main .tex file, how it takes the abstract, and its bibliography style."""
    if name not in supplied:
        raise ValueError(f"{name} is not among the supplied files")
    preamble = whole = supplied[name].decode(errors="replace")
    if name.endswith(".cls"):
        preamble = "\\documentclass{%s}" % Path(name).stem
    else:
        preamble, *rest = re.split(r"(?m)^[ \t]*\\begin\{document\}", whole, maxsplit=1)
        if not (name.endswith(".tex") and rest):
            raise ValueError(f"{name} is neither a class nor a .tex file with a document in it")
        whole = preamble
    # Classes built on REVTeX or elsarticle lose, without any error, an abstract that stands where article has it. Springer Nature's takes it as an argument, and its line of authors leaves bold formulas on.
    family = next((f for f in ("revtex", "elsarticle", "sn-jnl") if f in whole), "")
    style = next((Path(n).stem for n in supplied if n.endswith(".bst")), "" if family == "revtex" else "elsarticle-num")  # REVTeX chooses its own
    return preamble.rstrip(), family, "" if r"\bibliographystyle" in whole or family == "sn-jnl" else style


def source(text: dict, material: dict, journal: str = "prd", template: str = "", supplied: dict = {}, contents: bool = False) -> str:
    """The complete file, ready to set."""
    cls, start, affiliation, end, bibliography = JOURNALS[journal]
    numbers = names(text, material)

    def figure(m):
        if COMMENT.search(m.string[:m.start()].rpartition("\n")[2]):
            return ""
        stem = Path(m[1]).stem
        # At the size it was drawn for, as far as the page allows. Beside a second column, one much wider than a column stands across both.
        return (r"\setbox0=\hbox{\includegraphics{"+stem+r"}}\edef\kind{figure\ifdim\columnwidth<\textwidth\ifdim\wd0>1.2\columnwidth*\fi\fi}\edef\figwidth{\the\wd0}\begin{\kind}[!htbp]\centering\ifdim\figwidth>\linewidth\let\figwidth\linewidth\fi"
                r"\includegraphics[width=\figwidth,height=.8\textheight,keepaspectratio]{"+stem+r"}\caption{"
                + (text.get("captions", {}).get(m[1]) or plain(material["figures"][m[1]]["caption"]))+r"\label{fig:"+stem+r"}}\end{\kind}")
    body = FIGURE.sub(figure, text["body"]).replace("[[comparison]]", comparison(text["published"], numbers, text["references"]))
    body = (body if "[[files]]" in body else body+"\n\n[[files]]").replace("[[files]]", plain(material.get("delivered", "")))  # only the study knows them
    title, abstract = fill(text["title"], numbers), fill(text["abstract"], numbers)
    if template:
        preamble, family, style = own(template, supplied)
        front = [r"\begin{abstract}", abstract, r"\end{abstract}"]
        order = {"revtex": [*front, r"\maketitle"], "elsarticle": [r"\begin{frontmatter}", *front, r"\end{frontmatter}"], "sn-jnl": [r"\abstract{\unboldmath "+abstract+"}", r"\maketitle"]}
        head = OWN % (preamble, title, "\n".join(order.get(family, [r"\maketitle", *front])))
        bibliography = "\\bibliographystyle{%s}\n" % style if style else ""
    elif journal == "note":
        head = NOTE % (cls, title, material.get("version", 1), abstract, "\\tableofcontents\\newpage" if contents else "")
    else:
        head = PAGE % (cls, start, title, affiliation % "No physicist has reviewed this draft", abstract, end)
    return "\n".join([head, fill(body, numbers), *([bibliography+r"\bibliography{references}"] if text["references"] else []), r"\end{document}", ""])


def ready() -> None:
    if gone := [p for p in ("tectonic", "pdftoppm") if not shutil.which(p)]:
        raise ValueError(f"A paper needs {' and '.join(gone)}. Install it or ask without a paper.")


def dated(bib: str, tex: str) -> str:
    """The style of Physical Review prints the year of a journal that counts by the year only from the field number: JHEP 07 (2023), 020."""
    def entry(x):
        if not re.search(r'journal\s*=\s*"(JHEP|JCAP|JINST)"', x) or re.search(r"\bnumber\s*=", x):
            return x
        return re.sub(r'(\s*)\byear(\s*=\s*"\d+")', r"\1number\2,\1year\2", x, count=1)
    return "".join(map(entry, re.split(r"(?m)^(?=@)", bib))) if "revtex" in tex else bib


def typeset(tex: str, bib: str, figures: dict, folder, wrap=None) -> tuple[list, list]:
    """Write the source and set it. Returns the pages as pictures and remarks on the layout."""
    ready()
    folder = Path(folder)
    folder.mkdir(parents=True)
    for name, data in (figures | {"paper.tex": tex.encode(), "references.bib": dated(bib, tex).encode()}).items():
        (folder/name).write_bytes(data)
    command = ["tectonic", "--untrusted", "--keep-logs", "paper.tex"]
    p = subprocess.run(wrap(command, folder) if wrap else command, cwd=folder, capture_output=True, text=True, timeout=1800)
    if p.returncode:
        told = [x for x in p.stderr.splitlines() if x.startswith("error")] or p.stderr.splitlines()[-5:]
        raise ValueError("The text cannot be set. "+" ".join(told)[:900])
    log = (folder/"paper.log").read_text(errors="replace").replace("\n", "")
    if gone := dict.fromkeys(re.findall(r"(?:Reference|Citation) `([^']+)' on page", log)):
        raise ValueError(f"The text refers to labels that do not exist: {', '.join(gone)}")
    look = [f"A line or table is {float(w):.0f} pt too wide near line {n} of paper.tex." for w, n in
            re.findall(r"Overfull \\hbox \((\d+\.\d+)pt too wide\)[^\d]*?lines? (\d+)", log) if float(w) > 10]
    look += [f"The table or figure near line {n} of paper.tex is {float(h):.0f} pt higher than the page, and its lower part is not printed. Shorten or divide it."
             for h, n in re.findall(r"Float too large for page by (\d+\.?\d*)pt on input ?line (\d+)", log)]
    subprocess.run(["pdftoppm", "-r", "100", "-png", "paper.pdf", "page"], cwd=folder, check=True, timeout=600)
    return sorted(folder.glob("page*.png")), look


def setting(text: dict, material: dict, bib: str, figures: dict, supplied: dict, folder, wrap=None) -> dict:
    """Set the paper in the form asked for. A supplied template that cannot be set gives way to our own form and never holds the paper back."""
    form, kind = material.get("form") or {}, material.get("journal", "prd")
    made, said, used, first, template = None, [], {}, {}, form.get("template")
    if len(JOURNALS[kind]) == 1:
        beside = (Path(shutil.which("tectonic") or __file__).resolve()/"../../../springer-nature").resolve()
        first = {kind+".tex": b"\\documentclass%s\n\\begin{document}" % JOURNALS[kind][0].encode()}
        supplied = {p.name: p.read_bytes() for p in beside.glob("sn-*")} | supplied
        kind, template = "prd", template if str(template).endswith(".tex") else kind+".tex"
    with tempfile.TemporaryDirectory() as tmp:
        def attempt(name, files, inside=None, **how):
            tex = source(text, material, kind, **how)
            return (tex, *typeset(tex, bib, files, Path(tmp)/name, inside))
        if template:
            try:
                made, used = attempt("theirs", supplied | figures, wrap, template=template, supplied=first | supplied), supplied
            except (OSError, ValueError, subprocess.SubprocessError) as err:
                why = " ".join(str(err).split()).removeprefix("The text cannot be set. ")[:200].rstrip(".")
                said = [MISSING.format(beside) if first and "sn-jnl.cls" not in supplied else f"The supplied template {template} did not typeset, so the paper is in RAVEL's own form ({why})."]
        if not made:
            made = attempt("ours", figures)
            if kind == "note" and len(made[1]) > 6:
                made = attempt("contents", figures, contents=True)
        tex, pages, look = made
        shutil.copytree(pages[0].parent, folder)
    most = form.get("pages")
    long = f"It has {len(pages)} pages, at most {most} were asked for." if most and len(pages) > most else None
    return dict(tex=tex, pages=[Path(folder)/p.name for p in pages], look=look+([long] if long else []), said=said, long=long, supplied=used)


def main(argv=None) -> None:
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) not in (3, 4):
        raise SystemExit(__doc__)
    text, brief = json.loads(Path(argv[0]).read_text()), Path(argv[1])
    material, paths = json.loads((brief/"subject.json").read_text()), json.loads((brief/"evidence.json").read_text())
    read = {k: Path(v).read_bytes() for k, v in paths.items() if k.partition(".")[0] in {"figures", "sources", "steps"}}
    for k, step in material["steps"].items():
        step["program.py"] = read.get(f"steps.{k}.program.py", b"").decode()
    check(text, material)
    confirm(text["published"], lambda name: (read["sources."+name] if "sources."+name in read else papers.fetch(name, name+".txt")[0]).decode(errors="replace"))
    figures = {Path(n).stem+"."+kind: read[f"figures.{n}.image.{kind}"] for n in material["figures"] for kind in ("pdf", "png")
               if f"figures.{n}.image.{kind}" in read}
    supplied = {k.removeprefix("sources."): v for k, v in read.items() if k.startswith("sources.") and k.endswith(SUPPLIED)}
    made = setting(text, material | ({"journal": argv[3]} if argv[3:] else {}), references(text["references"]), figures, supplied, argv[2])
    print("\n".join([f"Set with {(re.search(r'.documentclass.*', made['tex']) or [''])[0]}. Open and read every page:", *map(str, made["pages"]), *made["said"], *made["look"]]))


if __name__ == "__main__":
    main()

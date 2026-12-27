# Ask a question

    ravel -w ~/studies/zprime ask "Your question in your own words" --profiles ~/ravel-install/site/normal.json --checkins

`-w` names the study folder. It holds the record of the study, every file it made and the working sessions of its roles. Use a new folder for each new question and keep it private. The command works until the study rests: at a check-in, at the end, or when its time is over.

## Size and time

The installer writes four site files that differ only in their limits. Choose one with the question:

| Site file | Hours | Model replies | Longest single run | Processors of a run |
|---|---|---|---|---|
| `quick.json` | 3 | 40 | 30 min | 8 |
| `normal.json` | 11.8 | 120 | 2 h | 16 |
| `open.json` | 16 | 160 | 3 h | 16 |
| `large.json` | 24 | 240 | 6 h | 32 |

On one machine a run gets at most half of the machine's processors. A model reply is one answer of one role. `--hours 6` gives the whole study the time you name, in place of the site file's. A time written in the question ("you have six hours") does the same, unless `--hours` was given. With a time:

- The planner aims to finish a first answer by halfway through the remaining time. The steps that a requested file waits for run [first](study-file.md#the-shortest-way), before variations and further checks.
- Without human check-ins, the early figure gets the first quarter of the study to itself at most, and never more than four hours. After that, independent work can run alongside it. A calculation still waits for any inputs it needs. The comparison and any corrections still precede release.
- `--no-early` leaves the early figure out. Intake then names no figure to reproduce and the planner spends no time on one. In Python use `Study.ask(..., early=False)`.
- a calculator plans its work to end before the last tenth of the study, or later on within half of the time left. Until an answer is accepted, a run that takes longer goes on until five minutes before the end;
- an accepted answer is released when the work ordered after it no longer fits;
- `ravel -w STUDY status` shows `hours_used` and `hours_left`.

## Files

`--file` hands a file to the study. Repeat it for several files. The study knows a file by its name, which may hold letters, digits, `.`, `_` and `-` and begins with a letter or digit. `ask` refuses another name, or two files of the same name, before the study begins: rename the file.

    ravel -w ~/studies/zprime ask "..." --profiles SITE --file model.zip --file fig3.png --file template.tex

| File | Becomes |
|---|---|
| a model file, data, an event file | an input every role can use |
| a PNG | a published figure. One part of it is redrawn at check-in 2, unless you give `--no-early` |
| `.txt`, `.md`, `.tex` | text that the roles read and cite |
| a template | the form of the delivered files. The final reviewer reads it beside them |

## What happens first

1. Intake splits the question into parts. It quotes each part, names the physical quantity that answers it and the files that will hold the answer.
2. A separate reviewer compares this with your words and points to any words that no part covers. One correction follows.
3. RAVEL fetches the papers, figures and tables that intake names, from arxiv.org, inspirehep.net, hepdata.net, cern.ch, zenodo.org and web.archive.org, and with the installer's site files from any other site. A published figure arrives with its own caption.
4. The assumptions become numbered flags. With `--checkins` you see them at [check-in 1](checkins.md).

The question can be long, or can send RAVEL to a supplied `.md`, `.txt` or `.tex` file that holds the task. What the question or that file asks for is delivered, nothing else is ordered: a description of your expertise or your tools is background. An idea beyond the request is named as a follow-up.

Every study delivers `report.md` and `result.json`. With them comes a folder `workflow/` that [calculates the numbers again](results.md#run-it-again) with one command. You can ask for further files by name and form in the question: PNG, JSON, CSV, YAML, text, Markdown, TeX, SLHA, YODA, ROOT, PDF, programs and cards (`.py`, `.ipynb`, `.sh`, `.cc`, `.cpp`, `.C`, `.h`, `.hh`, `.cmnd`, `.tcl`, `.xml`), tables and events (`.dat`, `.lhe`, `.hepmc`, `.gz`), and `.zip`, `.npz`, `.pt` or `.keras` archives. A package that others will install is delivered as one `.zip` with one start command, its list of software, a description of input and output and a small test input.

## The paper

By default the study ends with a short paper, `paper.pdf`, with its LaTeX source. The checked result is delivered first. `--no-paper` stops at the result. `ravel -w STUDY paper` asks for a paper later. The format is Physical Review D. For Elsevier's journals write `"journal": "elsevier"` in the `study` section of the site file, `epjc` or `nature` for these two, and `note` for a plain internal note.

The question itself can say otherwise: "for EPJC", "as a paper for Nature", "as an internal note of at most ten pages", "with a section on systematics", or "in our template" with its class or main `.tex` file and what it needs handed in with `--file`. A supplied template is set in a sandbox that shows it only its own files and the typesetter. If it does not typeset, the paper is in RAVEL's own form and the result page says why. Of a `.tex` file only what stands before `\begin{document}` is used. Name your `\bibliographystyle` there too, or hand in its `.bst` file. A paper over its limit of pages goes back to the writer once, and then goes out with its number of pages said.

EPJC and Nature share one class, which belongs to Springer Nature and does not come with RAVEL. Take the LaTeX template from springernature.com (LaTeX author support), and put its `sn-jnl.cls` and `.bst` files into `tools/springer-nature` of the installation, or hand them in with `--file`. Without them such a paper is in RAVEL's own form, and the result page says so.

## Settings in the site file

The `study` section of the site file holds what every question may use:

| Key | Meaning |
|---|---|
| `tools` | the tool profiles a calculation may run in. The first one also opens the delivered files, unless `reader` names another |
| `model_calls` | the number of model replies for the work. A paper has up to 12 of its own |
| `hours` | the time of the whole study |
| `role_seconds` | the longest turn of one role |
| `parallel` | how many programs run side by side, and twice as many model turns beside them |
| `review` | `full`, `focused` or `flat`. See [how results are checked](checking.md) |
| `hosts` | further sites from which sources may be fetched, such as `github.com` |
| `monitor_minutes` | minutes between two looks of the monitor, 10 unless set, 0 for none. It needs a `monitor` in `models` |
| `repairs` | `false` keeps the coordinator from [changing RAVEL's own program](checkins.md#somebody-watches-while-the-study-runs) for a study |
| `download_mb` | the largest source fetched, 60 MB unless set |
| `logs` | `true` keeps a [log for the developers](logs.md) in the study folder. `--logs` and `--no-logs` say it for one question |
| `journal` | `prd`, `elsevier`, `epjc`, `nature` or `note` |

## A follow-up question

A delivered study can start a new one. Hand its files to the new question:

    ravel -w ~/studies/zprime-2 ask "Extend the limit to 5 TeV" --profiles SITE --file ~/editions/zprime/result.json --file ~/editions/zprime/report.md

Intake treats them as a source: it cites them and says what the new study adds.

## While it runs

    ravel -w STUDY status

`status` begins with one sentence: where the study is, how many calculations are accepted, who is at work and what the study waits for. Under `outputs` it lists each requested file, what happened to it on this attempt, and which edition you can open now. `hours_used` and `hours_left` are the time. It calls no model.

Next: [check-ins, questions and redirection](checkins.md).

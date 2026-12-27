# What you receive and how to reopen it

## The delivered edition

    ravel -w STUDY read ~/editions/zprime

`read` copies the accepted files into a new folder inside the one you name and checks each copy against the record. Such a set of files is an edition. It holds:

| File | Content |
|---|---|
| `report.md` | the standard report gives the answer, method, assumptions and limits. When the review accepts it, a closing section records what remains open and notes edits made during review |
| `result.json` | the standard results table. When the review relies on a further calculation, `further_calculations` can list its source file and selected numbers. The selection follows the comparison fields when specified, skips long lists and includes at most 500 entries per calculation. See the source file for the full record |
| the files you asked for | figures, tables, ROOT files, histograms, model files or a program, under the names agreed at check-in 1 |
| `requested/` | when your question names folders: the files again, each at the place you named |
| `paper.pdf`, `paper.zip` | the short paper and its LaTeX source, once it is written |
| `result.md` | the page of the study: the answer and its limit, what stays open, what the reviewers of the paper still object to, and where the paper corrects the report |
| `workflow/` | the programs and inputs behind the numbers, and one command that calculates them again. It stands beside the folder of the files |

Beside the review, a delivery worker compares these files with your request: the form, the names, the folders, and each table, figure or comparison you asked to see. It writes a file again when only its form is wrong, for example into a table that you supplied, and it changes no number. The judge reads what it found missing and can order it, and the page `result.md` tells you. A correction that comes after the answer is out replaces the file, also at the places you named with `--deliver`.

A separate reader program opened the answer files before release: a ROOT file is as long as its header says, a PDF ends, an archive unpacks, a figure is drawn and a Markdown file holds no placeholder. Once the paper is added, `read` writes the same edition with it into a folder whose name ends in `-paper`.

If the paper goes back for a second reading, its reader can also correct the report and tables. Once the corrected paper is set, those edits go into files that still match the copies the reader saw. The report, when present, names the corrected files.

A large request can come in two answers. The first covers part of the question and receives its own review. A later answer can replace it. If the reviewers finally refuse the first part, the rest can go through a separate review when time permits. Look for the refusal and its reason in the remaining report or, if there is no report, on `result.md`. At a pause or the end of a study, files outside the accepted answer may appear in a separate `not-accepted-…/` folder. Its page says which runs finished.

Run `read` again at any time, into a new folder. It gives the current edition. A correction that is still under way leaves the earlier edition in place until the new one is accepted.

## Run it again

Every edition and every provisional copy comes with a folder `workflow/`. Pass it on with the answer. With one RAVEL installation on the machine, type in this folder:

    RAVEL_HOME=~/ravel-install ~/ravel-install/tools/main/bin/snakemake --cores 16

The numbers are calculated again from the supplied files, each step in the same closed box as in the study, and compared with the delivered ones. `steps/` holds the program of each run behind the answer with its arguments and limits, `inputs/` the files they read, `expected/` the delivered files, and `README.md` names the programs that were used. A supplied file above 50 MB is named in `inputs/README.md` with its size and sha256: put it there first. The same command with `second` at the end runs the independent second calculations as well. Where RAVEL is not installed, each step also runs by hand: `README.md` says how.

`check.md` is the table: each quantity as it was delivered and as it came out again, the difference, and whether the two agree. They agree within the tolerance of the study's plan, or within the scatter that their uncertainties allow. A simulation draws other random events on another kind of processor, or when one of its programs had no fixed seed. The limit is chosen so that a faultless repetition of all the numbers together passes in 99 of 100 cases. Its first sentence is the verdict, and the command ends with an error when a quantity of the plan, a requested table or a number with an uncertainty disagrees. A number without an uncertainty that moved by more than the tolerance is listed as such: whether that is much, its reader has to say.

On a cluster, submit the command as one batch job. To give each step a job of its own, install the Snakemake plugin of your batch system, such as `snakemake-executor-plugin-slurm`, and add `--executor slurm --jobs 10`. Each step names its processors, minutes and GPU.

    ravel -w STUDY workflow ~/again/zprime

`workflow` writes the folder alone, at any moment and for a study that ended long ago.

## The pages

    ravel -w STUDY checkin ~/pages/zprime

`checkin` writes the check-in pages and `result.md`, with their figures (`result-page.md` when you asked for a `result.md` of your own). If the folder already holds other files, the pages go into a folder of their own inside it, so nothing of yours is written over. `result.md` gives the answer, what limits it, each approach a calculator ran and dropped with the number it gave, what stays open with its reason, a later finding that speaks against the answer, and the objections a reviewer still holds. The paper is a draft written and checked by separate roles, and its page says that no physicist has reviewed it.

## A study that ends without an accepted answer

Time or model replies can run out before a reviewer accepts anything, a reviewer can answer "no", or both calculations of a step can fail. Then `checkin` writes `unaccepted.md` in a folder of its own, and `status` shows the same under `unaccepted`. If a measurement was finished and compared, a study without check-ins asks its judge once more, about ten minutes before its time ends or when it stops. The page then begins with that answer, and `status` has it as `finding`: what the measurements say, how far to trust it, what is missing and the next step. Nobody accepted it. If the judge gives no usable reply in time, the page does without it. The page also gives the last result a reviewer judged, the reviewer's decision and objections in their own words, and the steps that were unfinished or never judged. Where the two calculations disagree on what was asked, both results are handed over, as `STEP-producer-FILE` and `STEP-independent-FILE`.

    ravel -w STUDY provisional ~/drafts/zprime

`provisional` works at every moment: before there is a plan, while a step is held, after any ending and at the deadline. It copies the newest of the most complete sets of the files you asked for into a new folder, with `manifest.json` beside them. The manifest holds a `label` in one sentence and `standing`, which says for each file whether it was accepted, judged and not accepted, or measured by one or by both calculations and whether they agree, and on what they do not. A file that only an earlier run wrote, or a run that did not finish, is called that. `pending` lists the files that are still missing. Before the first calculation has finished, the label says that there are no files yet.

Where an asked file is missing, the numbers behind it come instead, as `STEP-producer-FILE` and `STEP-independent-FILE`. Read the label to see whether the other calculation finished, whether the pair was compared and whether it disagreed. A pending filename can still have numbers in a draft report. A draft shows the moment it was made, and later work can change its files. Only `read` gives you a released edition. Once protected data were opened in a study, its files need the ordinary release decision and `provisional` says so.

A study that ran out of work it could start, with nobody watching, ends as `unfinished`, after its coordinator has been asked what to do ([check-ins](checkins.md#pause-and-continue)). Its answer stands on the page. Any command of yours, such as `continue`, `question` or `redirect`, takes it up again in the state it had.

If somebody [watched the study](checkins.md#somebody-watches-while-the-study-runs) and reported a fault of the process, the page says in one paragraph what was seen and what was done.

If RAVEL's own program was changed while the study ran, the page and the end of the report say so: which files, when, by whom, why, and whether RAVEL took the change back. `workflow/repairs/N/` beside the answer holds the changed files, `changes.patch` with the difference, and `why.json` with the reason and what the trial of the change showed. Your installation does not have the change.

## When the study's own record is needed

| Command | Shows |
|---|---|
| `status` | where the study is, time used and left, work in progress, what needs attention, each requested file and the edition you can open |
| `inspect FIELD` | one part of the record, such as `work`, `requests`, `expertise`, `checkins` or `negative` |
| `history` | every event of the study in order |
| `graph` | the decision graph, as a Mermaid diagram |

`negative` holds the reason, as a sentence, whenever a study ends without a release.

## Keep the study folder

The study folder holds the record from which every edition and page is made, and the working sessions of the roles. A copy of the folder carries all of it. To pass a result on, pass the edition. To let someone check how it was made, pass the study folder.

Next: [how results are checked](checking.md).

To update named files unattended, give `--deliver path/to/result.json` before `ask`, `run` or `resume`. Repeat it for each destination. In Python use `Study(root, deliver=[path, ...])`. A restart remembers the destinations. Destinations given again replace them. Each basename must match a released product exactly. RAVEL replaces each file atomically after the reader confirms the edition checks permission again at the rename and reads the copy back. A copy that fails, or is damaged or removed later, is made again at the next event and twice more at the end. While a named copy is not at its place, `status` gives the phase `copying` and names the place and the reason, never `delivered`. The study and its edition are not affected: `read` still copies it elsewhere, and `resume` tries the place again. Existing copies outside the study remain with the recipient if an edition is later withdrawn. No provisional file takes this path.

A launcher that already supplies templates to `ask` can set `RAVEL_DELIVER_INPUTS` to a JSON list of path patterns, for example `["tables/*.csv"]`. Only matching supplied files are destinations. Explicit destinations take precedence. Use this only with writable output templates, since release replaces those paths.

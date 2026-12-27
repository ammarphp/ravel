# Write a study file yourself

`ask` turns your words into a study. You can also write the study yourself and fix exactly what is asked, which files come back, which tools run and, if you wish, the plan.

    ravel -w ~/studies/zmumu run study.json --profiles ~/ravel-install/site/normal.json

`run` reads `profiles`, `models` and `custodian` from the site file, and `"repairs": false` from its `study` section. Every other setting is in the study file. The other commands (`status`, `checkin`, `read`, `question`, and the rest) work as for `ask`.

## The smallest study

A study file holds a `contract` and, optionally, a `plan`. The easiest way to write one is a short script, run with the Python that has RAVEL, `~/ravel-install/ravel/bin/python`:

```python
import json
from pathlib import Path
import ravel

reader = Path(ravel.__file__).with_name("reader.py").read_text()   # the program that opens the delivered files
study = {"contract": {
    "question": "What is the fiducial cross section of pp -> Z -> mu+ mu- at 13.6 TeV "
                "for two muons with pT > 25 GeV and |eta| < 2.4?",
    "deliverables": {"result.json": "The cross section in pb with its uncertainties",
                     "report.md": "Method, numbers and assumptions"},
    "tools": ["physics"],
    "reader": {"tool": "physics", "program": reader, "args": ["result.json", "report.md"], "outputs": ["receipt.json"]},
    "autonomy": "assisted",
    "model_calls": 30}}
Path("study.json").write_text(json.dumps(study, indent=1))
```

Without a plan, the planner writes one and the study goes on as after intake in `ask`.

## The contract

| Key | Meaning |
|---|---|
| `question` | the question, in full |
| `deliverables` | each requested file and what it must hold |
| `tools` | the tool profiles of the site file that calculations may use |
| `reader` | the program that opens every delivered file before release. It writes `receipt.json` |
| `autonomy` | `assisted` stops at the two check-ins. `autonomous` (the default) goes on by itself |
| `model_calls` | the number of model replies for the work. A paper has up to 12 of its own. With 0, nothing is asked of any model |
| `deadline` | the end of the study, as a Unix time in seconds |
| `parallel` | programs side by side, 2 unless set, and twice as many model turns beside them. A follow-up after the answer takes a place of its own |
| `role_seconds` | the longest turn of one role |
| `review` | `full` (the default), `focused` or `flat`. See [how results are checked](checking.md) |
| `sources` | files of yours, each as `"name": "path"` or `"name": {"file": "path", "text": "caption"}`. Paths are relative to the study file |
| `figures` | the names among `sources` that are published figures, as PNG. One part of one is redrawn at check-in 2 |
| `early` | `false` leaves that early figure out |
| `literature` | the names among `sources` that are papers or notes to read |
| `methods` | method guides of the whole study, by name, such as `["search", "recast"]`. Each role reads first those that shape its own step and opens the others when their subject comes up |
| `expertise` | questions for a specialist before the plan, one per field |
| `controls` | checks that must be part of the plan, each with its purpose |
| `paper`, `journal` | `true` for a short paper after the result; `prd`, `elsevier`, `epjc`, `nature` or `note` |
| `monitor_minutes` | minutes between two looks of the monitor, 10 unless set, 0 for none |
| `repairs` | `false` keeps the coordinator from [changing RAVEL's own program](checkins.md#somebody-watches-while-the-study-runs) for this study |
| `hosts`, `download_mb` | further sites for sources, and the largest source in MB |
| `logs` | `true` keeps a [log of how RAVEL behaved](logs.md) in the study folder |
| `mode` | `execution` (the default) or `research`, for an open question with rival hypotheses |
| `level` | `science` (the default) requires an independent calculation behind each delivered number |

The [method guides](../src/ravel/methods/README.md) list the question each one answers.

## The plan

Give a plan when you know the method. RAVEL then starts from it in place of the planner's.

```json
"plan": {
 "rationale": "Generate, shower, select the muons at particle level and count. A second calculation applies the same selection with its own code.",
 "steps": {
  "events": {"question": "Generate 200000 events of pp -> Z -> mu+ mu- at 13.6 TeV with MadGraph and shower them with Pythia 8. Keep the cross section and the sum of weights.",
             "kind": "prepare", "inputs": {},
             "run": {"tool": "physics", "author": true, "outputs": ["events.hepmc", "rate.json"], "seconds": 3600}},
  "fiducial": {"question": "Fiducial cross section for two muons with pT > 25 GeV and |eta| < 2.4.",
               "kind": "measure",
               "inputs": {"events.hepmc": "events/events.hepmc", "rate.json": "events/rate.json"},
               "run": {"tool": "physics", "author": true, "outputs": ["result.json", "report.md"]},
               "methods": ["selection", "normalization"],
               "repeat": {"run": {"tool": "physics", "author": true, "outputs": ["result.json"]},
                          "fields": ["sigma_fid_pb"], "rtol": 0.001,
                          "alternative": "A wrong weight sum or muon choice"}}},
 "products": {"result.json": "fiducial/result.json", "report.md": "fiducial/report.md"}
}
```

| Key of a step | Meaning |
|---|---|
| `question` | what the step answers |
| `kind` | `prepare`, `measure`, `derive`, `present` (figures), and for research `screen`, `ablate`, `confirm`, `rebut` |
| `inputs` | each input file of the step: a name from `sources`, or `step/file` for an output of an earlier step |
| `run` | the recorded run: `tool`, and either `author: true` (a role writes the program), `program` (its text) or `args`; `outputs`; `seconds` |
| `methods` | the guides for this step |
| `repeat` | the second, independent calculation: its own `run`, the `fields` of `result.json` to compare, and the tolerances `rtol` and `atol`. A field that begins with `=` must agree exactly |

A `measure`, `ablate`, `confirm` or `rebut` step needs a `repeat`. `products` maps each requested file to the step output that supplies it. In a large plan `products` can hold the files of a first answer. `later` then maps every requested file for the second.

## The shortest way

The study reads from `products` and `inputs` which steps each requested file waits for. In a study with an end time these run first, and every other step runs beside the review. So let the step that measures the requested numbers write the requested data files itself, and give each variation and each check a step of its own on which no requested file depends.

A plan is refused only if it would break: a cycle, a file nobody writes, a tool that does not exist, a requested number calculated only once, or a protected sample used out of order. If a file waits for a step that its number does not seem to need, the planner is told once, before it hands the plan in, and decides. The critic sees the same note.

## Protected data

A study can hold back part of its data until a person decides. Under `disclosure` the contract names the checksums of the partial and the full sample. They are opened in two stages, each by a decision signed with a key that the custodian holds outside the study. Once the reviewers have judged the answer of such a stage, nothing is calculated again on its data: the answer goes out with what stayed open, or the study ends with the answer before it. In `research` mode, `confirmation` names a sample that one fixed confirmation step reads, once the custodian has signed. The custodian's public key goes into the site file under `custodian`.

Next: [how results are checked](checking.md).

For an ordinary science study put optional follow-up questions in `refinements`. Keep the full requested measurement, required variations and every check needed for acceptance in `steps`. The first edition goes through review and readback before any follow-up. The judge of that edition orders those that could change a number, its uncertainty, its range or the conclusion. The others do not run. Only another reviewed and read-back edition replaces it.

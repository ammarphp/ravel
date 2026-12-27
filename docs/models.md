# Choose models

Each role of a study is a language model at work in a session of its own. The site file says which model takes which role.

## Providers

You name the models at installation, in one line: first the model of the calculators, then the model of the planner and the reviewers, then `ROLE=MODEL` for a single role. Each may come from any provider, and every combination works the same way.

The suggestion is `sonnet,sonnet,intake=opus,planner=opus`: Claude Opus reads the question and writes the plan, and Claude Sonnet does everything else, both at effort `high`. For a large or hard question, write `xhigh` after `--effort` in the [session files](#the-session-file).

| You write | Works through | Sign in once |
|---|---|---|
| `opus` or `claude:opus` | the program `claude` | `CLAUDE_CONFIG_DIR=FOLDER/login claude auth login` |
| `codex:gpt-6.3-astra` | the program `codex` | `CODEX_HOME=FOLDER/login-codex codex login --device-auth` |
| `gemini:gemini-3-pro` | RAVEL's own agent and Google's address | a key in `FOLDER/login-gemini/key` |
| `qwen3-coder:30b@http://127.0.0.1:11434/v1` | RAVEL's own agent and any server that speaks OpenAI's Chat Completions: vLLM, Ollama, llama.cpp, LM Studio, OpenRouter, Mistral, your university's | a key in `FOLDER/login-ADDRESS/key`, if the server wants one |

The names are examples. `FOLDER` is the installation folder. A single role gets its own model behind the first two, by its name in the table below (`figure_reviewer` for the figure reviewer):

    --models "sonnet,opus,critic=codex:gpt-6.3-astra"

At its end the installer prints the sign-in for each provider you named. Every study uses that sign-in, and each role keeps its own conversation beside it, which no other role sees. This stores a key without showing it on the screen or in the shell's history:

    bash -c 'umask 077; read -rsp "Paste the key, then Enter: " k; echo "$k" > FOLDER/login-gemini/key'

To change the models later, remove the folder `site` and run `installer/install site FOLDER --models "..."`. A study keeps the site file it began with, but its session files are read at every turn: finish it first, or write the new files under other names.

What a model must be able to do here:

- **Call tools.** The own agent offers it a shell and a way to see a picture. Where a server does not pass on tool calls, the agent takes the last command block of an answer as the call. vLLM passes them on when started with `--enable-auto-tool-choice` and the `--tool-call-parser` of the model.
- **Keep about 100,000 tokens or more in view.** When the server says that a conversation is too long, the own agent has the model write a note on where it stands and goes on from the assignment and that note. Ollama shortens a long conversation without a word. Start it with a large `OLLAMA_CONTEXT_LENGTH` and add `"--context", "100000"`, a number below that length, to `command` and `resume` in the session file.
- **Search with commands.** A session has a shell with the web. The command `papers` and the addresses in the guides reach INSPIRE, arXiv and HEPData with any model. The programs `claude` and `codex` bring a search engine as well. The own agent has none.
- **See pictures**, in the roles that judge figures: critic, figure reviewer, adjudicator, evaluator, meta, referee and auditor.

`"--set", "reasoning_effort=\"high\""` in `command` and `resume` adds a field to every request of the own agent, for servers that know it. A wrong key or an unknown model ends the turn at once and says so. A server that is busy or away is waited for.

## The roles

| Role | Does |
|---|---|
| intake | turns one request into parts, sources, assumptions and files |
| planner | writes the plan |
| critic | reviews the method before any number exists, and the result after |
| proofreader | beside the critic of an answer: works out what each number has to be, then reads how the programs form it. It is shown neither the plan nor what others said |
| producer | makes the measurements and their files |
| independent | makes a second, separate calculation of the same quantity |
| illustrator | draws the final figures from measurements others made |
| figure reviewer | opens each figure and reads values off it |
| specialist | answers a question in one field, with advice and no decision |
| rebuttal | answers an objection with a further experiment or a repair |
| adjudicator | decides on disputes and on the release |
| proposer | in open research, proposes a hypothesis before the plan |
| evaluator | in open research, says whether an idea is new, weighs a finished group of tests and chooses the next |
| meta | in open research, the final decision, with every open objection |
| coordinator | gets a blocked role going again with a source, a specialist or you; decides for you when a study without check-ins would stop: retry, redirect or end; acts on what the monitor reports, and may, in a study that runs on one machine, change RAVEL's own program for it |
| monitor | looks at all workers every ten minutes and reports faults of the process to the coordinator ([check-ins](checkins.md#somebody-watches-while-the-study-runs)) |
| investigator | traces a fault and reports it, read only |
| delivery | compares the files with your request while the reviewers read: the form, the names, the folders and what is missing. Puts a file into the form you asked for and changes no number |
| writer | writes the short paper from the accepted results |
| referee | judges the paper from its pages alone |
| auditor | checks the paper against the results, programs and record |

## Which model takes which role

    "models": {"default": "reader", "investigator": "reader", "coordinator": "reader", "proofreader": "reader", "producer": "worker", "independent": "worker", "illustrator": "worker", "writer": "worker", "delivery": "worker", "monitor": "worker"}

Each value names a profile of the site file. `default` covers every role that is left out. For a worker whose request for a source or advice was refused, the investigator and the coordinator are asked only where `models` names both, as the installer's study files do; without them, in a study without check-ins, that worker is told to decide for itself. Before a study without check-ins would stop, the coordinator is asked under `default` too. Its two questions do not count against the study's model replies, nor does the judge's last sentence about a study that ends without an answer. `default` does not cover `monitor`, `delivery` and `proofreader`: only a site file that names them has them, and the profile of `monitor` must run `ravel.desk`. The installer writes two profiles from your answer at installation: `worker` for the roles that calculate and write, with the first model you named, and `reader` for the planner and the reviewers, with the second. To give one role its own model, add a profile and name the role:

    "models": {"default": "reader", "critic": "strict", ...},
    "profiles": {"strict": {"command": ["/path/to/install/ravel/bin/python", "-m", "ravel.desk", "/path/to/install/site/strict.json"], "opens_files": true}, ...}

`opens_files` lets the role open the figures it reviews. A reviewer whose profile lacks it is told which pictures it could not see.

## The session file

`ravel.desk` gives a role a working session: its own folder, a shell, the study's files, the method guides and the installed software, in a sandbox. Its settings come from a session file such as `site/worker.json`:

| Key | Meaning |
|---|---|
| `command` | starts your coding agent. It reads the assignment from standard input |
| `resume` | continues a conversation. `{id}` is replaced by its number |
| `login` | the folder with the agent's sign-in. Every role's session can read it, so keep one for studies alone |
| `mounts` | software and data to show, each as `[folder here, folder in the session]`, read only |
| `devices` | device files to pass in, such as a GPU |
| `env` | environment variables, such as `PATH` |
| `network` | `false` to work offline |
| `notes` | a file shown to every role. The installer names its software page here |
| `python` | how to run a program as the recorded run will, such as `["python3"]` |
| `cpus` | the processors one role may use in its session |
| `small` | `true` for a small or slow model. Its first reader, planner and critic of the plan then hear by when to reply, worked out from the hours of the study. RAVEL ends these turns itself, and that of the plan's judge, after 18 to 45 minutes, by the hours that the study has left, and takes what the worker has by then. The first reader goes through the 30 closest related works, not through all of them. Leave it out for a strong model |
| `repairs` | `false` for a model that may watch a study but not change RAVEL's program. Its hall monitor still reports a fault of RAVEL itself, and starts, repeats or redirects steps |
| `sandbox` | the path of bubblewrap, where it is elsewhere than `/usr/bin/bwrap` |

The installer writes one session file for the calculators, one for the other roles and one for each role you gave a model of its own. To use another model of the same provider, change `--model` in `command` and `resume`. For `codex` these lines also name its provider (`model_provider`), with a longer wait for a model that thinks before it says anything: 30 minutes and not 5. To use another provider of Codex, change it there. To use an agent program that [Providers](#providers) does not name, give its command line under `command` and `resume`: any program that reads the assignment from standard input, works in a shell in the session's folder and writes its answer to `/work/reply.json`, as the assignment asks.

The sessions and their conversations are kept in `workers/` inside the study folder, so a study never continues another's, and a copy of the study folder takes them along.

## Notes for every role

What one study found out and the next one should know, such as where a local table lies or that a program behaves differently on these machines, goes into a file `notes.md`. Make it yourself in the folder that holds `site`, for example `~/my-ravel/notes.md`:

    - The efficiency of our muon telescope against the angle from the zenith was measured in the study `telescope-1` on 14 December 2026. The table holds it with its errors.
      Data: /shared/group/telescope/efficiency.csv

Only a person writes this file, RAVEL reads it. Every role and the hall monitor gets it with its next turn, in every study with your site files. Keep it short: the fact, where it comes from, the day. A line that begins with `Data:` names one file or folder by its full path. The roles and the recorded runs may then read it, and nothing else outside the installation. A recorded run gets this when its study is asked, and the path has to exist on the machine that calculates.

The installer never touches `notes.md`. The software page, `software.md` in the installation, is another file: each `install check` writes it again.

Next: [write a study file yourself](study-file.md).

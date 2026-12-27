# RAVEL

RAVEL, the Research Automation, Verification, and Experimentation Laboratory, carries out studies in high-energy physics. You ask a question in plain words and receive checked results, figures and a short paper. RAVEL plans the work, finds the papers and data and runs the physics programs. Two authors calculate each number separately, and reviewers who did none of the work decide what is released.

**Set up:** [what you need](#what-you-need) · [on one machine](#install-on-one-machine) · [on a cluster](#install-on-a-cluster) · [check](#check-the-installation) · [what is installed](#what-is-installed) · [update](#update) · [when something stops](#when-something-stops)

**Use:** [ask](#ask) · [follow it](#follow-it) · [read the answer](#read-the-answer) · [guide](#guide) · [versions](#versions)

## What you need

| | |
|---|---|
| Machine | Linux on x86_64: a workstation, a server or an account on a cluster. Your own user account is enough |
| Programs | `bash`, `curl` and `git`. The installer brings the physics programs |
| Disk | 60 GB in a folder of your choice |
| Models | an account for Claude, or for [another provider](docs/models.md#providers) |

These lines check the machine. The last one tests the sandbox in which every calculation runs:

    uname -sm                                        # Linux x86_64
    df -h ~                                          # 60G or more under "Avail" for your folder
    unshare -Ur true && echo "user namespaces: ok"

## Install on one machine

**1. Install Claude Code,** the program through which Claude works for RAVEL:

    curl -fsSL https://claude.ai/install.sh | bash
    export PATH=~/.local/bin:$PATH

**2. Install RAVEL and the physics programs** into one folder:

    git clone https://github.com/ammarphp/ravel.git
    ravel/installer/install full ~/ravel-install

The installer soon asks two questions and then works by itself:

- Which licences you accept. `yes` accepts those of micrOMEGAs and, with a GPU, of NVIDIA's CUDA libraries. The texts are in `ravel/installer/licences/`.
- Which models take which roles. Enter takes the suggestion for Claude Code: Opus reads your question and writes the plan, and Sonnet does everything else.

The full set takes about an hour on 30 processors, and several hours on a shared network disk. After an interruption, give the same command again. Finished programs are kept.

**3. Sign in,** once for all your studies:

    CLAUDE_CONFIG_DIR=~/ravel-install/login claude auth login

It prints an address. Open it in the browser of your own computer, sign in, and paste the code it gives you into the terminal.

**4. Put the command `ravel` on your path:**

    echo 'export PATH=~/ravel-install/bin:~/.local/bin:$PATH' >> ~/.bashrc && source ~/.bashrc
    ravel -h

## Install on a cluster

Do the same four steps on the login node, and give the second one to a batch job. The compute nodes need a network connection. Write in your partition and account:

    git clone https://github.com/ammarphp/ravel.git
    sbatch -p PARTITION -A ACCOUNT -N 1 -n 1 -c 32 -t 10:00:00 --wrap 'ravel/installer/install full ~/ravel-install --models sonnet,sonnet,intake=opus,planner=opus --accept ml-gpu,micromegas --site "slurm partition=PARTITION account=ACCOUNT"'

- `~/ravel-install` can be any folder that the compute nodes see. Where the home folder is small, take a project disk for it and your studies.
- `--accept` says yes to the two licences in your name.
- `--site` sends the calculations of every study to the queue. Behind the account you can add `qos=Q`. For HTCondor write `--site "htcondor mem=32GB"`.
- `--gpu "partition=G"` names the partition with GPUs, on which RAVEL trains networks.

After the job ends, do steps 3 and 4.

A study is then a batch job too: `sbatch ~/ravel-install/bin/ravel-job` takes the place of `ravel` when you [ask](#ask), approve or resume. Where your partition allows less than 27 hours, add `--time=12:00:00` after `sbatch`. [Use RAVEL on a cluster](docs/on-a-cluster.md) shows every step, and [one installation for a group](docs/install.md#one-installation-for-a-group) lets your colleagues use yours, each with a sign-in of their own.

## Check the installation

    ravel/installer/install check ~/ravel-install

Every program is started on this machine, in a worker's session and in the sandbox, and gets one line. The installer does the same at its end.

## What is installed

Each file comes from its owner's address, with a fixed version and a checksum. Everything lies in the installation folder.

| For | Programs |
|---|---|
| Events | MadGraph5_aMC@NLO 3.7.0 and 2.9.27 with their loop libraries, Pythia 8.312, Herwig 7.3.0, HepMC3, LHAPDF 6.5.6 with 61 PDF sets, 565 public UFO models |
| Detector and jets | Delphes 3.5.1, ROOT 6.40, FastJet 3.5.2, RooUnfold 3.1.0 |
| Published measurements and searches | Rivet 4.1.5, Contur 3.1.5, MadAnalysis 5, CheckMATE 2, SimpleAnalysis, SModelS 3.2.1, HackAnalysis 2.4, AgentRivet 0.2.0, mapyde 0.5.0, public codes for long-lived particles |
| Statistics | pyhf, Combine, cabinetry, iminuit, spey, emcee |
| Spectra and dark matter | SPheno, SOFTSUSY, FeynHiggs, FlexibleSUSY, MadDM, micrOMEGAs |
| Higgs, flavour and global fits | HiggsTools, SMEFiT, SFitter, flavio, smelli |
| Loops and diagrams | FORM, pySecDec, FeynGraph, Diagrammatica |
| Machine learning | PyTorch, PyTorch Geometric, scikit-learn, XGBoost, LightGBM, ONNX Runtime, EnergyFlow |
| Data and workflows | hepdata-cli, cernopendata-client, Rucio clients, Snakemake |

[Physics software](docs/software.md) lists the programs, their use and their references. `default` or `core` in place of `full` installs a [smaller set](docs/install.md#sets).

Where the installer finds Mathematica, it adds FeynRules, SARAH, FeynArts and FeynCalc. Where it finds an NVIDIA GPU, it uses it.

## Update

When no study is running (on a cluster, as a job):

    git -C ravel pull
    ravel/installer/install full ~/ravel-install

Only what changed is made again. Your studies, sign-ins and settings stay. To remove RAVEL, delete the folders `ravel` and `ravel-install`.

## When something stops

| You see | Do this |
|---|---|
| `bubblewrap is here but this machine does not let you start it` | Ask the administrator to allow unprivileged user namespaces. On Ubuntu 24.04 the package `bubblewrap` brings the setting. Then delete `~/ravel-install/site` and install again |
| a download or a build that stopped | Give the same command again |
| a program that failed its check | Read its log in `~/ravel-install/log/`, delete `~/ravel-install/tools/NAME`, then `ravel/installer/install NAME ~/ravel-install` |
| `ravel: command not found` | `export PATH=~/ravel-install/bin:$PATH` |
| a study that ended with its terminal | `ravel -w STUDY resume` |

## Ask

    ravel -w ~/studies/ttbar ask "What is the cross section of top-quark pair production at 13.6 TeV at next-to-leading order, with its scale and PDF uncertainties?" --profiles ~/ravel-install/site/normal.json

The command runs until the answer or a check-in is there, so start it in `tmux`. After a break, `ravel -w ~/studies/ttbar resume` goes on.

For a first trial add `--checkins`. After about half an hour RAVEL stops with its plan and prints the line that writes it as a page. There you approve it or ask for a change.

The last file sets the size of the study: `quick.json`, `normal.json`, `open.json` and `large.json` allow 3, 12, 16 and 24 hours. [Time and money](docs/on-a-cluster.md#time-and-money) says what studies of each size took.

| Add | To |
|---|---|
| `--checkins` | approve the plan and a first figure before the large calculations |
| `--file PATH` | hand in a model, data, a paper or an earlier study |
| `--hours H` | set a time limit of your own |

## Follow it

    ravel -w ~/studies/ttbar status

Every study has a hall monitor, which looks at all workers every ten minutes. When something is stuck, a coordinator starts, repeats or redirects a step. In a study that runs on one machine it can also repair RAVEL's own program for that study, and every repair is listed with the answer. You can [ask, pause and redirect](docs/checkins.md) at any time.

## Read the answer

    ravel -w ~/studies/ttbar read ~/editions/ttbar

It writes a new folder there and prints its name. Begin with `result.md`. Beside it are the report, `result.json` with each number and its uncertainty, the files you asked for, a workflow that runs the analysis again, and the paper as PDF and LaTeX.

## Guide

- [Install](docs/install.md), [machines and clusters](docs/machines.md), [use an installation on a cluster](docs/on-a-cluster.md)
- [Ask a question](docs/ask.md), [check-ins](docs/checkins.md), [what you receive](docs/results.md), [write a study file yourself](docs/study-file.md)
- [Choose models](docs/models.md), [how RAVEL works](docs/how-it-works.md), [how results are checked](docs/checking.md)
- [Examples](examples/README.md), [physics software and how to cite it](docs/software.md), [logs you can send us](docs/logs.md)

## Versions

Every release has a tag. `git -C ravel checkout v1.4.0`, and then the installer's command again, brings back an earlier one. `git -C ravel checkout main` returns to the newest.

| Version | Date | Content |
|---|---|---|
| 1.4.1 | 27 December 2026 | Bug fixes: papers that are public only as PDF are read on every machine; the files of large public repositories arrive together; each finding of the critic reaches the first reader |
| 1.4.0 | 27 December 2026 | The new RAVEL |

RAVEL is released under the [Apache License 2.0](LICENSE). To cite it, use [CITATION.cff](CITATION.cff).

# RAVEL

RAVEL, the Research Automation, Verification, and Experimentation Laboratory, carries out studies in high-energy physics. You ask a question in plain words and receive checked results, figures and a short paper. RAVEL plans the work, finds the papers and data and runs the physics programs. Two authors calculate each number separately, and reviewers who did none of the work decide what is released.

## Set up

You need Linux on x86_64 with bash, curl, git and [user namespaces](docs/install.md#what-the-machine-needs), 60 GB of disk, and [Claude Code](https://code.claude.com/docs) or [another provider of models](docs/models.md#providers). Install Claude Code first, then:

    git clone https://github.com/ammarphp/ravel.git
    ravel/installer/install full ~/ravel-install
    CLAUDE_CONFIG_DIR=~/ravel-install/login claude auth login
    echo 'export PATH=~/ravel-install/bin:$PATH' >> ~/.bashrc && source ~/.bashrc

The installer brings the [physics programs](docs/software.md), from event generators to statistics. It takes about an hour on 30 processors and begins with two questions:

1. Which licences you accept. `yes` accepts them all.
2. Which models take which roles. Enter takes the suggestion for Claude Code: Opus reads your question and writes the plan, and Sonnet does everything else.

On a cluster, give the installation to a batch job [with this command](docs/install.md#on-a-cluster). The calculations of every study then run as jobs too.

## Ask

    ravel -w ~/studies/ttbar ask "What is the cross section of top-quark pair production at 13.6 TeV at next-to-leading order, with its scale and PDF uncertainties?" --profiles ~/ravel-install/site/normal.json

The command runs until the answer is there, so start it in `tmux`. After a break, `ravel -w ~/studies/ttbar resume` goes on.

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

RAVEL is released under the [Apache License 2.0](LICENSE). To cite it, use [CITATION.cff](CITATION.cff).

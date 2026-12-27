# Install

The installer puts RAVEL and the physics programs it uses into one folder. Every program, cache and temporary file goes there. Your home folder stays as it was.

## What the machine needs

- Linux on x86_64, with bash, curl and git.
- A network connection to the programs' own download addresses, during installation.
- Bubblewrap (`bwrap`), the sandbox program in which every calculation runs. The installer uses the machine's own, or brings one if there is none. The machine must let it create user namespaces; on Ubuntu 24.04 an administrator allows that.
- Models to work with, of any provider: through the program `claude` or `codex`, through Google's address, or through any server that speaks OpenAI's Chat Completions, also one on your own machine. [Choose models](models.md#providers) has the forms.
- Disk space: 48 GB for the full set, measured: 35 GB of tools and 13 GB of downloads and caches (`downloads/`, `cache/` in the installation folder), which you may delete once the check is green. The GPU build of PyTorch adds 8 GB, of which it keeps 5.

## Two commands

    git clone https://github.com/ammarphp/ravel.git
    ravel/installer/install full ~/ravel-install

The second argument is the installation folder. Its full path has no blanks and fewer than 90 characters. At the start the installer asks two things:

1. Whether you accept the licences of the tools that come with their own terms: micrOMEGAs, and NVIDIA's CUDA libraries for the GPU build of PyTorch. The texts are in `ravel/installer/licences/`.
2. Which model calculates and which model plans and reviews. The suggestion is `sonnet,sonnet,intake=opus,planner=opus`: Claude Opus reads the question and writes the plan, and Claude Sonnet does everything else. [Choose models](models.md#providers) shows how to name others.

Then it fetches every file from its owner's address, compares each with its checksum and builds the tools side by side. The full set took 48 minutes on 30 processors, with every file from its public address and the folder on the machine's own disk. On a shared network disk it takes several times longer.

If the installation stops, give the same command again. Finished tools are kept. The folder stays where it was made: to have RAVEL in another place, install it there.

## On a cluster

Answer both questions on the command line and give the command to a batch job:

    ravel/installer/install full ~/ravel-install --models sonnet,sonnet,intake=opus,planner=opus --accept ml-gpu,micromegas --site "slurm partition=P account=A"

Give this job many processors: the tools are built side by side. On Slurm each worker may then use 16 processors for its own test runs. Elsewhere it may use half of those the installer finds, 16 at most. `cpus` and the thread numbers in the [session files](models.md#the-session-file) change it later.

| Option | Meaning |
|---|---|
| `--models CALCULATORS,OTHERS` | the model of the calculators, then the model of the planner and reviewers, of [any provider](models.md#providers). `,ROLE=MODEL` behind them gives a single role its own |
| `--accept NAME,NAME` | the tools whose licence you have read and accept |
| `--site "..."` | where the calculations of a study run: `local`, `"slurm partition=P account=A qos=Q"` or `"htcondor mem=32GB"`. See [machines and clusters](machines.md) |
| `--gpu "partition=G"` | the part of that cluster with GPUs, for the runs that train networks |
| `--mine MY-FOLDER` | with `site`: settings, sign-in and caches of your own beside [an installation that somebody else made](#one-installation-for-a-group) |
| `--yes` | take every suggestion. A tool whose licence was declined is left out |

`MIRROR=FOLDER` before the command takes the files from a folder laid out like the column `file` of `installer/files.tsv`. A machine without a network connection installs this way.

## One installation for a group

Several people can use one installation, each with a sign-in and settings of their own. Put RAVEL's source and the installation into folders that your group can reach, name the batch system and the models of the place, and then let the group read:

    git clone https://github.com/ammarphp/ravel.git /shared/ravel
    /shared/ravel/installer/install full /shared/ravel-install --models sonnet,sonnet,intake=opus,planner=opus --accept ml-gpu,micromegas --site "slurm partition=P account=A" --gpu "partition=G"
    chmod -R g+rX /shared/ravel /shared/ravel-install/{bin,cache/tectonic,conda,ravel,site,tools} /shared/ravel-install/software.md

Whoever types `--accept` says yes to the terms of two programs in their own name: NVIDIA's CUDA libraries (`ml-gpu`) and micrOMEGAs. The texts are in `installer/licences/ml-gpu` and `installer/licences/micromegas`. Read them first. Without `--accept` these two are left out and everything else is installed.

The agent program, such as `claude`, is taken from each person's own path. Put a copy into `/shared/ravel-install/bin`, and everybody has it.

Everybody, you included, then makes a folder of their own with one command and signs in there. It takes over the batch system and the models you named:

    /shared/ravel/installer/install site /shared/ravel-install --mine ~/my-ravel

Give your group the two folders and the page [Use RAVEL on a cluster](on-a-cluster.md). Nobody signs in to the shared folder. To [update](#update) it, wait until nobody's study is running.

## Sets

| Set | Adds |
|---|---|
| `core` | compilers, Python with the statistics, flavour and event-file packages, RAVEL, MadGraph5_aMC@NLO 3.7.0 and 2.9.27 with their loop libraries, the library of public model files, Pythia 8, Rivet with Contur, FORM, Snakemake and the data clients |
| `default` | PDF sets, tested shower and detector cards, Herwig, Delphes with ROOT, MadAnalysis 5, SModelS, Combine, SimpleAnalysis with published detector efficiencies, mapyde, AgentRivet, SFitter, spectrum programs with FlexibleSUSY, EasyScan, MadDM, HiggsTools, SMEFiT, pySecDec, FeynGraph, Diagrammatica, the machine-learning packages (with the GPU build where a GPU is found), and Mathematica where a kernel answers |
| `full` | CheckMATE, HackAnalysis, the long-lived particle recasting codes, RestFrames, micrOMEGAs |

Each set holds the one before it. `install NAME,NAME FOLDER` installs single tools with what they need. The page [Physics software](software.md) lists every program.

## Mathematica

Mathematica is used where a kernel answers. The installer looks for `wolframscript` on the path, in the cluster's modules and in the usual install folders. `RAVEL_WOLFRAM=/path/to/wolframscript` before the command names one. FeynRules, SARAH, FeynArts and FeynCalc are then installed beside RAVEL's other tools and work in Mathematica 14 and 15, and the check at the end builds a model from the Lagrangian of the Standard Model. Every calculation also has a route without Mathematica, and that route is the one recorded.

## Check the installation

At the end the installer starts every tool three times: on this machine, in a worker's session and in a recorded run, where there is no network. It prints one line per tool and writes the software page, `~/ravel-install/software.md`, which every worker reads. Run the check again at any time:

    ravel/installer/install check ~/ravel-install

A tool that fails names its log in `~/ravel-install/log/`.

## Update

Wait until no study is running. A program that changed is removed and made again in its place, and a calculation that needs it in that time would stop.

    git -C ravel pull
    ravel/installer/install full ~/ravel-install

Only what changed is made again. Your studies, your sign-ins and the files in `~/ravel-install/site/` stay as they are. If `large.json` is missing there, all of them are written again. If you update a single tool by its name, the others stay in use. The check names each tool that an earlier version made, with the command that brings it up to date.

## Sign in and start

You sign in once for each provider, into a folder of the installation that every study uses. The installer prints the command at its end. For `claude`:

    CLAUDE_CONFIG_DIR=~/ravel-install/login claude auth login
    export PATH=~/ravel-install/bin:$PATH
    ravel -w ~/studies/first ask "Your question" --profiles ~/ravel-install/site/normal.json

Next: [ask a question](ask.md).

## Data on the grid

For an input that is a Rucio dataset or container, the part `griddata` (in the `default` set) brings the Rucio and AMI clients and XRootD, and makes the folder `~/ravel-install/login-grid` beside the sign-in folders. You hand over the right to read by putting two files there.

`rucio.cfg`, with the values your experiment gives its users. The names here are placeholders:

    [client]
    rucio_host = https://rucio.example.org
    auth_host = https://rucio-auth.example.org
    auth_type = x509_proxy
    account = YOUR_ACCOUNT

    [griddata]
    vo = YOUR_EXPERIMENT
    xcache = root://xcache.example.org:1094
    ami = https://ami.example.org:443/AMI/FrontEnd

`vo` is the name you give `voms-proxy-init`. Leave out `xcache` if your site has no cache, and `ami` if you have no AMI. With `xcache`, every address a worker is given goes through it.

`x509up`, a grid proxy, never your certificate's key and never a password. Where you usually make your proxy, type

    voms-proxy-init -voms YOUR_EXPERIMENT -valid 96:00 -out ~/ravel-install/login-grid/x509up

or make it on another machine and copy that one file there, readable by you alone (`chmod 600`). The installation has its own `tools/bin/voms-proxy-init`, which needs your experiment's `vomses` files as any such program does. When the proxy runs out, a study asks you for a new one with this command; write it to the same place and answer the question.

Before you do this:

- Every worker session of every study can read the folder, as it can the sign-in folders. A recorded run cannot.
- What a worker prints from your data reaches the provider of its model. Check that your experiment allows this.
- The AMI client checks no server certificate (it is so in `pyAMI-core`).

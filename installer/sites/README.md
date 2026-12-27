# The site files

The installer writes four study files into the folder `site` of the installation. They differ only in their limits. Choose one with the question:

    ravel -w my-study ask "Your question" --profiles FOLDER/site/normal.json

| File | Hours | Model replies | One run at most | Processors of a run |
|---|---|---|---|---|
| `quick.json` | 3 | 40 | 30 min | 8 |
| `normal.json` | 11.8 | 120 | 2 h | 16 |
| `open.json` | 16 | 160 | 3 h | 16 |
| `large.json` | 24 | 240 | 6 h | 32 |

Two tasks run side by side (`parallel`). A step may ask for less time than the largest. On one machine a run gets at most half of its processors.

It also writes `worker.json` (the calculators) and `reader.json` (the planner and the reviewers), which say how their agent is started, one such file for each role with a model of its own ([Choose models](../../docs/models.md#providers)), and on a batch system `examples.json` (below). `calculators` holds settings for the roles that keep one conversation through the study: with Claude their conversation stays stored for an hour, so waiting for a long simulation costs nothing extra. The installer writes these files once. Change them as you like. Remove the folder `site` and run `installer/install site FOLDER` to be asked again. `asked.json` keeps what you answered, for those who use this installation with `--mine`.

## Where the programs of a study run

| You write | Meaning |
|---|---|
| `--site local` | on this machine |
| `--site "slurm partition=P account=A qos=Q"` | one Slurm job for each run |
| `--site "htcondor mem=32GB"` | one HTCondor job for each run |

`cpus=N` sets the largest number of processors of one run. Leave `mem` out where the site fixes the memory for each processor. The nodes see the same folders as this machine. Where those of an HTCondor pool do not, add `should_transfer_files=YES` ([Machines that do not see your folders](../../docs/machines.md#machines-that-do-not-see-your-folders)).

## What the files hold, and what you may want to change

- **Threads**: `CPUS` is the number of processors of a run. `OMP_NUM_THREADS` and its relatives are set to it. Without them RAVEL gives every program one thread. A program that starts many processes of its own should set them back to 1.
- **`sandbox`**: the path of bubblewrap on this machine.
- **`mounts`**: folders a run may read, each as `[folder here, folder there]`: the installation, `/etc/alternatives` (where `awk` and its relatives point) and, on a machine with graphics cards, `/sys`, which the CUDA driver reads at its start.
- **`devices`**: device files a run may open. The installer lists the graphics cards it finds (`/dev/nvidia*`). One that a node lacks is skipped. The batch system still decides which cards a job may use.
- **`hosts`**: the sites from which a study fetches sources besides arxiv.org, inspirehep.net, hepdata.net, cern.ch and zenodo.org. `["*"]`, the suggestion, means any site. Write names in its place to keep to them.

## A GPU, and software licensed to one machine

On a cluster, `--gpu "partition=G cpus=16"` beside `--site` adds the profile `training` to every study file. It asks for one GPU, and what it leaves out is as in `--site`.

`examples.json` holds a profile to copy into a study file, beside `physics`, with its name added to `tools` under `study`: `licensed` runs every job on one named machine (`"nodelist": "NODE"` on Slurm, `"requirements": "Machine == \"NODE\""` on HTCondor). Write the machine's name for NODE.

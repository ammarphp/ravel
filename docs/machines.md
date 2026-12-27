# Set up a machine or a cluster

A study has two kinds of work. The roles think and write in working sessions on the machine where you type `ravel`. The calculations they plan run as recorded runs: each in a sandbox with the installed software, its declared input files and no network. A recorded run goes to this machine, to Slurm or to HTCondor, as the site file says.

## Choose where recorded runs go

At installation:

| You write | Recorded runs go |
|---|---|
| `--site local` | to this machine |
| `--site "slurm partition=P account=A qos=Q"` | to Slurm, one job each |
| `--site "htcondor mem=32GB"` | to HTCondor, one job each |

`cpus=N` sets the largest number of processors of one run. Leave `mem` out where the site fixes the memory per processor. To change the choice later, remove the folder `site` of the installation and run

    ravel/installer/install site ~/ravel-install --site "slurm partition=P account=A"

The installer writes the site files once. After that they are yours to edit.

## The batch system

- The compute nodes see the same folders as the machine where you type `ravel`, at the same paths. For an HTCondor pool whose nodes do not, see [below](#machines-that-do-not-see-your-folders).
- Slurm keeps accounting (`sacct`) and knows `squeue --me`. HTCondor's `condor_q` and `condor_history` reach the scheduler that accepted the job.
- Each run is one job. The installer sets its scheduler time to the profile's largest run time plus ten minutes. Time in the queue costs the step nothing: a run's time counts from the start of its job.
- A job that outlives its limit by more than ten minutes, belongs to a replaced step or to a stopped study is cancelled. `ravel pause` cancels the study's jobs.

The `ravel` command drives the study from the machine where you start it, and the roles work there. On Slurm the installer writes `bin/ravel-job` beside `bin/ravel`: the same command as a batch job, with the partition and account you named and 32 processors. [Use RAVEL on a cluster](on-a-cluster.md) shows every step with it:

    sbatch ~/ravel-install/bin/ravel-job -w STUDY ask "Your question" --profiles ~/ravel-install/site/normal.json

With HTCondor start `ravel` in a terminal session that stays open, such as `tmux`. If it stops, `ravel -w STUDY resume` goes on from the record.

## Machines that do not see your folders

On an HTCondor pool without a shared disk, let the files travel with the jobs:

    ravel/installer/install site ~/ravel-install --site "htcondor mem=32GB disk=20GB should_transfer_files=YES"

Each run then takes its input files and its part of the study's record along, works on the disk of its node, and brings back all that it wrote. `disk` is the room it asks for there, 20 GB if you name none. The installation has to be on the nodes at the same path, in a software area that they read, such as CVMFS. A job that dies, that HTCondor holds, or that brings back only a part of its files counts as lost and gets its second attempt like any other. While a run is at work you do not see its log.

Slurm sends no files with a job. On a Slurm cluster whose nodes do not see your folders, the single runs cannot be jobs of their own. A whole study can be one job there, on the disk of its node: install with `--site local`, and copy the study's folder home at the end of the job.

## What a site file holds

    {"profiles": {"physics": {...}, "worker": {...}, "reader": {...}},
     "models": {"default": "reader", "producer": "worker", ...},
     "study": {"tools": ["physics"], "hours": 11.83, "model_calls": 120, ...}}

`physics` is the profile of the recorded runs. [Choose models](models.md) explains `worker`, `reader` and `models`. [Ask a question](ask.md#settings-in-the-site-file) explains `study`.

| Key of `physics` | Meaning |
|---|---|
| `root`, `command` | the installed Python environment and the program that starts a run |
| `seconds`, `max_seconds` | the time of a run whose step names none, and the largest time a step may ask for |
| `site`, `options` | `slurm` or `condor`, and the job options |
| `env` | variables of the run. `CPUS`, `OMP_NUM_THREADS` and their relatives are the processors of one run. A run that is granted fewer reads the smaller number |
| `mounts` | folders a run may read, each as `[folder here, folder in the run]` |
| `devices` | device files a run may open, such as the GPUs |
| `sandbox` | the path of bubblewrap, where it is elsewhere than `/usr/bin/bwrap` |

Job options that Slurm accepts: `partition`, `account`, `qos`, `time`, `mem`, `cpus-per-task`, `gres`, `constraint`, `nodelist`. HTCondor: `request_cpus`, `request_memory`, `request_disk`, `request_gpus`, `requirements`, `should_transfer_files`. Each run is exactly one job.

On a cluster the installer also writes `here`, a profile without `site`. It runs short programs on the machine that drives the study: the check of the finished files (`"reader": "here"` under `study`), and any figure or table the planner sends there. They do not wait in the queue.

## A GPU

On one machine the installer finds the cards, and every run may use them. On a cluster, name the part that has GPUs beside `--site`:

    ravel/installer/install site ~/ravel-install --site "slurm partition=P account=A" --gpu "partition=G cpus=16"

Every site file then holds a second profile, `training`, which asks for one GPU. What `--gpu` leaves out is as in `--site`. It also takes `gres` (such as `gres=gpu:a100:1`), `constraint` and the other job options above. The planner sees each profile with its description and chooses one for each step. The batch system decides which GPU a job uses.

## Software licensed to one machine

On a batch system the installer also writes `site/examples.json` with a profile `licensed`. It sends every run to one named machine (`"nodelist": "NODE"` on Slurm, `"requirements": "Machine == \"NODE\""` on HTCondor). Write the machine's name for `NODE`, copy the profile into the site file and add its name to `tools`.

## Sources from further sites

A study fetches papers, figures and tables from arxiv.org, inspirehep.net, hepdata.net, cern.ch, zenodo.org, web.archive.org and, with `"hosts": ["*"]` in the `study` section, from any other site. The installer writes that. To keep to certain sites, name them there instead.

## A failed run

A failed run gets one more attempt by itself. The study page and `status` name the cause. A missing program or an expired sign-in is a matter of the machine: mend it, then type

    ravel -w STUDY continue

and every failed run gets its second attempt again.

Next: [choose models](models.md).

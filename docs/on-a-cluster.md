# Use RAVEL on a cluster

RAVEL is installed on your cluster and you want to put a question to it. This page takes you from the login to the answer. Type its lines in a terminal on the cluster's login node. Two folders appear in them. Ask the person who installed RAVEL where they are, and write them in:

- `/shared/ravel`, the folder with RAVEL's source,
- `/shared/ravel-install`, the installation.

If nobody has installed it yet: [one installation for a group](install.md#one-installation-for-a-group).

## Once: your own folder and your sign-in

1. Choose a folder of your own that the compute nodes can see, on a disk with 20 GB free or more. On this page it is `~/my-ravel`. This makes it and writes your settings into it, in about a minute:

       /shared/ravel/installer/install site /shared/ravel-install --mine ~/my-ravel

   It asks which AI models work for you. Press Enter for the suggestion, or see [choose models](models.md#providers).

2. Put the commands on your path. Type this line now, and add it to the file `~/.bashrc`, so that your next login knows them:

       export PATH=~/my-ravel/bin:/shared/ravel-install/bin:$PATH

   Where a later login still says `ravel: command not found`, type the line again.

3. Sign in with your own account at the provider, the company whose AI models work for you. For Claude:

       CLAUDE_CONFIG_DIR=~/my-ravel/login claude auth login

   It prints an address. Open it in the browser of your own computer, sign in, and paste the code it gives you back into the terminal. This shows whether it worked (`"loggedIn": true`):

       CLAUDE_CONFIG_DIR=~/my-ravel/login claude auth status

   For another provider the installer printed the line to use. Only you can read the folder `login`. All your studies use it, and nobody else's do.

## Ask

    sbatch ~/my-ravel/bin/ravel-job -w ~/my-ravel/studies/first ask "Your question in your own words" --profiles ~/my-ravel/site/normal.json --checkins

That is all. One question is one study. It works as a batch job with 32 processors and sends its larger calculations to the queue as jobs of their own. `--profiles` names its size: how long it may take and how much it may calculate. `--checkins` makes it stop and ask you, first with its plan, about half an hour after it began, and then with a first figure if there is a published one to compare with. Without `--checkins` it goes on to the answer by itself.

- **A new folder for each question.** `-w` names it, here `~/my-ravel/studies/first`. It is made for you. The whole study lies in it. Do not change anything there.
- **How long.** `quick.json`, `normal.json`, `open.json` and `large.json` in `~/my-ravel/site` allow 3, 12, 16 and 24 hours. They count from your question, also while the study waits for you or for processors. `--hours 6` names a time of your own. See [time and money](#time-and-money).
- **A long question** goes into a file: `ask "Do what task.md asks." --file task.md`. `--file` also hands over data, a model or a paper. Repeat it for several files.
- **Another partition or time for the job itself** goes between `sbatch` and the file: `sbatch --time=12:00:00 ~/my-ravel/bin/ravel-job ...`. With `--mail-type=END` there, a cluster that sends mail tells you when the study waits for you or is done.

## Look

    ravel -w ~/my-ravel/studies/first status | head -2
    squeue --me

The first line says in a sentence where the study is, who is at work, and whether it waits for you. `status` alone shows more: the hours used and left, the tokens, each step. The second line shows the batch jobs: `ravel` is the study, and names such as `0ae17f59` are its calculations. The sentence names RAVEL's AI workers: `producer` and `independent` calculate the same numbers separately, `critic` and `evaluator` review them. What the study prints goes into `ravel-NUMBER.log`, in the folder where you typed `sbatch`.

At a job that has not begun, `squeue` gives a reason in brackets. `(Priority)`, `(Resources)` and words such as `(MaxCpuPerAccount)` all mean that it waits for processors. It begins by itself.

## Answer a check-in

When the study waits for you, its job has ended. Write its page:

    ravel -w ~/my-ravel/studies/first checkin ~/my-ravel/pages/first

The same line brings each later page into the same folder, the second one as `check-in-2.md`. Read the page there, for example with `less`. To see its figures, copy the folder to your own computer. Type this on that computer, with the name and the address that you log in with:

    scp -r NAME@CLUSTER:my-ravel/pages/first .

Look above all at "Please check these", the assumptions of the plan. The page ends with two lines to copy, one to go ahead and one to ask for a change. They look like this:

    sbatch ~/my-ravel/bin/ravel-job -w ~/my-ravel/studies/first approve 3f2a91c0 "Go."
    sbatch ~/my-ravel/bin/ravel-job -w ~/my-ravel/studies/first change 3f2a91c0 "Use the expected limit instead."

The number is that of the page you read. Say what you decided between the quotation marks. After `approve` the study calculates. After `change` it plans again with your words and comes back to you.

## Several questions at once

Ask each question with a folder of its own in `~/my-ravel/studies`, such as `~/my-ravel/studies/second`. Each is a batch job. Name the folder that holds them all, and these lines speak about all of them:

    ravel -w ~/my-ravel/studies status
    ravel -w ~/my-ravel/studies checkin ~/my-ravel/pages
    ravel -w ~/my-ravel/studies approve 3f2a91c0,77aa01bc "Go."

The first says where each study is. The second writes `waiting.md` in that folder, a table with a row for each study that waits for you. The third line stands under the table, ready to copy. It sends each study into the queue. Take out the number of a study that you do not want to start.

## Pause, continue, redirect

    ravel -w ~/my-ravel/studies/first pause
    sbatch ~/my-ravel/bin/ravel-job -w ~/my-ravel/studies/first continue
    ravel -w ~/my-ravel/studies/first redirect "Leave the high-mass region out."

`pause` keeps what is finished and cancels the rest. `continue` goes on from there. `redirect` changes the plan of a study, and with `--checkins` the new plan waits for your answer. If the job of a study ended before the study did, because its time ran out or its node failed, this takes the study up where it was:

    sbatch ~/my-ravel/bin/ravel-job -w ~/my-ravel/studies/first resume

If `status` says that the study is out of time, this gives it three more hours from now:

    sbatch ~/my-ravel/bin/ravel-job -w ~/my-ravel/studies/first continue --hours 3

## Take the answer

When `status` says that the result is delivered:

    ravel -w ~/my-ravel/studies/first read ~/my-ravel/answers

It copies the report, the numbers, the files you asked for and the paper into a new folder there and prints its name. Begin with `result.md`. [What you receive](results.md) explains the files. Copy the folder home with `scp`, like the page of a check-in. Before the end, `provisional` in the place of `read` copies the best there is. If the study ended without an answer, `unaccepted.md` in that copy says what it measured and what is missing.

If the next studies should know something that you learned from this one, [write it into `notes.md`](models.md#notes-for-every-role) in `~/my-ravel`. Every later study reads it.

## Time and money

Measured with Claude Sonnet 5.5 in every role, at the list prices of December 2026:

| Site file | Hours | Price |
|---|---|---|
| `quick.json` | 1.5 to 3 | $12 to $35 |
| `normal.json` | 3 to 10 | $30 to $130 |
| `open.json` | 7 to 16 | $65 to $160 |
| `large.json` | 17 to 24 | $100 to $195 |

With Claude Opus 5.5 in every role it is two to three times as much, and the suggested mix lies between the two. `status` shows what a study has used so far, with Claude also as a price (`usd`). That is the estimate of Claude's own program, which was about a quarter above the list price in December 2026. With a subscription you pay nothing for the single study. It counts against the allowance of your plan, and a study whose allowance is used up waits until it is there again.

Next: [ask a question](ask.md), [check-ins, questions, pause and redirect](checkins.md).

# Logs you can send us

A study can keep a log of how RAVEL behaved: what it started, what failed, which replies it sent back and what its hall monitor saw. We use such logs to find faults in RAVEL. RAVEL sends nothing. You read the file and send it if you choose to.

## Switch it on or off

It is off unless you turn it on.

    ravel -w STUDY ask "Your question" --profiles SITE --logs

`--no-logs` turns it off for one question. To decide it for every question, set `"logs": true` in the `study` section of your site file. The study then writes `ravel-log.tar.gz` into its folder at each release and whenever it rests or ends.

## Write it by hand

At any time, also for a study that ran without the switch:

    ravel -w STUDY logs ravel-log.tar.gz

Add `--with-texts` to include your request, the plans, the workers' replies and their programs. That helps with faults in what a worker was told or wrote.

## What is in it

`README.txt`, the versions and limits (`version.json`), the course of the study (`course.jsonl`), what failed or was sent back (`refused.jsonl`), the ends of error output, also of RAVEL itself (`errors.jsonl`), the hall monitor's findings (`monitor.jsonl`) and, if RAVEL's program was changed while the study ran, each change as a patch (`repairs/`).

## What is not in it

No sign-ins, keys or environment variables, none of the files you supplied, no event or result files and nothing that a worker was given to read. Folder names appear as `STUDY`, `INSTALL`, `HOME` or `USERDIR`, your login name as `USER`, and mail addresses are removed. Of a study whose data are still closed to its workers, only the course and the counts are written.

## Read it before you send it

Error messages and reports are quoted as they are. They can name the subject of your study and can quote numbers from it and lines of your files, and no program can find every password, key or private word. Unpack the file and read it:

    tar -xzf ravel-log.tar.gz

## Where to send it

Open an [issue](https://github.com/ammarphp/ravel/issues) and attach the file. Everybody can read an issue there.

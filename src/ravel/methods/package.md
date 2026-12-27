# Delivering a reusable analysis program

## Scope

Use when the request asks for a program, a routine or a tool that others will
run again. A request for the code of the analysis needs none of this: the program
that made the numbers is delivered, as an output of its step. A reusable tool is
delivered as one `.zip` archive, tested on data it was not written with. A single
requested file is delivered as itself and run on the stated inputs. Its number is
checked like any other.

## Actions

- **For a tool, one flat archive**, with no folder around its files:
  - `run.sh`, the one start command: `sh run.sh INPUT OUTDIR`. It reads only
    INPUT, its own files and the installed software, and writes only into OUTDIR.
  - `README.md`: what it computes; the input (format, columns or branches,
    units, what one entry is); the output (files, fields, units); the start
    command; what it does not handle.
  - `NEEDS.txt`: the software it needs, one per line with the version it was
    tested with (`python3 3.12`, `numpy 2.1`, `ROOT 6.32`). Nothing else may be
    needed.
  - `test/`: a small input, seconds to run, and the output it must give.
- **No fixed paths.** Open the archive's own files relative to `run.sh`
  (`$(dirname "$0")`, `Path(__file__).parent`). Never `/work`, `/home`, a
  conversation folder, the network or a file you made in your session.
- **Pack and try it as a stranger would.** In your session, pack it with
  `python3 -c 'import shutil; shutil.make_archive("made", "zip", "pkg")'`. Unpack it
  in a new empty folder, run `sh run.sh test/<input> out` there and compare with
  the expected output. A fixed path into your own folder still works there; the
  recorded run of `pack` is the real test. Name the archive `made.zip` in `files`.
- **Plan two steps** (planner):
  - `pack`, of kind prepare: its program runs the test in an empty folder, then
    copies `made.zip` to the output `analysis.zip`.
  - A measuring step with a repeat. Inputs: `candidate.zip` from `pack`, listed in
    `implementation_inputs`, and a data set the program was not written with: a
    second supplied file, another public sample, or events made with another seed.
    Its program unpacks the archive in an empty folder, runs the start command on
    that data, writes the compared quantities to `result.json`, and copies
    `candidate.zip` unchanged to the output `analysis.zip`. That output is the
    delivered file, so the tested bytes are the delivered bytes.
  - The second calculator computes the same quantities from the same data with
    its own code. It never sees the archive.
- **One requested file**: deliver that file under its name, started as the
  request says, in a folder holding only the inputs the request names. `pack`
  writes it as `candidate.py`. The measuring step lists it in
  `implementation_inputs`, mounts it beside only those inputs, runs a copy under
  the requested name and passes the file on unchanged as that output. It may use
  a table from another step only if it gives the same values and errors without
  it, so leave such tables out. Compare errors and decisions (CLs, excluded or
  not) as well as central values.
- **Review it** (critic): run a single file in an empty folder with only its
  promised inputs. Unpack an archive there and
  run the start command once on an input of your own, such as the test input
  with a few entries changed. Read `README.md` and `NEEDS.txt` against what ran.

## Decline or stop when

- The program needs a second command, a file outside the archive or a network.
- For a tool, the test input and the second data set are the same events.

## Adverse examples

- A file reads a yield table from an earlier step if present and else takes
  √Σw² as the error. Beside the table it reproduces the checked result; on the
  stated inputs alone its error is larger.
- A program reads `/work/model/param_card.dat`. It works in the author's session,
  also unpacked in an empty folder there, and fails in the recorded run.
- The test input is the first hundred events of the sample the program was
  written on. It passes. A new file with its columns in another order gives a
  wrong number and no error. Read columns by name.

## Expected evidence and downstream effect

The file's or archive's checksum at the input and the output of the measuring step, both
calculations' numbers on the second data set, and the reviewer's own run. A
program that fails in an empty folder is not delivered.

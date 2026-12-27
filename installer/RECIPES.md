# How a tool is added to the installer

One tool is one table in `tools.toml`. A tool whose programs all come from conda-forge needs nothing else. One that is compiled, unpacked or patched also has a small shell file in `recipes/`. The installer finds these files by the tool's name:

| File | What it does |
|---|---|
| `tools.toml`, table `[name]` | says what the tool is. Always there |
| `env/name.lock` | conda packages, each with its address and checksum. They become the folder `tools/name`. `env/specs.tsv` holds what was asked for |
| `env/name.requirements.txt` | Python packages from PyPI, with checksums, put on top. One that has to be compiled goes into the recipe, after `use build` (see `ml.sh`) |
| `recipes/name.sh` | commands that run after these two |
| `licences/name/` | texts that a person must accept before the tool is fetched |

## The fields of a table

```toml
[smodels]
set = "default"                  # core, default or full. Each holds the one before it
needs = ["main"]                 # tools that must be finished first
files = ["data/smodels-*"]       # files to fetch, by their names in files.tsv (column file)
bin = "smodelsTools.py"          # programs of the tool to put on the path
check = "in-env smodels python -c 'import smodels; print(smodels.installation.version())'"
page = ["Statistics and fits", "in-env smodels python      SModelS: one model point against many published limits"]
```

Only `set` is required. Others: `only_if`, a command that must succeed before the tool is put into a set (a GPU, a Mathematica kernel). `otherwise`, the words for a person when the tool is not here. `made_from`, files of this repository that the tool is built from.

- **`check`** starts the tool once in an empty folder. It runs three times: on this machine, in a worker's session, and in a recorded run, where there is no network and the installation cannot be written. Status 0 means it works. The last line it prints goes into the report, so print the version. A check takes seconds. Larger proofs stay outside.
  What the two sandboxes show of the machine: the user has the name `ravel` and no password entry; a recorded run sees only the loopback network (a server such as xrootd does not start there); on a machine with NVIDIA cards both show `/dev/nvidia*`, `/sys` and the scheduler's `CUDA_VISIBLE_DEVICES`, as RAVEL's own runs do. A tool for a card (`ml-gpu`) tests it only where a card is visible and says on its last line which device it used.
- **`page`** names a section of `software.md` and gives the lines for it. They appear only if the check passed in the sandbox. A new section needs a line `{{Section}}` in `software.md`. `{TOOLS}` becomes the folder of all tools.

## Inside a recipe

It is sourced by bash, stops at the first error, and starts in an empty folder that is removed afterwards.

| Name | Meaning |
|---|---|
| `$T` | the tool's own folder, `tools/name`. Put everything here |
| `$TOOLS` | all tools. `$TOOLS/bin` is on the path of every worker |
| `$D` | the fetched files, `$D/src/...`, with their checksums already compared |
| `$J` | processors for `make -j` |
| `$SRC` | this folder |
| `use name` | puts the programs of another tool first, with its compilers. `use build` gives gcc, g++, gfortran 13, make and cmake |

```bash
# FORM, for traces and symbolic algebra.        (recipes/form.sh)
use build
tar xf "$D/src/form-4.3.1.tar.gz"; cd form-4.3.1
./configure --prefix="$T"; make -j"$J"; make install
printf '#!/bin/bash\nexec "%s/bin/form" "$@"\n' "$T" > "$TOOLS/bin/form"; chmod +x "$TOOLS/bin/form"
```

- A tool that needs settings (a data folder, a library path) writes them as `export` lines into `$T/etc/conda/activate.d/name.sh`. `in-env name command` and every program named in `bin` read them.
- Many tools write into their own folder at the first start. Nobody can do that later, so start the tool once at the end of the recipe, with a small example that makes it compile or write what it needs.
- Two tools may carry a library of the same name. Give each its own folder, and never let one overwrite the other.
- A folder outside the installation that the tool must see in the sandbox goes into `$T/mounts`, one path per line.
- A new file to fetch is a new line in `files.tsv`: address, name, size, checksum, licence. Take it from the software manifest. Never write `curl` into a recipe, and never let a tool download something later: a recorded run has no network.
- If an address refuses programs or a file may not be passed on, add the line all the same. The installer tells the person which page to open and where to put the file.

## Rules that the installer keeps for you

A finished tool is not made again until its table (`bin`, `needs`, `files`), its lock file, its recipe or a tool it needs changes. A half-made tool is removed and made again. One tool that fails does not stop the others. Home is a folder inside the installation, so nothing reaches the real one.

## Try one tool

    MIRROR=/folder/with/fetched/files installer/install NAME FOLDER      # in a batch job
    installer/install check FOLDER

`MIRROR` is optional. It is a folder laid out like the column `file`, with conda packages in `conda/` and Python packages in `pypi/`. Without it every file comes from its public address. The log of a tool is `FOLDER/log/NAME.log`. A tool is finished when a small real calculation has run with it inside a recorded run, not when its version prints.

The mapyde recipe repairs its own copy of `SAtoJSON.py`: signed region weights, and channels numbered in the order of the likelihood file, which is what a JSON patch addresses. It also repairs the card for merged jets in `main`, which counted events twice. When the pinned version changes, check both, with and without the flavour split.

"""A recorded run on a machine that does not see the study's folder: what it reads goes along with the job, and what it leaves comes back in one file.

Here `pack` makes a small copy of the study for this one run: the record as it stands, the input files and the order. There `python -m ravel.travel KEY`
executes the run in that copy like any other. `home` then takes in what came back, as if the run had left it here."""

import json
import os
import shutil
import sqlite3
import sys
import tarfile
from contextlib import closing
from pathlib import Path

from . import engine
from .archive import encode, once


def pack(archive, key):
    """What the job takes with it, as paths from the folder of the run. The inputs are links, so that they take no room twice."""
    d = archive.root/"spool"/key
    study, order = d/"trip/study", json.loads((d/"intent.json").read_bytes())
    for folder in (study/"objects", study/"spool"/key, d/"trip/back"):
        folder.mkdir(parents=True)
    for h in {*order["body"]["inputs"].values()}:
        os.link(archive.get(h), study/"objects"/h)
    shutil.copy(d/"intent.json", study/"spool"/key)
    (d/"trip/back/key").write_text(key)  # a batch system that finds nothing to bring back holds the job instead of ending it
    with closing(sqlite3.connect(study/"study.sqlite3")) as db, db:
        db.execute("CREATE TABLE current(value BLOB)")
        db.execute("INSERT INTO current VALUES(?)", (encode(archive.state()),))
    return ["trip/study", "trip/back"]


def away(key):
    """On the machine of the job: run it, then lay all that it left into one file, the receipt last. A file that broke off on the way has none.
    Links stay links, and thousands of small files travel as one."""
    os.environ.setdefault("HOME", os.getcwd())
    engine.execute("study", key)
    d = Path("study/spool")/key
    with tarfile.open("back/run.tar", "w") as tar:
        for name in ("view", "identity.json", "out", "err", "receipt.json"):
            tar.add(d/name, name, filter=lambda x: x if x.issym() or os.access(d/x.name, os.R_OK) else None)


def home(archive, key):
    """Take in what came back. The receipt comes last and only if all that it names is here. Otherwise say what is missing."""
    d = archive.root/"spool"/key
    came, op = d/"back/run", json.loads((d/"intent.json").read_bytes())["body"]["op"]
    try:
        for old in (came, d/"view"):  # of an attempt to take it in that was broken off
            shutil.rmtree(old, ignore_errors=True)
        with tarfile.open(d/"back/run.tar") as tar:
            tar.extractall(came, filter="tar")
        receipt = json.loads((came/"receipt.json").read_bytes())
        for name in ("view", "identity.json", "out", "err"):
            (came/name).replace(d/name)
        if op["program"]:
            archive.put(op["program"].encode())
        for file in (d/"out", d/"err", *(d/"view"/name for name in op["outputs"])):
            if file.is_file() and not file.is_symlink():
                archive.put(file)
        for h in (*receipt["outputs"].values(), *receipt["logs"].values()):
            archive.get(h)
    except (KeyError, OSError, ValueError, tarfile.TarError) as err:
        return f"what it left did not come back whole ({type(err).__name__}: {str(err)[-200:]})" if (d/"back/run.tar").exists() else "nothing came back from it"
    once(d/"receipt.json", receipt)
    for used in ("back", "trip"):
        shutil.rmtree(d/used, ignore_errors=True)


if __name__ == "__main__":
    away(sys.argv[1])

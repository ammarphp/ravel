"""The model of this session, for a program that brings questions of its own, such as AgentRivet.

    from ravel import model
    model.ask("...")            the answer as text
    model.ask("...", schema)    the answer as the object that this JSON schema describes
    model.left()                seconds until the turn of this session ends

Each question is a conversation of its own and works with whatever provider the study uses.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import tempfile
import time
from pathlib import Path


def read_json(text):
    """JSON that a model wrote. Mended only where no guess is needed: a code fence around it, a comma before a closing bracket, a line break
    or tab inside a string. NaN and infinity are written null."""
    how = dict(strict=False, parse_constant=lambda _: None)
    try:
        return json.loads(text, **how)
    except ValueError as wrong:
        mended = re.sub(r"\A\s*```(?:json)?[ \t]*\n(.*?)\n[ \t]*```\s*\Z", r"\1", text.lstrip("\ufeff"), flags=re.S)
        # strings stay as they are; a comma goes only where a value stands before it and a closing bracket after it
        cut = lambda m: m[1] or ("," if m.string[:m.start()].rstrip().endswith(("[", "{", ",")) else "")
        try:
            return json.loads(re.sub(r'("(?:[^"\\]|\\.)*")|,(?=\s*[}\]])', cut, mended, flags=re.S), **how)
        except ValueError:
            raise wrong from None


class Unanswered(RuntimeError):
    """No usable answer came back."""


def left() -> float:
    return json.loads(os.environ["RAVEL_MODEL"]).get("end", float("inf"))-time.time()


def ask(text: str, schema: dict | None = None, seconds: float = 1200):
    how = json.loads(os.environ["RAVEL_MODEL"])  # set by desk.main
    folder, name = Path(how["folder"]), "answer.json" if schema else "answer.txt"
    folder.mkdir(exist_ok=True)
    seconds = max(60, min(seconds, left()))
    here = Path(tempfile.mkdtemp(dir=folder))
    order = f"A program reads your answer. Write all of it into the file {here/name}, and nothing else there."
    if schema:
        order += " It must be JSON of this form:\n"+json.dumps(schema)
    try:
        with (folder/f"{here.name}.jsonl").open("wb") as log:
            subprocess.run(how["command"], input=f"{text}\n\n{order}\n".encode(), cwd=here, stdout=log, stderr=log, timeout=seconds, check=True,
                           env={k: os.environ[k] for k in how["env"] if k in os.environ})
        said = (here/name).read_text()
        return read_json(said) if schema else said.strip()
    except subprocess.TimeoutExpired:
        raise Unanswered(f"no answer in {seconds:.0f} seconds") from None
    except (OSError, ValueError, subprocess.CalledProcessError) as err:
        heard = " ".join((folder/f"{here.name}.jsonl").read_text(errors="replace").split())[-600:]
        raise Unanswered(f"No usable {name} ({err}). The session said: {heard}") from err

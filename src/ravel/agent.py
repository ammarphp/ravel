"""RAVEL's own agent, for a model behind an address that speaks OpenAI's Chat Completions: it gives the model a shell and shows it pictures.

It runs in a role's box as python3 /opt/agent.py --model M --address URL, reads the assignment from stdin and ends when the model answers
without a call. ravel.desk then reads /work/reply.json and may go on with the same conversation (--resume). It needs nothing but Python.
"""

import argparse
import base64
import http.client
import json
import os
import re
import signal
import ssl
import subprocess
import sys
import time
import urllib.error
import urllib.request
import uuid
from collections import Counter
from contextlib import suppress
from pathlib import Path

RULES = """You work in a shell on a Linux machine. Use the tool bash to run a command and the tool look to see a picture file, as often as the work needs.
Your turn ends with your first answer without a call, so give that answer only when every file you were asked for is written.
If you cannot call tools, end your answer with one command in a block that begins with ```bash, or with the path of one picture in a block that begins with ```look. The result is the next message.

"""
NOTE = """This conversation has become too long and starts afresh now. Call no tool. Write a note to yourself: where the work stands, what is found and in which files,
what was tried and failed, which background jobs run (process number, log), and what comes next. You will have the assignment and this note, nothing else."""
AFRESH = "The conversation so far became too long. This is the note you wrote for yourself. Go on from here.\n\n"
CUT, SHORT, LONGEST = 30_000, 1200, 21600
TOOLS = [dict(type="function", function=dict(name=name, description=what, parameters=dict(type="object", properties=has, required=[*has][:1]))) for name, what, has in (
    ("bash", "Run a command with bash in /work. Each command has a new shell. What it leaves running in the background goes on.",
     dict(command=dict(type="string"), seconds=dict(type="integer", description=f"time limit, {SHORT} if left out, at most {LONGEST}"))),
    ("look", "See a picture file: PNG, JPEG, GIF or WebP", dict(file=dict(type="string"))))]
PICTURES = {b"\x89PNG": "png", b"\xff\xd8\xff": "jpeg", b"GIF8": "gif", b"RIFF": "webp"}
TOO_LONG = re.compile(r"context.?(length|size|window)|(prompt|input) is too long|token count.{0,40}exceeds|maximum prompt length|request too large", re.I)
KEY = Path("/login/key")
TRUST = ssl.create_default_context()
for bundle in ("/etc/ssl/certs/ca-certificates.crt", "/etc/pki/tls/certs/ca-bundle.crt"):  # this machine's own, where a university adds its authority
    if Path(bundle).is_file():
        TRUST.load_verify_locations(bundle)


class Full(Exception):
    """The server says that the conversation is too long for the model."""


def bash(command, seconds=None, *, folder):
    """The output goes to a file and not through a pipe, which a program left in the background would hold open."""
    seconds, mark = min(float(seconds or SHORT), LONGEST), f"AGENT_CALL={uuid.uuid4().hex}"
    out = folder/f"output-{time.strftime('%m%d-%H%M%S')}-{mark[-6:]}.txt"
    with out.open("wb") as log:
        p = subprocess.Popen(["bash", "-c", command], stdin=subprocess.DEVNULL, stdout=log, stderr=log, env={**os.environ, "AGENT_CALL": mark[11:]}, start_new_session=True)
    try:
        end = f"[exit code {code}]" if (code := p.wait(seconds)) else ""
    except subprocess.TimeoutExpired:
        for _ in range(3):  # by the mark in its environment, since a program such as timeout or setsid leaves the group of the shell
            for f in Path("/proc").glob("[0-9]*/environ"):
                with suppress(OSError):
                    if mark.encode() in f.read_bytes():
                        os.kill(int(f.parent.name), signal.SIGKILL)
        p.wait()
        end = f"[Its {seconds:.0f} s were over. The command and everything it started were ended. Give it more seconds or run it in the background.]"
    with out.open("rb") as f:
        size = out.stat().st_size
        text = f.read(CUT if size <= CUT else CUT//2).decode(errors="replace")
        if size > CUT:
            f.seek(-CUT//2, 2)
            text += f"\n[… {size-CUT} bytes left out here. The whole output is in {out} …]\n" + f.read(CUT//2).decode(errors="replace")
    return "\n".join(filter(None, (text.rstrip("\n"), end))) or "(no output)"


def look(file):
    data = Path(file).read_bytes()
    kind = next((k for sign, k in PICTURES.items() if data.startswith(sign)), None)
    if not kind or len(data) > 5e6:
        raise ValueError(f"{file} is " + ("larger than 5 MB. Make a smaller copy" if kind else "no PNG, JPEG, GIF or WebP file. Convert it") + " and look at that.")
    return dict(type="image_url", image_url=dict(url=f"data:image/{kind};base64,{base64.b64encode(data).decode()}"))


def parsed(text):
    with suppress(TypeError, ValueError):  # a truncated record or missing call arguments
        return text if isinstance(text, dict) else json.loads(text, strict=False)  # a line break in a command stands as it is


class Talk:
    """One conversation. Its file gets every message at once; a line with a list is a fresh start from those messages."""

    def __init__(self, a):
        self.a, self.id, self.cannot, self.spent, self.length = a, a.resume or uuid.uuid4().hex, set(), Counter(), 0
        self.folder = Path.home()/".agent"/self.id
        self.file, self.messages = self.folder/"talk.jsonl", []
        if a.resume and not self.file.is_file():
            raise SystemExit(f"No conversation found with the session_id {a.resume}.")  # the desk then gives the whole assignment again
        self.folder.mkdir(parents=True, exist_ok=True)
        for line in self.file.read_text().splitlines() if self.file.is_file() else ():
            self.remember(parsed(line))

    def keep(self, message):
        with self.file.open("a") as f:
            f.write("\n"+json.dumps(message))
        self.remember(message)

    def remember(self, message):
        if isinstance(message, list):
            self.messages = message
        elif isinstance(message, dict):
            self.messages.append(message)

    def user(self, *parts, **mark):
        self.keep(dict(role="user", content=[dict(type="text", text=p) if isinstance(p, str) else p for p in parts], **mark))

    def sent(self, messages):
        """What the server gets: the model's own messages exactly as they came, and the user's in a row as one, since some models take turns strictly."""
        out = []
        for m in messages:
            if m["role"] == "user":
                parts = [dict(type="text", text="[This model takes no pictures.]") if p["type"] != "text" and "pictures" in self.cannot else p for p in m["content"]]
                if out and out[-1]["role"] == "user":
                    parts = out.pop()["content"] + parts
                m = dict(role="user", content=parts)
            elif "broken calls" in self.cannot and m.get("tool_calls"):
                m = dict(m, tool_calls=[c if isinstance(parsed(c["function"].get("arguments")), dict) else dict(c, function=dict(c["function"], arguments="{}"))
                                        for c in m["tool_calls"]])
            out.append(m)
        return [dict(m, content="\n\n".join(p["text"] for p in m["content"])) if m["role"] == "user" and all(p["type"] == "text" for p in m["content"]) else m for m in out]

    def ask(self, messages, **more):
        """The model's next message. What the server cannot take is left out and asked again; a busy server gets three more tries before the desk waits."""
        a, waits, calls = self.a, [2, 10, 60], [c for m in messages for c in m.get("tool_calls") or ()]
        head = {"Content-Type": "application/json", "User-Agent": "ravel"} | ({"Authorization": "Bearer "+KEY.read_text().strip()} if KEY.is_file() else {})
        while True:
            body = dict(model=a.model, messages=self.sent(messages), **({} if "tools" in self.cannot else dict(tools=TOOLS, **more)), **dict(a.set))
            pause = None
            try:
                with urllib.request.urlopen(urllib.request.Request(a.address.rstrip("/")+"/chat/completions", json.dumps(body).encode(), head), timeout=3600, context=TRUST) as r:
                    answer = json.load(r)
                if isinstance(answer, dict) and answer.get("choices"):
                    break
                code, why = 500, json.dumps(answer)
            except urllib.error.HTTPError as e:
                code, why, pause = e.code, e.read().decode(errors="replace"), e.headers.get("Retry-After")
            except (OSError, ValueError, http.client.HTTPException) as e:
                code, why = 495 if "CERTIFICATE_VERIFY_FAILED" in str(e) else 0, str(e) or type(e).__name__
            if TOO_LONG.search(why):
                raise Full
            for what, sign, here in (("tools", "tool", not calls), ("pictures", "image|vision|multimodal|mmproj", "image_url" in json.dumps(body["messages"])),
                                     ("broken calls", "", not all(isinstance(parsed(c["function"].get("arguments")), dict) for c in calls))):
                if code not in (0, 401, 403, 429) and here and what not in self.cannot and re.search(sign, why, re.I):
                    self.cannot.add(what)
                    break
            else:
                why = f"The server says: {' '.join(why.split())[:500]}"
                if code in (0, 402, 408, 425, 429) or code >= 500:
                    if not waits:
                        sys.exit(f"No answer from {a.address} ({code or 'no connection'}). {why}")
                    wait = waits.pop(0)
                    time.sleep(min(120, float(pause)) if (pause or "").isdigit() else wait)
                    continue
                key = code in (401, 403) or re.search("api.?key|authorization", why, re.I)
                sys.exit("The model cannot be used: " + ("the server refuses the key in the file 'key' of the sign-in folder. " if key and KEY.is_file() else
                         "the server wants a key, and the sign-in folder has no file 'key'. " if key else
                         f"the server does not know the model {a.model}, or the address {a.address} is wrong. " if code == 404 else
                         f"this machine does not trust the certificate of {a.address}. " if code == 495 else "") + why)
        used = answer.get("usage") or {}
        usage = dict(input_tokens=used.get("prompt_tokens") or 0, output_tokens=used.get("completion_tokens") or 0,
                     cached_input_tokens=(used.get("prompt_tokens_details") or {}).get("cached_tokens") or 0)
        self.spent.update(usage)
        self.length, message = usage["input_tokens"]+usage["output_tokens"], answer["choices"][0]["message"]
        print(json.dumps(dict(type="assistant", message=dict(message, id=uuid.uuid4().hex, usage=usage))), flush=True)  # counted by the desk if this agent is ended
        return message

    def afresh(self):
        """Go on from what was asked and a note by the model. A conversation that is too long even for that note loses its oldest quarter
        and the middle of its long outputs, as often as it takes."""
        given, rest = [m for m in self.messages if m.get("given")], self.messages
        while True:
            try:
                note = str(self.ask([*rest, dict(role="user", content=[dict(type="text", text=NOTE)])], tool_choice="none").get("content") or "")
                break
            except Full:
                later = [m for m in rest if not m.get("given")]
                if not later:
                    sys.exit(f"The model cannot be used: the assignment alone is too long for {self.a.model}.")
                later = later[len(later)//4+1:]
                while later and later[0]["role"] == "tool":  # the answer to a call that is gone
                    later.pop(0)
                rest = given+[dict(m, content=m["content"][:500]+" […] "+m["content"][-500:]) if m["role"] == "tool" and len(m["content"]) > 1500 else m for m in later]
        self.keep([*given, dict(role="user", content=[dict(type="text", text=AFRESH+note)])])
        self.length = 0

    def run(self, name, given):
        """One call: its text for the model and, from look, the picture. What is wrong with a call is its answer."""
        try:
            if name not in ("bash", "look"):
                raise ValueError(f"There is no tool {name}. The tools are bash and look.")
            if not isinstance(given := parsed(given), dict):
                raise ValueError("The arguments of this call are not a JSON object. Write the call again.")
            text, picture = (bash(**given, folder=self.folder), None) if name == "bash" else ("The picture follows.", look(**given))
        except (OSError, TypeError, ValueError) as e:
            text, picture = f"This call was not carried out: {e}", None
        print(json.dumps(dict(type="tool", name=name, text=text)), flush=True)
        return text, picture

    def work(self):
        while True:
            fresh = all(m["role"] == "user" for m in self.messages)
            try:
                if self.a.context and self.length > self.a.context and not fresh:
                    raise Full
                message = self.ask(self.messages)
            except Full:
                if fresh:
                    sys.exit(f"The model cannot be used: the assignment and any remaining note are too long for {self.a.model}.")
                self.afresh()
                continue
            self.keep(message)
            pictures, calls = [], message.get("tool_calls") or []
            for c in calls:
                text, picture = self.run(c["function"].get("name"), c["function"].get("arguments"))
                self.keep(dict(role="tool", tool_call_id=c.get("id"), content=text))
                pictures += [picture] if picture else []
            if pictures:
                self.user(*pictures)
            if not calls:
                # A server that has once passed on a real call would pass on this one too: then a block is only part of what the model says.
                blocks = re.findall(r"^```(bash|look)[ \t]*\n(.*?)^```[ \t]*$", str(message.get("content") or "").split("</think>")[-1]+"\n", re.M | re.S)
                if not blocks or any(m.get("tool_calls") for m in self.messages):
                    return
                name, text = blocks[-1]
                text, picture = self.run(name, dict(command=text) if name == "bash" else dict(file=text.strip()))
                self.user(text, *([picture] if picture else []))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--address", required=True, help="up to and with /v1")
    ap.add_argument("--resume", help="the session_id of the conversation to go on with")
    ap.add_argument("--context", type=int, help="start afresh from a note beyond this many tokens")
    ap.add_argument("--set", action="append", default=[], metavar="KEY=JSON", type=lambda s: (s.partition("=")[0], json.loads(s.partition("=")[2])),
                    help="one more field of every request")
    talk = Talk(ap.parse_args())
    print(json.dumps(dict(session_id=talk.id)), flush=True)
    # A turn that was ended in the middle of a call left it without the answer that servers insist on.
    last = next((i for i in reversed(range(len(talk.messages))) if talk.messages[i]["role"] == "assistant"), None)
    if last is not None:
        done = sum(m["role"] == "tool" for m in talk.messages[last+1:])  # calls are answered in order, even when their IDs repeat
        for c in (talk.messages[last].get("tool_calls") or [])[done:]:
            talk.keep(dict(role="tool", tool_call_id=c.get("id"), content="[The command was ended before it had finished.]"))
    text = ("" if talk.messages else RULES)+sys.stdin.read()
    if not talk.messages or talk.messages[-1].get("content") != [dict(type="text", text=text)]:  # after a long outage the same words come many times
        talk.user(text, given=True)
    try:
        talk.work()
    finally:
        print(json.dumps(dict(type="result", usage=talk.spent)), flush=True)


if __name__ == "__main__":
    main()

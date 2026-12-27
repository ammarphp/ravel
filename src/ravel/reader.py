"""Delivery check for a study that began as one request. Open every file. It judges the form, never the physics."""
import hashlib
import io
import json
import re
import sys
import zipfile
import zlib
from pathlib import Path

names = sys.argv[1:]


def need(ok, message):
    if not ok:
        raise SystemExit(message)


def pixels(data):
    """Decode a PNG far enough to know that something is drawn on it."""
    at, packed = 8, b""
    while at+8 <= len(data):
        size, kind = int.from_bytes(data[at:at+4], "big"), data[at+4:at+8]
        packed += data[at+8:at+8+size] if kind == b"IDAT" else b""
        at += size+12
    return zlib.decompress(packed)


# The shortest look that tells a whole file from a damaged one. A ROOT file names its own length. YODA and SLHA are read as text.
WHOLE = {(".zip", ".npz", ".pt", ".keras"): lambda d: (z := zipfile.ZipFile(io.BytesIO(d))).namelist() and not z.testzip(),
         ".gz": lambda d: zlib.decompress(d, 31), ".root": lambda d: d[:4] == b"root" and 100 < int.from_bytes(d[12:20 if d[4:8] >= b"\0\x0f\x42\x40" else 16], "big") <= len(d),
         ".pdf": lambda d: d[:5] == b"%PDF-" and b"%%EOF" in d[-1024:]}

raw = {n: Path(n).read_bytes() for n in names}
seen = dict(words=0, figures=0, tables=0)
for name, data in raw.items():
    need(data.strip(), f"{name} is empty")
    try:
        if name.endswith(".json"):
            need(json.loads(data, parse_constant=lambda _: None) not in (None, "", [], {}), f"{name} holds no values")  # 0 and false are results
            seen["tables"] += 1
        elif name.endswith(".png"):
            need(len(set(pixels(data))) > 8, f"{name} is blank")
            seen["figures"] += 1
        elif look := next((f for end, f in WHOLE.items() if name.endswith(end)), None):
            need(look(data), f"{name} is damaged, empty or not of the type its name says")
            seen["files"] = seen.get("files", 0)+1
        else:
            if name.endswith(".py"):
                compile(data, name, "exec")  # read, never run
            text = data.decode(errors="strict" if name.endswith((".md", ".txt", ".tex", ".csv", ".yaml", ".slha", ".yoda")) else "replace")  # a card may hold an old accent, a .dat packed events
            seen["words"] += len(text.split())
            if name.endswith(".md"):
                text = text.partition("\nAdded by the review when it accepted this answer.\n")[0]  # below stand the reviewers' words, which may quote what they object to
                # A placeholder stands alone on a line or in a cell, or opens a note. A quoted "TBD" is the source's word.
                need(not re.search(r"(?m)(^|\|)[\s*_#>-]*(TODO|TBD|FIXME)\b|\b(TODO|TBD|FIXME):", text), f"{name} is unfinished")
                for link in re.findall(r"!\[[^\]]*\]\(([^)\s]+)", text):
                    need(link in names, f"{name} shows {link}, which is not delivered")
    except (ValueError, SyntaxError, EOFError, zlib.error, zipfile.BadZipFile) as e:
        raise SystemExit(f"{name} cannot be read: {e}")
Path("receipt.json").write_text(json.dumps(dict(used={n: hashlib.sha256(b).hexdigest() for n, b in raw.items()}, observation=seen)))

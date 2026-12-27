"""Show a reviewer the rendered figures it judges. Graph-authenticated PNG objects only, never paths."""

import base64
from contextlib import suppress

from . import bindings as b, board, bridge, delivery
from .archive import digest, encode
from .knowledge import wording
from .review import DATA

PNG = b"\x89PNG\r\n\x1a\n"
READERS = {"critic", "adjudicator", "meta"}
UNSENT = "It was not made again: it could not go back to its maker."


def early(s):
    """Our early figure and the published one it is compared with."""
    target = s["plan"]["early"]
    step, name = target["figure"].split("/", 1)
    return {"ours.png": s["work"][step]["arms"]["producer"]["outputs"][name],
            "published.png": s["ports"][target["published"]]}


def products(s, role, stage):
    """Declared display names for this review. Only select can authorize image transport."""
    if stage == "early":
        return early(s)
    if stage == "paper":
        return s["paper"]["made"]["pages"] if role != "writer" else {}
    # A picture that a delivered program reads goes with it and is no figure of the study.
    ours = lambda files: {n: h for n, h in files.items() if n.lower().endswith(".png") and n in s.get("contract", {}).get("deliverables", files)}
    if stage == "figures":
        files = {n: h for n, h in ours(s["candidate"]["files"]).items() if s.get("figures", {}).get(n, {}).get("png") != h}
        return files | {"published/"+n: s["ports"][n] for n in s["contract"].get("figures", [])}
    if role == "planner" or role == "critic" and stage == "method":
        return {n: s["ports"][n] for n in s.get("contract", {}).get("figures", [])}
    if role not in READERS or stage not in {"result","decision"}:
        return {}
    return ours((s.get("candidate") or {}).get("files") or {})


def mark(s, name, passed, note):
    s.setdefault("figures", {})[name] = dict(png=s["candidate"]["files"][name], passed=passed, note=note)


def marks(s, edition):
    """What was found about the pictures of one edition."""
    return {n: f for n, f in s.get("figures", {}).items() if f["png"] in edition["files"].values()}


def orders(s, edition):
    """The corrections its figure reviewer asked for. They follow the delivery."""
    return {n: f["order"] for n, f in marks(s, edition).items() if "order" in f}


def inspect(t, archive):
    """Somebody who drew none of the final figures looks at each new one. True if the study can go on."""
    from .graph import assess, maker, redraw
    s = t["state"]
    edition = s["candidate"]
    new = {n: h for n, h in products(s, "figure_reviewer", "figures").items() if n in edition["files"]}
    if not new:
        return True
    profile = s["profiles"].get(s["models"].get("figure_reviewer", s["models"].get("default")), {})
    if not (profile.get("png_bytes") or profile.get("opens_files")):
        for name in new:
            mark(s, name, None, "No reviewer could look at this figure.")
        return True
    if b.ordinary(s) and "figures/"+digest([new, edition["revision"]]) not in s["requests"] and b.replies(s) < 2:
        return True  # the last reply is the judge's
    # The reviewer gets the picture, its caption and the numbers behind it, from the step that drew it at this stage.
    # The author's reasons would lead the eye.
    row, made = b.behind(s, edition)  # an answer heard again was drawn under the plan before its correction
    refs = b.products(dict(s, plan=row["plan"], access=edition["access"]))
    source = {n: refs[n].split("/", 1) for n in new}
    rows = {}
    for n, (step, file) in source.items():
        work = made[step]
        rows[n] = dict(png=new[n], asked=s["contract"]["deliverables"].get(n, ""), numbers=bridge.preview(archive, {k: h for k, h in s["effects"][work["arms"]["producer"]["id"]]["body"]["inputs"].items() if k in work["inputs"]}),
                       caption=bridge.preview(archive, {k: h for k, h in work["arms"]["producer"]["outputs"].items() if k == file[:-4]+".json"}))
        if ordered := work.get("redrawn", {}).get("producer", {}).get("problem"):  # its one redraw: was it made, and is the figure right?
            rows[n]["ordered"] = ordered
    record = assess(t, archive, "figures", "release", digest([new, edition["revision"]]),
        dict(figures=rows, questions={}, published={n: dict(png=s["ports"][n], source=s["contract"]["sources"][n])
                                                    for n in s["contract"].get("figures", [])}), "figure_reviewer",
        wording("figure reviewer: the figures")+(" "+wording("figure reviewer: a figure drawn again") if any("ordered" in r for r in rows.values()) else ""))
    if not record:
        return False
    decision = record["decision"]
    orders, passed = decision.get("redraw", {}), decision["action"] == "proceed"
    faults = {n: orders.get(n) or orders.get(step) for n, (step, _) in source.items()}
    passed = passed or decision["action"] == "revise" and any(faults.values())  # a fault of one figure is none of the others
    sent = bridge.issued_context(archive, s, record["actor"])
    seen = {*sent.get("figures", ()), *sent.get("pictures", ())}
    for n, fault in faults.items():
        note = fault or decision["limitation" if passed else "discriminator"]
        if passed and not fault and n not in seen:
            mark(s, n, None, "No reviewer could look at this figure. "+note)
        else:
            mark(s, n, passed and not fault, note)
    faults = {n: fault for n, fault in faults.items() if fault}
    ordinary, mine = b.ordinary(s), edition["revision"] == s["revision"]  # the answer goes out first, then the figure is drawn again
    sent = redraw(t, faults) if mine and not ordinary else set()
    for n in faults:
        if ordinary and mine and (step := maker(s, n)) and not s["work"][step].get("redrawn"):
            s["figures"][n]["order"] = faults[n]
        elif n in sent:
            del s["figures"][n]  # the new one is looked at again
        elif not made[source[n][0]].get("redrawn"):
            s["figures"][n]["note"] += " "+UNSENT
    return not sent


def looking(t, archive, edition):
    """Is the reviewer still at the figures of an answer that is out? Its reply is taken in here."""
    s = t["state"]
    held, s["candidate"] = s.get("candidate"), edition
    looked = inspect(t, archive)
    s["candidate"] = held
    return not looked and any(f["body"]["role"] == "figure_reviewer" for f in board.active(s, {"release"}))


def moved(archive, before, after):
    """The data files a redraw returns without a number that stood in them, or too large to tell. The record of the drawing itself (figures.save) may differ."""
    def head(h):
        with archive.get(h).open("rb") as f:
            return f.read(2**16)
    other = [n for n in sorted(before.keys() & after.keys()) if n.endswith(DATA) and before[n] != after[n] and b'"panels"' not in head(before[n])]
    texts = {n: [delivery.read(archive.get(files[n])) for files in (before, after)] for n in other}
    return [n for n, (old, new) in texts.items() if None in (old, new) or {*delivery.numbers(old)} - {*delivery.numbers(new)}]


def spend(s, orders):
    """A display is redrawn once. If it still fails, its numbers are delivered and the figure says why it did not pass."""
    from .graph import display_target
    left = {}
    for name, fault in orders.items():
        step = display_target(s["plan"], name)
        if not step or not s["work"][step].get("redrawn"):
            left[name] = fault
            continue
        for n, ref in s["plan"]["products"].items():
            if ref.startswith(step+"/") and n.lower().endswith(".png") and name in (n, step):
                mark(s, n, False, fault)
        for d in s["duties"].values():
            if d["target"] == step and d.get("display") and d["status"] not in {"resolved", "limited"}:  # an objection to the numbers stays
                d.update(status="limited", reason=fault)
    return left


def select(archive, s, role, stage, limit=0):
    """Name -> object hash of staged PNG figures within an aggregate raw byte budget. Off by default.

    Sources only the graph's candidate manifest, never a name or digest quoted in a
    reply, report or JSON evidence. The caller records omissions by difference."""
    if type(limit) is not int or limit <= 0:
        return {}
    chosen = {}
    for name, h in sorted(products(s, role, stage).items()):
        with suppress(ValueError):  # a picture that is gone is not shown
            p = archive.get(h)
            if p.stat().st_size <= limit and p.read_bytes().startswith(PNG):
                chosen[name] = h
                limit -= p.stat().st_size
    return chosen


def content(archive, images, prompt):
    """One stream-json user turn: the exact prompt, then each labelled figure. No figure, no change."""
    if not images:
        return prompt
    blocks = [{"type": "text", "text": prompt.decode()}]
    for name, h in sorted(images.items()):
        blocks += [{"type": "text", "text": f"Figure {name} sha256:{h}"},
                   {"type": "image", "source": {"type": "base64", "media_type": "image/png",
                                                "data": base64.b64encode(archive.get(h).read_bytes()).decode()}}]
    return encode({"type": "user", "message": {"role": "user", "content": blocks}}) + b"\n"

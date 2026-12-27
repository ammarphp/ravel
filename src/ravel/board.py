"""Scientific correspondence, keyed by the claim and the concrete action owed."""

from .archive import digest


def ask(s, owner, target, request, *, basis="", source="coordinator", material=True, kind="evidence"):
    if not request.strip() or not owner.strip() or not target.strip():
        raise ValueError("a request needs a recipient, subject and action")
    # Collapse repeated reports of the same gap, never different witnesses or requested actions.
    norm = " ".join(request.lower().split())
    key = digest([target, basis, norm, kind])
    # Revisiting an unresolved finding must preserve its witnesses AND answer.
    # A new measurement after settlement may falsify a prior defense.
    if kind == "evidence" and material:
        key = next((k for k, d in unresolved(s, {target}).items() if d["kind"] == kind and " ".join(d["request"].lower().split()) == norm), key)
    d = s["duties"].setdefault(key, dict(owner=owner, target=target, request=request,
        basis=basis, kind=kind, material=material, status="open", sources=[], answers=[]))
    if material and not d["material"]:
        d.update(material=True, status="open", owner=owner)
    if source not in d["sources"]:
        d["sources"].append(source)
    return key


def answer(s, key, author, text, evidence, *, refusal=False, experiment=None):
    d = s["duties"][key]
    if not author.strip() or not text.strip():
        raise ValueError("empty response")
    row = dict(author=author, text=text, evidence=evidence, refused=refusal)
    if experiment:
        # Only a commissioned calculation can identify itself as an experiment.
        row["experiment"] = experiment
    if d.get("retired_by"):
        if row not in d.setdefault("late",[]):
            d["late"].append(row)
        return
    if row not in d["answers"]:
        d["answers"].append(row)
        # A resumed answer supersedes the earlier refusal as the one to examine.
        d.update(status="open" if refusal else "answered", owner="adjudicator" if not refusal else "coordinator")


def settle(s, key, actor, verdict, reason, evidence):
    d = s["duties"][key]
    if d["status"] != "answered" or not reason.strip() or not actor.strip():
        raise ValueError("a decision needs an answer and grounds")
    if actor in {*[a["author"] for a in d["answers"]], *d["sources"]}:
        raise ValueError("independent disposition required")
    if verdict not in {"defend", "apply", "limit", "redirect"} or not evidence:
        raise ValueError("supply supporting evidence and disposition")
    if verdict=="defend" and not set(evidence).intersection(a for row in d["answers"] for a in row["evidence"]):
        raise ValueError("a defense must refer to evidence in the record")
    d.setdefault("decisions", []).append(dict(actor=actor, verdict=verdict, reason=reason, evidence=evidence))
    d["status"] = dict(defend="resolved", limit="limited", redirect="open", apply="pending")[verdict]
    d["owner"] = "coordinator" if verdict == "redirect" else "consumer"


def incident(s, key):
    """Only a measured scientific discrepancy belongs to the rebuttal author."""
    fx = s.get("effects", {}).get(key, {})
    if fx.get("status") == "failed":
        return {"environment":"operator", "timeout":"operator", "authority":"custodian"}.get(
            fx.get("receipt", {}).get("failure"))


def retire_help(s, duty):
    """Advisers may finish. They no longer hold the decision they were helping."""
    for prefix in ("help/","inspect/","route/","refer/"):
        row = s["requests"].get(prefix+duty)
        if row and "waiting" in row:
            row["overtaken"] = row.pop("waiting")
            s["effects"][row["overtaken"]]["superseded"] = duty
        if row and row.get("help") and row["help"] != duty:
            retire_help(s,row.pop("help"))


def active(s, targets):
    """A displaced adviser still uses resources, but no longer owns a decision."""
    for fx in s["effects"].values():
        if (fx["status"] in {"issued","unknown"} and fx["body"]["target"] in targets
                and not fx.get("superseded")):
            yield fx


def asking(s):
    """The requests whose worker has asked something and waits for the answer. Where its step was replaced nobody waits any more."""
    return [r for r in s["requests"].values() if s["duties"].get(r.get("help"), {}).get("status") == "open"]


def queued(s, e, now):
    """A batch job past the time it had at issue. Its time runs from the start of its job, so it waits, and is not late."""
    tool = e.get("body", {}).get("op", {}).get("tool")  # progress also reads partial records
    return e["status"] == "issued" and now >= e["due"] and bool(s.get("profiles", {}).get(tool, {}).get("site"))


def investigate(s, now):
    """Reconstruct the watch list from the journal projection. No power to act."""
    for eid, e in s["effects"].items():
        if e["status"] == "unknown" or e["status"] == "issued" and now >= e["due"] and not queued(s, e, now):
            yield dict(subject=eid, owner=e["actor"], problem="uncertain effect",
                       action="Check the provider and receipt before any retry.", due=e["due"])
    for key, d in unresolved(s, aside=True).items():
        yield dict(subject=key, owner=d["owner"], problem=d["status"], target=d["target"],
                   action=d["request"], latest=d["answers"][-1:] or None,
                   **{k:d[k] for k in ("address","exhibit") if k in d})
    for step, w in s.get("work", {}).items():
        if w.get("status") in {"failed", "disputed"}:
            owner = next((incident(s,a["id"]) for a in w.get("arms",{}).values()
                          if incident(s,a.get("id"))), "coordinator")
            yield dict(subject=step, owner=owner, problem=w["status"], action=w.get("why", "inspect the duty"))
    for key, hold in s["holds"].items():
        yield dict(subject=key, owner=hold["owner"], problem="hold", action=hold["reason"])


def support(item):
    """Product ancestors and any separate controls relied on by the final ruling."""
    return {"study", "release", *item["lineage"], *item.get("support", [])}


def block(s, target, reason, owner):
    if not owner or not reason.strip():
        raise ValueError("supply the hold owner and scope")
    old = s.get("selected") or (s["releases"][-1] if s.get("releases") else None)
    if target not in {*s.get("work", {}), *s["ports"], "release", "study"} and not (
            old and target in support(old)):
        raise ValueError("unknown hold target")
    if target in s["holds"] and owner != s["holds"][target]["owner"]:
        raise ValueError("an existing hold belongs to another authority")
    s["holds"][target] = dict(reason=reason, owner=owner)
    if old and s.get("selected") and target in support(old):
        old.update(status="withdrawn", withdrawal=reason)
        s["withdrawn"].append(old)
        s["selected"] = None


def unresolved(s, targets=None, aside=False):
    """What is still open, on these targets or on any, and with aside also the questions beside the claim."""
    return {key: d for key, d in s["duties"].items()
            if (targets is None or d["target"] in targets) and (aside or d["material"]) and d["status"] not in {"resolved", "limited"}}

"""Research decisions in the common graph. File availability is not permission to advance."""

from typing import Literal

from pydantic import ConfigDict, Field
from pydantic.json_schema import SkipJsonSchema

from . import access, bindings as b, board, early, graph, hearing, intake
from .archive import digest
from .bridge import given, preview, refusing, silent, solicit, standing, consultations
from .knowledge import wording
from .spec import Contract, Plan, Premise, Revision, Spec, Text


class Near(Spec):
    """A published work that comes near an idea."""
    paper: Text = Field(description="Its arXiv number, or its DOI if it has none")
    did: Text = Field(description="What it did, and on what")
    differs: Text = Field(description="What the idea does that this work did not. If nothing: that the idea repeats it")
    record: SkipJsonSchema[str] = Field("", exclude_if=lambda x: not x)  # its title and abstract. RAVEL looks them up (lookup.near)


class End(Spec):
    """One place where the known method ends."""
    limit: Text = Field(description="What it takes for granted, the region in which it was tested, or what its authors leave open")
    paper: Text = Field(description="Where that stands: the arXiv number of a paper, or the file of this study that shows it")
    words: Text = Field(description="The sentence there, copied. From a file of this study: the numbers")
    stands: SkipJsonSchema[str] = Field("", exclude_if=lambda x: not x)  # whether RAVEL found the words there


class Idea(Premise):
    # Each author fills these in. Ideas of older studies did not have them.
    model_config = ConfigDict(json_schema_extra=lambda schema: schema["required"].extend(["title", "ends", "nearest", "searches"]))
    part: int = Field(1, ge=1, description="Which entry of explore it is for, counted from 1")
    title: str = Field("", exclude_if=lambda x: not x, description="The title that a paper on this idea would have")
    ends: list[End] = Field([], exclude_if=lambda x: not x, description="Where the known method, or the known explanation, ends. First the place at which the idea begins")
    nearest: list[Near] = Field([], exclude_if=lambda x: not x, description="The published works that come nearest to the idea, the nearest first")
    searches: list[Text] = Field([], exclude_if=lambda x: not x, description=(
        "Three or four searches of two to five words each, in the words that a paper with this idea would have in its title or abstract, one of them under another name for the same thing. RAVEL runs them on INSPIRE"))
    found: SkipJsonSchema[list[str]] = Field([], exclude_if=lambda x: not x)  # the works that RAVEL found besides


class Proposal(Spec):
    ideas: list[Idea] = Field(min_length=1, description="One idea for each entry of explore")


class Place(Spec):
    """What one idea is beside the published work."""
    idea: int = Field(ge=1, description="The number of the idea in ideas")
    word: Literal["new", "variation", "known", "open"] = Field(description=(
        "known: a published work has tried this idea on this question, or gives this explanation, whatever its author calls it. variation: a published work did the same with another sample, "
        "variable, region or program. new: you searched, and none did either. open: nobody can tell, because the search did not work"))
    paper: str = Field("", description="The arXiv number or DOI of the work that decides it. For new: of the nearest one")
    because: Text = Field(description="What that work did, with the section or equation in which you read it, and what of the idea is left")
    ends: Text = Field(description="Where the known method ends: which of the places named for the idea its papers bear out, which not, which one is missing, and whether the idea begins at one of them")
    record: SkipJsonSchema[str] = Field("", exclude_if=lambda x: not x)  # the title of that work. RAVEL looks it up


class Same(Spec):
    """One idea in two forms."""
    ideas: list[int] = Field(min_length=1, description="The numbers of both in ideas. One number if the other is an older one, in before")
    before: str = Field("", exclude_if=lambda x: not x, description="The first words of that older one")
    cause: Text = Field(description="The cause that both name")
    test: Text = Field(description="The one result that would refute both")


class Places(Spec):
    ideas: list[Place] = Field(description="One entry for each idea")
    same: list[Same] = Field([], description="Ideas that fall together: the result that refutes one refutes the other. Empty if each can be true while the other is false, as is usual for two ideas on one question")


LANES = dict(mechanism=wording("proposer: the mechanism"), rival=wording("proposer: the rival"))


def refuted(s):
    """The evaluator's word that no idea is left, while the plan is changed for it. New ideas name it."""
    return row["address"] if (row := s.get("repair") or {}).get("address","").startswith("test/") and row["decision"]["action"]=="unsupported" else None


def unexplored(s):
    """The open parts of the request that wait for ideas, the first ones or others after those that failed: its words, and what has to be found."""
    parts = [(p["quote"],p["explore"]) for p in (s.get("frame") or {}).get("now",{}).get("parts",[]) if p.get("explore")]
    if not parts and s["contract"]["mode"]=="research" and not s.get("plan"):  # a contract that calls the whole question open
        parts = [(s["contract"]["question"],)*2]
    return [p for p in parts if (refuted(s) or p[0]) not in {x for r in s.get("proposals",[]) for x in (r.get("quote"),r.get("after"))}]


def propose(t, archive):
    """Two colleagues each propose an idea for every open part. Neither gets a preview of the other's approach. When no idea is left they read what was tried
    and why it failed, and propose others. The same numbers then lead both to the same cause (seen in 4 of 10 pairs), so the second hears what the first one proposes."""
    s = t["state"]
    c, parts, after = s["contract"], unexplored(s), refuted(s)
    more = given(tried=early.evident(s, archive, *(k for e in s["evaluations"] for k in e.get("tests",()) if k in s["work"])),
                 hours_left=c["deadline"] and round((c["deadline"]-t["now"])/3600, 1)) if after else {}
    t["route"] = "rest"
    proposals, lost = [], 0
    for lane, focus in LANES.items():
        if after and lane=="rival" and not proposals and not lost:
            return t
        heard = [dict(part=parts.index((r["quote"],r["part"]))+1, **{k:v for k,v in r["idea"].items() if k in {"title","assumption"}}) for r in proposals] if after else []
        address = "/".join(["proposal", lane, *([digest([parts,after] if after else parts)[:12]] if s.get("frame") else [])])
        silent(s,s["requests"].get(address,{}))
        result = solicit(t,archive,address,"proposer","study",s["id"],Proposal,
            wording("proposer: one idea of its kind", focus=wording("proposer: the rival to an idea that it knows") if heard else focus)+("\n"+wording("proposer: after ideas that failed") if after else ""),
            {"explore":[p[1] for p in parts], "inputs":preview(archive,s["ports"],c["sources"]), "expertise":s.get("expertise",{}),
             **given(frame=s.get("frame") and intake.view(s), colleague=heard), **more}, seconds=1800)  # the plan waits for them
        if result:
            with refusing(s, address):
                ideas = Proposal.model_validate(result[0] if isinstance(result[0], dict) and "ideas" in result[0] else dict(ideas=[result[0]])).ideas
                if result[1] in {r["actor"] for r in proposals} or sorted(x.part for x in ideas)!=[n for n in range(1,len(parts)+1) if not after or n in {x.part for x in ideas}]:
                    raise ValueError(f"give one idea for each of the {len(parts)} open parts, with its number in part. The rival ones need a separate author")
                proposals += [dict(actor=result[1], quote=parts[x.part-1][0], part=parts[x.part-1][1], idea=x.model_dump(exclude={"part"}),
                                   consultations=dict(consultations(s,result[1])), **given(after=after)) for x in ideas]
        lost += bool(silent(s,s["requests"][address]))
    if len({r["actor"] for r in proposals})==len(LANES)-lost and weighed(t, archive, proposals):  # a plan does not wait for ideas that never come
        s.update(proposals=s.get("proposals",[])+proposals, phase="planning" if s["phase"]=="framed" else s["phase"])
        t["route"] = "design"
    return t


def weighed(t, archive, proposals):
    """Before hours are spent on the ideas, an evaluator says of each whether it is new, a variation or known, and where the known method ends. He has the abstracts of what RAVEL
    found near it. The study keeps the titles. His word forbids nothing. It takes a tenth of the time left at most, and a plan does not wait for one that never comes."""
    s, address = t["state"], "published/"+digest([r["actor"] for r in proposals])[:12]
    ideas = {str(n):r["idea"] for n,r in enumerate(proposals,1)}
    seconds = min(1200, (s["contract"]["deadline"]-t["now"])/10) if s["contract"]["deadline"] else 1200
    asked = ideas and (address in s["requests"] or seconds>300)
    result = asked and not silent(s,s["requests"].get(address,{})) and solicit(t,archive,address,"evaluator","study",s["id"],Places,wording("evaluator: is an idea new"),
        {"ideas":{n:dict(x,part=r["part"]) for (n,x),r in zip(ideas.items(),proposals)}, "inputs":preview(archive,s["ports"],s["contract"]["sources"]),
         **given(frame=s.get("frame") and intake.view(s), before=s.get("proposals"))}, seconds=seconds)
    said = {}
    if result:
        with refusing(s, address):
            read = Places.model_validate(result[0])
            said = {str(x.idea):dict(x.model_dump(exclude={"idea"}), actor=result[1], **given(same=[
                dict(y.model_dump(exclude={"ideas"}), ideas=[ideas.get(str(n),{}).get("title") or str(n) for n in y.ideas]) for y in read.same if x.idea in y.ideas])) for x in read.ideas}
            if said.keys()!=ideas.keys():
                raise ValueError(f"give one entry for each of the ideas {', '.join(ideas)}, by its number")
    if asked and said.keys()!=ideas.keys() and not silent(s,s["requests"][address]) and ("waiting" in s["requests"][address] or b.replies(s, address) > 0):
        return False
    for (n,x),r in zip(ideas.items(),proposals):
        del r["idea"]
        kept = {k:v for k,v in x.items() if k not in {"searches","found"}} | given(nearest=[dict(y, **given(record=y.get("record","").partition("\n")[0])) for y in x.get("nearest",[])])
        r.update(proposal=kept, **given(published=said.get(n)))
    return True


def ranks(plan, order):
    """Keep derivations beside their last measured input. No reverse scientific dependencies."""
    levels = {}
    first = 0 if any(v["kind"]=="screen" for v in plan["steps"].values()) else 1
    for k in order:
        step = plan["steps"][k]
        parent = max((levels[v.split("/")[0]] for v in step["inputs"].values() if "/" in v), default=first)
        rank = {"screen":0, "measure":1, "ablate":1, "confirm":2}.get(step["kind"], parent)
        if rank < parent:
            raise ValueError(f"{k} consumes a later research stage")
        levels[k] = rank
    return levels


def room(t, word=None, tests=()):
    """Can the plan still change for such a word? It needs time and replies for the new steps, their review and the answer. After a word on finished
    `tests` such a test comes once more, and all that builds on it. Seen: new ideas were asked for until shortly before the end, none could be tested
    any more, and what was finished beside them stayed behind. New ideas need three replies more, and there are four rounds of them at most."""
    s, none = t["state"], word=="unsupported"
    return not (none and len({r.get("after") for r in s["proposals"]})>3 or graph.shortfall(s,t["now"],programs=graph.lasting(s,s)[1]+1,turns=5+3*none,anew=tests))


def unjudged(t):
    """What builds on the test of an idea waits for an evaluator's word on it, as it waits for the file. Returns every set of finished tests that
    lacks this word, with the steps that wait for it. A study without a proposed idea has none."""
    s, found = t["state"], {}
    # While the plan is changed for a test, nothing begins on it either.
    steps, heard = s["plan"]["steps"], {e["basis"] for e in s.get("evaluations",[]) if s["phase"]=="active" and "waits" not in e or e["decision"]["action"]=="proceed"}
    for name in s["order"] if s.get("proposals") and s["contract"]["mode"]!="research" and s["access"]=="expected" else ():
        read = {v.partition("/")[0] for v in steps[name]["inputs"].values()}
        tests = {k:s["work"][k] for k in s["order"] if k in read and steps[k]["kind"] in {"screen","ablate"}}
        if tests and s["work"][name]["status"]=="new" and all(w["status"]=="applied" for w in tests.values()):
            basis = digest([[k,w["basis"],w["arms"]] for k,w in tests.items()])
            row = s["requests"].get("test/"+basis)
            if basis not in heard and (not silent(s,row) if row else room(t)):
                found.setdefault(basis, (list(tests),[]))[1].append(name)
    return found


def unheard(archive, s):
    """What evaluators have said and nobody has taken up yet, by the address of the request: the plan is being changed, or what it is about has left the plan."""
    heard = {e["basis"] for e in s.get("evaluations",[])}
    for address,row in s["requests"].items():
        fx = s["effects"].get(row.get("waiting"),{})
        if "tests" in row and not row.get("failure") and address.partition("/")[2] not in heard and (row.get("reply") or fx.get("status")=="returned"):
            said = row.get("reply") or archive.glance(fx["receipt"]["outputs"]["reply.json"],2**20)
            if "inference" in said:
                yield address,row["tests"],said


def judge(t, archive, heard):
    """Ask for that word. If the idea did not hold, the planner changes the plan before anything is built on it, as after any mistake found early.
    If none is left, two colleagues first propose others. While an answer is heard this change waits, as a person's does. Its reviewers see the word, and what goes out names it.
    So they do with a word on what the plan does not have any more: it came while the plan was changed for another one, and nobody took it up."""
    s, open_ = t["state"], unjudged(t)
    for address,tests,_ in [*unheard(archive,s)]:
        stage,_,basis = address.partition("/")
        if basis not in {*open_, *(w["basis"] for w in s["work"].values())} and (record := graph.assess(
                t,archive,stage,"study",basis,early.evident(s,archive,*(k for k in tests if k in s["work"])),"evaluator","")):
            s.setdefault("evaluations",[]).append(dict(actor=record["actor"],stage=stage,access=s["access"],advanced=False,basis=basis,tests=tests,
                                                       decision=record["decision"],**given(waits=stage=="test" and "no step of the plan builds on it any more")))
    for basis,(tests,users) in open_.items():
        record = graph.assess(t,archive,"test","study",basis,early.evident(s,archive,*tests),"evaluator",
                        wording("evaluator: the test of an idea",tests=", ".join(tests),users=", ".join(users)))
        s["requests"].get("test/"+basis,{}).setdefault("tests",tests)
        if record and not (heard and any(e["basis"]==basis and "waits" in e for e in s.get("evaluations",[]))):
            t["route"] = "measure"
            waits = early.corrected(t,record,basis,(s["candidate"] or {}).get("status")=="staged" or room(t,record["decision"]["action"],tests),heard) and heard
            s["evaluations"] = [e for e in s.get("evaluations",[]) if e["basis"]!=basis]+[dict(actor=record["actor"],stage="test",access=s["access"],advanced=False,
                                                       basis=basis,tests=tests,decision=record["decision"],**given(waits=waits and "until this answer is out"))]
            return True
    return False


def frontier(s):
    """Return eligible work, last unexamined stage and whether another stage follows."""
    # A step that a corrected one has replaced never opens released data: an earlier plan had it behind the files of this stage, and the one in force has not.
    gone = {k for r in s["revisions"] if s["access"] in r["plan"]["staged_products"] for k in b.lineage(dict(s, plan=r["plan"])) if k in s["work"]}.difference(b.lineage(s)) if s["grants"] else set()
    allowed = {k:w for k,w in s["work"].items() if (stage := s["plan"]["steps"][k]["stage"]) == "expected"
               or b.STAGES.index(stage) <= b.STAGES.index(s["access"]) and gone.isdisjoint(b.lineage(s,k))}
    if (first := early.steps(s)) and s.get("early_until", True):
        return {k:w for k,w in allowed.items() if k in first}, None, True
    levels = ranks(s["plan"],s["order"]) if s["contract"]["mode"]=="research" else dict.fromkeys(allowed, 1)
    stages = sorted({levels[k] for k in allowed})
    # A commissioned additional experiment answers the request that
    # caused it. Reconsider an earlier stage only if its observations change.
    done = {r["rank"] for r in s.get("evaluations",[]) if r["access"]==s["access"]
            and (r["advanced"] or r.get("commissioned")) and r["support"]=={
                k:w["basis"] for k,w in allowed.items() if levels[k]<=r["rank"]}}
    rank = next((x for x in stages if x not in done),stages[-1])
    allowed = {k:w for k,w in allowed.items() if levels[k]<=rank or first and k in first}
    # Preserve the research screen and its evaluation before prioritizing the measurement.
    # The tests of an idea run beside the way to the answer, which gets the free places first (measure).
    if rank==1 and not (b.ordinary(s) and s.get("proposals")) and s["access"]=="expected" and s["contract"]["deadline"] and s["contract"]["level"]=="science":
        path = b.lineage(s)
        if any(w["status"]!="applied" for k,w in allowed.items() if k in path):
            allowed = {k:w for k,w in allowed.items() if k in path or first and k in first}
    return allowed, rank, rank!=stages[-1]


def evaluate(t, archive):
    s = t["state"]
    t["route"] = "rest"
    work, rank, _ = frontier(s)
    stage = "screen" if rank==0 else "ablate" if any(
        s["plan"]["steps"][k]["kind"]=="ablate" for k in work) else "measure"
    basis = digest([s["revision"],s["access"],rank,{k:v["arms"] for k,v in work.items()}])
    evidence = hearing.evidence(archive,s,{},work)
    evidence["questions"] = board.unresolved(s, set(work) | {"study","release"})
    hearing.attach(archive,s,evidence)
    record = graph.assess(t,archive,stage,"study",basis,evidence,"evaluator",wording("evaluator: promotion to the next experiment"))
    if not record:
        return t
    decision, action = record["decision"], record["decision"]["action"]
    # A request for a scheduled measurement goes with it. A request
    # to inspect a holdout never constitutes an authorization to do so.
    levels = ranks(s["plan"],s["order"])
    upcoming = min(levels[k] for k in levels if levels[k]>rank)
    next_tests = {k for k,v in levels.items() if v==upcoming and v!=2}
    # A request for a changed experiment is just as material as a question.
    # An empty list cannot make a request disappear. A claim nobody tested stands in
    # the decision and does not hold up a scheduled test.
    asks = {k:v for k,v in s["requests"][record["address"]]["reply"].get("questions",{}).items() if v}
    if not asks and action in {"question","revise"}:
        asks = {"study":[decision["discriminator"]]}
    advance = action=="proceed" or (action=="question" and asks.keys() <= next_tests)
    item = dict(actor=record["actor"],stage=stage,rank=rank,revision=s["revision"],basis=basis,advanced=advance,
                support={k:w["basis"] for k,w in work.items()},
                access=s["access"],decision=decision)
    s.setdefault("evaluations",[]).append(item)
    t["log"].append(["Q8",stage,action,basis])
    item |= given(requested=[board.ask(s,"producer",target if target in s["work"] else "study",q,source=record["actor"],basis=basis)
                             for target,questions in asks.items() for q in questions])
    if advance:
        t["route"] = "measure"
    elif action=="unsupported":
        b.end(s, decision["inference"]["claim"], **item)
    else:
        # At this point every commissioned arm is closed. Preserve the measured
        # evidence for a new experiment instead of restarting the original plan.
        s.update(phase="research_revision", research_objection=item)
        t["route"] = "experiment"
    return t


def experiment(t, archive):
    """One scientific writer may extend the current comparison after an adverse result."""
    s = t["state"]
    item = s["research_objection"]
    t["route"] = "rest"
    work,_,_ = frontier(s)
    address = "experiment/"+item["basis"]
    duties = board.unresolved(s,set(s["work"])|{"study"})
    reply = solicit(t,archive,address,"rebuttal","study",item["basis"],Revision,
        wording("rebuttal: an experiment added after an adverse result"),
        dict(standing(archive, s), objection=item, evidence=hearing.evidence(archive,s,{},work),
             duties=duties))
    if reply:
        try:
            # A measured step that a pending step still reads, such as the training a confirmation applies, may come back changed. Staged
            # beside its original, the change would answer the request while its reader kept the result under objection. Ask its author.
            readers = {}
            for k,step in s["plan"]["steps"].items():
                for source,slash,_ in (v.partition("/") for v in step["inputs"].values()):
                    if slash and source in work and k not in work:
                        readers.setdefault(source,[]).append(k)
            plan = b.extend(s,address,reply[0],{k:w for k,w in work.items() if k not in readers},duties)
            if changed := [k for k in work if k not in plan.steps or plan.steps[k].model_dump()!=s["plan"]["steps"][k]]:
                if not readers.keys() & set(changed):  # a new investigation in the wrong form. Its author hears the right one
                    raise ValueError(" ".join(["keep measured comparisons intact.", *(
                        f"{k} is measured. Leave it as it is. To repeat it on a corrected input, give the repeat its own name." for k in changed)]))
                # The held sample is never tested with an old fit as if it had been replaced.
                raise b.Replay(" ".join(["keep measured comparisons intact.", *(
                    f"{k} is measured and {', '.join(readers[k])} still reads it. Give a replacement its own name and point {', '.join(readers[k])} at it, "
                    "or give a diagnostic its own name and leave them." for k in changed if k in readers)]))
            contract = Contract.model_validate(s["contract"])
            order = plan.validate_for(contract, set(s["ports"]) | ({"partial","full"} if contract.disclosure else set()))
            rank = ranks(plan.model_dump(), order)
            # A previously scheduled arm cannot be the requested intervention.
            # Compare executable inputs too, so a new preparation is allowed.
            prior = set(b.experiments(s,Plan.model_validate(s["plan"]),s["order"]).values())
            proposed = b.experiments(s,plan,order)
            new = {k for k,step in plan.steps.items() if step.repeat and rank[k]<2 and k not in work
                   and proposed[k] not in prior}
            if not new:
                raise b.Replay("Supply an additional comparison before confirmation. Name the "
                               "changed input or calculation. A scheduled test is already in the plan.")
            # The controller owns the link when one request led to one experiment.
            # Only applied outputs can supply an answer. Its merit is still open.
            if len(new)==1 and len(item.get("requested",[]))==1:
                step = plan.steps[next(iter(new))]
                if not step.addresses:
                    step.addresses.extend(item["requested"])
            intake.decided(archive, s, plan.premises)
            b.seal(s,plan,reply[1],new_test=new,origin=address)
            t["route"] = "prospective"
        except ValueError as exc:
            if (refused := b.reissue(s,address,exc)) and isinstance(exc, b.Replay):
                # No additional discriminator. Keep the held cohort sealed.
                b.end(s, objection=item, **refused)
    return t


def wait_for_held(s):
    if not s["contract"].get("confirmation") or s.get("confirmation_grant"):
        return False
    _,rank,_ = frontier(s)
    if rank!=2:
        return False
    # Sign the live scientific question, without invalidating approval for a duplicate witness.
    basis = [s["id"],s["revision"],s.get("evaluations",[])]
    questions = {k:[d["request"],d["answers"]] for k,d in board.unresolved(s).items()}
    if questions:
        basis.append(questions)
    s.update(phase="awaiting_confirmation", frozen=digest(basis))
    return True


def confirmation_message(study, frozen, source, expires):
    """A research signature cannot open either signal-region fraction."""
    if type(expires) is not int:
        raise ValueError("expected a UTC expiry")
    return b"ravel.research.confirm.v1\n"+digest([study,frozen,source,expires]).encode()


def verify_held(s, grant, now):
    if grant["expires"]<=now:
        raise ValueError("confirmation grant expired")
    access.verify_signature(bytes.fromhex(s["custodian"]), grant["signature"], confirmation_message(
        s["id"],s["frozen"],s["contract"]["confirmation"],grant["expires"]), "signature does not authorize this frozen comparison")


def open_held(s, event, now, archive):
    prior = s.get("confirmation_grant")
    if not prior and (s["phase"]!="awaiting_confirmation" or "draft" in s or s["holds"]):
        raise ValueError("freeze the comparison and resolve holds before confirmation")
    if s["stopped"] or prior and prior["expires"]>now:
        raise ValueError("no new confirmation permitted")
    if not event["source"] or event["source"]!=s["contract"].get("confirmation"):
        raise ValueError("held bytes differ from the committed sample")
    verify_held(s,event["grant"],now)
    archive.get(event["source"])
    s["confirmation_grant"] = event["grant"]
    if not prior:
        s["phase"] = "active"

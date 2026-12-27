"""Decision records describe what was tested, the alternative and residual doubt.

No numerical tolerance or model vote can establish the physical interpretation.
"""

from itertools import product
from typing import Literal
import re

from pydantic import Field
from pydantic.json_schema import SkipJsonSchema

from .knowledge import wording
from .spec import KINDS, Name, Spec, Text


class Reason(Spec):
    claim: Text
    because: Text
    evidence: list[Text] = Field(default_factory=list, description="Exact supplied keys or dotted paths only. No free text or quotes.")
    premises: list["Reason"] = []


TEXTS = (".md", ".txt", ".tex")  # a delivered file with one of these endings is a text for a reader
DATA = (".json", ".yaml", ".yml", ".csv")  # and with one of these a table of numbers, see delivery.altered


class Where(Spec):
    """The place of a number."""
    file: Text = Field(description="The exact key of a supplied .json, .yaml or .csv file, as in evidence, or such a file of your own under /work")
    path: str = Field("", description="The names that lead to the number there, with '/' between them and '*' for every name: points/*/observed, or */limit for a column of a table. Empty for all numbers of the file")
    record: SkipJsonSchema[str] = Field("", exclude_if=lambda x: not x)  # the judge's own file, put on record by the desk


class Open(Spec):
    """One number that the request asks for, and that a finding can still move or that the answer lacks. RAVEL calculates from the two places how far the readings lie apart."""
    number: Text = Field(description="The number, as the request names it")
    delivered: Where | None = Field(description="Where the answer gives it, with all its bins or points. null if it does not, or if it gives a published value because the study's own calculation failed or was left out")
    other: Where | None = Field(description="Where the same number stands under the other reading, with the same bins, or the value that it can reach at most. Write what you calculated yourself into a file. null if there is neither: the size then counts as unknown")
    same_sample: Where | None = Field(None, description="Only if other was measured on events: where the delivered reading stands, measured on the very same events. On a smaller sample that is the value found there, otherwise the place in delivered once more. RAVEL takes the ratio of the two, in which their common error cancels. null if they are different events")
    systematic: bool | None = Field(None, description="Does the uncertainty that stands beside these numbers also hold systematic parts? Then it is no chance, and RAVEL leaves it out. null if none stands there")
    favours: Literal["delivered", "other", "neither"] = Field(description="Which reading the evidence favours. That the plan chose it is no evidence, nor that its value lies closer to a published one")
    shown: list[Text] = Field(description="The exact keys of the outputs or sources that show this, or files of your own under /work. For neither: those in which you looked. Never the plan")
    settles: str = Field(description="What would settle it in this study: the calculation, or the public source and its place. Empty if nothing here can, or if what you name in shown has settled it")
    cannot: str = Field("", description="Only if nothing in this study can settle it: what is missing, and where you looked for it")


class Ruling(Spec):
    action: Literal["defend","apply","limit","redirect"]
    reason: Text
    evidence: list[Text] = Field(min_length=1)
    test: str = Field("", exclude_if=lambda x: not x, description=(
        "To limit a finding: the calculation you ran or the source you found, and the size of the effect it showed."))
    effect: Literal["measured", "at most", "unknown", "nothing"] | None = Field(None, exclude_if=lambda x: x is None, description=(
        "Needed to limit a finding and to defend against one, whoever raised it: how far it can move the numbers that the request asks for. measured: open names both places of each. "
        "at most: the same, and other holds the value that the number can reach at most, worked out from what the study kept. unknown: nobody here can tell it, and cannot in open says why. "
        "nothing: the finding is wrong, or nothing that the request asks for depends on it. An effect that is small has a size and is not nothing"))
    open: list[Open] | None = Field(None, exclude_if=lambda x: x is None, description=(
        "Needed to limit a finding and to defend against one: each number that the request asks for and that the finding can still move, or that the answer lacks because of it. "
        "Give it with redirect if you can. An empty list if there is none"))
    none: str = Field("", exclude_if=lambda x: not x, description="For an empty list in open: what shows that the finding is wrong, or that nothing which the request asks for depends on it")
    settled: dict[str, Text] = Field({}, exclude_if=lambda x: not x, description=(
        "Only for an item that numbers its entries: for each entry by its number the exact key of the output or source that settles it, or that shows that nothing which the request asks for hangs on it"))
    unsettled: dict[str, Text] = Field({}, exclude_if=lambda x: not x, description=(
        "Only for such an item: for each other entry by its number the number in open that hangs on it, written as it stands there"))


class Critique(Spec):
    action: Literal["proceed", "revise", "question", "unsupported"]
    inference: Reason
    alternative: Text
    discriminator: Text
    limitation: Text
    # A targeted request is always addressed, never used as an implicit plan veto.
    questions: dict[str, list[Text]] = Field(default_factory=dict, description=(
        "Material outstanding requests only, by step. Leave empty if none. A final request "
        "commissions work. Prefer a limitation for useful extras outside the requested scope."))
    wording: dict[str, list[Text]] = Field(default_factory=dict, exclude_if=lambda x: not x, description=(
        "Required changes of text or presentation only, needing no new or repeated calculation, by step or release, one claim each. "
        "They hold nothing up. On a plan they go to the author of the step. On an answer the judge decides on each: quote the passage as it stands, or name the place in the figure, and show with a line, an output or your own calculation what is wrong with it. If something is missing, search the whole answer for it and quote what comes closest. Ask to strike nothing that the request or its form wants. Leave the new sentence to the judge. What the judge puts here is printed at the end of the report: sentences for its reader, never an order to an author. "
        "Anything that needs a calculation belongs in questions."))
    second_look: SkipJsonSchema[dict[str, dict[str, str]]] = Field(default_factory=dict, exclude_if=lambda x: not x)  # what became of each remark when its author looked at it again. The study asks for it


class MethodReview(Critique):
    # A display can be corrected before it runs. Only the judge can rule on the result.
    redraw: dict[str, Text] = Field(default_factory=dict, exclude_if=lambda x: not x, description=(
        "For a requested file that has to be made again from the same numbers, such as a faulty figure or a file that lacks what the request or its template asks for: "
        "its exact filename, or the present step that makes it, with the concrete fix. Keep the numerical method and inputs. Use proceed at method review for a display fix alone. Otherwise omit."))
    orders: dict[str, Text] = Field(default_factory=dict, exclude_if=lambda x: not x, description="Only the judge of a plan: a complete definition or correction, by the exact step that has to follow it.")


class Review(MethodReview):
    rulings: dict[str, Ruling] = {}
    earlier: bool = Field(False, exclude_if=lambda x: not x, description=(
        "Only when evidence shows an earlier answer beside this one. With proceed, true sends out the earlier one. Say in limitation what it leaves open."))
    better: str = Field("", exclude_if=lambda x: not x, description=(
        "Only when evidence shows an earlier answer and the new one goes out: which fault was put right, and what shows it. A value closer to a published one is no reason."))
    text: dict[str, str] = Field(default_factory=dict, exclude_if=lambda x: not x, description=(
        "With proceed: each delivered text for a reader, such as the report, that you corrected yourself: its filename, then where your version is under /work. "
        "The same for a delivered .json, .yaml or .csv file in which a number is withdrawn, or a name, a unit, a remark or the layout is wrong: strike the number (null) or give it a name that says what it is. No number may change there. One that the request wants in the file and that stands in a data file of another finished calculation can be copied into it, with its source."))


ABSENT = object()
HASH = re.compile("[0-9a-f]{64}")
STANDING = ("premises", "parts")  # what the plan took for granted, and what the request asks for: heard with every new set of files, entry by entry
UNSHOWN = {"plan", "method", "questions", "critique", "challenge", "request", *STANDING}


def look(data, path):
    """What stands under this name in the supplied object, or ABSENT. A name may hold dots, such as products.result.v2.json."""
    if path in data:
        return data[path]
    rest = re.sub(r"\[(\d+)\]", r".\1", path)
    while rest:
        if isinstance(data, dict):
            key = max((k for k in data if rest == k or rest.startswith(k+".")), key=len, default=None)
            if key is None:
                return ABSENT
            data = data[key]
        elif isinstance(data, list):
            key = rest.partition(".")[0]
            if not key.isdecimal() or len(key)>10 or int(key)>=len(data):
                return ABSENT
            data = data[int(key)]
        else:
            return ABSENT
        if rest == key:
            return data
        rest = rest[len(key)+1:]
    return ABSENT


class Unsaid(ValueError):
    """What a decision leaves out, one text for each gap. A judge hears each once and then has decided: what is still missing counts as unknown."""


def shows(key):
    """An output, a source or a calculation of the judge that is on record. The plan and the request say what was meant."""
    return re.split(r"[.\[]", key)[0] not in UNSHOWN


def proof(point):
    """What shows which reading is right: not the plan, and not the delivered file whose number is in question, under none of its names (hearing.compared)."""
    return [k for k in point.get("shown") or () if shows(k) and k not in {"products", (point.get("delivered") or {}).get("file"), *point.get("itself", ())}]


SMALL = re.compile(r"(?i)(?<![\d.])(?!100(?:\.0+)?\s*(?:%|per))(?:[1-9]\d*(?:\.\d+)?|0?\.\d*[1-9]\d*)\s*(?:%|per ?cent\b)|\b(?:small|negligible|minor|tiny|marginal|immaterial|insignificant"
                   r"|sub-?percent|less than|at most|no more than|within (?:\w+ ){0,3}(?:errors?|uncertaint\w+|tolerance))\b")


def nothing(ruling):
    """Does this ruling say, with what shows it, that its finding moves nothing that was asked for? A small effect is not nothing: it has a size."""
    return ruling.get("effect", "nothing") == "nothing" and bool(ruling.get("none")) and not SMALL.search(ruling["none"])


def passed(ruling, question):
    """The entries of an item of which this ruling says nothing, those that it calls settled although RAVEL knows better or the answer itself is all that is named,
    and those that it leaves unsettled without a number in open that hangs on them: a sentence alone would be lost. What the person wants, the request itself settles."""
    settles = lambda k: (shows(k) or k.startswith("request")) and not k.startswith("products") if question["kind"] == "premises" else shows(k)
    told = {n for n, k in ruling["settled"].items() if settles(k)} - question.get("doubted", {}).keys()
    words = lambda text: set(re.findall(r"\w+", text.casefold()))
    numbers = [words(x["number"]) for x in ruling.get("open") or ()]
    told |= {n for n, text in ruling["unsettled"].items() if any(2*len(x & words(text)) >= min(len(x), len(words(text))) for x in numbers)}
    return [n for n in map(str, range(1, question.get("entries", 0)+1)) if n not in told]


def weighed(review, questions):
    """Each ruling says how far its finding can move what the request asks for, whoever raised it, and what shows that."""
    rulings = {k: dict(dict(settled={}, unsettled={}), **r.model_dump()) for k, r in review.rulings.items()}
    silent, bare, known = [], [], []
    for k, r in rulings.items():
        if r["action"] not in {"limit", "defend"} or questions.get(k, {}).get("entries"):
            continue
        if not r.get("open"):
            if not r.get("effect") or not nothing(r):
                silent.append(k)
            elif (apart := questions.get(k, {}).get("apart", 0)) > 1:
                known.append(f"{k} ({apart:.3g} percent)")
        elif r.get("effect") in {"measured", "at most"} and not any(x["delivered"] and x["other"] for x in r["open"]):
            bare.append(k)
    asks = [*[wording("adjudicator: how far a finding can move the answer", findings=", ".join(sorted(silent)))]*bool(silent),
            *[wording("adjudicator: a size without its places", findings=", ".join(sorted(bare)))]*bool(bare),
            *[wording("adjudicator: two values that are known", findings=", ".join(sorted(known)))]*bool(known)]
    for k, r in rulings.items():
        if bare := [x["number"] for x in r.get("open") or () if not proof(x)]:
            asks.append(wording("adjudicator: nothing shows it", finding=k, numbers=", ".join(bare)))
        doubts = questions.get(k, {}).get("doubted", {})
        if over := [n+f" ({doubts.get(n)})"*(n in doubts) for n in passed(r, questions.get(k, {}))]:
            asks.append(wording("adjudicator: entries passed over", finding=k, entries=", ".join(over)))
    if asks:
        raise Unsaid(*asks)


def shown(data, name, path=()):
    """Every place of a packet that holds a file of exactly this name, alone or with its folders on the desk: the hash of its content and the place."""
    for k, v in data.items() if isinstance(data, dict) else ((str(i), v) for i, v in enumerate(data)) if isinstance(data, list) else ():
        h, at = v if isinstance(v, str) else isinstance(v, dict) and (v.get("digest") or v.get("png")) or "", (*path, k)
        if isinstance(h, str) and HASH.fullmatch(h):
            folders = [p for p in at if p not in {"arms", "outputs"}]  # desk.evidence leaves these two out of the path
            yield from [(h, ".".join(at))]*any(name == ".".join(folders[i:]) for i in range(len(folders)))
        yield from shown(v, name, at) if not k.endswith(".json") and k not in {"calculations", "attachments"} else ()  # as in desk.files, a report names no file


def verify(record, permitted, *, recursive, bare=False):
    review = Review.model_validate(record)
    if recursive and not review.inference.premises:
        raise ValueError("identify the premises bearing on this decision")

    def supplied(path):
        # A citation to an actual nested source is more precise than the packet name.
        # Resolve it against the supplied object only, never the filesystem.
        return look(permitted, path) is not ABSENT

    def unseen(path):
        """A file that the reviewer made is cited by its hash (desk.on_record). The key of a finding looks the same and shows nothing."""
        return not supplied(path) and (not HASH.fullmatch(path) or path in permitted.get("questions", {}))

    def canonical(path):
        # The graph encloses a prior review in its provenance record.
        # Accept an omitted wrapper only for a real review and an existing
        # field. Never search unrelated branches or guess a missing source.
        # A reader cites a delivered or supplied file by its own name. Resolve
        # that exact name in the issued lists, never by basename or substring,
        # and elsewhere in the packet if only one file there has it.
        bare = re.sub(r"^(/?evidence/)?((products|files|\w*sources|supplied|inputs)[./])?", "", path)
        for part, n in product(("products", "files", "available_sources"), (path, bare)):
            if n in (permitted.get(part) or {}) and not supplied(path):
                return f"{part}.{n}"
        if (guide := re.fullmatch(r"/?guides/([\w-]+)\.md", path)) and supplied(f"methods.{guide[1]}"):
            return f"methods.{guide[1]}"
        name, _, tail = path.partition(".")
        packet = permitted.get(name)
        if (tail and name in {"critique","prior","challenge","objection","method"}
                and isinstance(packet,dict) and {"address","decision","actor"} <= packet.keys()
                and not supplied(path)):
            field = tail.removeprefix("decision.")
            prefix = name+".decision."
            if field.partition(".")[0] in Review.model_fields and supplied(prefix+field):
                return prefix+field
            # A premise belongs to the single root inference. Do not search
            # children, resolve free prose or invent evidence from a sibling.
            if (re.split(r"[.\[]",field,1)[0] in Reason.model_fields
                    and supplied(prefix+"inference."+field)):
                return prefix+"inference."+field
        if "." in path and not supplied(path):  # the last try: a name behind another list, or a place on the desk
            if len(places := dict(reversed([*shown(permitted, path)] or [*shown(permitted, bare.replace("/", "."))]))) == 1:
                return [*places.values()][0]
            for i, x in enumerate((permitted.get("frame") or {}).get("sources") or ()):  # fetched after this review: the reader's line with its address is what was shown
                if x["name"] == bare:
                    return f"frame.sources.{i}"
        if not supplied(path) and ":" in path and supplied(whole := canonical(path.partition(":")[0])):
            return whole  # limit.py:272 and table.json:field name a place in a file that was shown
        return path

    # Return all unsupported paths together so one correction can address them.
    missing = set()
    untested = []

    def inspect(node, ancestors):
        label = " ".join(node.claim.casefold().split())
        if label in ancestors:
            raise ValueError("circular support")
        if not node.premises and not node.evidence:
            # A remembered rule may be right. Nobody may accept a result on it,
            # and nobody may discard it. It becomes an order to find out. So does
            # the bare approval of a critic who was asked for a source before.
            if review.action == "proceed" and not bare:
                raise ValueError(f"cite evidence for {node.claim}. If it rests on your own knowledge, "
                                 "ask for a test in questions instead")
            untested.append(node.claim)
        node.evidence = list(map(canonical,node.evidence))
        missing.update(filter(unseen, node.evidence))
        for child in node.premises:
            inspect(child, ancestors | {label})

    inspect(review.inference, set())
    for ruling in review.rulings.values():
        ruling.evidence = list(map(canonical,ruling.evidence))
        ruling.settled = {n: canonical(p) for n, p in ruling.settled.items()}
        cited = [*ruling.evidence, *ruling.settled.values()]
        for x in ruling.open or ():
            x.shown = list(map(canonical, x.shown))
            places = [w for w in (x.delivered, x.other, x.same_sample) if w and not w.record]
            for w in places:
                w.file = canonical(w.file)
            cited += [*x.shown, *(w.file for w in places)]
        missing.update(filter(unseen, cited))
    if missing:
        raise ValueError(f"unseen evidence {sorted(missing)}")
    if unknown := review.rulings.keys()-permitted.get("questions", {}).keys():
        raise ValueError(f"rulings on {sorted(unknown)}, which are no keys of evidence.questions")
    if untested:
        review.questions.setdefault("study", []).extend(
            wording("calculator: a claim nobody tested", claim=claim)
            for claim in untested)
    return review


class Help(Spec):
    action: Literal["consult", "read", "clarify"]
    question: Text
    source: str = Field("",description="For read, the authorized source. For consult, name the closest methods_available specialty.")
    start: int = Field(1, ge=1)
    offset: int = Field(0, ge=0, description="Characters of these lines already read, as the last reply gives it")


class Service(Spec):
    finding: Text
    scope: Text
    references: list[Text]
    proposed_test: Text
    refused: bool = False


class Routing(Spec):
    action: Literal["owner","consult","read","plan"]
    reason: Text = Field(description="Why this removes the block. For plan, what the planner must change")
    source: str = ""


class Steer(Spec):
    action: Literal["retry", "redirect", "end"]
    reason: Text = Field(description="Why. For end, the sentence the physicist reads first on the final page")
    step: str = Field("", description="For retry: the step whose failed work runs again, by its name in work, release for the reading of the delivered files, or study")
    note: str = Field("", description="For retry: a sentence for the author of the failed program, who writes it again. For redirect: what the planner changes")
    minutes: int = Field(0, ge=0, le=240, description="For retry after a fault of the machine: wait this long first")


class Done(Spec):
    """What an author did for one order of the reviewers. A working session looks whether the words stand in the file (desk.check)."""
    did: Text = Field(description="What you did for it. If you did not carry it out: why")
    file: str = Field("", description="The output that shows it, or program.py. Empty if you did not carry it out")
    words: str = Field("", description="The words, the number or the line there that show it, exactly as they stand. For something taken out: what now stands in its place")
    holds: list[Text] = Field([], exclude_if=lambda x: not x, description="Only for a row of an account that gives a rate, a share or an efficiency: what the number at this source has in it already, or nothing. "
        f"By these names where one fits, else in your own words, such as the states and decays that a cross section counts: {', '.join(KINDS)}")
    value: float | None = Field(None, exclude_if=lambda x: x is None, description="Only for a row of an account that is one number, such as a rate, a luminosity or a branching fraction: the number that you take from this source, in its unit there")


class Events(Spec):
    rehearsal: int = Field(gt=0, description="Events generated in the small run")
    recorded: int = Field(gt=0, description="Events that the recorded run will generate")
    seconds: float = Field(0, ge=0, description="What these take there on all its processors, by the speed that you measured")
    passes: int = Field(1, ge=1, description="How often each generated event goes through the shower or the detector")


class Code(Spec):
    program: Text
    approach: Text
    limits: Text = Field(description="What limits the result. Also each approach you ran and dropped, the number it gave and why you dropped it: "
                                     "the reviewers and the final page show this, the other calculator never sees it")
    plan_is_wrong: str = Field("", exclude_if=lambda x: not x, description=(
        "Only if an order of the plan or of the judge cannot be carried out, you can show that the plan is wrong, or a source you name speaks against it although you cannot settle it (keep the plan's number then): "
        "the order, the program's message or the source's file and line, what you did, and what it changes in the result. Otherwise empty"))
    files: dict[Name, Text] = Field({}, exclude_if=lambda x: not x, description=(
        "Other files the program reads that you made or fetched, such as an edited model: the name it opens, then where the file is under /work, or under /evidence/last_run for one your last run left. "
        "Pack a folder as .tar.gz and let the program unpack it. What the program writes is not listed: it is taken from its run"))
    orders: dict[str, Done] = Field({}, exclude_if=lambda x: not x, description="One entry for each order of the reviewers, under its number")
    events: dict[Text, Events] = Field({}, exclude_if=lambda x: not x, description="If the program makes events: how many, for each process, under the name that it has in the report")
    estimate: str = Field("", exclude_if=lambda x: not x, description=(
        "The main result worked out by hand: the numbers that go in, what comes out, and beside it what the program gives. If they differ by more than the estimate allows: why"))
    rehearsed: SkipJsonSchema[str] = Field("", exclude_if=lambda x: not x)  # the report of its small run, put on record by the desk
    still_to_write: SkipJsonSchema[str] = Field("", exclude_if=lambda x: not x)  # what the time of its turn did not reach. Its author goes on with it first (graph.goes_on)
    handed: SkipJsonSchema[dict[str, str]] = Field({}, exclude_if=lambda x: not x)  # the files of other steps that it called missing, and that RAVEL then laid before its author (desk.check)


def task(role, schema, objective, context):
    return {"role": role, "objective": objective, "context": context,
            "reply_schema": schema.model_json_schema(), "help_schema": Help.model_json_schema(),
            "rules": wording("every worker: rules for the reply")}

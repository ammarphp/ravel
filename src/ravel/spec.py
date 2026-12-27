"""The study is the scientist's contract. A revision changes methods, never authority."""

import ast
import re
from contextlib import suppress
from functools import cache
from difflib import SequenceMatcher, get_close_matches
from fnmatch import fnmatchcase
from graphlib import TopologicalSorter
from itertools import count
from typing import Annotated, Literal

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field, model_validator, PrivateAttr, StringConstraints, ValidationError
from pydantic.json_schema import SkipJsonSchema

from .knowledge import guide, wording
from .press import JOURNALS

NAME = r"^[a-zA-Z0-9][a-zA-Z0-9._-]{0,119}$"
Name = Annotated[str, StringConstraints(pattern=NAME)]
Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
Hash = Annotated[str, StringConstraints(pattern=r"^[a-f0-9]{64}$")]
# A working session finds each guide as a file in /guides, such as recast.md, and its index names them so. The study knows it as recast.
Guide = Annotated[Name, BeforeValidator(guide)]
Said = Annotated[str, BeforeValidator(lambda x: "" if x is None or isinstance(x, str) and x.strip(" .").lower() in {"-", "–", "?", "none", "no", "nothing", "n/a", "null"} else x)]  # these say nothing
Place = Annotated[Text, BeforeValidator(lambda x: re.sub(r"^\s*(?:/+|[\w.-]+\.json/+)+", "", x) if isinstance(x, str) else x)]  # in a report, whose own name does not belong to it
PRINTED = (".png", ".pdf", ".svg", ".eps", ".md", ".tex", ".html", ".py", ".zip", ".gz", ".tgz")  # to read or unpack. Any other file holds data
REPRODUCES = wording("every worker: a file that reproduces a published one")
CARDS = (".tcl", ".cmnd", ".cmd")  # settings, from whatever step


DESK = re.compile(r"(/work/)?(brief/)?((role|software|notes)\.md|(task|subject|evidence|public|reply_schema|help_schema)\.json)|requirements(\.(question|deliverables|level|mode|review|controls|ours)\b.*)?")  # what lies on every desk


def shown(text):
    """The numbers under which the description of a file lists what the published one shows."""
    return re.findall(r"(?m)^(\d+)\. ", text.partition(REPRODUCES)[2])


def card(step, name, about=""):
    """A card, or the events of a step that makes events for the others: no number that somebody has to calculate twice. about: what the request says of the file."""
    if name.endswith(CARDS) or name.endswith((".dat", ".txt", ".slha")) and re.search(r"(?<![a-z])(?<!data[ _-])cards?(?![a-z])|^(settings|configuration)", f"{about}\n{name}", re.I | re.M):
        return True
    return step.kind == "prepare" and name.endswith((".dat", ".slha", ".root", ".lhe", ".hepmc")) and any(re.search(r"\.(lhe|hepmc)(\.\w+)?$", n) for n in step.run.outputs)


bare = lambda name: re.sub(r"[\W_]", "", name).lower()  # two names that differ in their marks only are one
analysts = lambda step: all(op.author and not op.program for op in (step.run, *([step.repeat.run] if step.repeat else [])))  # they write every program of this step


# What acts on a requested number, in the usual order, and for which kind of number. A failed candidate is an object that misses its definition: dropped, or kept
# as something else. A compound variable is made of several objects. A combination adds or averages samples.
KINDS = (dict.fromkeys(("rate", "exposure", "branching or filter", "generation", "weights", "trigger", "object", "isolation", "failed candidate", "tag", "missing momentum",
                        "compound variable", "cut", "binning", "combination", "published number"), "count") | {"map": "map"}
         | dict.fromkeys(("data", "background", "background uncertainty", "correlation", "signal uncertainty", "likelihood", "edge between points"), "limit")
         | dict.fromkeys(("published prediction", "interference", "width", "coupling", "correction factor", "routine normalisation", "covariance"), "measurement"))
THINGS = ("events", "photon", "electron", "muon", "lepton", "tau", "jet", "large jet", "track", "missing momentum")
EVENTS = {"eventgeneration", "generation", "detector", "selection", "recast", "recastrun", "rivet", "opendata", "trigger"}  # guides of a step that makes or counts events
SELECTED = "selected_events.csv"  # the events behind the counted numbers of a step, one line each. RAVEL asks for it itself
LONG = 7  # Steps on the way to an answer. Of the recorded studies with more, only some delivered, after 4 to 14 hours.


class Spec(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

    @classmethod
    def model_validate(cls, obj, **more):
        """As pydantic does it, but a wrong form is told in words: each fault once with its places, then what these fields are for."""
        try:
            return super().model_validate(obj, **more)
        except ValidationError as exc:
            faults, about = {}, {}
            for x in exc.errors(include_url=False):
                top = x["loc"][0] if x["loc"] else ""
                said, known = x["msg"].removeprefix("Value error, "), cls.model_fields.get(top)
                if x["type"] == "extra_forbidden":
                    said = "there is no such field" + (f". The fields are {', '.join(cls.model_fields)}" if len(x["loc"]) == 1 else "")
                elif x["type"] != "value_error":
                    if x["type"] == "string_pattern_mismatch" and NAME == x["ctx"]["pattern"]:
                        said = f"{x['input']!r} is not a name. It has letters, digits, points, dashes and underscores, and no folder"
                    if known and known.description:
                        about[top] = f"{top} is for: {known.description}"
                faults.setdefault(said, []).append(".".join(str(k) for k in x["loc"][:-2 if x["loc"][-1:] == ("[key]",) else None]))
            told = [f"{', '.join(places)}: {said}" if any(places) else said for said, places in faults.items()]
            raise ValueError("\n- ".join([*told, *about.values()])) from None


DESCRIBE = ('"program" holds a finished Python program that runs as it stands. If an analyst writes it, leave "program" out, set author to true and say what it does: for run in question, '
            'for repeat.run in repeat.protocol, which must name no measured and no published value.')
AWAY = re.compile(r"\s|:|@")  # in a source: words or an address, and no name of the study


class Operation(Spec):
    tool: Name
    args: list[str] = []
    # Inline programs are data executed only inside the same restricted tool view.
    program: str = Field("", description="The whole text of a finished Python program that runs as it stands. Left out where an analyst writes it")
    author: bool = Field(False, description="True if an analyst writes the program")
    outputs: list[Name] = ["result.json"]
    seconds: int | None = Field(None, gt=0)

    @model_validator(mode="after")
    def distinct(self):
        if self.author and len(self.program.split()) < 2:
            self.program = ""  # the name its file shall have
        self.outputs = [n for n in dict.fromkeys(self.outputs) if n != "stderr.log"]  # RAVEL keeps that one itself
        if not self.outputs:
            raise ValueError("outputs names the files that the program writes, at least one")
        return self


def fingerprint(op):
    """Reject cosmetic copies. Different code still needs independent scientific review."""
    value = op.program
    with suppress(SyntaxError):
        value = ast.dump(ast.parse(value))
    return (op.tool, op.args, value)


def alike(left, right):
    """Programs that share most of their lines are one calculation, whoever submits them."""
    left, right = ([x.strip() for x in p.splitlines() if x.strip()] for p in (left, right))
    return len(left) > 5 and SequenceMatcher(None, left, right, autojunk=False).ratio() > .5


class Tolerance(Spec):
    rtol: float = Field(default=0.0, ge=0, lt=1)
    atol: float = Field(default=0.0, ge=0)


class Repeat(Spec):
    run: Operation
    fields: list[Text] = Field(min_length=1, description="Paths in the report such as sums/pass or bins/0/mean. The slash separates nested keys, and '*' stands for every name at its place, as in points/*/rate: protocol then lists the names. '=' in front asks for an exact match. Name what decides. Whatever else both report under the same path is compared too and shown to the reviewers")
    protocol: Text | None = Field(None, description="Neutral definitions for both analysts: population, units, variants and field meanings. Each measured field holds value, uncertainty and unit together at its path, even if a requested file needs bare numbers. An exact count is a bare integer. Say what it counts. A yield of zero is 0 with its uncertainty. A value undefined on an empty bin, such as a mean, is null with entries: 0. Include no code, observed answers, predictions or preferred solution.")
    alternative: Text = Field(description="How the second calculation differs from the first: which other program, detector step or method it takes. The second calculator reads this. No published or measured value and no prediction")
    tests: Literal["implementation", "method", "calibration"] = "implementation"
    limitation: Text = "Common physical assumptions remain untested."
    report: Name = Field("result.json", description="The JSON file that holds these fields. Both programs write it, so it stands in the outputs of both")
    rtol: float = Field(default=0.0, ge=0, lt=1, description="Relative tolerance: the precision the question needs")
    atol: float = Field(default=0.0, ge=0, description="Absolute tolerance, in the unit of the quantities")
    tolerances: dict[Text, Tolerance] = Field(default_factory=dict, exclude_if=lambda x: not x, description="By its path, a compared field that needs another precision than rtol and atol give, such as {\"cutflow/veto\": {\"rtol\": 0.02}}. A path above several fields holds for them all")
    same_events: bool = Field(default=False, exclude_if=lambda x: not x, description="True if both programs reduce the very same event rows. The results must then agree within rtol and atol, whatever their uncertainties: a shared fluctuation excuses no difference. False for independent samples")


class Passage(Spec):
    file: Name = Field(description="The delivered file, such as report.md")
    words: Text = Field(description="The number, the sentence or the limitation there, exactly as it stands")


class Decides(Spec):
    """What of the answer hangs on an ordered test, and the rule by which it is judged, fixed before it runs."""
    hangs: list[Passage] = Field(min_length=1, description="Everything in the delivered files that hangs on this test")
    number: str = Field("", description="The number in this step's report that decides, by its path, such as ratio. Empty if none does, but what a source or a program says")
    low: float | None = Field(None, description="The answer stays as it is if that number lies between low and high")
    high: float | None = None
    edge: float | None = Field(None, ge=0, description="Only if this range lies around zero, as for a difference: by how many percent the requested number would be off if the result lay at low or high")
    error: float | None = Field(None, ge=0, description="The statistical error that it will have, with the events or toys that you give this step")
    stands: Text = Field(description="In words: which result leaves the answer as it is")
    changes: Text = Field(description="What has to change in the answer otherwise")


class Contained(Spec):
    in_it: Literal["yes", "no", "unknown"] = Field(description="Whether this published number has it in it. unknown: both are calculated")
    source: Text = Field(description="Where that stands, with page, or file and line. For unknown: where you looked")


class Row(Spec):
    """One thing that acts on a requested number."""
    name: Name
    kind: Literal[tuple(KINDS)] = Field(description="What it is. An object, a tag or an isolation says what counts as one, and that an event must have two of them is a cut with a row of its own. Only where one line of the published cutflow does both is it one row, and cutflow names it")
    of: str = Field("events", pattern=rf"^({'|'.join(THINGS)}|-?\d+)$", description=f"What it acts on: {', '.join(THINGS)}, or the number of a particle whose decay it is, such as 23")
    only: list[Name] = Field([], description="If this acts on some of the numbers only, such as those of one experiment, one sample or one region: their names. Empty: on all")
    collection: str = Field("", description="For an object or a tag: the name of the list in the event file that holds it, as both programs read it, such as Jet or PhotonLoose. Only the name. Empty if the programs read no such list. Look into the detector card which module fills that list, with which correction and after which overlap removal, and take the list that fits the row")
    request_says: str = Field("", description="The request's own words, if they define this themselves, with a number or a rule. Then use that: it is the answer, and what the experiment did runs beside it on the same events. That it should be as in the published analysis defines nothing: then paper and program count")
    paper_says: str = Field("", description="What the paper says about it, in its own words, with page, equation or line. Empty if it says nothing. For a compound variable: which objects enter, how many and in which order")
    program: Literal["not looked", "looked, none public", "plausible", "confirmed"] = Field("not looked", description="The authors' own program, card, map or table for this row. plausible: there is one, but nothing shows that this revision made the published number. A public program is not always the one that was used")
    confirmed_by: str = Field("", description="For confirmed: what shows that this program made the published number, such as its date, its version or a cutflow that it reproduces")
    code_does: str = Field("", description="What that program, card, map or table does here, with file and line or address. Look there also where the paper is clear: the two contradict each other more often than one expects")
    better: Said = Field("", description="Only where the experiment did not do the best: what is right instead, such as a correlation that its simulation leaves out, and how far it moves the number")
    own: str = Field("", description="What this study does itself here: how it applies the source, or a measurement, a setting or an assumption of its own, and the step that makes it. Both calculators get it")
    same: Literal["", "yes", "no", "cannot tell"] = Field("", description="Whether all that is filled in above says the same: request, paper, program and what this study does itself. If not, or if you cannot tell, the first calculator counts the same events with each")
    use: Literal["request", "paper", "code", "better", "own"] = Field(description="Which of these this study applies. Where paper and program differ, a published number was made with the program that is confirmed")
    value: float | None = Field(None, description="If it is one number, such as a cross section, a luminosity or a branching fraction: the number, here only. The second calculator is not shown it and takes it from the source")
    unit: str = Field("", description="The unit of value, such as fb. Empty for a fraction, which is never given in percent")
    holds: list[Text] = Field([], description="For a rate, a branching or filter, a trigger, an object, an isolation or a tag: what this number has in it already, each by the name of its kind above, or nothing. An efficiency may hold the isolation or the trigger, a cross section a branching ratio. What has no kind stands here in your own words, such as the states, the decays and the order that a cross section counts. It must not act a second time: what another row's number holds has no row of its own, and absent says where it is")
    acts: Literal["", "in the detector simulation", "in the routine", "as a factor afterwards", "nowhere"] = Field("", description="For a trigger, an object, an isolation, a tag or the missing momentum behind a limit: where the loss in the detector comes in. A routine works on true particles and loses nothing by itself")
    measured_for: str = Field("", description="For which events and objects the number or efficiency was measured: its denominator, and whether anything stood beside these objects. For an object, an isolation or a tag the first calculator then counts what its chain keeps of those with nothing beside them, and of all")
    published: dict[Name, float] = Field({}, description="If the authors published a cutflow, table or limit: the number of its line for this row, under the name in numbers or limits at which that table ends, and in the unit of the report. A published result of what is asked stands here and in no sentence of a row or of repeat.protocol: the second calculator reads those, and RAVEL takes out of them what stands here. Another name is refused")
    errors: dict[Name, float] = Field({}, description="The printed statistical uncertainty of a published number, by the same names. RAVEL works out how many simulated events stand behind it, and so how precise a comparison can be")
    corrections: dict[Text, Contained] = Field({}, description="For a published number: each correction that the paper or its program names (weights for recoil, pile-up, tags or the trigger, an average of two definitions, a normalisation) and whether this number has it in it. Tables often lack a weight that the paper describes")
    open: Said = Field("", description="What is not settled about it: the other reading, and how far it could move the number. Empty if nothing is. The first calculator then counts the same events with both. If the source leaves open which objects enter a compound variable, and in which order, that stands here")
    settled: Said = Field("", description="What settled the doubt in open, or one that an earlier plan had there, with its source: page, file and line, a number that shows it, or the step that measured it. With a source the doubt is closed. One that is only left out stays")
    taken: SkipJsonSchema[bool] = Field(False, exclude_if=lambda x: not x)  # word for word from the step that the account names in like


class Found(Spec):
    names: list[Text] = Field(min_length=1, description="Names of what RAVEL found public, such as 2401.00001/rate-1. The number of a paper stands for all of its rows")
    use: Literal["used", "aside"]
    why: Text = Field(description="For used: in which row. For aside: why it does not count here, such as another signal")


class Account(Spec):
    """What a requested number is made of. Both calculators report what is left of it after each row, and it is compared row by row."""
    numbers: dict[Name, Place] = Field({}, max_length=40, description="All requested numbers that are counted: a short name for each, such as sample and region, and its path in the report of this step, such as yields/1000/SRA. A star stands for every name there, and a path can lead to a list: RAVEL follows each number in it. "
        "What is left after each row is reported anyway, so a line of a cutflow is no number of its own. Neither is an uncertainty, nor a ratio to a published number: that one goes into published. If the authors published a cutflow, take its last line as one of them: its sample and its selection")
    beside: dict[Name, dict[Name, Place]] = Field({}, exclude_if=lambda x: not x, description="Where a cut parts two regions: a number of this account, and for it the name and path of the region on the other side, also if nobody asked for that one. What moves over the cut is lost in one and hides in the other. Both calculators follow it like the number, and no published value of it is needed")
    limits: dict[Name, Place] = Field({}, max_length=40, exclude_if=lambda x: not x, description="The requested limits, CLs values and mass edges of this step in the same way, a name and its path in the report, such as limit/*/observed, and not in numbers. Their rows are of the kinds from data on. The number for such a row is the limit without it")
    data: Literal["counts in regions", "a measured distribution", "a published limit"] | None = Field(None, exclude_if=lambda x: x is None, description="For a limit: what it is set against. A measured distribution is corrected for the detector, its bins have a covariance, and a new state can interfere with the known process there")
    signal: Literal["an existing routine", "a routine written here", "a published map", "a formula"] | None = Field(None, exclude_if=lambda x: x is None, description="For a limit: what turns the new state into events in a region or into a distribution. Look first whether a routine exists. A draft of AgentRivet is a routine written here")
    like: str = Field("", exclude_if=lambda x: not x, description="The step of this plan whose rows act here too, so that you do not write them again. rows then holds only what is different: a row with a name from there takes its place, and a new one stands at the end")
    asks: Literal["what the experiment did", "what is right"] = Field(description="Which of the two the request asks for where they differ. To reproduce a published number, or to set one beside it, is to ask for what the experiment did. For what is right, the path of a number leads to the most exact value that this step works out, and an approximation that it tests has a name of its own")
    rows: list[Row] = Field([], description="One row for each thing that acts, in the order in which it acts, from the rate of the process to the last bin. A published number that the result is set beside has a row of its own at the end: which program, selection, weights, order and average made it")
    absent: dict[Literal[tuple(KINDS)], Text] = Field({}, description="Each other kind for such a number, with the reason why it has no row. For a count that is every kind from rate to published number")
    cutflow: dict[Text, str] = Field({}, exclude_if=lambda x: not x, description="If the authors published a cutflow: each of its lines as printed, in its order, and the name of the row here that does it. Empty for a line that has none")
    public: list[Found] = Field([], exclude_if=lambda x: not x, description="What RAVEL found public beside the papers: each rate, efficiency, generator setting, program and cutflow is used or set aside in one of the accounts")

    @model_validator(mode="after")
    def distinct(self):
        if twice := sorted({r.name for r in self.rows if [x.name for x in self.rows].count(r.name) > 1}):
            raise ValueError(f"two rows of the account have the name {twice}")
        names = {*self.numbers, *self.limits, *(m for there in self.beside.values() for m in there)}
        if odd := [p for there in (self.numbers, self.limits, *self.beside.values()) for p in there.values() if "/" not in p and len(p.split()) > 1]:
            raise ValueError(f"numbers, limits and beside give a name and its path in the report, such as limit/observed, and no description: {'; '.join(odd[:4])}")
        if not names:
            raise ValueError("an account follows at least one number or limit")
        bares, kept = [bare(m) for m in names], names | {f"{n}.{m}" for n, there in self.beside.items() for m in there}  # kept: with what a region beside may still be called
        meant = lambda x: next(m for m in names if bare(m) == bare(x)) if x not in kept and bares.count(bare(x)) == 1 else x
        for r in self.rows:
            r.only = [meant(n) for n in r.only]
            r.published, r.errors = ({n if meant(n) in x else meant(n): v for n, v in x.items()} for x in (r.published, r.errors))  # a number given by its own name stands
        self.fold()
        places, seen = {p: n for n, p in self.numbers.items()}, {}
        for n, there in self.beside.items():  # a region that is requested itself keeps that name, and two regions never share one
            self.beside[n] = {places.get(p) or (m if seen.setdefault(m, p) == p and m not in self.numbers else f"{n}.{m}"): p for m, p in there.items() if p != self.numbers.get(n)}
        names = {*self.numbers, *self.limits, *(m for there in self.beside.values() for m in there)}
        if lost := [n for n in self.beside if n not in self.numbers]:
            raise ValueError(f"beside names {', '.join(lost)}, and numbers has no such name")
        if not (self.rows or self.like):
            raise ValueError("an account has rows, or names in like the step whose rows act here too")
        for r in self.rows:  # beside a value for a number of this account, one for something else is not compared. A row that has only such values goes back
            r.published, r.errors = ({n: v for n, v in x.items() if n in names or names.isdisjoint(x)} for x in (r.published, r.errors))
            r.only = [n for n in r.only if n in names] or r.only
        if strange := [f"the row {r.name} has a value for {', '.join(odd)}" for r in self.rows if (odd := [n for n in dict.fromkeys([*r.only, *r.published, *r.errors]) if n not in names])]:
            raise ValueError(f"{'; '.join(strange)}, and no number of this account has that name: {', '.join([*names][:12])}. What is left after a row belongs to one of these numbers")
        return self

    def fold(self):
        """A line of a cutflow is what is left after a row, and no number of its own. Its printed value belongs to that row, for the numbers at which the same table ends."""
        parent, flow = lambda n: self.numbers[n].rpartition("/")[0], [n for n, p in self.numbers.items() if re.search("cut.?flow", p, re.I)]
        last = {n: max((i for i, r in enumerate(self.rows) if n in r.published and r.kind != "published number"), default=None) for n in flow}
        plain, place = lambda x: re.sub(r"\W+", "_", x.lower()).strip("_"), {r.name: i for i, r in enumerate(self.rows)}
        named = {plain(line): place.get(name) for line, name in self.cutflow.items()} | {plain(name): i for name, i in place.items()}
        for n in flow:
            if last[n] is None:
                last[n] = named.get(plain(self.numbers[n].rpartition("/")[2]))
        for n in [n for n, p in self.numbers.items() if re.search("varianc|uncertaint", p, re.I)][:len(self.numbers)-1]:  # nor is an uncertainty
            flow = [m for m in flow if m != n]
            self.beside.pop(n, None)
            del self.numbers[n]
            self.rows = [r for r in self.rows if r.only != [n]]
            for r in self.rows:
                r.published.pop(n, None), r.errors.pop(n, None)
                r.only = [m for m in r.only if m != n]
        for n in flow:
            ends = [m for m in flow if parent(m) == parent(n) and last[m] is not None and last[m] == max(last[k] for k in flow if parent(k) == parent(n) and last[k] is not None)]
            if len(self.numbers) < 2 or n in ends or last[n] is None and "*" not in self.numbers[n]:
                continue
            for r in self.rows:
                value, error = r.published.pop(n, None), r.errors.pop(n, None)
                if error is not None and value is None:  # the errors of all lines stand in one row
                    self.rows[last[n]].errors |= {m: error for m in ends if m not in self.rows[last[n]].errors} if last[n] is not None else {}
                for m in ends:
                    if value is not None:
                        r.published.setdefault(m, value)
                        r.errors |= {m: error} if error is not None else {}
                r.only = r.only and ([m for m in r.only if m != n] or ends)
            self.beside.pop(n, None)
            flow = [m for m in flow if m != n]
            del self.numbers[n]

    def join(self, base):
        """The rows of another step that act here too, with those that are different here in their place."""
        names, own = {*self.numbers, *self.limits, *(m for there in self.beside.values() for m in there)}, {r.name: r for r in self.rows if not r.taken}
        kept = lambda x: {n: v for n, v in x.items() if n in names}
        there = [r.model_copy(update=dict(taken=True, only=[n for n in r.only if n in names], published=kept(r.published), errors=kept(r.errors))) for r in base.rows if r.name not in own and (not r.only or names & {*r.only})]
        place = {r.name: r for r in there}
        self.rows = [own.pop(r.name, None) or place[r.name] for r in base.rows if r.name in own or r.name in place] + [r for r in self.rows if r.name in own]
        self.absent = {k: x for k, x in (base.absent | self.absent).items() if k not in {r.kind for r in self.rows}}
        self.data, self.signal = self.data or base.data, self.signal or base.signal


class Step(Spec):
    question: Text
    kind: Literal["prepare", "screen", "measure", "derive", "ablate", "confirm", "rebut", "present"]
    inputs: dict[Name, Text] = Field(description=(
        "Each file that the program reads, under its name beside the program: a study input by its name, or step/filename for an output of another step. What a file is for belongs in question. "
        "A file that the study does not have comes in through a step of its own"))
    implementation_inputs: list[Text] = Field(default_factory=list, exclude_if=lambda x: not x, description=(
        "Only for a step that tests a finished program, a plugin or a prediction: the names of those inputs, which the second calculator must not see. What the step itself writes never reaches the second one. "
        "The common data, population, exposure and calibration stay open to both"))
    run: Operation
    methods: list[Guide] = []
    repeat: Repeat | None = None
    # A new measurement can address duties while a different branch is still running.
    addresses: list[Hash] = []
    decides: Decides | None = Field(None, exclude_if=lambda x: x is None, description="For a step that tests an order and makes none of the asked files: what of the answer hangs on it")
    stage: Literal["expected", "partial", "full"] = "expected"
    account: Account | None = Field(None, exclude_if=lambda x: x is None, description=(
        "For a step that counts requested numbers from simulated or recorded events, or sets a limit with them: what enters them, row by row. It replaces these definitions in repeat.protocol"))

    _faults: list = PrivateAttr(default_factory=list)

    @model_validator(mode="after")
    def scope(self):
        """What is clear in the form of a step is settled here. What is not goes back with all other faults of the plan (Plan.validate_for)."""
        self._faults = bad = []
        if self.account and self.account.numbers and EVENTS.intersection(self.methods) and not any(SELECTED in n for n in self.inputs):
            for op in filter(None, (self.run, self.repeat and self.repeat.run)):
                if op.author and not any(n.startswith(SELECTED) for n in op.outputs):
                    op.outputs = [*op.outputs, SELECTED+".gz"]
        sides = {"run": self.run, **({"repeat.run": self.repeat.run} if self.repeat else {})}
        for side, op in sides.items():
            file = re.fullmatch(r"(?:python3?\s+(?:-[uB]+\s+)*)?([\w./-]+\.py)", op.program.strip())
            if op.author and op.program:
                bad.append(f"{side}: {DESCRIBE}")
            elif file and file[1] in self.inputs and (side == "run" or file[1] not in self.implementation_inputs):
                op.program = f'import runpy; runpy.run_path("{file[1]}", run_name="__main__")'
            elif file:
                bad.append(f"{side}.program is only the name of a file, and this calculation gets no file {file[1]}. Name it in inputs, and not in implementation_inputs. If an analyst writes it, leave program out and set author to true")
        if self.repeat:
            asked, common = self.repeat.report, [n for n in self.run.outputs if n.endswith(".json") and n in self.repeat.run.outputs]
            if len(common) == 1 and not any(asked in op.outputs for op in sides.values()):
                self.repeat.report = asked = common[0]
            for side, op in sides.items():
                if asked not in op.outputs and op.author and asked != "stderr.log":
                    op.outputs = [*op.outputs, asked]
                elif asked not in op.outputs:
                    bad.append(f"repeat.report is the file in which both programs write the compared fields, here {asked}, and the finished program of {side} has no such output. "
                               "Name a file in repeat.report that this program writes, or let an analyst write the program")
        writes = {"program.py", "stdout.log", "stderr.log"}.union(*(op.outputs for op in sides.values()))  # after the report: its name may be an input's
        for n in [n for n in self.inputs if n in writes]:
            new = f"{'first' if '/' in self.inputs[n] else 'template'}-{n[-105:]}"
            if new not in {*self.inputs, *writes} and all(op.author and not op.program for op in sides.values()):  # who writes the program finds it under that name
                self.inputs = {new if k == n else k: ref for k, ref in self.inputs.items()}
                self.implementation_inputs = [new if k == n else k for k in self.implementation_inputs]
            else:
                bad.append(f"inputs has a file called {n}, and the step writes one of that name. Give the input another name, such as {new}, also in the program that reads it"
                           +(" and in implementation_inputs" if n in self.implementation_inputs else ""))
        if (self.repeat and not (self.run.author or self.repeat.run.author)
                and fingerprint(self.run) == fingerprint(self.repeat.run)):
            bad.append('run and repeat.run are the same program, so the repeat would test nothing. Leave out program and write "author": true inside run and inside repeat.run: two calculators then write it separately')
        return self


class Premise(Spec):
    assumption: Text
    alternative: Text
    evidence: Text = Field(description="Why this one: its source or reason. For a definition taken from a publication: its page or equation, and file and line in the authors' own code, or where you looked for that code")
    # Distinguish availability of a definition from availability of its physical inputs.
    observable: Text = Field(description="What can be calculated or seen that tells it from its alternative")
    test: Text
    scope: Literal["definition", "implementation", "method", "calibration"] = Field(description="What it concerns")


class Assumption(Premise):
    """What a study takes as given. Who decided it goes with it from the first reader to the report (intake.decided)."""
    model_config = ConfigDict(json_schema_extra=lambda schema: schema["required"].append("origin"))  # each author says it. Older plans did not
    origin: Literal["request", "source", "ours"] | SkipJsonSchema[None] = Field(None, exclude_if=lambda x: x is None, description=(
        "Who decided it. request: the request or a file handed in with it says so, and words copies what it says. source: a publication or database states it for this case, and words "
        "names it with page, table or line. ours: everything else, also what a guide advises and each value you worked out yourself. RAVEL looks it up and writes ours where it is not there"))
    words: Text | SkipJsonSchema[None] = Field(None, exclude_if=lambda x: x is None, description="Only for request and source: the copied words, or the place in the source")


class Early(Spec):
    # Check-in 2. The owner sees this figure beside the published one before anything expensive runs.
    figure: Text = Field(description="step/file.png, drawn by a present step from a small, fast calculation")
    published: Name = Field(description="The supplied published figure it is compared with")
    element: Text = Field(description="The part reproduced, such as one simulated background line, and what a mismatch would expose")
    expect: Text = Field(description="What should already match at this precision, and what will differ and why")


class Plan(Spec):
    rationale: Text
    summary: Text | None = Field(None, exclude_if=lambda x: x is None, description=(
        "For a physicist with one minute: at most five short sentences. What is calculated and how, what it is compared with "
        "and what the answer will look like. No step names, file names or settings. The full method belongs in rationale."))
    refinements: list[Text] = Field(default_factory=list, exclude_if=lambda x: not x)
    early: Early | Text | None = Field(None, exclude_if=lambda x: x is None, description=(
        "One part of a supplied published figure to reproduce first, where it tests something the measurement needs. Otherwise the reason as text."))
    premises: list[Assumption] = []
    steps: dict[Name, Step] = Field(min_length=1)
    order: list[Name] = Field(default_factory=list, exclude_if=lambda x: not x, description=(
        "The names of the steps in the order in which they should begin, where more could begin than there are places. Left out, it is the order in which steps lists them. It holds no step back: every step of the plan is calculated."))
    routines: dict[Text, Text] = Field(default_factory=dict, exclude_if=lambda x: not x, description=(
        "For each published search or measurement whose cuts are applied to events in this study, under the number of its paper: the program that applies them, and why they pick out this signal. "
        "That is the installed routine, as find-analysis names it, if its selection is made for a signal like this one. If it is not: a copy of it with the cuts that have to change, or a program of the study's own, with the step that writes and tests it. "
        "Where there is no routine and the paper can be read: agentrivet, and the step that drafts the routine with it. Otherwise what stands in the way."))
    products: dict[Name, Text] = Field(min_length=1, description=(
        "Exactly the requested files. Each maps to the step output that supplies it, as step/filename"))
    reproduces: dict[Name, dict[str, Text]] = Field(default_factory=dict, exclude_if=lambda x: not x, description=(
        "For each file whose description ends in a numbered list of what a published figure or table shows: under each number the step that delivers it, or why it cannot be made here."))
    # Keep filenames fixed for the agreed reader. Never infer a later binding
    # by guessing a filename or serving the previous edition again.
    staged_products: dict[Literal["partial","full"], dict[Name,Text]] = {}
    # The files of a second answer: every requested one. Only for a large request whose first parts would wait too long for the last (advice).
    later: dict[Name, Text] = Field(default_factory=dict, exclude_if=lambda x: not x)

    _held: set = PrivateAttr(default_factory=set)  # steps that stand in the plan as it is: a new file for one of them would make it calculate again

    @model_validator(mode="before")
    @classmethod
    def older(cls, x):
        """An older plan mapped each file to its steps by hand. The way is read from the inputs now."""
        return {k: v for k, v in x.items() if k != "nominal"} if isinstance(x, dict) else x

    @model_validator(mode="after")
    def joined(self):
        """An account that takes over the rows of another step holds them from here on, as they stand there now."""
        accounts, done = {k: x.account for k, x in self.steps.items() if x.account}, set()

        def fill(k, way=()):
            a = accounts[k]
            if a.like and k not in done:
                if a.like not in accounts or a.like in (*way, k):
                    raise ValueError(f"the account of {k} takes over the rows of {a.like}, and that is no other step with an account of its own")
                fill(a.like, (*way, k))
                a.join(accounts[a.like])
            done.add(k)
        for k in accounts:
            fill(k)
        return self

    def settle(self, contract, ports):
        """What needs no guess: the only tool, a source as the desk or its step spells it, and a hidden input called by its source. What a step writes itself is hidden anyway."""
        faults, changed, own_files = [], set(), ("program.py", "stdout.log", "stderr.log")
        def source(ref, reader=None):
            """step/file as it is meant: listed, or listed with other marks, or one that the analyst of another step can add. None: no such file."""
            parent, _, name = ref.partition("/")
            if parent not in self.steps:
                return None
            there = self.steps[parent].run.outputs
            if name not in there and len(like := [n for n in there if bare(n) == bare(name)]) == 1:
                return f"{parent}/{like[0]}"
            new = re.fullmatch(NAME, name) and re.search(r"\.[a-zA-Z0-9]+$", name) and name not in own_files
            return ref if name in there or new and parent != reader and parent not in self._held and analysts(self.steps[parent]) else None

        def take(ref):
            parent, _, name = ref.partition("/")
            if name not in self.steps[parent].run.outputs:
                self.steps[parent].run.outputs.append(name)
                changed.add(parent)
            return ref
        for key, step in self.steps.items():
            for op in filter(None, (step.run, step.repeat and step.repeat.run)):
                if len({*contract.tools}) == 1 and (op.author or op.program) and op.tool != contract.tools[0]:
                    op.tool = contract.tools[0]
                    changed.add(key)
            written = dict(step.inputs)
            for n, ref in written.items():
                if ref in ports:
                    continue
                if ref.partition("/")[0] in self.steps:
                    parts = [*dict.fromkeys(filter(None, re.split(r"\s*(?:[,;&+]|(?<!\S)and(?!\S))\s*", ref)))]
                    if None in (found := [source(x, key) for x in parts]):
                        continue
                    if parts == [ref]:
                        step.inputs[n] = take(found[0])
                    elif len(parts) > 1 and analysts(step):  # each of the files that it names is an input
                        taken, new = {*step.inputs, *own_files, *step.run.outputs, *(step.repeat.run.outputs if step.repeat else ())} - {n}, {}
                        for file in map(take, found):
                            name = file.partition("/")[2]
                            new[next(x for i in count(1) if (x := name if i == 1 else f"{i}-{name[-105:]}") not in {*taken, *new})] = file
                        step.inputs = {k: x for old, was in step.inputs.items() for k, x in (new.items() if old == n else [(old, was)])}
                        step.implementation_inputs = [k for x in step.implementation_inputs for k in (new if x in (n, ref) else [x])]
                    continue
                if (plain := re.sub(r"^/?(evidence[./])?((inputs|available_sources)[./])?(template-)?", "", ref)) in ports:
                    step.inputs[n] = plain
                elif DESK.fullmatch(ref) and not any(ref.rpartition("/")[2] in x.run.outputs for x in self.steps.values()) and analysts(step):
                    del step.inputs[n]  # it lies on the desk of whoever writes the program
            if step.implementation_inputs and not all(n in step.inputs for n in step.implementation_inputs) or not step.repeat:
                own, named, lost = {*step.run.outputs, *(step.repeat.run.outputs if step.repeat else ())}, [], []
                for n in step.implementation_inputs if step.repeat else ():
                    found = [n] if n in step.inputs else ([k for k, ref in step.inputs.items() if n in (ref, written.get(k))]
                                                          or [k for k, ref in step.inputs.items() if n not in ports and ref.rpartition("/")[2] == n.rpartition("/")[2]])
                    if len({step.inputs[k] for k in found}) > 1 or not found and "/" in n and n.partition("/")[0] in self.steps.keys() - {key}:
                        lost.append(n)  # two files of one name, or a file of another step that this one does not read: what is meant is a guess
                        found = [n]
                    elif not found and n in ports and n not in own:
                        step.inputs[n], found = n, [n]
                    named += found  # what the step does not read, neither calculator gets
                if lost:
                    faults.append(f"{key}: implementation_inputs names {', '.join(lost)}, and this step reads no such file or several of that name. It lists inputs that the second calculator must not see, by their names in inputs")
                step.implementation_inputs = [*dict.fromkeys(named)]
            hidden = {*step.implementation_inputs}
            if hidden and not step.inputs.keys() - hidden:
                faults.append(f"{key}: implementation_inputs hides every input from the second calculator: {', '.join(sorted(hidden))}. Take out the data that both need")
            if any(step.inputs.get(n) in {"partial", "full", "confirmation"} for n in hidden):
                faults.append(f"{key}: both calculations must see the authorized population. Take it out of implementation_inputs")
        for outputs in (self.products, self.later, *self.staged_products.values()):
            for name, ref in outputs.items():
                if name in contract.deliverables and (meant := source(ref)):
                    outputs[name] = take(meant)
        for key in changed:
            self.steps[key].scope()
        return faults

    def validate_for(self, contract, ports, whole=None):
        whole = whole or self  # with all its files, also while its second answer is looked at
        faults = self.settle(contract, {*ports, *(["confirmation"] if contract.confirmation else [])})  # with those below: what the planner has to mend, all told at once
        faults += [f"{k}: {x}" for k, step in self.steps.items() for x in step._faults]
        asked, named = set(contract.deliverables), set(self.products)
        rests = {k: {ref.partition("/")[0] for ref in x.inputs.values()} & self.steps.keys() for k, x in self.steps.items()}
        for _ in self.steps:
            rests = {k: x.union(*(rests[p] for p in x)) for k, x in rests.items()}  # all steps on the way to this one
        ways = [{root, *rests[root]} for files in (whole.products, whole.later, *whole.staged_products.values()) for n, ref in files.items()
                if n in asked and (root := ref.partition("/")[0]) in self.steps and not n.endswith(PRINTED) and not card(self.steps[root], n, contract.deliverables[n])]
        for k, step in self.steps.items():
            if step.kind == "confirm" and not step.repeat:  # if no requested number rests on it alone, it is a screen
                if contract.mode == "research" or "confirmation" in step.inputs.values() or any(k in way and not any(self.steps[x].repeat for x in way) for way in ways):
                    faults.append(f"{k}: a step of kind confirm is calculated twice: give it a repeat, or another kind if it carries no requested number, such as screen")
                else:
                    step.kind = "screen"
        if self.later:
            try:
                self.model_copy(update=dict(products=self.later, later={})).validate_for(contract, ports, whole)
            except ValueError as err:
                faults += str(err).split("\n- ")
        elif asked - named:
            faults.append(f"products must name every requested file. Missing: {', '.join(sorted(asked-named))}."
                          +(f" Not requested: {', '.join(sorted(named-asked))}." if named-asked else ""))
        for outputs in (self.products, *self.staged_products.values()):  # a further file stays an output of its step
            for name in named - asked:
                outputs.pop(name, None)
        for name, ref in self.products.items():  # a supplied form goes to the step that fills it
            step = self.steps.get(ref.partition("/")[0])
            if step and name in ports and name not in {*step.inputs.values(), *contract.review_sources}:
                taken = {*step.inputs, *step.run.outputs, *(step.repeat.run.outputs if step.repeat else ())}
                step.inputs[next(x for i in count() if (x := f"template{i or ''}-{name[-105:]}") not in taken)] = name  # a name has at most 120 signs
        if contract.confirmation:
            ports = set(ports) | {"confirmation"}
            held = [s for s in self.steps.values() if "confirmation" in s.inputs.values()]
            if not any(s.kind in {"screen","measure","ablate"} for s in self.steps.values()):
                raise ValueError("screen or compare before held confirmation")
            if len(held) != 1 or held[0].kind != "confirm":
                raise ValueError("one fixed confirmation must consume the held sample")
        edges, outside, made = {}, [], [f"{k}/{n}" for k, v in self.steps.items() for n in v.run.outputs]
        def check(ref):
            parent, sep, name = ref.partition("/")
            if not sep and ref in ports:
                return None
            if not sep or parent not in self.steps or name not in self.steps[parent].run.outputs:
                raise ValueError(f"unknown source {ref}. Name a study input, or step/filename for an output of that step."
                                 +" A file of the installed software is no input: every calculation reads it at its path, so give that path in question."*(ref.startswith("/") and not ref.startswith(("/work/", "/evidence/")))
                                 +(f" {parent} has the outputs {self.steps[parent].run.outputs}: name {name} there too if {parent} writes it" if sep and parent in self.steps else
                                   f" The nearest names: {', '.join(near)}." if (near := get_close_matches(ref, [*ports, *made], 3, .5)) else ""))
            return parent

        runs = {k: [v.run, *([v.repeat.run] if v.repeat else [])] for k, v in self.steps.items()}
        written = {op.tool for ops in runs.values() for op in ops if op.author or op.program}
        for key, step in self.steps.items():
            for side, op in zip(("run", "repeat.run"), runs[key]):
                if op.tool in written and not (op.author or op.program or op.args):
                    faults.append(f"nobody writes the program of {key}.{side}: set author to true if the analyst writes it, or give program or args")
                if op.tool not in contract.tools:
                    faults.append(f"unavailable capability for {key}.{side}: there is no tool {op.tool}. Choose from {', '.join(contract.tools)}")
            edges[key], away = {}, {}
            for n, ref in step.inputs.items():
                try:
                    edges[key] |= {p: None for p in [check(ref)] if p}
                except ValueError as err:
                    if ref.partition("/")[0] in self.steps or not AWAY.search(ref) and ("/" in ref or "nearest" in str(err)):
                        faults.append(f"{key}.inputs.{n}: {err}")
                    else:
                        away[n] = ref
            lost = {n: x for n, x in away.items() if analysts(step) and n not in step.implementation_inputs}
            if lost and (not step.implementation_inputs or step.inputs.keys() - {*step.implementation_inputs, *lost}):  # its analyst fetches them
                step.question += "\n\n" + wording("calculator: an input that is no file of the study", files=", ".join(f"{n} ({x})" for n, x in lost.items()))
                step.inputs = {n: x for n, x in step.inputs.items() if n not in lost}
                away = {n: x for n, x in away.items() if n not in lost}
            outside += [f"{key}.inputs.{n}"+f" ({x})"*(x != n) for n, x in away.items()]
            if step.stage != "expected" and not contract.disclosure:
                faults.append(f"{key}: no custodian for protected inputs. Use the stage expected")
        if outside:
            faults.append(f"these inputs are no files of this study: {'; '.join(outside)}. Let a step of its own bring them in: kind prepare, author true, every address in its question, the files in its outputs. "
                          "Its author fetches them and hands them in with the program. All others read them as step/filename, so that both calculations have the same bytes")
        given = [x for outputs in (self.products, *self.staged_products.values()) for x in outputs.items()]
        for name, ref in given:
            if ref in ports:
                faults.append(f"products.{name}: a supplied source is not a result. Name step/filename of the step that makes it")
            elif ref not in made:
                try:
                    check(ref)
                except ValueError as err:
                    faults.append(f"products.{name}: {err}")
        for k, step in self.steps.items():  # what a present step copies is for the advice below
            once = sorted({n for n, ref in dict(given).items() if ref in made and ref.partition("/")[0] == k and not n.endswith(PRINTED) and not card(step, n, contract.deliverables.get(n, ""))})
            if contract.level == "science" and once and not step.repeat and step.kind != "present":
                faults.append(f"{k}: requested numbers would be calculated only once, in {', '.join(once)}. Give that step a repeat"
                              + ", or let a step that has one read these files under other names and write them out"*(contract.mode != "research"))
        if faults:
            raise ValueError("\n- ".join(dict.fromkeys(faults)))
        if isinstance(self.early, Early):
            if not check(self.early.figure) or not self.early.figure.endswith(".png"):
                raise ValueError("the early figure must be a PNG drawn by a step")
            if self.early.published not in contract.figures:
                raise ValueError(f"compare the early figure with one of {contract.figures}")
        order = list(TopologicalSorter(edges).static_order())
        if len(order) > contract.max_steps:
            raise ValueError("requested work exceeds authorized study scope")
        stages = {"expected":self.products, **self.staged_products}
        if set(stages) != {v.stage for v in self.steps.values()} or ("full" in stages and "partial" not in stages):
            raise ValueError("supply products for each planned disclosure stage in order")
        # Trace each input once for disclosure, confirmation and independent evidence.
        sources = {}
        for k in order:
            step = self.steps[k]
            sources[k] = set(step.inputs.values()).union(*(sources[p] for p in edges[k]))
            if contract.confirmation and "confirmation" in sources[k] and any(op.author for op in runs[k]):
                raise ValueError("freeze all held analysis before opening")
        if isinstance(self.early, Early):  # it comes before every release, so nothing it rests on may wait for one
            last = check(self.early.figure)
            late = sorted(k for k in {last, *filter(None, map(check, sources[last]))} if self.steps[k].stage != "expected"
                          or (contract.confirmation and "confirmation" in self.steps[k].inputs.values()))
            if late:
                raise ValueError(f"the early figure needs {late}, which open only later. "
                                 "Draw it from inputs open at the start, or explain why no early comparison is possible.")
        for stage, outputs in stages.items():
            if outputs.keys()!=self.products.keys():
                raise ValueError("each stage must serve the requested filenames")
            roots = {check(ref) for ref in outputs.values()}
            if None in roots:
                raise ValueError("a supplied source is not a result")
            if any(self.steps[k].stage!=stage for k in roots):
                raise ValueError("a product must originate from the corresponding stage")
            if stage!="expected" and any(stage not in sources[k] for k in roots):
                raise ValueError("a staged product must depend on its authorized sample")
        refs = [x for outputs in stages.values() for x in outputs.items()]
        if contract.mode == "research":
            from .research import ranks
            ranks(self.model_dump(), order)
            if alone := [k for k in order if self.steps[k].kind in {"measure", "ablate", "rebut"} and not self.steps[k].repeat]:
                raise ValueError(f"open research compares {alone} with a second calculation: give each a repeat")
            if contract.confirmation and not any("confirmation" in sources[ref.split("/")[0]] for _, ref in refs):
                raise ValueError("the held result must reach a product")
        if (self.refinements or self.later) and (contract.level!="science" or contract.disclosure or contract.confirmation):
            raise ValueError("post-release refinements need an ordinary science plan")
        return order

    def advice(self, contract, done=(), ideas=False):
        """What looks unwise in this plan and would not break it. The planner is told once and decides. The critic sees the same list."""
        before = lambda k: sorted({ref.split("/")[0] for ref in self.steps[k].inputs.values() if "/" in ref})
        # All steps on the way to this one, and the longest row of steps to write that ends with it. Both are kept, because a plan has more ways through it than steps.
        way = cache(lambda k, without=(): {k}.union(*(way(p, without) for p in before(k) if p not in without)))
        row = cache(lambda k: max(map(row, before(k)), key=len, default=()) + (k,)*bool(self.steps[k].run.author and k not in done))
        notes, waits, rows = [], {}, {}
        measured = set().union(*(way(k) for ref in self.products.values() if self.steps[k := ref.split("/")[0]].kind != "present"))
        long = set().union(*(way(ref.split("/")[0]) for ref in self.products.values())) - set(done)
        if len(long) > LONG and not self.later and contract.level == "science" and contract.deadline and not (contract.disclosure or contract.confirmation):
            notes.append(wording("planner: a long way to the first answer", count=len(long)))
        # The test of a proposed idea that a later calculation builds on is no side check. An evaluator hears it first (research.unjudged).
        tests = {p for k, x in self.steps.items() if ideas and x.kind != "present" for p in before(k)}
        for name, ref in self.products.items():
            root = ref.split("/")[0]
            behind = way(root) - {root}
            if self.steps[root].kind in {"present", "derive"} and not self.steps[root].repeat and not name.endswith(PRINTED):
                once = sorted(k for k in behind if contract.level == "science" and self.steps[k].kind == "measure" and not self.steps[k].repeat)
                notes.append(f"{name} comes from {root}, which measures nothing and waits for {sorted(behind)}. "+f"Nobody calculates a second time what {once} counts. "*bool(once)
                             + "Let the step that measures its numbers write the file itself, in the requested format")
            extra = behind - way(root, tuple(k for k in behind if self.steps[k].kind in {"confirm", "rebut"} or self.steps[k].kind == "ablate" and k not in tests))
            if measured and self.steps[root].kind == "present":
                extra |= behind - measured  # whatever its kind is called: a figure or text alone reads it
            if extra:
                waits.setdefault(tuple(sorted(extra)), []).append(name)
            if contract.level == "science" and not card(self.steps[root], name, contract.deliverables.get(name, "")) and not any(self.steps[k].repeat for k in behind | {root}):
                notes.append(f"no second calculation checks {name}. Take it from a step with a repeat")
            if contract.mode != "research" and not name.endswith(PRINTED) and len(row(root)) > 1:
                rows.setdefault(row(root), []).append(name)
        notes += [f"{', '.join(names)}: {len(r)} steps one after the other ({', '.join(r)}). Writing each takes about an hour, and each waits for the one "
                  "before it. One calculator can look up the rate, generate, simulate, select and write the file within one step. Join the steps, "
                  "unless one has to decide what the next one does" for r, names in rows.items()]
        notes += [f"{', '.join(names)}: waiting for {list(extra)}, which are checks or variations or serve only these, or which no measured requested file needs. "
                  "The review begins when every requested file is there, so the numbers wait for them too. Unless a requested number needs them, take them out of "
                  "the inputs on the way. As steps of their own they run beside the review, which hears what they find and can have the report completed" for extra, names in waits.items()]
        near = lambda n, f: all(a == b or fnmatchcase(a, b) or fnmatchcase(b, a) for a, b in zip(n.split("/"), f.lstrip("=").split("/"), strict=False))  # one names the other, or what stands above it
        notes += [f"{k} compares {loose} without a tolerance, so any difference counts. Give rtol or atol, or its own in tolerances: the precision the question needs"
                  for k, x in self.steps.items() if (r := x.repeat) and not (r.rtol or r.atol) and (loose := [f for f in r.fields if not f.startswith("=")
                  and not any(n.count("/") <= f.count("/") and near(n, f) for n in r.tolerances)])]
        notes += [f"{k} gives a tolerance for {lost}, which it does not compare" for k, x in self.steps.items() if x.repeat and (lost := [
                  n for n in x.repeat.tolerances if not any(near(n, f) for f in x.repeat.fields)])]
        cut = [k for k, x in self.steps.items() if k not in done and {"recast", "recastrun"} & set(x.methods) and {"generation", "eventgeneration", "detector", "selection"} & set(x.methods)]
        if cut and not self.routines:
            notes.append(wording("planner: whose cuts, by which program", steps=", ".join(cut)))
        notes += [wording("planner: what the published figure shows and no step delivers", file=n, lost=", ".join(lost))
                  for n, text in contract.deliverables.items() if (lost := [i for i in shown(text) if i not in self.reproduces.get(n, {})])]
        if contract.figures and contract.early and self.early is None:
            notes.append("a published figure is supplied. Reproduce a part of it early if that tests something the measurement needs, or say in early why not")
        return notes


class Revision(Plan):
    """Supply complete changed or new steps only. Omitted steps and output bindings survive."""
    products: dict[Name, Text] = Field(default_factory=dict, min_length=1)

    @model_validator(mode="after")
    def joined(self):
        """Its steps meet the others in the plan that it changes."""
        return self

    def apply_to(self, current):
        # Only omission means retain. A replacement is a complete step, never a
        # recursive overlay that could mix two different methods or inputs.
        edits = self.model_dump(exclude_unset=True)
        if gone := {k for k, x in edits.get("steps", {}).items() if x is None}:  # what such a step was to deliver of a published figure is open again
            edits.setdefault("reproduces", {n: {i: x for i, x in rows.items() if not gone & set(re.findall(r"[\w-]+", x))} for n, rows in (current.get("reproduces") or {}).items()})
        edits["steps"] = {k: x for k, x in (current["steps"] | edits.get("steps", {})).items() if x}
        if type(self) is Revision:  # a correction that names only the files it moves takes none of the others out of the answer
            edits |= {k: current.get(k, {}) | edits[k] for k in ("products", "later") if edits.get(k)}
        return Plan.model_validate(current | edits)


class Change(Revision):
    """Only what has to change. Whatever is left out stays as it is. A field that is given replaces the old one whole."""
    steps: dict[Name, Step | None] = Field({}, description="Each new step and each step that changes, complete. null takes a step out")


class Disclosure(Spec):
    partial: Hash
    full: Hash
    # Keys are supplied by the operator separately from the plan and the files.
    version: Hash


class Contract(Spec):
    question: Text
    deliverables: dict[Name, Text] = Field(min_length=1)
    tools: list[Name] = Field(min_length=1)
    reader: Operation
    mode: Literal["execution", "research"] = "execution"
    level: Literal["inspection", "screen", "science"] = "science"
    review: Literal["full", "focused", "flat"] = "full"
    autonomy: Literal["autonomous", "assisted"] = "autonomous"
    methods: list[Name] = []
    audience: Text = "private study owner"
    controls: dict[Name, Text] = {}
    expertise: dict[Name, Text] = Field(default_factory=dict, exclude_if=lambda x: not x,
        description="Questions requiring a specialist before design or method review, keyed by domain.")
    disclosure: Disclosure | None = None
    confirmation: Hash | None = None
    deadline: int | None = None
    parallel: int = Field(2, gt=0)
    model_calls: int = Field(0, ge=0)
    role_seconds: int = Field(3600, gt=0)
    max_steps: int = Field(128, gt=0)
    sources: dict[Name, Text] = {}
    literature: list[Name] = []
    figures: list[Name] = Field(default_factory=list, exclude_if=lambda x: not x,
        description="Published figures among the sources, as PNG. One is partly reproduced at check-in 2.")
    early: bool = Field(True, exclude_if=lambda x: x, description="Reproduce part of a published figure before the large calculations")
    paper: bool = Field(False, exclude_if=lambda x: not x, description="Write a short paper once the result is out")
    journal: Literal[tuple(JOURNALS)] = Field("prd", exclude_if=lambda x: x == "prd", description="The format the paper is set in")
    review_sources: list[Name] = Field(default_factory=list, description="Ordinary text inputs available on request to assigned reviewers.")
    hosts: list[Text] = Field(default_factory=list, exclude_if=lambda x: not x, description="More hosts that sources may be fetched from")
    monitor_minutes: float = Field(10, ge=0, exclude_if=lambda x: x == 10, description="Minutes between two looks of the hall monitor, if the site names one. 0 = none")
    repairs: bool = Field(True, exclude_if=lambda x: x, description="Whether the coordinator may change RAVEL's own program for this study where RAVEL itself is at fault")
    download_mb: int = Field(60, gt=0, exclude_if=lambda x: x == 60, description="The largest source fetched, in MB. A larger one is an error")
    logs: bool = Field(False, exclude_if=lambda x: not x, description="Keep a log of how RAVEL behaved in the study folder, for a person to send to its developers")

    @model_validator(mode="after")
    def usable(self):
        if self.reader.tool not in self.tools or self.reader.outputs != ["receipt.json"]:
            raise ValueError("supply an authorized reader producing receipt.json")
        if set(self.review_sources) - self.sources.keys():
            raise ValueError("reviewers can read only authorized ordinary sources")
        if set(self.literature) - self.sources.keys():
            raise ValueError("unavailable literature")
        if set(self.figures) - self.sources.keys() or not all(x.endswith(".png") for x in self.figures):
            raise ValueError("supply each published figure as a PNG source")
        if self.confirmation and (self.mode!="research" or self.disclosure or self.reader.author):
            raise ValueError("held confirmation requires a research study and a fixed reader separate from signal disclosure")
        if set(self.sources) & {"partial", "full", "confirmation"}:
            raise ValueError("disclosure names are reserved")
        if taken := set(self.deliverables) & {"receipt.json", "stdout.log", "stderr.log"}:
            raise ValueError(f"the study itself writes {', '.join(sorted(taken))}. Ask for the file under another name")
        if self.paper and ({"paper.pdf", "paper.zip"} & set(self.deliverables) or self.level == "inspection"):
            raise ValueError("the paper's file names are reserved, and a paper is written from a reviewed result, which level inspection never has")
        return self

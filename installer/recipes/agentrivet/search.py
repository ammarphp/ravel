"""AgentRivet for a search. The published numbers of a search are counts in the detector, and a Rivet routine works on true particles. So the routine has to lose what
the detector loses and to measure as badly, and only the authors' own cut table shows whether it does. AgentRivet's own forms and prompts are for measurements that
are corrected to true particles."""
import csv
import gzip
import io
import math
import os
import re
import subprocess
import tarfile
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from pathlib import Path
from typing import Annotated, Literal

from agentrivet import analyst_agent, coder_agent, physics_reviewer_agent
from pydantic import BaseModel, BeforeValidator, Field
from ravel import papers


def plain(name, joint="_"):
    """A name as Rivet and C++ take it. An answer of many pages is not refused for a hyphen in a name."""
    name = re.sub(r"[\W_]+", joint, str(name)).strip("_")
    return name if name[:1].isalpha() else "R"+name


class Loss(BaseModel):
    of: str = Field(description="The object and what is asked of it: electron reconstruction, medium identification, tight isolation, a tag with its working point, a trigger, a further selection at high momentum")
    efficiency: str = Field(description="The fraction that passes: a number, or a table by pT and eta. For a tag one for each of b, c, tau and light jets (a rejection of 300 is 1/300)")
    source: str = Field(description="Where that stands: page, table, figure, HEPData table, or the name of a function of Rivet if the paper gives nothing")


class Region(BaseModel):
    name: Annotated[str, BeforeValidator(plain)] = Field(pattern=r"^[A-Za-z][A-Za-z0-9_]{0,39}$", description="A short name. The routine has a counter with it")
    asks: str = Field(description="Everything that the region asks of an event, in the order of the paper, with the rule that picks or pairs objects")
    observed: float | None = Field(None, description="Observed events, if printed")
    background: float | None = Field(None, description="Expected background, if printed")
    error: float | None = Field(None, description="Its uncertainty")


class Row(BaseModel):
    printed: str = Field(description="The row as it is printed")
    asks: str = Field(description="What an event has to pass at this row, in full. If the row does something that generated events cannot show, such as cleaning of detector noise: its loss as a number")
    left: float = Field(description="What is left after it, as published")
    of: int | None = Field(None, description="Only if this row is not a part of the row before it: the number of the row that it is a part of, where the first row is 1. Tables often end in categories that are all parts of one row")


class Sample(BaseModel):
    name: Annotated[str, BeforeValidator(lambda x: plain(x, ""))] = Field(pattern=r"^[A-Za-z][A-Za-z0-9]{0,23}$", description="A short name: the same letters for every mass of one signal, then the masses, such as signal1000")
    made: str = Field(description="How the authors made these events, so that somebody else can make the same: process, masses, decays with their branching fractions in the sample, generator, order, extra partons, shower, filter, number")
    counts: str = Field(description="What the published numbers of this sample count, in two sentences. Above the line: which events and objects, and whether leptons from decays of a tau, or from a W, Z or Higgs boson that decays in another way than the signal is named after, are among them. "
        "Below the line: all events of the process, only those that decay in one way, or only those that passed a filter in the authors' generator, and what that filter asked")
    whole: dict[int, float] = Field({}, description="Only for a cut table. Another table often has the acceptance times efficiency of a region in which a row of this one ends, as a share of all events. Copy it for these very masses, as a fraction, under the number of that row in rows, where the first one is 1, for every such region. Open the files before you leave it empty: the program divides the two tables by each other, and that shows what this one counts")
    filtered: int | None = Field(None, description="Only if the events of this table passed a filter in the authors' generator that nobody can repeat, since its thresholds are not published, also if the authors speak only of decays: the number in rows of the row by which an event has passed what the filter asked. After a filter on a lepton that is the row that asks for the lepton")
    unit: Literal["simulated events", "weighted events", "fractions"] = Field("simulated events", description="What the numbers in rows are. If the paper prints both, take the simulated ones, without weights")
    simulated: float | None = Field(None, description="How many events the authors simulated for this sample, if a table or the text prints it. Their numbers are not more exact than that")
    rows: list[Row] = Field([], description="The published cut table of this sample, every row, the first one included. Only if the table begins with simulated events and goes on with weighted ones, begin with the first weighted row: every row is held as a share of the one before it. Empty if there is none")
    passed: Annotated[dict[str, float], BeforeValidator(lambda x: {plain(k): v for k, v in x.items()})] = Field({}, description="Published acceptance times efficiency, as a fraction of all events of this very sample, by the name of the region. Where the paper counts only events that decay in one way, that is a sample of its own, with these decays alone. If only one of the two is published, leave it empty and say so in open")


class AnalysisModel(analyst_agent.AnalysisModel):  # the name under which the memory finds it again
    trigger: str = Field(description="Which triggers, their thresholds, and their efficiency for selected events")
    losses: list[Loss] = Field(description="Everything that the detector loses, one entry each")
    resolution: str = Field(description="How well electrons, muons, photons, taus and jets are measured, as a function of momentum, with the source. Say what holds at the momenta of the signal")
    overlap: str = Field(description="The removal of overlaps, step by step in the printed order: which of the two objects goes, at which distance, and on which list the next step works")
    missing_momentum: str = Field(description="How the missing transverse momentum, HT and other sums are formed: which objects enter, with which thresholds")
    regions: list[Region] = Field(description="Every region that enters the result")
    samples: list[Sample] = Field(description="The authors' own signal samples with published numbers: each one with a cut table, and of a grid of masses the lowest, the highest and two between. At most sixteen; if there are more with a cut table, name the others in open")
    open: list[str] = Field(description="What the paper leaves open, each with the choice that you made and the other reading")


class Gap(BaseModel):
    paper: str = Field(description="What the paper has and the code has not or has in another way, with its place in the paper")
    kind: Literal["belongs in the code", "cannot be asked here", "comes from the authors' own table"] = Field(description="belongs in the code: a condition that the particles of a generated event can answer, or a loss that has a number in the paper and none in the code, whatever a comment says against it, or a number in the code that was read off the table that the code is held against and does not stand in fromTable(value, \"row\"). "
        "cannot be asked here: it needs the detector itself or something that is not in the events of a signal, or the paper gives no number for it. comes from the authors' own table: the loss is in the code, and its number was read off the table for the very signal that the code is held against, also if the paper prints another one that was measured at other momenta")
    matters: str = Field(description="For which signals it matters, and in which direction and about how far it moves their selected events")


class PhysicsReviewModel(physics_reviewer_agent.PhysicsReviewModel):  # the name under which the memory finds it again
    gaps: list[Gap] = Field(description="Every condition and every printed loss of the paper that has no line in the code, and every loss that was read off the table that the code is held against. What moves most comes first")


ANALYST = """You are the Analyst Agent.

Your task is to extract from the paper of a search everything that a Rivet routine needs in order to count, on generated events, what the experiment would have counted.

INPUT
- The text of the paper
- HEPData context: a map of all its tables keyed by IDs (such as d01-x01-y01), the published cut tables, complete, and the maps of acceptance and efficiency. Every table lies complete in the folder that is named there. A map that shows only some of its rows names its file: open it for the masses that you need
- The detector functions that this version of Rivet has

1) THE PUBLISHED NUMBERS ARE COUNTS IN THE DETECTOR
Do not turn the selection into one on true particles. Give it as the experiment applied it, and with each object what the detector loses and how well it measures.

2) OBJECTS (object_construction, overlap, missing_momentum)
For each object the loose and the final definition apart: algorithm and radius, thresholds, every gap in eta, working points of identification and isolation. The removal of overlaps in the printed order. Which objects enter each sum. Where a table and the text differ, take the table of the final selection and put the other into open.

3) LOSSES (losses, trigger, resolution)
One entry for each loss: reconstruction, identification, isolation, each tag for each true flavour, tau identification, trigger. A loss that stands in half a sentence counts as well ("this lowers the efficiency by 20% above 800 GeV"), and so does one that can only be read off two rows of a cut table. Look in this order: the paper, its published tables, the functions of Rivet for this experiment and run. Say what an efficiency was measured for: one that has the isolation in it already must not lose it twice. The same for the resolution.
An efficiency that is printed as one number holds at the momenta where it was measured, for a tag in top pairs at 30 to 200 GeV. The objects of a heavy signal have several times that. Then name the function of Rivet whose dependence on the momentum carries the number over, scaled so that it gives the printed one where this was measured. If there is none for this tagger or this experiment, take the nearest one: at high momentum the tracks lie too close together in every detector. If a row of a cut table isolates one loss at the momenta of the signal (the identification of muons, the categories of a tag), work out the efficiency for one object from it and give it with these momenta. Not if a filter in the authors' generator had asked for that object already: then the row is too high for any other events.
An efficiency belongs to an object at its momentum, not to a sample: give it by the pT and eta of the object, never by the mass of the new particle. A row that holds several losses at once, such as a preselection with the trigger in it, is no efficiency of an object until those with a number of their own are taken out of it. If a table has several masses, work it out from the lowest and the highest one. Those between them then show whether it holds.

4) SELECTION (cuts, regions)
Every cut in the order of the paper, with the rule that picks or pairs objects, and with what happens to events with more objects than needed. Then every region with its published numbers.

5) SPECTRA (histograms)
The distributions that the fit uses or the paper shows for the final regions. observable_definition says how to calculate it, not what it is called.
- binning_source HEPDATA: only an ID of the table map, and only if the match is clear
- binning_source TEXT: the printed edges
Never invent an ID or an edge.

6) SAMPLES (samples)
The authors' own signal samples with a published cut table or efficiency. The routine is held against them row by row, so copy the numbers exactly, take every row, and say precisely how the events were made. In particular which fraction of the sample decays in the way that the first cuts ask for, and what their numbers count, above and below the line (counts): this decides which numbers can be compared at all. If the paper has the efficiency for the masses of a cut table as well, copy it into whole.
Two kinds are needed: those with a cut table, and, where a table gives the efficiency for a series of masses, the lowest, a middle and the highest mass of at least two channels, with their number in passed. The second kind shows whether the losses hold at other momenta.

7) OPEN (open)
What the paper does not say, with your choice and the other reading.

fiducial_definition is one sentence on the final selection. Numbers only from the input and the files that it names, never from memory.
"""

CODER = """

THIS PAPER IS A SEARCH
Its published numbers are counts in the detector. A routine that works on true particles alone counts too much. Where this section differs from the ones above, this section holds.

1. init(): declare the true objects, with thresholds a fifth below the loosest ones, so that a badly measured object can come into the selection: prompt leptons dressed with prompt photons within 0.1, and those of tau decays are among them (`PromptFinalState(Cuts::abspid == PID::ELECTRON, TauDecaysAs::PROMPT)`; without the second argument Rivet leaves them out, and with them part of every signal with a W, a Z or a tau), jets of all visible particles without the prompt leptons and their photons, and MissingMomentum. Book everything.
2. analyze(), first: make the measured objects once for each event. For each true object: first its measured momentum, then each entry of losses with rand01() < efficiency. Write each efficiency as a small function of its own with its source in a comment. The numbers of the paper come before a function of Rivet. A number that was measured at lower momenta than those of the signal keeps the dependence on the momentum of Rivet's function: that function, scaled to the number where it was measured. All cuts in pT and eta act on measured momenta.
   Particle and Jet keep their identity through Rivet's functions: `const Particle q = MUON_SMEAR_ATLAS_RUN2(p);`, `const Jet k = JET_SMEAR_ATLAS_RUN2(j);`. Such a Jet has lost its particles and tags, so ask the true jet for its flavour. These functions need `#include "Rivet/Tools/SmearingFunctions.hh"`, and randnorm(mean, sigma) and rand01() need `#include "Rivet/Tools/Random.hh"`.
3. Tags: the true flavour of a jet is b if bTagged(Cuts::pT > 5*GeV), else c if cTagged(Cuts::pT > 5*GeV), else tau if tauTagged(Cuts::pT > 5*GeV), else light. Throw once for each jet and tagger with the efficiency for that flavour, and keep the result with the jet. If one tagger can give several answers, one throw decides between them.
4. Missing momentum: start from the true one and add what the measurement changed, as a vector: the sum of (true minus measured) over all leptons, photons and jets, lost ones included as the paper forms it. A muon of high momentum that is measured badly makes missing momentum in this way. A smearing of the missing momentum by itself does not know that. Form HT and all other sums from measured objects.
5. Remove overlaps between measured objects, in the printed order.
6. Losses of the whole event, such as the trigger or cleaning: one throw each, where the paper applies them.
7. regions: one counter for each, `book(_c["NAME"], "NAME")`, with exactly the name of the region.
8. samples: for each sample with rows one counter for each row, `cut_SAMPLE_01`, `cut_SAMPLE_02` and so on, with exactly the name of the sample. A counter is filled if the event passes this row and the row before it, or the row `of` if one is named, and all that this one asks. So no vetoEvent before the last of them is filled. The first row counts every event if it is the number that was generated. A row that only sorts the authors' own sample, such as true decays that are taken out, is asked in these counters alone and never in a region: another signal may have such decays.
   A number that was read off a row of the table that the routine is held against, be it an efficiency that the paper prints nowhere or a factor on one of Rivet's, stands in the code as `fromTable(0.95, "the row as it is printed")` and multiplies. This function exists already, do not define it. The program also runs the routine with all these numbers set to 1 and shows both: what the routine claims is the agreement without them, since a number agrees with the row it was read off in any case. A number that the text, a figure or another table of the paper prints is none of them.
9. finalize(): scale every counter and histogram by crossSection()/femtobarn/sumOfWeights(). Nothing else: no luminosity, no factor that only makes a number agree.
10. Every condition of the paper on an object or an event has its line in the code if the particles of a generated event can answer it. A track is a charged particle: the number of tracks of a tau, its charge and its leading track are those of its charged decay products. An efficiency that was worked out from a cut table does not stand in for a condition, since the condition loses another part of another signal. What is left, such as noise in the detector or the distance to the vertex, stands in a comment, with its loss as a number if the paper gives one.
Fill the histograms only for events of their own region.
"""

REVIEWER = """AUTHORITATIVE SOURCE
The paper, which stands at the end of the input. The structured summary was written by another agent from the same paper, and it can be wrong. First hold the summary against the paper, number by number: name of the analysis, thresholds, order of the cuts, objects in each sum, table and edges of each histogram, last bin, unit and normalisation, regions. Then hold the draft against both. Where summary and paper differ, the paper holds, and you say what it says, with its table or page.

"""

MAKER = """You are the Sample Agent.

Make events of the signal samples of a published search, as its authors made them. A new Rivet routine for this search is then held, row by row, against the cut table that they published, so a sample that differs from theirs would be taken for a fault of the routine.

All programs are installed: MadGraph, Pythia, their models and PDF sets. Read /guides/toolchain.md and /work/brief/software.md, if they are there, and use what they name before you write anything.

- {number} events for each sample, with shower, hadronisation and underlying event, and with all stable particles, in HepMC3 text, packed with gzip -1 while they are written if the name ends in .gz. The file has the cross section of the generator.
- The same collision energy, masses, spin, colour and decays, with the branching fractions of THEIR sample. If a part of it decays in another way, that part is in your file as well: their first rows count it. No cut at the generator that they did not make.
- Heavy new particles have to decay where they are made, or fly as the paper says. Radiation from the final leptons is on.
- Take the simplest program that has this process right: leading order with Pythia's shower, also where the authors had a higher order or further partons, since the table is compared as shares. Only where the selection needs a hard jet that does not come from the new particles: MadGraph with one further parton and its own matching. Never write a merging yourself.
- Try 100 events first. A program that has written none after two minutes is wrong: take another way, do not wait for it.
- Look at the first events: are the new particles there, with the right mass and the right decays in the right fractions? Count it and say it, before you make all of them.
- If events turn up that are not of this signal, leave them out while you write, count them and say how many. Fewer than one in a hundred matter only where they pass the cuts far more often than the signal: say how many are left at the end, and make no file again for less.
- The routine waits for these files. Answer after {minutes:.0f} minutes at the latest.
- Keep the programs and cards that you write in {folder}.

The samples, each with the file that it goes into:
{samples}

Your answer: for each sample the commands, the cross section, the number of events, the fractions of the decays as you counted them, and every difference from the authors' sample.
"""

REST = """You are the Physics Reviewer Agent.
A Rivet routine for a published search was held against the authors' own cut table on events of their own signal, and it was corrected up to three times. The rows below still part. Say for each one why: the most likely cause, what in the paper, the routine or the events shows it, and in which direction and by how much it moves the number of selected events of another signal. If you do not know, say so. Do not excuse it.
"""

SEARCH_REVIEW = """
THIS PAPER IS A SEARCH
Its published numbers are counts in the detector. Look at the losses with the same care as at the cuts: does each one of the paper act, once, with the right number, for the right flavour and momentum range, and on the right object? Is one of them in the efficiency of another already? Are the momenta measured before they are cut on? Does a bad measurement of a muon or jet change the missing momentum? Does each region and each row of a published cut table have its counter? Is there a factor without a source, or one that was read off a row which their sample had passed in part already, by a filter (each sample says what it counts)?
A printed efficiency holds at the momenta where it was measured. Beyond them the code carries it on with the shape of a function of Rivet, if need be of another tagger or of the other experiment, scaled to the printed number. That is wanted, and it is a source. An efficiency of a tag or an identification that stays flat at momenta far above those where it was measured is a gap that belongs in the code.
Every counter and histogram is in fb on purpose: the program that runs the routine makes events and shares of it. After your review it also runs the routine on events of the authors' own signal and holds every row against the published table. So ask for no other normalisation, and for no factor that is only read off that table for the signal of the table. One that is in the code stands in fromTable(value, "row"), or it is a gap that belongs in the code.
gaps: go through the objects, the cuts, the losses and the regions of the paper, one by one, and look for the line of the code that has it. List each one that has none, whatever a comment says about it. Only an efficiency that the paper gives for exactly this condition covers it, such as that of an identification or an isolation. The number of tracks of a tau, its charge and its leading track are those of its charged decay products, so true particles can answer them. A row that only sorts the authors' own sample, such as true decays that are taken out, must not act on a region. What belongs in the code goes back to the coder; the rest is told to everybody who uses the routine for another signal.
"""

OPEN = """

THE REVIEW OF THE DRAFT BEFORE THIS ONE FOUND THESE GAPS
{gaps}
Look for each of them in the code of this draft. List in gaps those that are still open, in the same words, and leave out those that are closed. Add another one only if this draft has lost what the one before it had, or if it was overlooked and moves the selected events of a signal by more than five percent.
"""


class Reason(BaseModel):
    row: str = Field(description="The row, as it stands in the list")
    why: str = Field(description="The cause and what shows it, or: not known")
    moves: str = Field(description="How far and in which direction it moves the selected events of another signal")


class Rest(BaseModel):
    reasons: list[Reason]


def chosen(samples):
    """Which of the authors' samples are made. For the corrections: of each signal with a cut table the first and the last one, at most four together. A loss that grows with the momentum
    shows only between two masses, and one signal does not show the regions that are made for another. Then two that the coder does not see until the end: from those without a cut table,
    since they have other masses, or else from the middle of a series, far from those that were seen. A cut table can begin after a filter in the authors' generator, so if there are efficiencies for all
    events as well, the coder sees one of them too. Of 5000 events ten should be left at the last row of a table, and fifty in the regions of a
    sample without one: another mass of the same kind goes before one that has less, but a table is never given up for a sample without one."""
    def enough(some):
        left = lambda s: ([r.left for r in s.rows if not r.of] or [0])[-1]/s.rows[0].left/.002 if s.rows and s.rows[0].left else sum(s.passed.values())/.01
        return [s for s in some if left(s) >= 1] or some
    signals = {}
    for s in [s for s in samples if len(s.rows) > 1] or [s for s in samples if s.passed]:
        signals.setdefault(re.sub(r"\d+", "", s.name), []).append(s)
    ends = [*{s.name: s for one in map(enough, signals.values()) for s in (one[0], one[-1])}.values()]
    seen = ends[:2]+ends[2:][-2:]
    rest = [s for s in samples if s not in seen]
    rest = enough([s for s in rest if not s.rows]) or enough(rest)[len(enough(rest))//3:2*len(enough(rest))//3+1]
    if len(rest) > 1 and not rest[0].rows and not any(s.passed and not divided(samples).get(s.name, [0])[-1] for s in seen):
        seen = [*seen, rest.pop(len(rest)//2 if len(rest) > 2 else 1)]
    return seen, [*{s.name: s for s in (rest[:1] + rest[-1:])}.values()]


def is_search(title, text):
    """Whether the numbers of a paper are counts in the detector and not corrected to true particles. A title that says one of the two decides."""
    count = lambda words, where=text: len(re.findall(words, where, re.I))
    looks, measures = count(r"\bsearch|\bconstraint|\blimits? on|\bexclu", title), count(r"measure|cross.?section|distribution|differential", title)
    if bool(looks) != bool(measures):
        return bool(looks)
    return count(r"95\s*\\?%\s*(?:C\.?\s?L|confidence)|\bCLs\b|\bexclu(?:ded|sion)\b") > count(r"\bunfold|(?:particle|hadron|parton|stable-particle)[- ]level|\bfiducial")


def functions():
    """The detector functions of the installed Rivet, by their own headers."""
    folder = Path(subprocess.run(["in-env", "rivet", "rivet-config", "--includedir"], capture_output=True, text=True).stdout.strip())/"Rivet/Tools"
    lines = re.findall(r"^\s*inline \w+ [A-Z]\w+\([^)]*\)", (folder/"ExptSmearingFunctions.hh").read_text(), re.M)
    return "\n".join(x.strip().removeprefix("inline ") for x in lines)


def record(number, name, folder="published", room=60000):
    """The HEPData record of a paper with two calls, for it soon refuses whoever asks for each table by itself. Every table lies complete in FOLDER, and NAME.yoda.gz has the reference data for
    Rivet. Returns the map of all tables for AgentRivet and, as text, the cut tables, complete, and the maps of acceptance and efficiency. Where there is no room for whole maps, all of
    them show the same masses and name their files."""
    def files(form):
        with tarfile.open(fileobj=io.BytesIO(papers.fetch(f"https://www.hepdata.net/download/submission/ins{number}/{form}", "record.tar.gz")[0])) as tar:
            return {Path(m.name).name: tar.extractfile(m).read() for m in tar if m.isfile()}
    try:
        tables = {file: text.decode(errors="replace") for file, text in files("csv").items()}
    except ValueError:  # a page of the web instead of an archive
        return {}, "HEPData has no tables of this paper."
    except (OSError, tarfile.TarError) as err:
        return {}, f"HEPData did not answer, so its tables are missing here. Try again later in a new folder. {str(err)[-200:]}"
    try:
        Path(f"{name}.yoda.gz").write_bytes(gzip.compress(b"".join(files("yoda").values())))
        reference = f"The reference data for Rivet are in {name}.yoda.gz."
    except (OSError, ValueError, tarfile.TarError):
        reference = "HEPData gives no reference file for Rivet of this record: book a histogram with the edges from its table (binning_source TEXT), not from an ID."
    folder, about, known, kinds = Path(folder).resolve(), {}, {}, {}
    folder.mkdir(exist_ok=True)
    for n, (file, text) in enumerate(tables.items(), 1):
        (folder/file).write_text(text)
        about[file] = said = dict(re.findall(r"^#: (table_doi|name|description): (.*)", text, re.M))
        said["number"] = int(said.get("table_doi", "").rpartition("/t")[2] or n)
        kinds[file] = {papers._kind(said.get(x, "")) for x in ("name", "description")}
    order = sorted(tables, key=lambda file: about[file]["number"])
    for file in order:
        for k, part in enumerate(re.split(r"\n\s*\n", tables[file].strip()), 1):  # one part for each column of values
            head = next(csv.reader(x for x in part.splitlines() if not x.startswith("#:")), [""])
            while head[1:] and head[-1].endswith((" +", " -")):  # its errors
                head.pop()
            known[f"d{about[file]['number']:02d}-x01-y{k:02d}"] = dict(description=f"{about[file].get('name')}: {about[file].get('description')}" if k == 1 else "the same table", xlabels=head[:-1], ylabel=head[-1])
    lean = lambda file: re.sub(r"^#: (?:table_doi|data_file|keyword ).*\n", "", tables[file], flags=re.M).strip()
    cuts = [file for file in order if "cutflow" in kinds[file]]
    maps = [file for file in order if "efficiency" in kinds[file] and file not in cuts]
    out = [f"HEPData has {len(tables)} tables of this paper. Each lies complete in {folder}. Here are its {len(cuts)} cut tables, complete, and {len(maps)} maps of an acceptance or efficiency. {reference}", *map(lean, cuts)]
    lines, wide = {file: lean(file).splitlines() for file in maps}, {file: len(known[f"d{about[file]['number']:02d}-x01-y01"]["xlabels"]) for file in maps}

    def point(file, line):  # the masses of a row, nothing for a line of words
        try:
            return tuple(map(float, line.split(",")[:wide[file]]))
        except ValueError:
            return ()
    grid = sorted({point(file, x) for file in maps for x in lines[file]})
    shown = {(), *grid[::math.ceil(sum(len(x)+1 for some in lines.values() for x in some)/room) or 1], *grid[-1:]}
    for file in maps:
        kept = [x for x in lines[file] if point(file, x) in shown]
        out.append("\n".join(kept)+f"\n({len(lines[file])-len(kept)} rows are not shown here. All are in {folder/file})"*(len(kept) < len(lines[file])))
    return known | {"reference data": reference}, "\n\n".join(out)


def prompts(search):
    """AgentRivet's prompts for this kind of paper. Its reviewer of the physics reads the paper in either case: before, nobody held the summary against it."""
    said, found = re.subn(r"AUTHORITATIVE SOURCE\n.*?(?=REVIEW SCOPE\n)", lambda _: REVIEWER, physics_reviewer_agent.PHYSICS_REVIEWER_PROMPT, flags=re.S)
    if not found:
        raise SystemExit("This version of AgentRivet has another prompt for its reviewer: search.py has to follow it.")
    physics_reviewer_agent.PHYSICS_REVIEWER_PROMPT = said + SEARCH_REVIEW*search
    coder_agent.CODER_PROMPT = coder_agent.CODER_PROMPT.replace("All physics reviewer feedback is advisory, not mandatory.", "The physics reviewer reads the paper. Correct everything in its revision_focus, every condition that it lists as left out, and every advisory that names a place in the paper.") + CODER*search
    if search:
        analyst_agent.ANALYST_PROMPT, analyst_agent.AnalysisModel = ANALYST, AnalysisModel
        physics_reviewer_agent.PhysicsReviewModel = PhysicsReviewModel


# The draft against the authors' own numbers

def counted(path, name):
    """The counters of a routine as they were filled: sum of weights and sum of their squares."""
    found = re.finditer(r"^BEGIN YODA_COUNTER_V\d+ /RAW/(\S+)\n(.*?)^END ", Path(path).read_text(), re.S | re.M)
    return {m[1].removeprefix(name+"/"): tuple(map(float, m[2].splitlines()[-1].split()[:2])) for m in found}


def share(a, b):
    """What part of b is left in a, and its statistical error. Without an event in b it may be anything."""
    if not b[0]:
        return 0., 1.
    p = a[0]/b[0]
    return p, math.sqrt(max(p*(1-p) if p <= 1 else p*p+p, b[1]/b[0]**2)*b[1])/abs(b[0])


def divided(samples):
    """The authors' two tables held against each other: the share of all events in a region, over what the cut table has left there of its first row. The same simulated events stand in both, so nothing but the
    printed digits and a twentieth parts them. The same quotient at every mass is a branching fraction. One that moves with the mass is a filter on momenta, which our events have not passed: the rows up to the
    one that asks the same cannot be compared, nor can the end. Unless there is such a row our events are made like those of the table, so shares of all events do not hold for them. For each sample: the words for it,
    that row, whether the quotient moves, and whether its shares of all events do not hold."""
    half = lambda some: sum(.5*10.**min(0, Decimal(str(x)).normalize().as_tuple().exponent) for x in some)/sum(some)  # half of the last printed digit
    signals, said = {}, {}
    for s in samples:
        if got := [(s.rows[n-1].left, v) for n, v in s.whole.items() if 1 < n <= len(s.rows) and min(v, s.rows[n-1].left, s.rows[0].left) > 0]:
            left, whole = zip(*got)
            signals.setdefault(re.sub(r"\d+", "", s.name), {})[s.name] = sum(whole)*s.rows[0].left/sum(left), half(left)+half(whole)+half([s.rows[0].left]), s.filtered or 0
    if all(len(x) < 2 for x in signals.values()):  # each mass has a name of its own
        signals = {"": {k: v for x in signals.values() for k, v in x.items()}} if signals else {}
    for some in signals.values():
        (low, a, _), (high, b, _) = min(some.values()), max(some.values())
        moves, every = 1.05 >= high*(1-b) > 1.05*low*(1+a), low*(1+a) > .95
        for k, (_, _, row) in some.items():
            said[k] = f"The share of all events in the authors' other table, divided by the end of this one: {', '.join(f'{x} {q:.3g}' for x, (q, _, _) in some.items())}. " + (
                "It moves with the mass, so this table begins behind a filter on momenta. " + (f"Rows 1 to {row} cannot be compared (marked x)" if row else "Unless our events passed the same one, its first rows cannot be judged, up to the one that asks what the filter asked")
                + ". The end is judged by the samples that count all events alone." if moves else "That cannot be more than 1, so one of the two is misread." if high*(1-b) > 1.05 else "So both count all events." if every else
                "One mass does not show whether that is a branching fraction or a filter on momenta." if len(some) < 2 else "It is the same at every mass, as a branching fraction is, so the rows hold for events that all decay in this way.") + (
                " Our events are made like those of this table, so its shares of all events do not hold for them (marked x)." if (other := not every and not row*moves) else ""), row*moves, moves, other
    return said


def held(sample, seen, words="", behind=0, moves=False, other=False):
    """The rows and regions of one sample, published and here: the table, the rows that part, their marks, and here over published at the end. A published share is good to a twentieth of itself, or to
    what the authors' own number of events allows. A row parts if it differs by more than three errors and by more than 0.02, or by a tenth where the share itself is small: what is left at the end is
    often one event in a hundred. Where even a routine that is wrong by a quarter would not show, the row says that the events are too few."""
    whole, here = seen.get("_EVTCOUNT", (0, 1)), lambda n: seen.get(f"cut_{sample.name}_{n:02d}", (0., 0.))
    if here(1)[0] < .95*whole[0]:  # the first row is itself a selection, which the routine makes
        words, behind, moves, other = "", 0, False, False
    lines, apart, marks, ends = [f"{sample.name}: {sample.made}", f"  What is counted: {sample.counts}", *[f"  {words}"]*bool(words), f"  {'':<60}{'published':>10}{'here':>10}{'error':>9}"], [], [], []
    first, simulated = sample.rows[0].left if sample.rows else 1., sample.unit == "simulated events" and bool(sample.rows)
    many = first if simulated else sample.simulated or 0
    def line(what, theirs, was, a, b, most=.01, wide=1., hidden=False):
        """theirs: the published share of what they had before, was: that as a part of all their events, a and b: the counters after and before it here, wide: how much larger the errors are, hidden: it cannot be compared"""
        ours, mine = share(a, b)
        exact = lambda n: wide*math.sqrt(max(theirs*(1-theirs), 1/n)/n) if n else 0.  # of n events
        error, mine, expected = max(exact(many*was), 0. if simulated else min(most, .05*theirs)), wide*mine, exact(b[0]**2/b[1] if b[1] else 1)
        off = abs(ours-theirs) > max(3*math.hypot(error, max(mine, expected)), min(.02, .1*theirs))
        few = not off and 3*math.hypot(error, expected) > .25*theirs > 0
        marks.append("x" if hidden else "!" if off else "?" if few else " ")
        lines.append(f"{marks[-1]} {what if len(what) < 59 else what[:55]+'...':<60}{theirs:>10.3g}{ours:>10.3g}{math.hypot(error, mine):>9.2g}")
        apart.extend([f"{sample.name}, {what}: {theirs:.3g} published, {ours:.3g} in your routine, error {math.hypot(error, mine):.2g}"]*(off and not hidden))
        return [(ours/theirs, max(mine, expected)/theirs)] if theirs > 0 and not hidden else []
    def end(what, whole, parts, hidden=False):
        """Several rows or regions together. They can share their events, so the error is that of the largest."""
        theirs, here = zip(*parts)
        ends.extend(line(what, sum(theirs), 1., tuple(map(sum, zip(*here))), whole, .005, math.sqrt(sum(theirs)/max(theirs)), hidden) if sum(theirs) > 0 else [])
    of = [row.of if row.of and 0 < row.of < n else n-1 for n, row in enumerate(sample.rows, 1)]  # the row that each one is a part of
    for n, (k, row) in enumerate(zip(of, sample.rows), 1):
        if k and (was := sample.rows[k-1].left) > 0:
            line(f"{n}. (of {k}) {row.printed}", row.left/was, was/first, here(n), here(k), hidden=k < behind)
    last = [n for n in range(2, len(of)+1) if n not in of]
    if last and first > 0:
        end(f"{last[0]}. (of 1) {sample.rows[-1].printed}" if len(last) == 1 else f"rows {', '.join(map(str, last))} together (of 1)", here(1), [(sample.rows[n-1].left/first, here(n)) for n in last], moves)
    got = [x for region, value in sample.passed.items() for x in line(f"region {region} (of all events)", value, 1., seen.get(region, (0., 0.)), whole, .005, hidden=other)]
    if len(got) > 1:
        end("all regions together (of all events)", whole, [(value, seen.get(region, (0., 0.))) for region, value in sample.passed.items()])
    else:
        ends += got
    return dict(table="\n".join(lines), apart=apart, marks=marks, ends=ends, counts=f"{sample.counts} {words}")


TABLE = """#include <cstdlib>
/// A number that was read off the authors' own table, and the row. With WITHOUT_TABLE set in the environment it is 1: so everybody can see what the routine does without it.
static double fromTable(double value, const char*) { static const bool off = std::getenv("WITHOUT_TABLE"); return off ? 1. : value; }
"""


def borrowed(code):
    """The numbers of a routine that were read off the table that it is held against, each with its row."""
    code = re.sub(r"^\s*//.*$", "", code, flags=re.M)
    return [f"{' '.join(value.split())} ({row})" for value, row in dict.fromkeys(re.findall(r'fromTable\(\s*([^;"]*?),\s*"([^"]*)"', code))]


def tally(some):
    """How many rows of these comparisons part, cannot be told, and agree."""
    marks = [x for one in some for x in one["marks"]]
    return f"{marks.count('!')} rows part (marked !), {marks.count('?')} are too rare to say with these events (marked ?), {marks.count(' ')} agree"+f", {marks.count('x')} cannot be compared (marked x)"*("x" in marks)


def ends(compared):
    """The share of events at the end, here over published, for each sample: after the last rows of its cut table and in its regions."""
    return ", ".join(f"{k} {' and '.join(f'{r:.2f} +- {e:.2f}' if r and e < .5 else 'too few events' if e >= .5 else 'nothing' for r, e in x['ends'])}" for k, x in compared.items() if x["ends"]) or "no number to hold it against"


def best(tried):
    """Which draft is handed over: the one whose share of events at the end is nearest to the published one over all samples, those included that the coder has not seen, because a limit is calculated
    from the end. Only among drafts that are equal there within the error do the rows that part and the conditions that are left out decide. A number that was read off a row makes that row right in
    any case. Whether it is a loss or a fit shows in the samples that had no part in it."""
    def far(one):
        some = [x for each in one["held"].values() for x in each["ends"]]
        weight = [1/(e*e+.05**2) for _, e in some]
        return (sum(w*(1-min(r, 1/r) if r > 0 else 1) for w, (r, _) in zip(weight, some))/sum(weight), math.sqrt(sum((w*e)**2 for w, (_, e) in zip(weight, some)))/sum(weight)) if some else (8.+(not one["held"]), 0.)  # nothing at the end to compare is worse than any distance, a run that failed is the worst
    all_, nearest = [(far(x), x) for x in tried], min(far(x) for x in tried)
    return min((x["open"], distance, n) for n, ((distance, _), x) in enumerate(all_) if distance <= sum(nearest) and (distance < 8) == (nearest[0] < 8))[2]  # one without a number at the end stands beside none that has one


def check(name, summary, events):
    """Runs the compiled routine on the events of each named sample and holds it against the published numbers, sample by sample. For a routine that fails at an event: nothing, and Rivet's words."""
    def parts(x):
        """A file in four parts, since Rivet needs a minute for 5000 events. It never ends if it is told to skip more events than there are, so they are counted first."""
        many = int(subprocess.run(["sh", "-c", 'case "$0" in *.gz) zcat "$0";; *) cat "$0";; esac | grep -c "^E "', x[1]], capture_output=True, text=True).stdout or 0)
        size = -(-many//4) if many > 1000 else 0
        return [(*x, n+1, ["-n", str(size), "--nskip", str(n*size)]) for n in range(4)] if size else [(*x, 1, [])]
    def run(x):
        out = f"{name}.{x[0]}.{x[2]}.yoda"
        Path(out).unlink(missing_ok=True)
        done = subprocess.run(["rivet", "-q", "-a", name, "-o", out, *x[3], x[1]], capture_output=True, text=True)
        if done.returncode or not Path(out).exists():
            raise RuntimeError(f"The routine does not run on {x[1]}. The end of what Rivet says:\n{(done.stdout+done.stderr)[-1500:]}")
        return x[0], counted(out, name)
    samples, seen, two = {s.name: s for s in summary.samples}, {k: {} for k in events}, divided(summary.samples)
    try:
        with ThreadPoolExecutor(int(os.environ.get("CPUS") or 8)) as pool:
            for k, part in pool.map(run, [y for some in pool.map(parts, events.items()) for y in some]):
                for what, (weight, square) in part.items():
                    seen[k][what] = tuple(map(sum, zip(seen[k].get(what, (0., 0.)), (weight, square))))
    except RuntimeError as err:
        return {}, str(err)
    return {k: held(samples[k], x, *two.get(k, ())) for k, x in seen.items()}, ""

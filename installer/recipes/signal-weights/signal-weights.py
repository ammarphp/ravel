#!/usr/bin/env python3
"""signal-weights FILE.toml: one event sample, then weights for a wide or interfering state of any mass, width and sign.

The squared amplitude with a new state is |B + g P S|^2 = |B|^2 + g^2 |P|^2 |S|^2 + 2 g Re(P S B*), with its propagator P = 1/(m^2 - M^2 + iMW).
MadGraph's stand-alone code gives the square at every event for four parameter cards that differ in the state's mass and width only. They fix
|B|^2, |S|^2 and S B*, and with them the weights for every M, W and strength g, for any model, spin and parity that MadGraph can compute.
The background and the new state must both need a loop, or both none. An example of FILE.toml, for two gluons into Z pairs:

events = "Events/run_01/unweighted_events.lhe.gz"  # one MadGraph process: the background itself, or a quicker one with the same particles, whose
                                                   # own amplitude is divided out. It must reach every mass and angle that you need
output = "weighted.lhe.gz"                         # for the shower: the same events with the weights
model = "loop_sm"                                  # a name, or the path of a model with loops
process = "g g > z z"                              # with everything that interferes: orders and "/ x" for left-out particles as in MadGraph
loop = true                                        # the lowest order needs a loop
state = 25                                         # PDG code whose propagator carries the new state, with its couplings from the model
set = []                                           # changes of the parameter card, such as "yukawa 6 172.5". The masses, widths and couplings of the
                                                   # Standard Model come from the sample's card, so set them there
light = [125.0, 0.00407]                           # mass and width of a known state with the same couplings that stays in the background; or leave out
masses = [300, 400, 600]                           # GeV
widths = [0.01, 0.1, 0.4]                          # shares of the mass
running = false                                    # true: the width grows with the square of the event's mass

Two more states, with HiggsCharacterisation models of the library. A pseudoscalar that couples to the top quark and to Z pairs (kAzz/Lambda = 0.004/GeV):
model HC_NLO_X0_UFO, process "g g > z z QNP=1", state 25, set = ["frblock 2 0", "frblock 5 1", "frblock 17 4"]. Spin 1 from quarks, coupled to Z pairs with
the epsilon tensor: model HC_UFO, process "u u~ > e+ e- mu+ mu- / x0 x2", loop = false, state 5000001, set = ["frblock 26 1", "frblock 27 0", "frblock 28 0",
"frblock 29 0", "frblock 36 0", "frblock 37 0.3"] (quarks 26 and 27, leptons 28 and 29, Z pairs with CP broken 36, kept 37).
A quicker sample for two gluons into four leptons is HC_UFO's scalar, "g g > x0 > e+ e- mu+ mu-", with contact couplings to gluons and to pairs of Z and
photon (frblock 3 0, 8 0, 10 40, 12 20, 16 1), mass 170 and width 60: 100000 events in a minute on 32 processors, where one of MadGraph's own loop events
costs 10 seconds of one. The mass and the width of such a state decide where its events lie.

Weights in the output, all at strength g = 1: the event's own weight is the background with the light state, S_M400_W40 the new state alone and
I_M400_W40 its interference with all of that. A strength g gives background + g^2 S + g I; the other sign of the coupling is g < 0. Histograms of the
three can be added like this after the shower and the selection; Pythia and Rivet call the weights AUX_S_M400_W40 and AUX_I_M400_W40. No correction
for higher orders is in them. Not covered: a state that a loop makes beside a background that needs none, such as two gluons into a pair of quarks.
The program compares one point with MadGraph's direct answer and stops if they differ. Rates, effective numbers of
events and that comparison go into output + ".json".
"""
import collections, concurrent.futures as cf, gzip, itertools, json, os, re, shutil, subprocess, sys, tempfile, tomllib
from pathlib import Path
import numpy as np

NAMES = dict(zip("g a z w+ w- h d d~ u u~ s s~ c c~ b b~ t t~ e- e+ mu- mu+ ta- ta+ ve ve~ vm vm~ vt vt~".split(),
                 (21, 22, 23, 24, -24, 25, 1, -1, 2, -2, 3, -3, 4, -4, 5, -5, 6, -6, 11, -11, 13, -13, 15, -15, 12, -12, 14, -14, 16, -16)))
CODES, CPUS = {v: k for k, v in NAMES.items()}, int(os.environ.get("CPUS") or len(os.sched_getaffinity(0)))
WORK = Path(sys.argv[-1]).with_suffix(".work").resolve()
# reads points (energy and momentum of every particle in the order of the process) and writes the square for each
MAIN = """      PROGRAM POINTS
      IMPLICIT NONE
      INTEGER N, IOS, RET, D, K
      PARAMETER (N={n})
      REAL*8 P(0:3,N), Q(4*N), ANS
      REAL*8, ALLOCATABLE :: M(:,:), ACC(:)
      CHARACTER*512 A, B, C
      CALL GETARG(1,A)
      CALL GETARG(2,B)
      CALL GETARG(3,C)
      CALL SETPARA(C)
{start}
      OPEN(11,FILE=TRIM(A),FORM='UNFORMATTED',ACCESS='STREAM',STATUS='OLD')
      OPEN(12,FILE=TRIM(B),FORM='UNFORMATTED',ACCESS='STREAM',STATUS='REPLACE')
 10   READ(11,IOSTAT=IOS) Q
      IF (IOS.NE.0) GOTO 20
      P=RESHAPE(Q,(/4,N/))
{call}
      WRITE(12) ANS
      GOTO 10
 20   CLOSE(12)
      END
"""
TREE = dict(start="", call="      CALL SMATRIX(P,ANS)")
LOOP = dict(start="""      CALL ML5_0_GET_ANSWER_DIMENSION(D)
      ALLOCATE(M(0:3,0:D))
      CALL ML5_0_GET_NSQSO_LOOP(D)
      ALLOCATE(ACC(0:D))
      K=0""", call="""      DO K=K,4  ! MadLoop looks for the helicities that vanish in its first calls: the first point is done again
        CALL ML5_0_SLOOPMATRIX_THRES(P,M,-1.0D0,ACC,RET)
      ENDDO
      K=4
      ANS=M(1,0)
      IF (RET/100.EQ.4) ANS=0D0/(ANS-ANS)""")  # unstable even in quadruple precision: not a number


def run(command, log, cwd=None):
    with open(WORK/log, "w") as f:
        if subprocess.run(command, cwd=cwd or WORK, stdin=subprocess.DEVNULL, stdout=f, stderr=subprocess.STDOUT).returncode:
            sys.exit(f"{command[0]} failed. The end of {WORK/log}:\n" + "\n".join(Path(WORK/log).read_text(errors="replace").splitlines()[-15:]))


class Amplitude:
    """The squared amplitude of one process, summed over spins and colours, from MadGraph's stand-alone code."""

    def __init__(self, name, model, process, n, loop, card, own, changes=()):
        print(f"{name}: import model {model}; generate {process}{' [virt=QCD]' if loop else ''}", flush=True)
        self.name, out = name, WORK/name
        shutil.rmtree(out, ignore_errors=True)
        (WORK/f"{name}.mg5").write_text(f"import model {model}\ngenerate {process}{' [virt=QCD]' if loop else ''}\noutput standalone {out} -f\n")
        run(["mg5_aMC", f"{name}.mg5"], f"{name}.log")
        folders = [p for p in (out/"SubProcesses").glob("P*") if p.is_dir()] if out.is_dir() else []
        if len(folders) != 1:
            sys.exit(f"{process}: MadGraph wrote {len(folders)} processes instead of one. See {WORK/name}.log")
        if loop and (folders[0]/"born_matrix.f").exists():
            sys.exit(f"{process}: the background needs no loop. A state that a loop makes beside such a background is not covered by this program")
        self.folder, self.cards = folders[0], out/"Cards"
        for f in out.rglob("MadLoopParams.dat"):  # helicities that mirror each other stay apart: a pseudoscalar changes one against the other
            f.write_text(re.sub(r"(#HelicityFilterLevel\n)\d", r"\g<1>1", f.read_text()))
        (self.folder/"check_sa.f").write_text(MAIN.format(n=n, **(LOOP if loop else TREE)))
        run(["in-env", "madgraph-3.7", "make", "check"], f"{name}.make.log", self.folder)
        self.base = card if own else (self.cards/"param_card.dat").read_text()  # the card of the sample, if the sample was made with this model
        for entry in [("sminputs", 1), ("sminputs", 2), ("sminputs", 3), *itertools.product(("mass", "decay"), (5, 6, 15, 23, 24)), ("yukawa", 5), ("yukawa", 6)]:
            if not own and (known := value(card, *entry)) and value(self.base, *entry):  # another model comes with other values for the Standard Model
                self.base = put(self.base, *entry, known)
        for line in changes:
            self.base = put(self.base, *line.split())

    def __call__(self, points, *changes):
        """The square at every point with these changes of the parameter card, on all processors."""
        text = self.base
        for c in changes:
            text = put(text, *c)
        card = Path(tempfile.mkstemp(".dat", "", self.cards)[1])
        card.write_text(text)
        if not any((self.folder/"../MadLoop5_resources").glob("*HelFilter.dat")):
            self.some(card, points[:3])  # MadLoop finds out once which helicities vanish and writes that down
        with cf.ThreadPoolExecutor(CPUS) as pool:
            return np.concatenate(list(pool.map(lambda q: self.some(card, q), np.array_split(points, max(1, min(len(points)//20, 4*CPUS))))))

    def some(self, card, points):
        with tempfile.TemporaryDirectory() as d:
            points.astype("<f8").tofile(f"{d}/in")
            r = subprocess.run(["./check", f"{d}/in", f"{d}/out", f"../../Cards/{card.name}"], cwd=self.folder, capture_output=True, text=True)
            if r.returncode or len(answer := np.fromfile(f"{d}/out", "<f8")) != len(points):
                sys.exit(f"{self.name} stopped:\n{r.stdout[-800:]}{r.stderr[-800:]}")
        return answer


def find(card, block, *code):
    """The line numbers of an entry of a parameter card: find(card, "mass", 25), find(card, "decay", 25)."""
    now, code = "", [*map(str, code)]
    for i, line in enumerate(card.split("\n")):
        w = line.split("#")[0].split()
        if w[:1] and w[0].lower() == "block":
            now = w[1].lower()
        elif w[:1] and w[0].lower() == "decay":
            now = ""
            if block.lower() == "decay" and w[1:2] == code:
                yield i
        elif w and now == block.lower() and w[:-1] == code:
            yield i


def value(card, block, *code):
    """An entry of a parameter card, or 0 if it is not there."""
    return next((float(card.split("\n")[i].split("#")[0].split()[-1]) for i in find(card, block, *code)), 0.)


def put(card, block, *rest):
    """A parameter card with one entry changed: put(card, "mass", 25, 400.0)."""
    *code, number = rest
    if len(at := [*find(card, block, *code)]) != 1:
        sys.exit(f"the parameter card has {len(at)} entries {block} {' '.join(map(str, code))}")
    lines = card.split("\n")
    lines[at[0]] = " ".join(["DECAY" if block.lower() == "decay" else " ", *map(str, code), f"{float(number):.12e}"])
    return "\n".join(lines)


def read(path):
    """(header, events, end): of every event its own lines, the codes of the particles that come in and go out, and their momenta in the rest frame."""
    text = (gzip.open if str(path).endswith("gz") else open)(path, "rt").read()
    head, *blocks = re.split(r"<event\b[^>]*>\n?", text)
    events = []
    for b in blocks:
        lines = b.split("</event>")[0].strip("\n").split("\n")
        first = lines[0].split()
        rows = [x.split() for x in lines[1:1+int(first[0])]]
        ins, outs = ([(int(r[0]), [float(r[k]) for k in (9, 6, 7, 8)]) for r in rows if r[1] == s] for s in ("-1", "1"))
        events.append((record(lines[0].split(), rows), sorted(ins, key=lambda x: -x[0]), sorted(outs, key=lambda x: -x[0])))
    return head, events


def record(first, rows):
    """The lines of one event for the shower: of the particles in between only W, Z and top stay, and no helicity, as both were drawn for the other amplitude."""
    keep = [i for i, r in enumerate(rows, 1) if r[1] != "2" or abs(int(r[0])) in (6, 23, 24)]
    new = {i: k for k, i in enumerate(keep, 1)}
    rows = [[*r[:2], *(map(str, (new[int(r[2])], new[int(r[3])])) if int(r[2]) in new and int(r[3]) in new else ("0", "0") if r[1] == "-1" else ("1", "2")), *r[4:12], "9."]
            for r in (rows[i-1] for i in keep)]
    return [str(len(rows)), *first[1:]], rows


def explicit(process, ins, outs):
    """The process with the particles of the events in the place of labels such as p or l+."""
    a, *middle, b = re.sub(r"\[.*?\]", "", process).split(">")
    names = lambda codes: " ".join(CODES.get(c, str(c)) for c in codes)
    return " > ".join([names(ins), *(m.strip() for m in middle), " ".join([names(outs), *b.split()[len(outs):]])])


def main(path):
    c = tomllib.loads(Path(path).read_text())
    WORK.mkdir(exist_ok=True)
    head, events = read(c["events"])
    made = [x.strip() for x in re.sub(r"\\\n", "", re.search(r"<MG5ProcCard>(.*?)</MG5ProcCard>", head, re.S)[1]).splitlines()]  # long lines are broken with a backslash
    generate = [x.split(None, 1)[1] for x in made if x.startswith(("generate ", "add process "))]
    if len(generate) != 1 or "," in generate[0]+c["process"]:
        sys.exit(f"The sample must come from one generate line without a decay chain: all final particles in one process, as in g g > e+ e- mu+ mu-. It has {generate}")
    if "signal_weights" in head:
        sys.exit("These events have weights of this program already. Start from the sample that MadGraph wrote")
    model = ([x.split()[2] for x in made if x.startswith("import model ")] or ["sm"])[-1]
    slha = re.search(r"<slha>(.*?)</slha>", head, re.S)[1]
    groups = collections.defaultdict(list)
    for i, (_, ins, outs) in enumerate(events):
        groups[tuple(x[0] for x in ins), tuple(x[0] for x in outs)].append(i)
    n = len(events)
    own, shape, alpha, w = np.zeros(n), np.zeros((n, 4)), np.array([float(e[0][0][5]) for e in events]), np.array([float(e[0][0][2]) for e in events])
    s, worst, state = np.zeros(n), 0, c["state"]
    P = lambda s, M, W: 1/(s-M*M+1j*(s*W/M if c.get("running") else M*W))
    points = list(itertools.product(c["masses"], c["widths"]))
    print("from the sample's card:", ", ".join(f"{k} {value(slha, *v):g}" for k, v in {"1/alpha": ("sminputs", 1), "G_F": ("sminputs", 2), "alpha_s": ("sminputs", 3),
          "Z mass": ("mass", 23), "width": ("decay", 23), "top mass": ("mass", 6)}.items()))
    for k, ((ins, outs), which) in enumerate(groups.items()):
        p = np.array([[x[1] for x in events[i][1]+events[i][2]] for i in which])
        total = p[:, :2].sum(1)
        beta = total[:, 3]/total[:, 0]  # both partons fly along z
        gamma = 1/np.sqrt(1-beta**2)
        p[:, :, 0], p[:, :, 3] = gamma[:, None]*(p[:, :, 0]-beta[:, None]*p[:, :, 3]), gamma[:, None]*(p[:, :, 3]-beta[:, None]*p[:, :, 0])
        q = p[:, :2, 0].sum(1)**2
        new = Amplitude(f"new{k}", c["model"], explicit(c["process"], ins, outs), p.shape[1], c["loop"], slha, c["model"] == model, c.get("set", []))
        old = Amplitude(f"old{k}", model, explicit(generate[0], ins, outs), p.shape[1], "[" in generate[0], slha, True)
        low, high = np.sqrt([q.min(), q.max()])
        mid = np.sqrt(low*high)
        cards = [(low/2, 0.), (2*high, 0.), (mid, high**2/mid), (1000*high, 0.)]  # P positive, negative, mostly imaginary, next to nothing
        square = np.array([new(p, ("mass", state, M), ("decay", state, W)) for M, W in cards])
        x = np.array([q/(q-M*M+1j*M*W) for M, W in cards])
        shape[which] = part = np.linalg.solve(np.stack([np.ones_like(x.real), abs(x)**2, 2*x.real, -2*x.imag], -1).swapaxes(0, 1), square.T[:, :, None])[:, :, 0]
        own[which], s[which] = old(p), q
        # MadGraph's direct answer at one point against the four parts
        M, W = points[len(points)//2][0], points[len(points)//2][0]*points[len(points)//2][1]
        few = np.unique(np.linspace(0, len(q)-1, 200).astype(int))
        y = q[few]/(q[few]-M*M+1j*M*W)
        direct, sums = new(p[few], ("mass", state, M), ("decay", state, W)), (part[few]*np.stack([y.real**0, abs(y)**2, 2*y.real, -2*y.imag], -1)).sum(1)
        worst = max(worst, abs(sums/direct-1).max())
        # the strong coupling of the event counts where the two amplitudes hold different powers of it
        power = [np.log2(a(p[:1], ("sminputs", 3, .2))/a(p[:1], ("sminputs", 3, .1)))[0] for a in (new, old)]
        own[which] *= (alpha[which]/value(old.base, "sminputs", 3))**round(power[1])/(alpha[which]/value(new.base, "sminputs", 3))**round(power[0])
    if not worst < 1e-6:
        sys.exit(f"The parts differ from MadGraph's direct answer at one point by up to {worst:.1e}. The state must enter through one propagator that carries"
                 " the whole energy of the collision, with couplings that do not depend on its mass or width")
    B, S, C = shape[:, 0], shape[:, 1], shape[:, 2]+1j*shape[:, 3]
    known = s*P(s, *c["light"]) if c.get("light") else np.zeros(n)
    lost = ~np.isfinite(B+S+C+own) | ~(own > 0)
    f = np.where(lost, 0, w/np.where(lost, 1, own))
    weight = {"SM": f*np.where(lost, 0, B+abs(known)**2*S+2*(known*C).real)}
    for M, r in points:
        y = s*P(s, M, r*M)
        weight[f"S_M{M:g}_W{r*M:g}"] = f*np.where(lost, 0, abs(y)**2*S)
        weight[f"I_M{M:g}_W{r*M:g}"] = f*np.where(lost, 0, 2*(y*C+y*known.conjugate()*S).real)
    effective = lambda v: v.sum()**2/(v**2).sum()
    size = {k: [float(v.mean()), float(v.std()/n**.5), float(effective(abs(v)))] for k, v in weight.items()}
    report = dict(events=n, lost=int(lost.sum()), largest_difference_from_direct=float(worst), sample_rate=float(w.mean()), rate_error_effective_events=size)
    Path(c["output"]+".json").write_text(json.dumps(report, indent=1))
    names = list(weight)
    text = "".join(f"<weight id='{k}'> {k} </weight>\n" for k in names[1:])
    head = re.sub(r"<initrwgt>.*?</initrwgt>\n?", "", head, flags=re.S).replace("</header>", f"<initrwgt>\n<weightgroup name='signal_weights' combine='none'>\n{text}</weightgroup>\n</initrwgt>\n</header>")
    before, init, after = re.split(r"(<init>.*?</init>)", head, maxsplit=1, flags=re.S)
    rows = init.split("\n")
    for i, r in enumerate(rows[2:], 2):
        if len(v := r.split()) == 4 and v[0][0] in "+-.0123456789":
            rows[i] = " ".join(f"{float(a)*size['SM'][0]/w.mean():.8e}" for a in v[:3])+f" {v[3]}"
    values = np.array([weight[k] for k in names]).T
    with (gzip.open if c["output"].endswith("gz") else open)(c["output"], "wt") as out:
        out.write(before+"\n".join(rows)+after)
        for (((count, group, _, *more), rows), *_), v in zip(events, values):
            out.write("\n".join(["<event>", " ".join([count, group, f"{v[0]:+.9e}", *more]), *map(" ".join, rows), "<rwgt>",
                                 *(f"<wgt id='{k}'> {a:+.9e} </wgt>" for k, a in zip(names[1:], v[1:])), "</rwgt>", "</event>", ""]))
        out.write("</LesHouchesEvents>\n")
    print(f"{n} events, {lost.sum()} lost. Largest difference from MadGraph's direct answer: {worst:.1e}\n{'':24s}{'pb':>12s}{'+-':>11s}  effective events")
    for k, v in size.items():
        print(f"{k:24s}{v[0]:12.5g}{v[1]:11.2g}{v[2]:12.0f}"+("  FEW: more events, or a sample with more of them near this mass" if v[2] < 1000 else ""))


if __name__ == "__main__":
    if len(sys.argv) != 2 or sys.argv[1].startswith("-"):
        sys.exit(__doc__)
    main(sys.argv[1])

"""mapyde without a container program. Each stage runs with the installed tool that its image stood for, and sees the folders /data, /cards,
/scripts and /likelihoods as in the container. A stage that fails stops the chain with its own status and the end of its log."""
import copy, functools, math, os, re, shutil, subprocess, sys, tempfile
from pathlib import Path
from mapyde import prefix, runner, utils
from mapyde.backends import madgraph
from mapyde.cli import app, run

TOOLS = Path(__file__).resolve().parents[1]
TOOL = {"madgraph": ["in-env", "madgraph-3.7"], "delphes": ["in-env", "detector"], "pyplotting": ["in-env", "main"], "simple-analysis": ["in-image", "simpleanalysis"]}
WORDS = [(r"rsync -rav --exclude hepmc \. /data/", "rm -f hepmc && cp -r . /data/"), (r"rsync -rav \. /data/", "cp -r . /data/"),
         (r"rsync -a PROC_madgraph /data/madgraph\b", "mkdir -p /data/madgraph && cp -r PROC_madgraph /data/madgraph/"), (r"rsync -a ", "cp -r "),
         (r"/usr/local/share/delphes/delphes/DelphesHepMC2 ", "in_parts "), (r"/usr/local/share/delphes/delphes/", ""), (r"python3\.8 ", "python3 "), (r"(&& \\?\n)(/scripts/\S+\.py)", r"\1python3 \2")]
# The detector step on all processors: a thousand events in each part, whatever the machine, each part with the card's seed plus its number, and
# joined in their order. Up to a thousand events it does what one run did. It takes both formats of HepMC: DelphesHepMC2 alone makes an empty
# file of version 3 and ends without an error. The muons belong to the missing momentum in every card.
PARTS = r"""in_parts() {
  local card=$1 out=$2 in=$3 run=DelphesHepMC2 at n i seed=$(sed -n 's/^ *set RandomSeed  *\([0-9][0-9]*\).*/\1/p' "$1" | tail -1)
  if head -c 1000 "$in" | grep -q Asciiv3; then run=DelphesHepMC3; fi
  at=($(LC_ALL=C grep -abo '^E ' "$in" | awk -F: 'NR%1000 == 1 {print $1} END {print NR}')); n=${at[-1]}
  (( n )) || { echo "mapyde: the event file holds no event in a format of HepMC" >&2; return 1; }
  at[-1]=$(stat -c %s "$in"); mkdir parts
  if sed -n '/^module Merger MissingET /,/^}/p' "$card" | grep -q '^ *add InputArray Calorimeter/towers' && ! sed -n -e '/^module Merger Calorimeter /,/^}/p' -e '/^module Merger MissingET /,/^}/p' "$card" | grep -q '^ *add InputArray Muon'; then
    sed '/^module Merger MissingET /,/^}/ s@^ *add InputArray Calorimeter/towers@&\n  add InputArray MuonMomentumSmearing/muons@' "$card" > whole.tcl; card=whole.tcl
    echo "** the card leaves the muons out of the missing momentum: put in, as Delphes2SA.py expects"
  fi
  for ((i = 0; i < ${#at[@]}-1; ++i)); do
    while (( $(jobs -rp | wc -l) >= ${CPUS:-$(nproc)} )); do sleep .2; done
    { cat "$card"; (( ! ${seed:-0} )) || printf '\nset RandomSeed %d\n' $((seed+i)); } > part-$i.tcl
    { { head -c ${at[0]} "$in"; tail -c +$((at[i]+1)) "$in" | head -c $((at[i+1]-at[i])); } | $run part-$i.tcl parts/$(printf %05d $i).root > parts/$i.log 2>&1 || echo $i >> parts/bad; } &
  done
  wait
  if [[ -e parts/bad ]]; then cat parts/$(head -1 parts/bad).log; return 1; fi
  grep -v 'events processed' parts/0.log; hadd -fk "$out" parts/*.root > parts/join.log || { tail -5 parts/join.log; return 1; }
  rm -rf parts part-*.tcl whole.tcl; echo "** $n events processed in $i parts"
}
"""


class Stage:
    def __init__(self, *, image, name, mounts, output_path, logs_path, cwd="/tmp", **_):
        self.tool = next((t for k, t in TOOL.items() if k in image), None) or sys.exit(f"No tool is installed for the image {image}.")
        self.name, self.mounts, self.cwd, self.out = name.rpartition("__")[2], mounts, cwd, Path(output_path)
        self.log = self.out/logs_path/f"docker_{self.name}.log"  # mapyde reads the cross section from this file

    def __enter__(self):
        return self

    def __exit__(self, *_):
        pass

    def call(self, command):
        command = command.decode().strip()
        if self.tool == TOOL["simple-analysis"]:  # its reader drops the last event of a file with no final newline
            command = command.replace("gunzip -f hepmc.gz &&", "gunzip -f hepmc.gz && echo >> hepmc &&")
        for old, new in WORDS:
            command = re.sub(old, new, command)
        command = PARTS*("in_parts " in command)+command
        self.log.parent.mkdir(parents=True, exist_ok=True)
        work = tempfile.mkdtemp(prefix=f"work-{self.name}-", dir=self.out)  # on disk: /tmp can be memory, and events are large
        view = [shutil.which("bwrap") or str(TOOLS/"bubblewrap/bin/bwrap"), "--unshare-user", "--die-with-parent"]
        for d in sorted(Path("/").iterdir()):
            view += ["--symlink", os.readlink(d), str(d)] if d.is_symlink() else ["--dev-bind-try", str(d), str(d)]
        for here, there in self.mounts:
            view += ["--bind", here, there]
        view += ["--chdir", work if self.cwd == "/tmp" else self.cwd, str(TOOLS/"bin"/self.tool[0]), self.tool[1], "bash", "-c", command]
        with open(self.log, "w") as log, subprocess.Popen(view, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace") as p:
            for line in p.stdout:
                log.write(line)
                print(line, end="", flush=True)
        code = p.returncode or ("interrupted with error" in self.log.read_text(errors="replace"))  # MadGraph reports a failure with status 0
        if code:
            print(f"\nmapyde: the stage {self.name} stopped with status {int(code)}. Its log is {self.log}, its files are in {work}.", file=sys.stderr)
            sys.exit(int(code))
        shutil.rmtree(work, ignore_errors=True)
        return b"", b""


def sa2json(config):
    """For HepMC input mapyde 0.5.0 scales by analysis.kfactor / [madgraph] nevents. Its default kfactor -1 reverses every yield, XSoverride
    is dropped and no template sets that nevents. The ratio is right only when each HepMC weight is the whole cross section in pb."""
    if "hepmc" not in config["simpleanalysis"]["input"]:
        return upstream(config)
    k, xs, options = config["analysis"]["kfactor"], config["analysis"]["XSoverride"], config["sa2json"]["options"]
    if not re.search(r"(?<!\S)(?:--scale(?=[=\s]|$)|-s(?=[+\d.\s=-]|$))", options):  # a given --scale stands
        if xs > 0:  # share it over the signed weight sum of all events, as Delphes2SA does
            import uproot
            total = 0.
            for name in config["sa2json"]["inputs"].split():
                with uproot.open(utils.output_path(config)/name) as f:
                    total += math.fsum(f["ntuple"]["eventWeight"].array(library="np"))
            if not total > 0:
                sys.exit(f"mapyde: the weights of all events sum to {total}, so XSoverride cannot be divided among them.")
            options += f" --scale {xs*(k if k > 0 else 1)/total!r}"
        elif k > 0 and config["madgraph"].get("nevents", 0) > 0:
            print("mapyde: scaling by kfactor / [madgraph] nevents, right only if each event weight is the whole cross section.", file=sys.stderr)
            return upstream(config)
        else:
            sys.exit("mapyde: HepMC input needs a normalisation. Give analysis.XSoverride (cross section in pb), or sa2json.options = "
                     '"--scale S" (1 keeps weights that are already in pb), or a positive analysis.kfactor with [madgraph] nevents if each '
                     "event weight is the whole cross section.")
    config = copy.deepcopy(config)
    config["sa2json"]["options"], config["simpleanalysis"]["input"] = options, ""  # so that mapyde adds no --scale of its own
    return upstream(config)


def checked(user):
    """mapyde goes on without a word when nothing reads a setting, its card has no place for it, or another value replaces it. Here that stops the run."""
    config, shipped, lost = build(user), build({}), []
    at = lambda x, *path: functools.reduce(lambda y, k: y.get(k) if isinstance(y, dict) else None, path, x)
    leaves = lambda x, *path: [y for k, v in x.items() for y in leaves(v, *path, k)] if isinstance(x, dict) else [path]
    text = lambda *path: p.read_text() if (p := Path(*map(str, path))).is_file() else ""
    value = lambda card, k: next((m[1] for x in reversed(card.splitlines()) if (m := re.match(rf"\s*([^\s#!][^=!]*?)\s*=\s*{k}\b", x))), None)
    same = lambda *pair: pair[0] == pair[1] or all(re.fullmatch(r"-?[\d.]+", str(x)) for x in pair) and float(pair[0]) == float(pair[1])
    read = "".join(text(m.__file__) for m in (runner, madgraph, run)).replace("'", '"')
    named = " ".join(re.findall("{{.*?}}", repr(user)+"".join(map(text, Path(prefix.templates).glob("*.toml")))))
    masses = text(at(config, "base", "param_path"), at(config, "madgraph", "paramcard"))
    for *way, k in leaves(user):
        if way == ["madgraph", "masses"]:
            heard = not masses or re.search(rf"{{{{\s*{k}\b", masses)
        elif way == ["madgraph", "run", "options"]:
            heard = k != "iseed"  # any other that the card lacks, mapyde refuses itself
        else:
            heard = (way and re.search(rf'"{way[-1]}"\](\[|\.get\()"{k}"', read) or re.search(rf"\b{k}\b", named)
                     or at(config, *way, k) == at(shipped, *way, k))
        lost += [".".join((*way, k))]*(not heard)
    card, options, given = text(at(config, "base", "run_path"), at(config, "madgraph", "run", "card")), *(at(x, "madgraph", "run", "options") or {} for x in (config, user))
    lost += [f"{k} = {x} in your run card, which the template's {options[k]} replaces" for k in sorted(options.keys()-given.keys())
             if (x := value(card, k)) and not same(x, options[k]) and not same(x, value(text(prefix.cards, "run/default_LO.dat"), k))]
    source = at(config, "simpleanalysis", "input") or ""
    if (at(config, "analysis", "branchingratio") or 1) != 1 and ((at(config, "analysis", "XSoverride") or 0) > 0 or "hepmc" in source):
        lost.append("analysis.branchingratio, which a given cross section must hold already")
    if source and "hepmc" not in source:
        lost.append("simpleanalysis.input that names no HepMC file")
    if lost:
        sys.exit("mapyde would pass over these settings: " + "; ".join(lost) + ". Take them out, or give them where they count: the seed as madgraph.run.seed, a run option "
                 "in your file itself, a detector card of your own in cards_path/delphes, any other change in a card. To leave a stage out, run the others one by one.")
    return config


os.environ["DELPHES_PATH"] = str(TOOLS/"mapyde/delphes")
prefix.scripts = TOOLS/"mapyde/scripts"  # {{MAPYDE_SCRIPTS}} is the copy that mapyde.sh repaired
runner.Container = Stage
upstream, run.run_sa2json = run.run_sa2json, sa2json  # the commands sa2json and all look it up here
build, run.build_config = run.build_config, checked  # and every command its settings here
app()

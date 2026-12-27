# MadAnalysis 5 and its two databases of re-implemented searches. Its own installer does the work; only its downloads are replaced by our files.
use detector
# Its recasting needs Spey with the pyhf plugin: these pure-Python packages are taken from the rivet tool, only they; scipy and pyhf from main.
mkdir "$T/python"; for p in spey spey_pyhf semantic_version autograd joblib; do ln -s "$TOOLS"/rivet/lib/python3.12/site-packages/$p{,-*.dist-info} "$T/python/"; done
export PYTHONPATH="$T/python:$TOOLS/main/lib/python3.12/site-packages" MA5_FILES="$D/data"
python -c 'import spey; spey.get_backend("pyhf")'   # a link that found nothing would hide the plugin without an error
tar xf "$D/src/madanalysis5-1.11.1.tar.gz"; mv madanalysis5-* "$T/ma5"
# Its Delphes is the one of the detector tool. Its own Delphes 3.5.0 bundles FastJet 3.3.4 and so cannot share a process with the FastJet 3.5.3
# it links as well; and the headers of ROOT's environment, which are those of Delphes 3.5.1, came first anyway. Its interface wants the
# ExRootAnalysis headers under external/: a folder of links gives it that layout. Without the zlib named, it takes the machine's.
mkdir "$T/delphes-include"; for x in classes modules ExRootAnalysis; do ln -s "$CONDA_PREFIX/include/$x" "$T/delphes-include/"; done
ln -s "$CONDA_PREFIX/include" "$T/delphes-include/external"
printf 'zlib_includes = %s/include\nzlib_libs = %s/lib\nfastjet_bin_path = %s/bin\nroot_bin_path = %s/bin\n' "$CONDA_PREFIX"{,,,} >> "$T/ma5/madanalysis/input/installation_options.dat"
printf 'delphes_includes = %s\ndelphes_libs = %s/lib\n' "$T/delphes-include" "$CONDA_PREFIX" >> "$T/ma5/madanalysis/input/installation_options.dat"
cat >> "$T/ma5/madanalysis/install/install_service.py" <<'END'


def from_disk(files, log, folder):
    """Take the files that the installer fetched and checked, not the network."""
    for name, url in files.items():
        for part in ([] if "PADForSFS" not in log else ["PADForSFS"]) + ["PAD"]:
            for try_name in (name, url.split("/")[-1]):
                path = os.path.join(os.environ["MA5_FILES"], part, try_name)
                if os.path.isfile(path):
                    shutil.copy(path, os.path.join(folder, name))
                    break
            else:
                continue
            break
        else:
            logging.getLogger('MA5').error("not among the fetched files: " + name)
            return False
    return True


if "MA5_FILES" in os.environ:
    InstallService.wget = staticmethod(from_disk)
    InstallService.check_ma5site = InstallService.check_dataverse = staticmethod(lambda: True)
END
# At every start it writes into its own folder: a compiler test, the log of its test program, links to the external libraries. Here the first
# two go to a temporary folder and a link that is already right is left alone, so that it starts where its folder cannot be written. It finds
# programs with `which`, which a recorded run lacks (a link into /etc). And it deleted Delphes after the objects Delphes still cleans up.
python - "$T/ma5" <<'END'
import sys
d = sys.argv[1]
def patch(name, old, new, count=1):
    p = d + "/" + name; s = open(p).read()
    assert s.count(old) == count, name
    open(p, "w").write(s.replace(old, new))
patch("madanalysis/system/detect_gpp.py", "os.path.join(self.archi_info.ma5dir, ", "os.path.join(cxxtest_dir, ", 5)
patch("madanalysis/system/detect_gpp.py", "        # Check C++ version\n        try:\n",
      "        # Check C++ version\n        try:\n            import tempfile; cxxtest_dir = tempfile.mkdtemp()\n")
patch("madanalysis/core/main.py", '            precompiler = LibraryWriter("lib", self)\n',
      '            precompiler = LibraryWriter("lib", self)\n            import tempfile\n            testdir = tempfile.mkdtemp()\n'
      '            if os.path.isfile(self.archi_info.ma5dir + "/tools/SampleAnalyzer/Bin/TestSampleAnalyzer"):\n'
      '                os.symlink(self.archi_info.ma5dir + "/tools/SampleAnalyzer/Bin/TestSampleAnalyzer", testdir + "/TestSampleAnalyzer")\n')
patch("madanalysis/core/main.py", '                self.archi_info.ma5dir + "/tools/SampleAnalyzer/Bin/",\n                silent=True,\n', '                testdir,\n                silent=True,\n', 2)
patch("madanalysis/system/checkup.py", "        # Is there a previous link?\n        if os.path.islink(destination):",
      "        # Is there a previous link?\n        if os.path.islink(destination) and os.readlink(destination) == source:\n            return True\n        if os.path.islink(destination):")
# A search declares which particles are invisible to it. Then the program that a run builds reset that list, and only neutrinos, 1000022 and
# 1000039 were left: dark mesons became jets, without an error. Without the reset the search's own codes stay beside these.
patch("madanalysis/IOinterface/job_writer.py", "            file.write('  PHYSICS->mcConfig().Reset();\\n')\n", "")
# `set main.random_seed` fixed only the smearing and tagging of its own simplified detector. Now the seed of a run also goes into the card of Delphes,
# and it is set before a search takes random numbers of its own. Without one every run draws another, also when many start in the same second.
patch("madanalysis/IOinterface/job_writer.py", "    def CopyDelphesCard(self,input,output,cfg,theFile):\n",
      "    def CopyDelphesCard(self,input,output,cfg,theFile):\n        if self.main.random_seed:\n            output.write(f'set RandomSeed {self.main.random_seed}\\n')\n")
patch("madanalysis/misc/run_recast.py", "                newfile.write(line)\n                for analysis in analysislist:\n",
      "                newfile.write(line + '  RANDOM->flat();\\n' + (f'  RANDOM->SetSeed({self.main.random_seed});\\n' if self.main.random_seed else ''))\n"
      "                for analysis in analysislist:\n", 2)
patch("tools/SampleAnalyzer/Commons/Service/RandomService.h", "    std::srand(time(0));", "    std::srand(std::random_device{}());")
patch("tools/SampleAnalyzer/Commons/Service/RandomService.h", "#include <cstdlib>\n", "#include <cstdlib>\n#include <random>\n")
# At every start it asked GitHub for a newer version. An answer that took more than a second, or none because one address may ask only 60 times
# in an hour, ended the program.
patch("madanalysis/core/main.py", "        checkup.check_updates()\n", "")
patch("tools/ReportGenerator/Services/shell_command.py", "    def Which(theCommand,all=False,mute=False):\n",
      "    def Which(theCommand,all=False,mute=False):\n        found = []\n"
      "        for folder in os.environ.get('PATH', '').split(os.pathsep):\n            path = os.path.join(folder, theCommand)\n"
      "            if os.path.isfile(path) and os.access(path, os.X_OK) and path not in found:\n                found.append(path)\n"
      "        if not found and not mute:\n            logging.getLogger('MA5').error('command '+str(theCommand)+' is not found')\n"
      "        return found if all else found[:1]\n")
patch("tools/SampleAnalyzer/Interfaces/delphes/DetectorDelphes.cpp",
      "  delete confReader_; confReader_=0;\n  delete treeWriter_; treeWriter_=0;\n  delete modularDelphes_; modularDelphes_=0;\n",
      "  delete modularDelphes_; modularDelphes_=0;\n  delete confReader_; confReader_=0;\n  delete treeWriter_; treeWriter_=0;\n")
END
# Started from its own folder: the PADForSFS installer makes tools/PADForSFS relative to the current folder. With FastJet found, the PAD
# brings PADForSFS; that one compiles each analysis in the user's own output folder, at the run.
todo=$PWD/todo.ma5; cd "$T/ma5"
echo "install PAD" > "$todo"
"$T/ma5/bin/ma5" -f -s "$todo" || true
# At every start it compares the machine with that of the day it was built: the version of the kernel, the order in which the disk lists its libraries,
# their dates. After an update of the kernel, or as a copy on another disk, it wanted to build itself again, could not, and ended without a result and
# without an error status. What is finished here is not compared again.
sed -i 's/UpdateNeed = not builder.compare()/UpdateNeed = False/' madanalysis/core/main.py; [[ $(grep -c 'UpdateNeed = False$' madanalysis/core/main.py) == 2 ]]
find "$T/ma5/tools/PAD" -name '*.log' -size +0 | while read -r l; do echo "== $l"; tail -n 5 "$l"; done
# Three searches of PADForSFS did not compile with this version: the header of one lacks the two files that are made from its card, two use short names
# of lists that are gone. These two (CMS 1803.11116, 2112.03949) also took the lepton's own momentum off a sum of tracks in which it was smeared a second
# time, so half of the electrons near 1 TeV failed; as their papers have it, its own track is left out. The older one's card made up for that with
# an electron efficiency of 0.99 and is the newer one's otherwise. Now electron pairs from a W_R of 4 and 5 TeV pass at 53% and 52% (papers 57% and
# 49-50%), muon pairs at 72% and 70% (75% and 54-67%), and an excited quark of 4 TeV in ATLAS 1910.08447 at 56% (about 55%).
sfs="$T/ma5/tools/PADForSFS" python - <<'END'
import os
from pathlib import Path
sfs = Path(os.environ["sfs"]); code = sfs/"Build/SampleAnalyzer/User/Analyzer"
def patch(p, old, new):
    s = p.read_text()
    assert s.count(old) == 1, p
    p.write_text(s.replace(old, new))
base = '#include "SampleAnalyzer/Process/Analyzer/AnalyzerBase.h"\n'
patch(code/"atlas_exot_2019_03.h", base, base + '#include "new_tagger.h"\n#include "new_smearer_reco.h"\n')
for name in "cms_exo_17_011", "cms_exo_20_002":
    patch(code/f"{name}.h", "namespace MA5\n{\n", "namespace MA5\n{\n  typedef std::vector<const RecLeptonFormat*> RecLeptons;\n  typedef std::vector<const RecTrackFormat*> RecTracks;\n")
    patch(code/f"{name}.cpp", "coneSize && Is_final == true )", "coneSize && Is_final == true && trk->mc() != mylepton->mc() )")
    patch(code/f"{name}.cpp", "iso = track_pt - mylepton->pt();", "iso = track_pt;")
(sfs/"Input/Cards/sfs_card_cms_exo_17_011.ma5").write_bytes((sfs/"Input/Cards/sfs_card_cms_exo_20_002.ma5").read_bytes())
END
# Five searches took their seed from the clock, one a new one from the machine for every number: now from the run, whose seed can be set.
sed -i 's/std::mt19937(time(NULL))/std::mt19937(std::rand())/; s/mt19937 gen{rd()};/mt19937 gen{unsigned(rand())};/' "$T"/ma5/tools/PAD*/Build/SampleAnalyzer/User/Analyzer/*.cpp
# Its ATLAS 1908.08215 code (their record, these lines unchanged since 2020) leaves out a step of the paper: leptons within 0.4 of the jets left
# after cleaning are discarded. Its limit for electrons above 200 GeV compares energy over pT with max(0.015 pT, 3.5 GeV), so it always passes;
# taken as the paper writes it, it would reject isolated electrons, because here the calorimeter sum minus the electron spreads by +-10 GeV
# (two independent smearings), and the share of events with two leptons would fall from 0.60 to 0.53 (ATLAS 0.63). That line stays as it is.
python - "$T/ma5/tools/PAD/Build/SampleAnalyzer/User/Analyzer/atlas_susy_2018_32.cpp" <<'END'
import sys
p = sys.argv[1]; s = open(p).read()
old = "  SignalElectrons = Removal(SignalElectrons, SignalMuons, 0.2);"
assert s.count(old) == 1
s = s.replace(old, "  SignalElectrons = Removal(SignalElectrons, Jets, 0.4);\n  SignalMuons     = Removal(SignalMuons, Jets, 0.4);\n" + old)
open(p, "w").write(s)
END
# Its cards too drop what is born behind the tracker, where K0S and Lambda often decay. It now reaches the calorimeter, up to its outer face as in RAVEL's own
# cards: a new neutral particle that decays farther out stays missing momentum.
sed -i -E '/^module ParticlePropagator /,/^\}/ {
  s/^( *)set HalfLength +3\.51.*/&\n\1set RadiusMax 4.25\n\1set HalfLengthMax 6.10/
  s/^( *)set HalfLength +3\.0.*/&\n\1set RadiusMax 2.95\n\1set HalfLengthMax 5.70/ }' "$T"/ma5/tools/PAD/Input/Cards/*.tcl "$T"/ma5/tools/SampleAnalyzer/Interfaces/delphes/*.tcl
# Its card for CMS 1911.04968 gives b jets the published rate of light ones (1 to 5%) and light jets that of b jets (52 to 69%): the two are exchanged back.
sed -i -E '/^module BTagging/,/^\}/{s/(EfficiencyFormula )\{0\}/\1{b}/;s/(EfficiencyFormula )\{5\}/\1{0}/;s/\{b\}/{5}/}' "$T/ma5/tools/PAD/Input/Cards/delphes_card_cms_exo_19_002.tcl"
grep -q 'EfficiencyFormula {5} {(pt>0 && pt<50)\*(0.194' "$T/ma5/tools/PAD/Input/Cards/delphes_card_cms_exo_19_002.tcl"
(set +u; cd "$T/ma5/tools/PAD/Build" && . ./setup.sh > /dev/null && make -j"$J")   # its setup reads LD_LIBRARY_PATH unset
# Its first recasting run copies main.cpp of the database to main.bak beside it; here that copy is made now, before the folder is read-only.
for p in PAD PADForSFS; do cp "$T/ma5/tools/$p/Build/Main/main.cpp" "$T/ma5/tools/$p/Build/Main/main.bak"; done
ls "$T"/ma5/tools/PAD/Build/MadAnalysis5job "$T"/ma5/tools/PADForSFS/Build/SampleAnalyzer/User/Analyzer/atlas_exot_2022_37.cpp
if ldd "$T"/ma5/tools/SampleAnalyzer/Lib/libdelphes_for_ma5.so | grep 'libDelphes.so' | grep -v "$CONDA_PREFIX/lib/"; then echo 'not the Delphes of the detector tool'; exit 1; fi
(head -1 "$TOOLS/rivet/analyses.tsv"; grep -P '^madanalysis5' "$SRC/recipes/searches.tsv") > "$T/analyses.tsv"
printf '#!/bin/bash\nexport PYTHONPATH="%s"\nexec "${BASH_SOURCE[0]%%/*}/in-env" detector "%s/bin/ma5" "$@"\n' "$PYTHONPATH" "$T/ma5" > "$TOOLS/bin/ma5"; chmod +x "$TOOLS/bin/ma5"

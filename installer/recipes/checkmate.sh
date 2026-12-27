# CheckMATE 2 with its own Delphes and, for showering, Pythia 8.2. ROOT here is built for C++20 and clang.
use checkmate
tar xf "$D"/src/delphes-*.tar.gz; mv delphes-* "$T/delphes"
(cd "$T/delphes"; ./configure; make -j"$J" CXX=clang++; rm -rf tmp)
tar xf "$D"/src/checkmate2-*.tar.gz; mv checkmate2-* "$T/checkmate"; cd "$T/checkmate"
autoreconf -fi
# Its 13 TeV ATLAS card adds the muons to the tracks, so Delphes 3.5 puts them into the energy flow, which CheckMATE writes as towers and
# builds jets from. Without these two changes every muon fails its calorimeter isolation (its own track is counted) and a third of the rest
# are removed as overlapping their own jet; electrons are not affected. The isolation now leaves out the muon's own tower, as it already does
# for electrons, and the jets of that card are made without muons, as ATLAS makes them. The other cards keep muons out of the tracks.
python - <<'END'
import re
p = "tools/fritz/src/analysishandler/AnalysisHandler.cc"; s = open(p).read()
old = "                    // Muons do not deposit into towers, so no tower=?=muon\n"
assert s.count(old) == 1
open(p, "w").write(s.replace(old, """                    bool candidatesTower = false;
                    for (int p = 0; p < neighbour->Particles.GetEntries(); p++)
                        if (neighbour->Particles.At(p) == cand->Particle)
                            candidatesTower = true;
                    if (candidatesTower)
                        continue;
"""))
p = "data/cards/delphes_skimmed_ATLAS_13TeV.tcl"; s = open(p).read()
s, n = re.subn(r"(module FastJetFinder (?:Fast|Fat)JetFinder \{\n\s*set InputArray )EFlowMerger/eflow", r"\1JetInputFilter/eflow", s)
assert n == 2 and s.count("  EFlowFilter\n") == 1 and s.count("module PdgCodeFilter EFlowFilter {") == 1
s = s.replace("  EFlowFilter\n", "  EFlowFilter\n  JetInputFilter\n").replace("module PdgCodeFilter EFlowFilter {",
    "module PdgCodeFilter JetInputFilter {\n  set InputArray EFlowMerger/eflow\n  set OutputArray eflow\n  add PdgCode {13}\n  add PdgCode {-13}\n}\n\nmodule PdgCodeFilter EFlowFilter {")
open(p, "w").write(s)
END
# All its cards multiply the energy of every jet by 1.08, and drop what is born behind the tracker, where K0S and Lambda often decay: of 100 hard jets 5 came out
# more than 30% low, and the missing momentum of gluinos of 1.4 TeV spread by 62 GeV. What is born there now reaches the calorimeter, up to its outer face as in
# RAVEL's own cards, and the factor is the one that gives jets the energy of the generated ones: within 1% from 20 GeV to 1 TeV, and 26 GeV.
python - data/cards/delphes_skimmed_*.tcl <<'END'
import re, sys
for p in sys.argv[1:]:
    s = open(p).read(); f, r, z = ("1.0", 4.25, 6.10) if "ATLAS" in p else ("1.005 + (abs(eta) <= 1.5)*3.3/pt + (abs(eta) > 1.5)*1.4/pt", 2.95, 5.70)
    s, n = re.subn(r"(?m)^( *)set HalfLength .*$", rf"\g<0>\n\1set RadiusMax {r}\n\1set HalfLengthMax {z}", s)
    s, k = re.subn(r"(?m)^( *set ScaleFormula) \{ 1\.08 \}", rf"\1 {{ {f} }}", s); assert n == k == 1, p
    if "ATLAS_1" in p:  # Run 2: the cut against pile-up (JVT) also takes 8% of the real jets below 60 GeV and 3% up to 120 GeV, as in `detected`
        s, n = re.subn(r"(?m)^( *)JetEnergyScale$", r"\1JetEnergyScale\n\1JetVertexTagger", s, count=1); a = "module EnergyScale JetEnergyScale {"
        s, k = re.subn("add Branch JetEnergyScale/jets Jet Jet", "add Branch JetVertexTagger/jets Jet Jet", s); assert n == k == s.count(a) == 1, p
        s = s.replace(a, "module Efficiency JetVertexTagger {\n  set InputArray JetEnergyScale/jets\n  set OutputArray jets\n"
                         "  set EfficiencyFormula { 1.0 - (abs(eta) <= 2.5)*((pt <= 60.)*0.08 + (pt > 60. && pt <= 120.)*0.03) }\n}\n\n" + a)
    open(p, "w").write(s)
END
python "$SRC/recipes/checkmate-btag.py" "$SRC/recipes/detected"  # its tag rates at 13 TeV fell far below the published ones for b jets above 300 GeV
# For searches with a covariance matrix it asks spey for a backend by the name of an older spey, and stops. Every backend it asks for must answer.
sed -i 's/default_pdf\.correlated_background/default.correlated_background/' tools/python/spey_wrapper.py
python - <<'END'
import re, spey
names = set(re.findall(r'get_backend \("([^"]+)"\)', open("tools/python/spey_wrapper.py").read()))
assert names == {"pyhf", "default.correlated_background"}, names
for n in names: spey.get_backend(n)
END
# The fit of all bins (-mb) reads the signal of the control regions from one file for each event file. From the second on it added every region to the last
# one, and it added files that are each normalised to the whole cross-section of their process. With eight event files a signal that is just allowed came out
# as excluded 57 times over. Now each file goes to its own regions, and the files of a process are averaged, as for the signal regions.
python - <<'END'
p = "tools/python/multibin_limit_full.py"; s = open(p).read(); a = "            MCevents=float(table_CR.split('\\n')[5].split()[1])\n"; n = "float(line.split()[4])"
e = " "*24 + "else:\n"; head, tail = s.split(a); assert tail.count(n) == 4 and tail.count(e + " "*28 + "SRs[i]['o']=") == 1
new = r'''            process=lambda p: re.sub(r'_event\d+_','_',p)
            weight=lambda p: float(open(path+'/analysis/'+p).read().split('\n')[6].split()[-1])
            share=weight(CR_path)/sum(weight(p) for p in CR_paths if process(p)==process(CR_path))
'''
open(p, "w").write("import re\n" + head + new + a[:-1] + "/share\n" + tail.replace(n, "share*" + n).replace(e, e + " "*28 + "i=ind_i\n", 1))
END
# Three searches (ATLAS 2106.09609, 2211.08028, 2411.02040) ask a network. They let go of its environment before the first event, so the first thing
# that the network wanted to log ended CheckMATE, and with it every other search of that run. Each network also started one thread for every
# processor of the machine, and these kept a finished run from ending. Now the environment stays, and one thread does the work.
nets=$(echo tools/analysis/src/analyses/ATLAS_13TeV/atlas_{2106_09609,2211_08028,2411_02040}.cc)
sed -i -E 's/^  Ort::Env env(\[[0-9]\])?;$/  static Ort::Env env\1;/; s/^( +)(session(\[i\])? = new Ort::Session\(env)/\1session_options\3.SetIntraOpNumThreads(1);\n\1\2/' $nets
for n in $nets; do test "$(grep -c 'static Ort::Env env\|SetIntraOpNumThreads(1)' $n)" = 2; done
# CMS 1909.03460 asks for MT2 above 200 GeV, and above 400 GeV only from HT = 1500 GeV on. Its routine asks for 400 GeV everywhere: the bins below stay empty.
f=tools/analysis/src/analyses/CMS_13TeV/cms_sus_19_005.cc
sed -i 's/^    if (MT2 < 400\.) return;$/    if (MT2 < 400. and HT >= 1500.) return;/' $f; grep -q 'MT2 < 400\. and HT >= 1500\.' $f
# Its names for the bins lose more events of that search or put them into a wrong bin: two b-jets with 7 to 9 jets from HT = 1500 GeV on, and with 10 jets
# from 1200 to 1500 GeV, had no bin at all; four b-jets with at most 6 jets got a name that does not exist below 450 GeV, and the bins of 7 to 9 jets from
# 575 to 1200 GeV; 7 jets without a b-jet below 450 GeV are split at MT2 = 500 GeV, not at 400 GeV.
python - $f <<'END'
import sys
p = sys.argv[1]; s = open(p).read()
for old, new in {"else if (Nj < 10 and Nb < 2 ){": "else if (Nj < 10 and Nb < 3 ){", "else if ( Nj >= 10 and Nb < 2){": "else if ( Nj >= 10 and Nb < 3){",
                 "else if (Nj < 7 and Nb == 3){": "else if (Nj < 7 and Nb >= 3){", 'std::to_string(Nb) + "b_250_"': 'std::to_string(std::min(Nb, 3)) + "b_250_"',
                 'else labj = "7j_";': 'else { labj = "7j_"; if (MT2 >= 400.) labmt2 = MT2 < 500. ? "300" : "500"; }'}.items():
    assert s.count(old) == 1 + ("b_250_" in old), old
    s = s.replace(old, new)
open(p, "w").write(s)
END
# ATLAS 2106.09609: ATLAS's own code gives its network 5 for a jet with a b tag and 1 for any other, and the mass of two groups of the selected jets. The
# routine gave -0.5 for the others and took every jet of the event: the more jets, the fewer events the network kept (with eight jets 1% in place of 24%).
f=tools/analysis/src/analyses/ATLAS_13TeV/atlas_2106_09609.cc
sed -i 's|cat\.push_back(-0\.5); //v8|cat.push_back(1.);|; s|\(sum[12] += \)jets\[i\]|\1sigjets[i]|' $f; test "$(grep -c '^ *cat\.push_back(1\.);$\|+= sigjets\[i\]->P4();$' $f)" = 3
# For the region of the network it also calculated with the event limit of a neighbour, 12.3 in place of the 16.7 of its own table (ATLAS 18.1).
f=data/analysis_info/ATLAS_13TeV/atlas_2106_09609_var.j; sed -i 's|"S95_obs": "12\.3"|"S95_obs": "16.7"|' $f; test "$(grep -c '"S95_obs": "16\.7"' $f)" = 1
# ATLAS 2411.02040: 70% of the events ask for one trigger and 30% for the other. Without braces its else belonged to the inner if, and no event of the 30% passed.
f=tools/analysis/src/analyses/ATLAS_13TeV/atlas_2411_02040.cc
sed -i '/^  if (rand()\/(RAND_MAX +1\.) < 0\.7) *$/,/^  else *$/{s/0\.7) *$/0.7) {/; s/^  else *$/  } else/}' $f; test "$(grep -c '< 0\.7) {$\|^  } else$' $f)" = 2
# ATLAS 2202.07953: the errors of its 16 regions are those after one fit to all of them, so they belong together. The author of the routine marked it as not to be combined ("!n"),
# but the simple model, which -mb takes by itself, combined it as if they were independent: a limit 2.3 times too strong. The best single region gives what ATLAS expects.
f=tools/python/checkmate_core.py
sed -i 's/^\( *\)if "mb_signal_regions" in Info\.get_analysis_parameters(analysis):$/\1if Info.get_analysis_parameters(analysis).get("likelihoods") == "!n":\n\1    AdvPrint.cout(analysis+": its regions are not combined, because their background errors come from one fit to all of them. Take the best single region.")\n\1    continue\n&/' $f
[[ $(grep -c '\.get("likelihoods") == "!n":$' $f) == 1 ]]
# Six more routines (found by the compiler's warnings and by three short searches through all of them). 1911.12606, 2004.14060, 2106.01676 and
# 2209.13935 were compared with ATLAS's published yields afterwards, 2006.05880 only with its own cut table; in 2211.08028 the change matters for two leptons of one flavour only.
python - <<'END'
import re
def mend(name, *changes):
    p = f"tools/analysis/src/analyses/ATLAS_13TeV/atlas_{name}.cc"; s = open(p).read()
    for n, old, new in changes:
        s, k = re.subn(old, new, s); assert k == n, (name, old, k)
    open(p, "w").write(s)
# 2209.13935, 2211.08028: the loop over the leptons stopped at the first one, so a second muon entered the missing momentum twice. No pair of smuons reached the
# slepton regions without a jet. The slepton regions with one jet asked for an angle of 2.2 between the leptons, ATLAS asks for 2.8: three times too many events.
for name in "2209_13935", "2211_08028": mend(name, (2, r"(->Particle \))(\s+used = true;\s+break;)", r"\1 {\2 }"))
mend("2209_13935", (1, r"2\.2(\)\{countCutflowEvent\(\"Cutflow-1J-15)", r"2.8\1"))
# 2106.01676: an else belonged to the wrong if, so the regions b to e at low missing momentum stayed empty and f and g lost two cuts; the cut on the mass of the
# three leptons did nothing; their momentum was that of one lepton; regions 17 to 20 asked for HT below 200 GeV, not above.
three = "(leptons[0]->P4() + leptons[1]->P4() + leptons[2]->P4())"
mend("2106_01676", (2, r'(bin == "e"\))(\s+if \([^;]*;\s+)else\b', r"\1 {\2} else"), (1, r"(\.M\(\) < 100\.\))\n", r"\1 return false;\n"), (2, r"lepton3->PT/", three+".Perp()/"),
     (1, r'lepton3(->Type == "electron")', r"leptons[2]\1"), (1, r'HT < (200\.\) \{\s+countCutflowEvent\("onWZ_29)', r"HT > \1"))
# 1911.12606: a function without a return value; every event that passed all its cuts ended the program with a memory fault.
mend("1911_12606", (1, r'(countSignalEvent\("E-low-mm-60"\);\s+else return false;\s+\}\s+)\}', r"\1return true;\n}"))
# 2004.14060: the regions SRA had their cut on the significance of the missing momentum switched off, and its line in the cut table was filled all the same.
mend("2004_14060", (1, r"//  (if \(calcMETSignificance\(jets\) < 25\.\) return false;)", r"  \1"))
# 2006.05880: two regions were filled under the name or by the flag of another one.
mend("2006_05880", (1, r'(S_score>12\)\) countSignalEvent\("SR-h-1A-MB1-1)0', r"\g<1>2"), (1, r'SRh1A(\) countSignalEvent\("SR-h1B")', r"SRh1B\1"))
END
./configure CXX=clang++ CC=clang CXXFLAGS="-O2 -std=c++20 -I$T/include -I$T/include/onnxruntime -Wno-c++11-narrowing" LDFLAGS="-L$T/lib -Wl,-rpath,$T/lib" --with-rootsys="$T" --with-delphes="$T/delphes" \
  --with-hepmc="$T" --with-pythia="$TOOLS/pythia82" --with-onnx="$T" --with-python="$T/bin/python"
# ROOT here brings Pythia 8.312, whose library has the same name and is found first. fritz is written for Pythia 8.2: it gets that one's archive,
# and that one's data folder at run time (8.244 refuses the data of 8.312).
find . -name Makefile | xargs sed -i "s|-L$TOOLS/pythia82/lib -lpythia8|$TOOLS/pythia82/lib/libpythia8.a|g"
printf 'export PYTHIA8DATA="%s/pythia82/share/Pythia8/xmldoc"\n' "$TOOLS" > "$T/etc/conda/activate.d/zz-checkmate.sh"
make -j"$J"
if ldd tools/fritz/bin/fritz | grep libpythia8; then echo 'fritz still loads a second Pythia'; exit 1; fi
ls bin/CheckMATE tools/fritz/bin/fritz
# Whoever changes a search copies this folder. fritz named the installed searches by their full path, so a copy went on with those. Now it loads the
# ones beside it. The new path is as long as the old one, because the file has no room for a longer one.
python - <<'END'
import os
p = "tools/fritz/bin/fritz"; b = open(p, "rb").read(); old = f"{os.getcwd()}/tools/analysis/lib".encode(); assert b.count(old) == 1
open(p, "wb").write(b.replace(old, b"$ORIGIN/../../analysis/lib".ljust(len(old), b"/")))
END
# It makes the name of a search lower-case and so cannot find its control regions of 1403.5294, which end in _CR.
(head -1 "$TOOLS/rivet/analyses.tsv"; grep -P '^checkmate\t(?!\S*_CR\t)' "$SRC/recipes/searches.tsv") > "$T/analyses.tsv"
# Its results go to the folder where it is started, not into the installation.
cat > "$TOOLS/bin/CheckMATE" <<END
#!/bin/bash
for a in "\$@"; do [[ \$a != -od && \$a != *.in && \$a != *.dat && \$a != -h ]] || { own=1; }; done
exec "\${BASH_SOURCE[0]%/*}/in-env" checkmate "$T/checkmate/bin/CheckMATE" "\$@" \$([[ -n \${own:-} ]] || echo "-od \$PWD")
END
chmod +x "$TOOLS/bin/CheckMATE"

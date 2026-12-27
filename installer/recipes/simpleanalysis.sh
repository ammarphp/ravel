# SimpleAnalysis of ATLAS with RestFrames, from its public container image. unpack-image and in-image say how it starts without a container program.
"$SRC/recipes/unpack-image" "$D/images/simpleanalysis/3156f065211d6b0a70e5dbe679bc7cfbeb56b4cdacd139a240dfc2f2207ba30f" "$T"
cp "$SRC/recipes/in-image" "$TOOLS/bin/"
# The image sets itself up with a long script. Run it once and keep what it sets.
HOME=/tmp TMPDIR=/tmp "$TOOLS/bin/in-image" simpleanalysis /bin/bash -c '. /release_setup.sh > /dev/null; env -0' > environment
grep -zvE '^(PWD|OLDPWD|HOME|TMPDIR|TERM|SHLVL|PS1|_)=' environment > "$T/environment"
# The program is built anew from the source in the image, to mend three routines. EwkThreeLepton2016 left every event off the Z mass before its regions slepa
# to slepe, which ask for just these, and gave 0 there for every signal; detected's check compares them with the paper. EwkMultiBjets2021 halves the number
# of Higgs bosons, for files that hold each of them twice, and then asks for two: slimMaker writes each once, so its low-mass regions stayed empty. EwkFullHad2018
# took every b quark inside a large jet for a tag (it loads a tool for the tag rate and never asks it): now each b is tagged with the 85% of its paper's working
# point on track jets, inside the large jets and outside them, where a tag vetoes the event. Compiler,
# headers and the list of libraries are the image's own; every routine that is not mended writes the same output as before, byte for byte.
mkdir build; (cd build; "$TOOLS/bin/in-image" simpleanalysis /bin/bash -ec '
  s=/usr/SimpleAnalysis; cp $s/src/SimpleAnalysisCodes/src/*.cxx $s/src/SimpleAnalysisFramework/util/simpleAnalysis.cxx .
  # The two four-lepton routines lost hadronic taus by chance: beside muons they gave overlapRemoval the distance itself for a radius and 0.2 for a word of
  # bits, so a tau went whenever the rounded distance came out larger, at any distance: each muon took about half of them. Now the radius is 0.2, as their papers say.
  for f in ANA-SUSY-2016-21.cxx ANA-SUSY-2018-02.cxx; do test "$(grep -c "return t\.DeltaR(m);\|return 1\.e5;" $f)" = 2; sed -i "s/return t\.DeltaR(m);/return 0.2f;/; s/return 1\.e5;/return 0.f;/" $f; done
  # The older of the two also left out two cuts of its regions with taus, SR1 and SR2: taus above 30 GeV and the Z veto (Table 4, page 11, of arXiv:1804.03602).
  f=ANA-SUSY-2016-21.cxx; sed -i -e "s/N_SignalLep == 3 && N_SignalTau >= 1 && Meff > 700/N_SignalLep == 3 \&\& countObjects(signalTaus, 30, 2.47) >= 1 \&\& ZVeto \&\& Meff > 700/" \
    -e "s/N_SignalLep == 2 && N_SignalTau >= 2 && Meff > 650/N_SignalLep == 2 \&\& countObjects(signalTaus, 30, 2.47) >= 2 \&\& ZVeto \&\& Meff > 650/" $f
  test "$(grep -c "countObjects(signalTaus, 30, 2.47) >= [12] && ZVeto" $f)" = 2
  # The routine of the stop search with a b jet and a lepton took the truth label of a jet for a b tag and asked looser leptons than its paper (Section 4 of
  # arXiv:1710.05544): a tag of MV2c10 at 77%, loose baseline electrons, tight signal electrons, medium muons, signal muons within |eta| 2.5.
  f=ANA-SUSY-2016-29.cxx; sed -i -e "s/pass(TrueBJet)) leadb1j/pass(BTag77MV2c10)) leadb1j/" -e "s/getMuons(10,2.7, MuLoose)/getMuons(10,2.7, MuMedium)/" -e "s/getElectrons(10, 2.47, EVeryLooseLH)/getElectrons(10, 2.47, ELooseLH)/" \
    -e "s/ELooseLH|ED0Sigma5/ETightLH|ED0Sigma5/" -e "s/filterObjects(baseMuons, 40, 2.7,/filterObjects(baseMuons, 40, 2.5,/" $f
  test "$(grep -c "pass(BTag77MV2c10)) leadb1j\|getMuons(10,2.7, MuMedium)\|getElectrons(10, 2.47, ELooseLH)\|ETightLH|ED0Sigma5\|filterObjects(baseMuons, 40, 2.5," $f)" = 6
  grep -q "mll_minMT - Zmass)> 10" ANA-SUSY-2016-24_3L.cxx; sed -i "/mll_minMT - Zmass)> 10/d" ANA-SUSY-2016-24_3L.cxx
  grep -q "numHiggs = 0.5\*numHiggs;" ANA-SUSY-2020-16.cxx; sed -i "/numHiggs = 0.5\*numHiggs;/d" ANA-SUSY-2020-16.cxx
  f=ANA-SUSY-2018-41.cxx; sed -i -e "1i #include \"TRandom3.h\"" -e "s/int fatJet2NGATrkB85 = 0;/&\n  int nbOut = ntrackbjets; TRandom3 draw(1 + static_cast<unsigned>(1000.*met)); auto tagged = [\&draw](int n) { int k = 0; while (n-- > 0) k += draw.Rndm() < 0.85; return k; };/" \
    -e "s/fatJet\([12]\)NGATrkB85 = \(fatjets.at([01]).getNBtags()\);/nbOut -= \2; fatJet\1NGATrkB85 = tagged(\2);/" -e "s/if(ntrackbjets-fatJet1NGATrkB85-fatJet2NGATrkB85 == 0){/if(nbOut >= 0 \&\& tagged(nbOut) == 0){/" $f
  test "$(grep -c "tagged(fatjets.at([01]).getNBtags())\|tagged(nbOut) == 0\|auto tagged =" $f)" = 4
  export CPLUS_INCLUDE_PATH=$ROOT_INCLUDE_PATH:$s/src/SimpleAnalysisFramework:$s/src/SimpleAnalysisFramework/util
  ls *.cxx | xargs -P "$0" -I{} g++ -c -O2 -fPIC -std=c++17 -DROOTCORE -DROOTCORE_RELEASE_SERIES=212 -DXAOD_ANALYSIS -DXAOD_STANDALONE {}
  g++ *.o -o "$1/simpleAnalysis" -L$s/lib $(tr : "\n" <<< "$LD_LIBRARY_PATH" | sed "s/./-L&/") $(objdump -p $s/bin/simpleAnalysis | sed -n "s/^ *NEEDED *lib\(.*\)\.so.*/-l\1/p") -Wl,--allow-shlib-undefined' "$J" "$T")
printf '#!/bin/bash\nd=${BASH_SOURCE[0]%%/*}; exec "$d/in-image" simpleanalysis "$d/../simpleanalysis/simpleAnalysis" "$@"\n' > "$TOOLS/bin/simpleAnalysis"
cat > "$TOOLS/bin/slimMaker" <<'END'
#!/bin/bash
# For slimMaker only neutrinos and 1000022 are invisible. Another stable new particle becomes a jet or is lost: the first events tell its code.
for f in ${*//[=,]/ }; do [[ -s $f && $f == *hepmc* ]] || continue; case $f in *.gz) zcat "$f";; *) cat "$f";; esac 2> /dev/null | head -c 20000000 | awk '
/^HepMC::Asciiv3/ { id = 4 } /^HepMC::IO_GenEvent/ { id = 3 }
$1 == "P" && id && $(id + 6) == 1 { c = $id < 0 ? -$id : $id; if (c > 16 && c < 100 && c != 21 && c != 22 || c > 1000000 && c < 10000000 && c !~ /^([12]00001[246]|10000(22|23|25|35|39|45))$/) n[c] }
END { for (c in n) s = s " " c; if (s) print "Stable and new:" s ". slimMaker takes it for a jet or drops it: rename what is invisible to 1000022 in the event file." > "/dev/stderr" }'; done
exec "${BASH_SOURCE[0]%/*}/in-image" simpleanalysis slimMaker "$@"
END
chmod +x "$TOOLS/bin/"{simpleAnalysis,slimMaker}
# For the check: one hand-made event of chargino pairs, W bosons to e nu and mu nu, at the end of the decays and with no momentum of anything
# else, so that mT2 = sqrt(2 (|pT1| |pT2| + pT1.pT2)) = 184.116 GeV exactly (massless leptons and invisible particles, no upstream momentum).
# Leptons (150, 30, 40) and (-40, 120, -60) GeV; two neutrinos and two neutralinos balance them. Made with pyhepmc.
cp "$SRC/recipes/simpleanalysis-event.hepmc" "$T/event.hepmc"
# Its analyses with their papers, for find-analysis (papers found on HEPData by the name of each analysis's file, which ATLAS links there).
# The image has the source of EwkCompressedVBF2018 but was built without it.
(printf 'framework\tanalysis\texperiment\tpaper\tTeV\tfb-1\ttitle\n'; grep -P '^simpleanalysis\t(?!EwkCompressedVBF2018\t)' "$SRC/recipes/searches.tsv") > "$T/analyses.tsv"

# mapyde comes with the environment `main`. Only its start program is put here: every stage runs with the installed tools, not in a container.
cp "$SRC/recipes/mapyde-start.py" "$T/start.py"
printf '#!/bin/bash\nexec "${BASH_SOURCE[0]%%/*}/in-env" main python3 "%s/start.py" "$@"\n' "$T" > "$TOOLS/bin/mapyde"; chmod +x "$TOOLS/bin/mapyde"
# Its converter from Delphes to SimpleAnalysis looks for the headers and the library in the layout of a Delphes source folder.
mkdir -p "$T/delphes/external"; cd "$T/delphes"
ln -s ../../detector/include/classes classes; ln -s ../../../detector/include/ExRootAnalysis external/ExRootAnalysis; ln -s ../../detector/lib/libDelphes.so libDelphes.so
[[ -e classes/DelphesClasses.h && -e external/ExRootAnalysis/ExRootTreeReader.h && -e libDelphes.so ]]
# Its scripts, repaired in this copy. SAtoJSON.py kept only positive weights, summed numpy float32 that json cannot write, and took each
# channel's number from pyhf's sorted list, while the patch addresses channels in the order of the file.
# mapyde-start.py makes it the folder {{MAPYDE_SCRIPTS}} of the templates.
cp -r "$TOOLS/main/share/mapyde/scripts" "$T/scripts"
convert="$T/scripts/SAtoJSON.py"
sed -i -e 's/branches\[SAname\] > 0/branches[SAname] != 0/g' \
       -e 's/sum(branches\[SAname\]\[mask\])/sum(map(float, branches[SAname][mask]))/' \
       -e 's/for channel in ws.channels:/for c_index, original in enumerate(spec["channels"]):/' \
       -e 's/c_index = ws.channels.index(channel)/channel = original["name"]/' "$convert"
grep -q 'sum(map(float, ' "$convert"
grep -q 'channel = original\["name"\]' "$convert"
[[ $(grep -c 'branches\[SAname\] != 0' "$convert") == 2 ]]
# muscan.py writes the scan of the limit with arrays of numpy in it; json writes them as lists.
sed -i 's/json.dump(jsonoutput, jsonoutputfile, indent=4)/json.dump(jsonoutput, jsonoutputfile, indent=4, default=lambda o: o.tolist())/' "$T/scripts/muscan.py"
grep -q 'default=lambda o: o.tolist()' "$T/scripts/muscan.py"
# Its card for merged jets kept every number of jets inclusive (0), so events counted twice: Z with up to two jets came out 23% above the rate of Z.
card="$TOOLS/main/share/mapyde/cards/pythia/pythia8_card_MLM.dat"
sed -i 's/^\(JetMatching:exclusive *= *\)0/\12/' "$card"
grep -q '^JetMatching:exclusive *= *2' "$card"
# Its detector cards for ATLAS are older copies of that of Delphes and get the same repairs; the efficiencies of their b tags stay. As mapyde ships them, they stay in the folder as_shipped.
# They left the muons out of the missing momentum, and Delphes2SA.py put them in: with any other card it counted them twice. Now they are in it in every card, and the converter leaves it
# as it is. A card from elsewhere that leaves them out is completed at the start of the detector step (mapyde-start.py).
sed -i '/# remove muons from MET/,/metvec = metvec - muonvec/d' "$T/scripts/Delphes2SA.py"
[[ $(grep -c 'muons.Add(\|metvec' "$T/scripts/Delphes2SA.py") == 5 ]]
. "$SRC/recipes/cards/electrons.sh"; . "$SRC/recipes/cards/jets.sh"
C="$TOOLS/main/share/mapyde/cards/delphes"; mkdir -p "$C/as_shipped"
for card in "$C"/delphes_card_ATLAS*.tcl; do
  o="$C/as_shipped/${card##*/}"; [[ -f $o ]] || cp "$card" "$o"
  if grep -q '^module LeptonDressing ElectronFilter' "$o"; then cp "$o" "$card"; else electrons ATLAS < "$o" > "$card"; fi  # where the original has them in already
  [[ $(grep -cE '\* min\(sqrt|^module LeptonDressing' "$card") == 4 ]]
  "$TOOLS/bin/in-env" main python3 -B "$SRC/recipes/cards/invisible.py" "$card"
  sed -i -E 's/^( *set ParameterR) 0\.6 *$/\1 0.4/' "$card"; [[ $(grep -cE '^ *set ParameterR 0\.4 *$' "$card") == 2 ]]  # SimpleAnalysis selects jets of 0.4; those of 0.6 hold more, and events without a jet were a seventh too few
  # A jet takes the flavour of a quark within a distance, 0.1 less than its radius as in $TOOLS/cards/delphes: with 0.5 for jets of 0.4, 4 to 26% too many events had two b tags (cards/tag-card.py)
  sed -i -E '/^module JetFlavorAssociation /,/^\}/ s/^( *set DeltaR) 0\.5 *$/\1 [expr {$::FastJetFinder::ParameterR - 0.1}]/' "$card"; [[ $(grep -cF 'ParameterR - 0.1}]' "$card") == 1 ]]
  scale ATLAS "$card"; threshold "$card"; as_atlas "$card"; late "$card"
done
# Its program wrote a run option into the first line of the card with that name, also into a commented one, and MadGraph takes the last: ordered
# with lhaid = 247000, it generated with 260000. Now a comment stays a comment, and every other line of a card can be set. The switch for
# multiparton interactions had no end of line, so the next line of the card ran into it.
program=$(ls "$TOOLS"/main/lib/python3*/site-packages/mapyde/backends/madgraph.py | tail -n 1)  # an environment may hold a link python3.1 beside python3.12
sed -i -e 's/(?P<value>\[^\\s\]+)\\s\*=\\s\*(?P<key>\[a-z_0-9\]+)\\s\*\\!\.\*\$/(?P<value>[^\\s#!][^=!]*?)\\s*=\\s*(?P<key>\\w+)\\s*(?:!.*)?$/' \
       -e 's/"partonlevel:mpi = \(o[nf]*\)"/"partonlevel:mpi = \1\\n"/' "$program"
grep -qF '(?P<value>[^\s#!][^=!]*?)\s*=\s*(?P<key>\w+)\s*(?:!.*)?$' "$program"
[[ $(grep -c '"partonlevel:mpi = o[nf]*\\n"' "$program") == 2 ]]
# The published likelihoods that mapyde ships, for find-analysis.
(printf 'framework\tanalysis\texperiment\tpaper\tTeV\tfb-1\ttitle\n'; grep -P '^mapyde\t' "$SRC/recipes/searches.tsv") > "$T/analyses.tsv"

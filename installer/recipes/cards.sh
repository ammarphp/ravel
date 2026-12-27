# Delphes cards with the jet radius of Run 2 and 3, and cards for dark showers: the shower card of the guide, detector cards in which new invisible particles are invisible, the card maker of
# arXiv:2103.01238, and the MadGraph cards of the two semi-visible-jet templates. cards-check.py runs the first three on a calculation with a known answer.
use pythia   # its Python
R="$SRC/recipes/cards"
mkdir -p "$T/pythia" "$T/delphes" "$T/madgraph"
cp "$R/dark-shower.cmnd" "$T/pythia/"
. "$R/jets.sh"  # their scale, their threshold, ATLAS's missing momentum, and what decays behind the tracker
# Everyone takes the ATLAS and CMS cards from Delphes's own folder. So tag-card.py changes them there; as Delphes ships them they stay in the folder as_shipped.
C="$TOOLS/detector/cards"; mkdir -p "$C/as_shipped"
for c in $(grep -l "^module BTagging BTagging {" "$C"/delphes_card_{ATLAS,CMS}*.tcl); do
  o="$C/as_shipped/${c##*/}"; [[ -f $o ]] || cp "$c" "$o"
  cp --remove-destination "$o" "$c"; d=${c##*_card_}; d=${d%%[_.]*}; point=77; [[ $d == ATLAS ]] || point=M
  "$TOOLS/bin/in-env" detector python -B "$R/tag-card.py" $d "$c" $point
  [[ $(grep -c 'set DeltaR 0\.5' "$c") == 0 ]]
  python "$R/invisible.py" "$c"  # gravitinos, sneutrinos, dark matter: Delphes took them for hadrons
  [[ $c == *PileUp* ]] || { scale ${d}_shipped "$c"; threshold "$c"; [[ $d == CMS ]] || as_atlas "$c"; }
  [[ $c == *CSCCluster* ]] || late "$c"  # not in the card for particles that decay in the muon chambers
done
# The standard cards build jets of radius 0.6 and 0.5, as in Run 1. Above many a setting they have a commented line with the same words: a program that
# changed the first match changed the comment, and the efficiency of the card stayed in force. These lines go.
. "$R/electrons.sh"  # and hard electrons measured by the calorimeter
for d in ATLAS CMS; do
  sed -E -e '/^ *# *(set|add) /d' -e 's/^( *set ParameterR) 0\.[56] *$/\1 0.4/' "$C/delphes_card_$d.tcl" | electrons $d > "$T/delphes/delphes_card_${d}_R04.tcl"
  [[ $(grep -cE '^ *set ParameterR 0\.4$|\* min\(sqrt|^module LeptonDressing' "$T/delphes/delphes_card_${d}_R04.tcl") == 6 ]]  # jets and true jets; electrons: three regions, photons
  scale $d "$T/delphes/delphes_card_${d}_R04.tcl"
  cp "$T/delphes/delphes_card_${d}_R04.tcl" "$T/delphes/delphes_card_${d}_dark.tcl"
  python "$R/invisible.py" "$T/delphes/delphes_card_${d}_dark.tcl" 51 53 4900111 4900113 4900211 4900213  # the dark mesons by name, should the table of Delphes ever learn them
done
tar xzf "$D"/src/dark_showers_tool-*.tar.gz
mkdir "$T/dark-showers-tool"
cp -r dark_showers_tool-*/{dark_shower.py,dark_shower_two_flavor.py,data,cards,README.md} "$T/dark-showers-tool/"
tar xzf "$D"/src/SVJProduction-*.tar.gz
cp -r SVJProduction-*/data/DMsimp_SVJ_s_spin1/mg_input_templates "$T/madgraph/svj-s_spin1"
cp -r SVJProduction-*/data/DMsimp_SVJ_t/mg_input_templates "$T/madgraph/svj-t"
cp "$R/cards-check.py" "$R/svj-chain.py" "$R/tag-card.py" "$R/invisible.py" "$R/INDEX.tsv" "$T/"

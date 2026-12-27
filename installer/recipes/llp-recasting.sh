# The public recasting codes of long-lived-particle searches (LLP Recasting Repository). Each folder's README says what a code needs and what it
# was checked against. They open their data by a path relative to their own folder: that becomes the full path, so that they run from a worker's folder.
use detector
tar xf "$D"/src/llp-recastingCodes-*.tar.gz; cp -r recastingCodes-*/. "$T"/; cd "$T"
mkdir -p bin python etc/conda/activate.d
build() {  # FOLDER SOURCE PROGRAM DATA...
  local d=$1 s=$2 p=$3; shift 3
  for f in "$@"; do sed -i "s|\"$f\"|\"$T/$d/$f\"|" "$d/$s"; grep -q "\"$T/$d/$f\"" "$d/$s"; done
  g++ -O2 -o "bin/$p" "$d/$s" $(pythia8-config --cxxflags --libs) $(root-config --cflags --glibs) -lz
}
build HSCPs/CMS-EXO-12-026 recastCode/main_hscp.cc llp-cms-exo-12-026 recastCode/CMS_data/EXO13006_ASCII_TABLES_ALL.root
build HSCPs/ATLAS-SUSY-2016-32 recastCode/main_HSCP.cc llp-atlas-susy-2016-32-hscp recastCode/ATLAS_data/HEPData-ins1718558-v2-root.root
build HSCPs/ATLAS-SUSY-2016-32 recastCode/main_Rhadron.cc llp-atlas-susy-2016-32-rhadron recastCode/ATLAS_data/HEPData-ins1718558-v2-root.root
# Its cards name a setting that this Pythia does not know: no event was made, and the code printed nan. Its acceptance was a share of the events with
# trigger and four jets, for light mediators three times CMS's, which is a share of all events.
sed -i '/altHadronSpecies/d' EmergingJets/CMS-EXO-18-001/pythiacode/*.cmnd; sed -i 's|/nEvs2*)|/nEvent)|' EmergingJets/CMS-EXO-18-001/pythiacode/maindEJ.cc
build EmergingJets/CMS-EXO-18-001/pythiacode maindEJ.cc llp-cms-exo-18-001 Iter_5.csv fig14_d0_resolution_pT.csv
# Five codes read the output of a Delphes with one more module, which keeps the new particles with their decays. The FastJet in it names a member that
# does not exist, and this compiler refuses that.
tar xf Delphes_LLP/DelphesLLP.tar.gz; rm Delphes_LLP/DelphesLLP.tar.gz DisplacedVertices/*/DelphesLLP.tar.gz
(cd DelphesLLP; rm *.so; sed -i 's/this->_Et/this->_pT/' external/fastjet/plugins/D0RunIICone/ProtoJet.hpp; ./configure; make -j"$J"; rm -rf tmp)
# The program for the other version of HepMC reads no event and says so only in a warning.
printf '#!/bin/bash\nv=3; head -n 4 "${3-}" 2>/dev/null | grep -q IO_GenEvent && v=2\nexec "%s/DelphesLLP/DelphesHepMC$v" "$@"\n' "$T" > bin/llp-delphes; chmod +x bin/llp-delphes
# They are Python with ROOT. The packages that this environment lacks are linked from those that have them, all with the same Python and NumPy (a whole
# environment on the path would bring a second C++ library, and ROOT stops); a progress bar does nothing here.
P=lib/python3.12/site-packages; ln -s "$TOOLS"/main/$P/{pandas,scipy,dateutil,pyhepmc*} "$TOOLS/rivet/$P/pyslha" python/
printf 'class ProgressBar:\n    def __init__(self, **k): pass\n    def start(self, *a): pass\n    update = finish = start\n\n\ndef ETA(**k): pass\n\n\nPercentage = Bar = RotatingMarker = ETA\n' > python/progressbar.py
printf 'use detector\nexport PYTHONPATH=%s LD_LIBRARY_PATH=%s ROOT_INCLUDE_PATH=%s\n' "$T/python" "$T/DelphesLLP" "$T/DelphesLLP:$T/DelphesLLP/external" > etc/conda/activate.d/llp-recasting.sh
script() {  # FOLDER SOURCE PROGRAM. Events of Pythia alone have one weight, not two. This NumPy has no cross product in two dimensions. A list class of
  # ROOT that is imported past ROOT loses the first entry of every list, here the leading jet, without a warning.
  sed -i "s|\./DelphesLLP|$T/DelphesLLP|; s|\./MG5/HEPTools/pythia8/lib|$T/DelphesLLP|; s|\./ATLAS_data|ATLAS_data|; s|\([\"']\)ATLAS_data/|\1$T/$1/ATLAS_data/|
    s|Weight\.At(1)|Weight.At(min(1, tree.Weight.GetEntries()-1))|; s|np\.cross(vTrack,pTrack)|x*pTrack[1]-y*pTrack[0]|; s|^from cppyy.gbl import|from ROOT import|" "$1"/*.py
  printf '#!/bin/bash\nexec python "%s" "$@"\n' "$T/$1/$2" > "bin/$3"; chmod +x "bin/$3"
}
script HSCPs/ATLAS-SUSY-2018-42 atlas_susy_2018_42_Recast.py llp-atlas-susy-2018-42
script DisplacedLeptons/ATLAS-SUSY-2018-14 computeEfficiencies.py llp-atlas-susy-2018-14
script DisplacedVertices/ATLAS-SUSY-2018-13_ALessa atlas_susy_2018_13_Recast.py llp-atlas-susy-2018-13
# Its limits: this NumPy makes no number of a list with one entry, and atlas_susy_2018_13_UpperLimits.py then wrote 0 in place of the limit
sed -i 's/float( *mu *)/float(np.ravel(mu)[0])/' DisplacedVertices/ATLAS-SUSY-2018-13_ALessa/statisticalTools/simplifiedLikelihoods.py
script DisplacedVertices/ATLAS-SUSY-2016-08_ALessa atlas_susy_2016_08_Recast.py llp-atlas-susy-2016-08
script DisappearingTracks/ATLAS-SUSY-2018-19 computeEfficiencies.py llp-atlas-susy-2018-19
script DisplacedJets/ATLAS-EXOT-2019-23 getEffsFromHepMC.py llp-atlas-exot-2019-23
printf 'framework\tanalysis\texperiment\tpaper\tTeV\tfb-1\ttitle\n' > analyses.tsv; grep -P '^llp-recasting\t' "$SRC/recipes/searches.tsv" >> analyses.tsv

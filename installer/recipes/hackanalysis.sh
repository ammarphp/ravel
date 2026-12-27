# HackAnalysis: searches with long-lived particles, soft leptons and one jet, on generated events. Built with the Pythia, FastJet and YODA of Rivet.
use rivet
tar xf "$D"/src/HackAnalysis_v2.4.tar.gz; mv HackAnalysis_v2.4/* "$T"; cd "$T"
# Its YAML reader is the yaml-cpp that YODA bundles in its sources (namespace YODA_YAML): the conda YODA has the symbols but not the headers.
# The headers must be those of the same YODA.
test "$(yoda-config --version)" = 2.1.5
mkdir yaml; tar xf "$D"/src/yoda-2.1.5.tar.gz -C yaml --strip-components=3 --wildcards '*/src/yamlcpp/*'
# Its own RestFrames (edited to work without ROOT) is used by its soft-lepton searches.
printf 'hepmcpath=%s\npythia8path=%s\nfastjetpath=%s\nYODApath=%s\nYAMLpath=%s\nUSEYODATWO=1\nUSE_RESTFRAMES=1\n' "$CONDA_PREFIX"{,,,} "$T/yaml" > Paths.inc
# ATLAS_EXOT_2022_04 asks six networks that its authors give out on their own (Zenodo record 14610411, CC-BY-4.0, in files.tsv). The library that reads them is
# the one of CheckMATE; its headers lie one folder deeper than the build looks. The networks go where the program looks for its data.
test -f "$TOOLS/checkmate/include/onnxruntime/onnxruntime_cxx_api.h"
mkdir -p onnx DATA/ATLAS_EXOT_2022_04
ln -sfn "$TOOLS/checkmate/include/onnxruntime" onnx/include; ln -sfn "$TOOLS/checkmate/lib" onnx/lib
cp "$D"/data/hackanalysis/*_model.onnx DATA/ATLAS_EXOT_2022_04/
printf 'ONNXPATH=%s\n' "$T/onnx" >> Paths.inc
make -j"$J"
ls analyse{PYTHIA,PYTHIA_LHE,HEPMC}.exe
ldd analysePYTHIA.exe | grep -q libonnxruntime  # without the library the build leaves the routine out and says nothing
(head -1 "$TOOLS/rivet/analyses.tsv"; grep -P '^hackanalysis\t' "$SRC/recipes/searches.tsv") > "$T/analyses.tsv"

# MadDM 3.2.13: relic density, direct and indirect detection of dark matter, as a plugin of MadGraph 2.9.27.
# Not 3.7.0: MadDM 3.2.13 calls MadGraph functions whose arguments changed after 2.9 (write_source_makefile). It is written for Python 2,
# so its files are converted to Python 3 here (lib2to3 of MadGraph's Python 3.10).
# MadDM keeps its options and its spectra tables in MadGraph's own folder, so it gets its own copy of MadGraph (160 MB) with the tables beside it.
use build
use madgraph-2.9
cp -a "$TOOLS/madgraph-2.9/mg5" "$T/mg5"; cd "$T/mg5"
tar xf "$D/src/maddm_V3.2.13.tar.gz" -C PLUGIN; tar xf "$D/data/PPPC4DMID_V1.16.tar.gz"
python -W ignore -m lib2to3 -w -n PLUGIN/maddm > /dev/null 2>&1
# Its indirect-detection output asks for MadGraph's helicity recycling, whose routines it does not write (undefined ffv4p1n_2_ at the link).
sed -i "s|do_output('indirect %s/%s' % (path, directory))|do_output('indirect %s/%s --hel_recycling=False' % (path, directory))|" PLUGIN/maddm/maddm_interface.py
# Its fast (inclusive) <sigma v> takes sigma at one particle's velocity v and multiplies by v, not by the relative velocity 2v (the 2.d0 is
# commented out): half of its default method and of micrOMEGAs, channel by channel at SPS1a. The factor is put back.
sed -i 's|\*pbtocm3\*vID_natural  ! 2.d0|*pbtocm3*vID_natural*2.d0  ! relative velocity|' PLUGIN/maddm/Templates/src/maddm.f
[[ $(grep -c 'vID_natural\*2.d0' PLUGIN/maddm/Templates/src/maddm.f) == 2 ]]
# For direct detection it merges its operators into the model with "add model", which writes into MadGraph's models folder: read-only
# in a session and a recorded run, so any new model stopped at "define darkmatter". The merged model then goes into the working folder.
sed -i "/eff_dm_name,DM.get('name'))/a\\            if not os.access(pjoin(MG5DIR, 'models'), os.W_OK):\\n                mg5_command += ' --output=%s' % pjoin(os.getcwd(), '%s__%s' % (os.path.basename(self._curr_model.get('modelpath')), EFT))" PLUGIN/maddm/maddm_interface.py
grep -q "mg5_command += ' --output=" PLUGIN/maddm/maddm_interface.py
cp PLUGIN/maddm/maddm bin/maddm
echo "pppc4dmid_path = $T/mg5/PPPC4DMID" >> input/mg5_configuration.txt
# Its default method builds Python modules with numpy.distutils, which the setuptools 84 of madgraph-2.9 breaks
# ("Compiler.__init__() takes from 1 to 3 positional arguments"); the distutils of Python 3.10 itself still works.
printf '#!/bin/bash\nexport SETUPTOOLS_USE_DISTUTILS=stdlib\nexec "${BASH_SOURCE[0]%%/*}/in-env" madgraph-2.9 python "%s/bin/maddm" "$@"\n' "$T/mg5" > "$TOOLS/bin/maddm"; chmod +x "$TOOLS/bin/maddm"
. "$SRC/recipes/theory/proof.sh"
# At its first indirect detection MadDM offers to download Pythia 8 and DRAGON. It is answered here, once, with no:
# the fast mode with the PPPC4DMID tables needs neither, and a recorded run has no network.
# The proof point, SPS1a (the card of MadGraph's MSSM model), is generated and compiled now, while the folder can be written; the check runs a copy.
printf 'import model MSSM_SLHA2\ndefine darkmatter n1\ngenerate indirect_detection\npythia8 noinstall\ndragon noinstall\ndragon_data_from_galprop noinstall\n\noutput %s/test/sps1a\n' "$T" > "$T/test/make.mdm"
"$TOOLS/bin/maddm" "$T/test/make.mdm" < /dev/null  # a question left open at the end is answered by the end of input
# The proof with both methods. The default one compiles the whole process again in its copy (5 minutes), so the readiness check runs
# only the fast one.
"$TOOLS/bin/theory-check" maddm reshuffling inclusive

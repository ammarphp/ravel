# MadGraph, ready to run from a read-only folder without a network. The same file serves both versions.
use build   # only for the checks of the compilers; MadGraph's own environment comes first
use "${T##*/}"
tar xf "$D"/src/MG5_aMC_v"${T##*-}"*.tar.gz; mv MG5_aMC_v* "$T/mg5"; cd "$T/mg5"
# Two links of 3.7.0 point to files that moved.
[[ -e vendor/SudGen/NNPDFDriver.f || ! -L vendor/SudGen/NNPDFDriver.f ]] || ln -sf ../../Template/Common/Source/PDF/NNPDFDriver.f vendor/SudGen/NNPDFDriver.f
[[ ! -L Template/NLO/MCatNLO/include/pineappl_maxproc.inc ]] ||
  printf '      integer mxpdflumi\n      integer max_nproc\n      parameter(mxpdflumi=1,max_nproc=1)\n' > Template/NLO/SubProcesses/pineappl_maxproc.inc  # each process writes its own
! find . -xtype l | grep . || { echo "dead links remain"; exit 1; }
# "All cores" means the cores of this step, not of the machine. CPUS is set by the site file.
grep -rl 'multiprocessing.cpu_count()' madgraph | xargs sed -i "s/multiprocessing.cpu_count()/min(len(os.sched_getaffinity(0)), int(os.environ.get('CPUS') or 4096))/"
grep -L '^import os\|^ *import os' $(grep -rl sched_getaffinity madgraph) | grep . && { echo "a file above uses os and does not import it"; exit 1; }
# 3.7.0 sets the scales and clusters the jets of a grouped process on momenta in the wrong order (its issue 453, repaired in 3.8.2), and does so
# while it only probes the channels (repaired in 3.7.1). Matched samples stop with "Clustering failed"; others get a rate that is a few percent low.
f=madgraph/iolibs/template_files/super_auto_dsig_group_v4.inc
if grep -q 'update_scale_coupling(pp, wgt)' $f; then
  sed -i 's/IF (VECSIZE_MEMMAX.LE.1) THEN/IF (VECSIZE_MEMMAX.LE.1.and.imode.ne.5) THEN/; s/update_scale_coupling(pp, wgt)/update_scale_coupling(p1, wgt)/' $f
  [[ $(grep -c 'imode.ne.5\|update_scale_coupling(p1, wgt)' $f) == 2 ]]
fi
# make builds each module of this library twice at the same time, once for the object and once for the .mod file. Now and then one compiler
# removes the other's file, and the run ends without events. One at a time takes a few seconds more, once per process folder.
f=Template/Common/Source/PDF/gammaUPC/makefile
[[ ! -f $f ]] || echo .NOTPARALLEL: >> $f
# 3.7.0 keeps a coupling that runs as an array and one that does not as a number. A quark loop between gluons and a photon, real or virtual, hands
# both to one function, and gfortran refuses the process ("Rank mismatch between actual argument"): no events. The function reads the first element of
# the array, which is the right value, so the compiler may let it pass. Every new process folder gets its options from this file.
f=Template/LO/Source/.make_opts
sed -i 's/^FFLAGS += \$(GLOBAL_FLAG)$/& -fallow-argument-mismatch/' $f
grep -q 'GLOBAL_FLAG) -fallow-argument-mismatch$' $f
# The shower runs in parts, one per core. Each part reports the sum of its event weights, and MadGraph adds the parts, so the merged rate
# it printed was the number of events times too large (the weights in the HepMC file are right). Divide by the number of events.
f=madgraph/interface/madevent_interface.py
sed -i "s|# PY8_extracted_information\['cross_sections'\]\[key\]\[0\] /= float(n_added)|PY8_extracted_information['cross_sections'][key][0] /= float(sum(partition_for_PY8))|
        s|\(math.sqrt(PY8_extracted_information\['cross_sections'\]\[key\]\[1\])\) / float(n_added)|\1 / float(sum(partition_for_PY8))|" $f
[[ $(grep -c 'float(sum(partition_for_PY8))' $f) == 2 ]]
# When MadGraph computes widths, it sets every partial width below 0.1 GeV of a coloured particle to zero, because such a particle forms a hadron first.
# A squark close in mass to what it decays to was then stable, and Pythia lost 24 of 25 events. Here the width stays, and the log says so.
f=madgraph/interface/madgraph_interface.py
sed -i '/lower than QCD scale:%s\. Set it to zero/,/^ *\(value = 0\|continue\)$/{s/^\( *\)\(value = 0\|continue\)$/\1pass/; s/Set it to zero\./It is kept, though the particle forms a hadron before it decays./}' $f
[[ $(grep -c 'lower than QCD scale:%s\. It is kept' $f) == 2 && $(grep -A9 'lower than QCD scale:%s\. It is kept' $f | grep -c '^ *pass$') == 2 ]]
# The program that showers the events of a process with Pythia, and matches jets.
mkdir HEPTools; tar xf "$D"/src/MG5aMC_PY8_interface-*.tar.gz -C HEPTools; mv HEPTools/MG5aMC_PY8_interface-* HEPTools/MG5aMC_PY8_interface
cd HEPTools/MG5aMC_PY8_interface; p=$TOOLS/pythia
# Pythia's flags carry -DGZIP: without it Pythia cannot read MadGraph's events.lhe.gz, and the interface then waits forever for an event.
# It must stop instead when Pythia cannot start.
sed -i 's/^\( *\)pythia\.init();/\1if (!pythia.init()) { cerr << "ERROR: Pythia could not start, see above" << endl; return 1; }/' MG5aMC_PY8_interface.cc
[[ $(grep -c 'if (!pythia.init())' MG5aMC_PY8_interface.cc) == 2 ]]
"$CXX" $("$p/bin/pythia8-config" --cxxflags) -w MG5aMC_PY8_interface.cc -o MG5aMC_PY8_interface $("$p/bin/pythia8-config" --libs) -lHepMC
sed -n 's/^version = *//p' "$T/mg5/VERSION" > MG5AMC_VERSION_ON_INSTALL; python get_pythia8_version.py "$p" | tr -d '\n' > PYTHIA8_VERSION_ON_INSTALL; cat ./*_ON_INSTALL
cd "$T/mg5"
cat > input/mg5_configuration.txt <<END
pythia8_path = $TOOLS/pythia
mg5amc_py8_interface_path = $T/mg5/HEPTools/MG5aMC_PY8_interface
ninja = $TOOLS/loops/lib
collier = $TOOLS/loops/lib
golem = None
lhapdf_py3 = $T/bin/lhapdf-config
fortran_compiler = gfortran
cpp_compiler = g++
pjfry = None
samurai = None
automatic_html_opening = False
auto_update = 0
run_mode = 2
acknowledged_v3.1_syntax = True
END
# Without this file MadGraph never looks for a new version. With it, a run that ends with quit on a writable installation asked the web and
# (3.7.0) stopped with TypeError: abs() of auto_update, read back as text after launch, although auto_update = 0 above.
rm -f input/.autoupdate
tar xf "$D/src/RunningCoupling.tgz" -C Template
# The compilers' own settings come first and set LDFLAGS; MadGraph then leaves out the -lstdc++ it adds itself, and a process at
# leading order with a PDF set of LHAPDF did not link. The name of this file sorts after theirs.
# Reweighting imports its matrix elements through numpy's f2py, and with this Python's setuptools that fails for every process ("Compiler.__init__() takes
# from 1 to 3 positional arguments but 4 were given"): the events come back without weights. With the distutils of Python itself it works.
mkdir -p "$T/etc/conda/activate.d"
printf 'export PYTHIA8DATA=%s\nexport LDFLAGS="$LDFLAGS -lstdc++"\nexport SETUPTOOLS_USE_DISTUTILS=stdlib\n' "$TOOLS/pythia/share/Pythia8/xmldoc" > "$T/etc/conda/activate.d/${T##*/}.sh"
[[ $T == *3.7 ]] && name=mg5_aMC || name=mg5_aMC-2.9
printf '#!/bin/bash\nexec "${BASH_SOURCE[0]%%/*}/in-env" %s python "%s/bin/mg5_aMC" "$@"\n' "${T##*/}" "$T/mg5" > "$TOOLS/bin/$name"
chmod +x "$TOOLS/bin/$name"
# MadGraph compiles and writes some of its own files at the first start and at the first loop process. Do both now, while it can be written.
# The loop has photons and must give events (see the compiler's refusal above).
printf 'import model loop_sm\ngenerate p p > e+ e- [QCD]\noutput %s/nlo\ngenerate g g > a a [noborn=QCD]\noutput %s/loop\nlaunch\nset nevents 10\n' "$PWD/../first" "$PWD/../first" > ../first.mg5
"$TOOLS/bin/$name" ../first.mg5
[[ -d ../first/nlo/SubProcesses && -f vendor/CutTools/includects/libcts.a ]]
[[ $(gunzip -c ../first/loop/Events/run_01/unweighted_events.lhe.gz | grep -c '<event>') == 10 ]] || { echo "two gluons into two photons gave no events"; exit 1; }
rm -rf ../first*

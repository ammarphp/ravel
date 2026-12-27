# micrOMEGAs 7.1.1: relic density and direct detection. A worker copies the folder (80 MB) to its own place and builds the model it needs there.
# None is built here: a built model keeps the path of its folder. From a copy it could add no process, left it out of the relic density and still
# ended with 0 (0.090 in place of 0.008 for a wino of 577 GeV).
use build
tar xf "$D/src/micromegas_7.1.1.tgz" -C "$T"; mv "$T"/micromegas_* "$T/micromegas"; cd "$T/micromegas"
sed -i 's/printf(" Can not \(compile %s\|load the\).*);/& exit(10);/' CalcHEP_src/c_source/dynamicME/dynamic_cs.c  # as shipped it leaves such a process out and ends with 0
[[ $(grep -c '); exit(10);' CalcHEP_src/c_source/dynamicME/dynamic_cs.c) == 3 ]]
export LD_LIBRARY_PATH="$TOOLS/build/lib"  # the Fortran library that the libraries of CalcHEP need at link time
make > /dev/null  # not in parallel: the first libraries of CalcHEP race when built together (serv.a truncated)
sed -i "s|-rdynamic -ldl|& -Wl,-rpath-link,$TOOLS/build/lib|" CalcHEP_src/FlagsForMake CalcHEP_src/FlagsForSh  # a worker's own link line finds it here
cp "$SRC/recipes/theory/mssm.c" MSSM/; cp "$SRC/recipes/theory/singlet.c" SingletDM/
. "$SRC/recipes/theory/proof.sh"

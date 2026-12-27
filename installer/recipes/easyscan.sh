# EasyScan_HEP runs with the main Python. Its nested sampler dynesty is laid beside it, where only it looks: in main it would be a new lock file.
# MultiNest, its other nested sampler, is left out: it is for non-commercial use only and needs a Fortran library with MPI. dynesty gives the same two
# results, a posterior and an evidence.
tar xf "$D"/src/EasyScan_HEP-*.tar.gz; mv EasyScan_HEP-*/ "$T/EasyScan"; cd "$T/EasyScan"
rm -rf ui utils scripts  # its web page, and examples for programs that are not here
"$TOOLS/main/bin/python3" -m zipfile -e "$D"/src/dynesty-*.whl src
# Its Metropolis step compares exp(-chi2) and not the likelihood exp(-chi2/2), so every width came out smaller by the square root of 2.
grep -q 'random() < exp(CurChisq-Chisq)' src/scanner.py
sed -i 's/random() < exp(CurChisq-Chisq)/random() < exp((CurChisq-Chisq)\/2)/' src/scanner.py
# A random seed in the input reached the start of the chains of emcee and nothing of dynesty, so every run gave other numbers. Both now draw from it.
grep -q '^    sampler = emcee.EnsembleSampler(' src/scanner.py; grep -q 'n_dims, nlive=n_live_points)$' src/scanner.py
sed -i -e 's/^    sampler = emcee.EnsembleSampler(/    numpy.random.seed(int(random()*2**32))\n&/' \
  -e 's/n_dims, nlive=n_live_points)$/n_dims, nlive=n_live_points, rstate=dynesty.utils.get_random_generator(int(random()*2**32)))/' src/scanner.py
"$TOOLS/main/bin/python3" -W ignore -m compileall -q .
cp "$SRC"/recipes/easyscan/{check.py,spheno.ini} "$T/"
printf '#!/bin/bash\nexec "%s/main/bin/python3" "%s/EasyScan/bin/easyscan.py" "$@"\n' "$TOOLS" "$T" > "$TOOLS/bin/easyscan"; chmod +x "$TOOLS/bin/easyscan"
mkdir "$T/proof"; cd "$T/proof"; PATH=$TOOLS/bin:$PATH "$TOOLS/main/bin/python3" ../check.py sampler  # one minute
cd ..; rm -rf proof

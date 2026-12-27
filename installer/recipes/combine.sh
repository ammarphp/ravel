# Combine, the statistics tool of CMS, from its public container image. unpack-image and in-image say how it starts without a container program.
"$SRC/recipes/unpack-image" "$D/images/combine/5da96967107b141708fd7c53a8565ce7844ae82bfd21b36e3c070f65f9d48020" "$T"
cp "$SRC/recipes/in-image" "$TOOLS/bin/"
for c in combine text2workspace.py combineCards.py; do
  printf '#!/bin/bash\nexec "${BASH_SOURCE[0]%%/*}/in-image" combine %s "$@"\n' $c > "$TOOLS/bin/$c"; chmod +x "$TOOLS/bin/$c"
done
cp "$T"/image/code/HiggsAnalysis/CombinedLimit/data/tutorials/counting/realistic-counting-experiment.txt "$T/example.txt"

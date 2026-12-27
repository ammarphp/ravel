# The public model library: every archive unpacked, converted to Python 3 once, loaded in both MadGraph versions from a read-only folder,
# each model run once on a process of its own (INDEX.tsv), and fill-svj for the two dark-shower templates.
use madgraph-3.7   # its Python; mg5_aMC and mg5_aMC-2.9 are on the path of the tools
export PATH="$TOOLS/bin:$PATH"
R="$SRC/recipes/models"
python "$R/build.py" "$D/models" "$T" "$J"
python "$R/index.py" "$T" "$SRC" "$J"
cp "$R/fill-svj.py" "$R/svj-proof.py" "$R/mgrun.py" "$T/"
printf '#!/bin/bash\nexec "${BASH_SOURCE[0]%%/*}/in-env" madgraph-3.7 python "%s/fill-svj.py" "$@"\n' "$T" > "$TOOLS/bin/fill-svj"; chmod +x "$TOOLS/bin/fill-svj"

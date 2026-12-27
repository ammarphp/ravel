# RAVEL's own small program: published efficiencies and resolutions for generated objects. It runs in the environment of the detector tool, which has ROOT.
cp "$SRC"/recipes/detected/*.py "$SRC/recipes/compared.tsv" "$T/"   # compared.tsv: how routines did behind it, for find-analysis
printf '#!/bin/bash\nexec "${BASH_SOURCE[0]%%/*}/in-env" detector python "%s/detected.py" "$@"\n' "$T" > "$TOOLS/bin/detected"; chmod +x "$TOOLS/bin/detected"

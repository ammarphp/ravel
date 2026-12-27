# signal-weights: background, signal and interference of a wide or interfering state as weights on one event sample, for every mass, width and sign.
# MadGraph's own reweighting calculates the loops again for each point. Here four calculations for each event serve all points.
cp "$SRC/recipes/signal-weights/signal-weights.py" "$T/"
printf '#!/bin/bash\nexec "%s/main/bin/python3" -B "%s/signal-weights.py" "$@"\n' "$TOOLS" "$T" > "$TOOLS/bin/signal-weights"; chmod +x "$TOOLS/bin/signal-weights"

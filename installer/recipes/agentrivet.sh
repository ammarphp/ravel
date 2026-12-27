# AgentRivet drafts a Rivet routine for a published measurement or search that has none. start.py lends it the model of the session in place of its three providers,
# search.py knows what a search needs beside that: the losses of the detector, and the authors' own cut table to be held against.
tar xf "$D/src/AgentRivet-0.2.0.tar.gz" --strip-components=1
mkdir -p "$T/lib" "$T/proof/lib/ravel"; cp -r agentrivet COPYING "$T/lib/"
cp "$SRC/recipes/agentrivet/"{start,search}.py "$T/"; cp "$SRC/recipes/agentrivet/"{check.sh,model.py,event.hepmc,memory.json,search.json} "$T/proof/"
cp "$SRC/../src/ravel/"{__init__,model,papers}.py "$T/proof/lib/ravel/"  # for the proof alone: a session brings its own
printf '#!/bin/bash\nexec "${BASH_SOURCE[0]%%/*}/in-env" main python3 "%s/start.py" "$@"\n' "$T" > "$TOOLS/bin/agentrivet"; chmod +x "$TOOLS/bin/agentrivet"

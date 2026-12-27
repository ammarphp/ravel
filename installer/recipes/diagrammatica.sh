# Diagrammatica is one tool of HEPTAPOD. Only its plain functions are taken: its servers, its language-model agents and the package orchestral
# they stand on are left out. The small folder orchestral here holds the few names that the functions import from it.
# It runs with the main Python; FeynGraph comes from the part diagrams, which has the same Python version.
mkdir "$T/heptapod" "$T/lib"
tar xf "$D/src/heptapod-3.20.0.tar.gz" -C "$T/heptapod" LICENSE.txt AUTHORS.txt CITATION.bib tools/{__init__.py,sandbox_paths.py,eda,feyngraph,logging,nda,wolfram}
cp -r "$SRC/recipes/diagrammatica/orchestral" "$T/lib/"; cp "$SRC"/recipes/diagrammatica/{diagrammatica,check}.py "$T/"
ln -s "$(echo "$TOOLS"/diagrams/lib/python3.12/site-packages/feyngraph)" "$T/lib/feyngraph"
"$TOOLS/main/bin/python3" -W ignore -m compileall -q "$T/heptapod" "$T/lib/orchestral"
printf '#!/bin/bash\nPYTHONPATH="%s/lib:%s/heptapod" exec "%s/main/bin/python3" "%s/diagrammatica.py" "$@"\n' "$T" "$T" "$TOOLS" "$T" > "$TOOLS/bin/diagrammatica"
chmod +x "$TOOLS/bin/diagrammatica"

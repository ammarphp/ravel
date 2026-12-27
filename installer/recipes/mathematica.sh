# Mathematica itself is not installed. A kernel that is already here gets a name on the path, and its folder becomes visible in the sandbox.
w=$("$SRC/find-wolfram") || { echo "No Mathematica kernel answers here."; exit 1; }
real=$(readlink -f "$w"); [[ $real == /usr/* ]] || echo "${real%/Executables/*}" > "$T/mounts"
printf '#!/bin/bash\nexec "%s" "$@"\n' "$w" > "$TOOLS/bin/wolframscript"; chmod +x "$TOOLS/bin/wolframscript"
# The packages that a physicist loads into it, as their authors publish them, and the loaders that make them work in versions 14 and 15.
for a in feynrules-fr-2.3.49-github SARAH-4.15.4 FeynArts-3.12 feyncalc-1ee480093293; do tar xzf "$D/src/$a.tar.gz" -C "$T"; done
cp "$SRC"/recipes/mathematica/*.m "$SRC"/recipes/mathematica/check.wl "$T/"

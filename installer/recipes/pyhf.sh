# pyhf itself comes with the environment `main`. This puts a published full likelihood beside it: three regions of one ATLAS search, each a
# background-only workspace with control, validation and signal regions, and a patch set with one signal per model point (README inside).
mkdir -p "$T/example"; tar xzf "$D/data/likelihoods/HEPData-ins1748602-workspaces.tar.gz" -C "$T/example"
[[ -s $T/example/RegionB/BkgOnly.json ]]
# The published likelihoods here, for find-analysis.
(printf 'framework\tanalysis\texperiment\tpaper\tTeV\tfb-1\ttitle\n'; grep -P '^pyhf\t' "$SRC/recipes/searches.tsv") > "$T/analyses.tsv"

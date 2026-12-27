# SFitter fits many measurements together. The procedures of its agents lie beside it as reading matter for whoever prepares such a fit.
# It runs with PyTorch of the tool ml-gpu where a graphics card answers, else of the tool ml, which lack PyYAML alone.
tar xf "$D/src/SFitterAgents-6072a79e0f13.tar.gz" --strip-components=1
mkdir -p "$T/lib" "$T/agents" "$T/proof"; cp -r sfitter LICENSE THIRD_PARTY_NOTICES.md "$T/"
cp -r "$TOOLS"/main/lib/python3.12/site-packages/yaml "$T/lib/"
cp -r sfitteragents/docs sfitteragents/.claude/skills sfitteragents/.claude/agents sfitteragents/.claude/rules "$T/agents/"
cp "$SRC/recipes/sfitter/"check.{sh,py} "$T/proof/"
cp "$SRC/recipes/sfitter/start" "$TOOLS/bin/sfitter"; chmod +x "$TOOLS/bin/sfitter"

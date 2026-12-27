# Sourced by every theory recipe: its physics proof (check.py) goes into the tool's folder, and `theory-check NAME` runs it,
# in the tool's own Python when it has one (the Higgs and EFT fitters), otherwise in main's.
mkdir -p "$T/test"; cp "$SRC"/recipes/theory/{check.py,sps1ap.in} "$T/test/"
cat > "$TOOLS/bin/theory-check" <<'END'
#!/bin/bash
t=${BASH_SOURCE[0]%/bin/*}; e=$1; [[ -x $t/$e/bin/python3 ]] || e=main
exec "$t/bin/in-env" "$e" python3 "$t/$1/test/check.py" "$@"
END
chmod +x "$TOOLS/bin/theory-check"

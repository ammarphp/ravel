# Grid data. A person puts a proxy and their experiment's settings into login-grid, beside the sign-in folders; src/ravel/desk.py shows it to sessions.
install -m 755 "$SRC/recipes/griddata.py" "$T/bin/griddata"
mkdir -p -m 700 "$TOOLS/../login-grid"

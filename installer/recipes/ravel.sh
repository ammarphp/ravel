# RAVEL itself goes beside the tools, not among them, so that a worker sees the tools and not the program that runs the study.
use main
cp -r "$SRC"/../{pyproject.toml,README.md,src} .
rm -rf "$PREFIX/ravel"; python -m venv --system-site-packages --without-pip "$PREFIX/ravel"
python -m pip --python "$PREFIX/ravel/bin/python" install --no-deps --no-build-isolation --no-index .
mkdir -p "$PREFIX/bin"
cat > "$PREFIX/bin/ravel" <<END
#!/bin/bash
export PATH="$PREFIX/ravel/bin:$TOOLS/main/bin:\$PATH" XDG_CACHE_HOME="$PREFIX/cache" TECTONIC_CACHE_DIR="$PREFIX/cache/tectonic"
exec "$PREFIX/ravel/bin/ravel" "\$@"
END
chmod +x "$PREFIX/bin/ravel"

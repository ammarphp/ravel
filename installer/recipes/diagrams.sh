# FeynGraph, a Feynman-diagram generator in Rust with Python bindings, built without a network: its crates are fetched files, which cargo
# reads from a folder of vendored sources. The bindings for Mathematica are left out (no kernel is needed for the Python library).
use diagrams
here=$PWD; mkdir vendor
for c in "$D"/src/crates/*.crate; do
  tar xzf "$c" -C vendor
  printf '{"files":{},"package":"%s"}' "$(sha256sum "$c" | cut -d' ' -f1)" > "vendor/$(basename "$c" .crate)/.cargo-checksum.json"
done
tar xzf "$D"/src/feyngraph-*.tar.gz; cd FeynGraph-*/
printf '\n[source.crates-io]\nreplace-with = "vendored"\n[source.vendored]\ndirectory = "%s/vendor"\n[net]\noffline = true\n' "$here" >> .cargo/config.toml
sed -i 's/features = \["python-bindings", "pyo3\/extension-module", "wolfram-bindings"\]/features = ["python-bindings", "pyo3\/extension-module"]/' pyproject.toml
CARGO_HOME=$here/cargo maturin build -r --offline -j "$J" -o "$here/wheels"
python -m pip install --no-deps --no-index "$here"/wheels/feyngraph-*.whl

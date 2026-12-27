# The proof of the machine-learning environment goes beside it, so that the readiness check finds it in both sandboxes.
mkdir -p "$T/proof"; cp -r "$SRC"/recipes/ml-proof/* "$T/proof/"
# Wasserstein, which EnergyFlow needs, has no ready-made package for this Python. The compiler of `build` makes one that also loads on machines with an older C library.
( use build; "$T/bin/python" -m pip install --no-deps --no-build-isolation --no-cache-dir ${MIRROR:+--find-links "$MIRROR/pypi"} --require-hashes \
    -r <(echo "Wasserstein==1.0.1 --hash=sha256:d88eacaea5e9ffb36bd7bcaaebe5ae065676f0cd082b6007b2030a3d30023421") )

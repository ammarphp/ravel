#!/bin/bash
# The readiness check of SFitter: a likelihood of five peaks whose marginal and profile are known exactly, and its own Higgs data card loads.
set -euo pipefail
here=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
sed '/^sampling:/,/^$/ s/batches: .*/batches: 10/' "$here/../sfitter/params/five_point_fit.yaml" > five.yaml
sfitter run five.yaml > s.log 2>&1 || { tail -c 1500 s.log; exit 1; }
PYTHONPATH=$PWD/sfitter in-env ml python "$here/check.py" sfitter/output/*/results.pkl

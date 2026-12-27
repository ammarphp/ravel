#!/bin/bash
# The readiness check of the machine-learning environment (and of its GPU build), and an example of the four programs in use: a few hundred jets from the installed
# Pythia, one table, trees and a particle-flow network, saved, loaded and judged. Usage: check.sh [cpu|cuda]. It runs in an empty folder, with no network.
# It proves that the programs run and learn. How the trainings compare with published results stands in the help of fit.py.
set -euo pipefail
dev=${1:-auto}; here=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd); t0=$(date +%s)
for i in 1 2; do
  in-env pythia python "$here/gen.py" quark $i 800 quark$i.npz > /dev/null &
  in-env pythia python "$here/gen.py" gluon $i 800 gluon$i.npz > /dev/null &
done
wait
tool=$(basename "$(dirname "$here")")
# On the GPU build: where this process can open a card, PyTorch must find it and the check trains on it; a green check on the processor would hide that the card is out of reach.
[[ $dev != auto ]] || dev=$(in-env "$tool" python -c "
import os, torch
try: os.close(os.open('/dev/nvidiactl', os.O_RDWR)); card = True
except OSError: card = False
assert torch.cuda.is_available() or not card, 'a graphics card is open to this process, but PyTorch finds none'
print('cuda' if card else 'cpu')")
cat > plan.json <<'JSON'
{"radius": 0.4, "pt": [500, 550], "eta": 2.0, "particles": 100, "samples": [
  {"name": "quark", "label": 1, "files": ["quark?.npz"]}, {"name": "gluon", "label": 0, "files": ["gluon?.npz"]}]}
JSON
in-env "$tool" python - "$here" "$dev" "$t0" <<'PY'
import contextlib, json, sys, time
here, dev, t0 = sys.argv[1:]; sys.path.insert(0, here)
import energyflow, numpy as np, onnxruntime, torch, fit, judge, table
with open("steps.txt", "w") as f, contextlib.redirect_stdout(f):  # one process, because on a slow disk the packages take longer to load than the work itself
    table.main("make plan.json jets.h5".split())
    sys.argv = f"fit.py train jets.h5 -o models --method trees,pfn --beside count,mass,ptd,width --batch 64 --steps 200 --starts 1 --device {dev}".split(); fit.main()
    judge.main("jets.h5 --models models --at 0.5 0.3".split())
t = table.read("jets.h5"); n = len(t["label"]); r = json.load(open("judged/judged.json")); x = r["signals"]["quark"]["methods"]; area = {k.split(" ")[0]: v["area"] for k, v in x.items() if " and " not in k}
for k, name in (("trees", "boosted trees"), ("pfn", "the particle-flow network"), ("cut", "the best cuts")):
    assert 0.7 < area[k] < 0.95, f"{name}: area {area[k]:.3f} on {x['trees'].get('jets', n)} jets, expected 0.7 to 0.95"
assert r["saved_models"] < 1e-3, f"a saved model gives other scores than at its training, by up to {r['saved_models']}"
p = t["particles"][:20]; pt, (y, f) = np.hypot(p[..., 0], p[..., 1]), table.angles(p)  # EnergyFlow: its one-edge graph is the sum over pairs of z z dR
direct = [(np.outer(a, a) * np.hypot(b[:, None] - b, table.turn(c[:, None] - c))).sum() / a.sum()**2 for a, b, c in zip(pt, y, f)]
graph = energyflow.EFP([(0, 1)], measure="hadr", beta=1, coords="ptyphim").batch_compute([np.stack([a, b, c, 0 * a], 1)[a > 0] for a, b, c in zip(pt, y, f)], n_jobs=1)
assert np.allclose(direct, graph, rtol=1e-3), "EnergyFlow differs from the direct sum"
small = torch.nn.Sequential(torch.nn.Linear(4, 8), torch.nn.ReLU(), torch.nn.Linear(8, 1)); one = torch.tensor(p[:, 0]) / 500
torch.onnx.export(small, (one,), "net.onnx", input_names=["x"], output_names=["y"], dynamo=False)
assert np.allclose(onnxruntime.InferenceSession("net.onnx").run(None, dict(x=one.numpy()))[0], small(one).detach().numpy(), atol=1e-5), "ONNX gives other numbers than PyTorch"
print(f"taggers on {dev} in {time.time() - int(t0):.0f} s: {n} jets of quarks and gluons, area of the particle-flow network {area['pfn']:.2f}, of trees {area['trees']:.2f}, of the best cuts {area['cut']:.2f}; PyTorch {torch.__version__}")
PY

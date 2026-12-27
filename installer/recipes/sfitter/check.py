"""Compare SFitter's fit of five Gaussian peaks (four of width 0.2 at +-1.5, one of width 0.4 and tenfold weight at 0) with the exact curves."""
import pickle, sys
import numpy as np
r = pickle.load(open(sys.argv[1], "rb"))
g = lambda x, m, s: np.exp(-(x-m)**2/2/s**2)/np.sqrt(2*np.pi)/s
x, y = r.marginal_1d_points["x1"], r.marginal_1d["x1"]
exact = (2*g(x, -1.5, .2)+2*g(x, 1.5, .2)+10*g(x, 0, .4))/14
off = np.abs(y/y.sum()-exact/exact.sum()).sum()/2
u, v = r.profile_1d_points["x1"], np.asarray(r.profile_1d["x1"])
line = np.linspace(-2.2, 2.2, 881)
best = lambda a: max(sum(g(a, 1.5*i, .2)*g(line, 1.5*j, .2) for i in (-1, 1) for j in (-1, 1))+10*g(a, 0, .4)*g(line, 0, .4))
exact = np.array([best(a) for a in u])
far = np.abs(v/v.max()-exact/exact.max()).max()
assert off < 0.03 and far < 0.03, (off, far)
from sfitter.likelihood.datacard import ReadDataCard
n = len(ReadDataCard("sfitter/data/Higgs_Full.json")._names)
assert n > 100, n
print("SFitter finds five known peaks: its marginal is %.1f%% and its profile %.1f%% from the exact curves; its card of %d published measurements loads" % (100*off, 100*far, n))

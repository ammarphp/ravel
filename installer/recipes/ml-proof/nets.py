"""Published networks for jets as plain PyTorch modules, written from the papers. fit.py trains them; or import one into your own program.

  pfn          particle-flow network       arXiv:1810.05165, Sec. 3.2 and App. B    82 thousand parameters
  lite         ParticleNet-Lite            arXiv:1902.08570, Sec. III.2             26 thousand
  particlenet  ParticleNet                 the same                                366 thousand
  transformer  Particle Transformer        arXiv:2202.03772, Sec. 4                 2.1 million
  lorentz      LorentzNet                  arXiv:2201.08187, Sec. 3                 0.2 million

All take the same: net(p4, extra=None, beside=None)
  p4      (jets, particles, 4): px, py, pz, E in GeV as measured, sorted by falling pT, zeros behind the last particle
  extra   (jets, particles, K): more of each particle, such as its charge and type
  beside  (jets, Q): numbers of the whole jet, or a parameter of the signal; they join before the last layers
and give one number for each jet and class (before the softmax). For two classes out[:, 1] - out[:, 0] is the logarithm of the odds.
Each network makes its own inputs from the momenta. The scaling is measured once with net.learn(p4, extra, beside) and is saved with the weights."""
import math
import torch
from torch import nn
from torch.nn import functional as F


def polar(p, rapidity=False):
    """Transverse momentum, pseudorapidity (or rapidity) and azimuth of (px, py, pz, E)."""
    px, py, pz, e = p.unbind(-1)
    pt = torch.hypot(px, py)
    eta = torch.atanh((pz/e.clamp_min(1e-9)).clamp(-.9999999, .9999999)) if rapidity else torch.asinh(pz/pt.clamp_min(1e-9))
    return pt, eta, torch.atan2(py, px)


def around(phi):
    return torch.remainder(phi + math.pi, 2*math.pi) - math.pi


class Scale(nn.Module):
    """Subtract the mean and divide by the spread of the training jets; a missing number (NaN) counts as the mean."""
    def __init__(self, n):
        super().__init__()
        self.register_buffer("mean", torch.zeros(n)); self.register_buffer("std", torch.ones(n))

    def learn(self, x):  # x: entries, columns
        for i, c in enumerate(x.double().T):
            c = c[c.isfinite()]
            if len(c) > 1:
                self.mean[i], self.std[i] = c.mean(), c.std().clamp_min(1e-6)

    def forward(self, x):
        return torch.nan_to_num((x - self.mean)/self.std)


class Net(nn.Module):
    """What the networks share: their inputs, the scaling, and the last layers, which also see the numbers beside the particles."""
    rapidity = False
    enter = {}  # arrays that meet the particle columns: the dimension, and how many of its places come before the extra columns

    def __init__(self, own, extra, beside, width, hidden, classes, drop=0., act=nn.ReLU):
        super().__init__()
        self.own, self.scale, self.scale_beside, layers = own, Scale(own + extra), Scale(beside), []
        if beside and not hidden:
            hidden = [width]
        for a, b in zip([width + beside, *hidden], hidden):
            layers += [nn.Linear(a, b), act(), nn.Dropout(drop)]
        self.last = nn.Sequential(*layers, nn.Linear(hidden[-1] if hidden else width, classes))

    def particles(self, p4):
        """The seven inputs of arXiv:1902.08570, Table 1: deta, dphi, log pT, log E, log pT/pT(jet), log E/E(jet), dR. The jet is the sum of the particles."""
        jet = p4.sum(1, keepdim=True)
        (pt, eta, phi), (jpt, jeta, jphi) = polar(p4, self.rapidity), polar(jet, self.rapidity)
        deta, dphi, lpt, le = eta - jeta, around(phi - jphi), pt.clamp_min(1e-9).log(), p4[..., 3].clamp_min(1e-9).log()
        return torch.stack([deta, dphi, lpt, le, lpt - jpt.log(), le - jet[..., 3].log(), torch.hypot(deta, dphi)], -1)

    def inputs(self, p4, extra):
        x = self.particles(p4)
        return x if extra is None else torch.cat([x, extra], -1)

    @torch.no_grad()
    def learn(self, p4, extra=None, beside=None):
        x = self.inputs(p4, extra)[p4[..., 3] > 0]
        self.scale.learn(x)
        flag = x[:, self.own:].abs().amax(0) <= 1  # charge and kind of a particle stay as they are: 0 also means unknown
        self.scale.mean[self.own:][flag], self.scale.std[self.own:][flag] = 0., 1.
        if beside is not None:
            self.scale_beside.learn(beside)

    def end(self, x, beside):
        return self.last(x if beside is None else torch.cat([x, self.scale_beside(beside)], -1))


class PFN(Net):
    """One network on each particle, the sum over the particles, a second network on the sum. Inputs: share of pT, rapidity and azimuth from the jet axis.
    turn: rotate the axis of largest spread onto one direction and mirror the hardest quadrant to one place, as for the top jets of App. B."""
    rapidity, enter = True, {"each.0.weight": (1, 3)}

    def __init__(self, extra=0, beside=0, classes=2, width=100, latent=256, turn=True):
        super().__init__(3, extra, beside, latent, [width]*3, classes)
        self.turn = turn
        self.register_buffer("typical", torch.ones(()))  # the sum is divided by the mean number of particles: without this the first losses are 5 to 40
        self.each = nn.Sequential(nn.Linear(3 + extra, width), nn.ReLU(), nn.Linear(width, width), nn.ReLU(), nn.Linear(width, latent), nn.ReLU())
        for m in self.modules():
            if isinstance(m, nn.Linear):
                nn.init.kaiming_uniform_(m.weight, nonlinearity="relu"); nn.init.zeros_(m.bias)

    def particles(self, p4):
        x = super().particles(p4)
        real = p4[..., 3] > 0
        pt = torch.hypot(p4[..., 0], p4[..., 1])
        z, a, b = pt/pt.sum(1, keepdim=True), x[..., 0]*real, x[..., 1]*real
        if self.turn:
            angle = .5*torch.atan2(2*(z*a*b).sum(1), (z*(a*a - b*b)).sum(1))[:, None]
            a, b = a*angle.cos() + b*angle.sin(), b*angle.cos() - a*angle.sin()
            best = torch.stack([(z*(a*s > 0)*(b*t > 0)).sum(1) for s in (1, -1) for t in (1, -1)]).argmax(0)[:, None]
            a, b = a*(1 - 2*(best // 2)), b*(1 - 2*(best % 2))
        return torch.stack([z, a, b], -1)

    def learn(self, p4, extra=None, beside=None):
        super().learn(p4, extra, beside)
        self.typical.fill_((p4[..., 3] > 0).sum(1).float().mean())

    def forward(self, p4, extra=None, beside=None):
        real = p4[..., 3] > 0
        x = self.each(self.scale(self.inputs(p4, extra))[real]).float()
        jet = torch.arange(len(real), device=x.device)[:, None].expand_as(real)[real]
        return self.end(x.new_zeros(len(real), x.shape[-1]).index_add(0, jet, x)/self.typical, beside)


class EdgeConv(nn.Module):
    """For each particle the mean of a network on (itself, neighbour - itself) over its k nearest neighbours, plus a shortcut."""
    def __init__(self, k, width, channels):
        super().__init__()
        self.k, layers = k, []
        for a, b in zip([2*width, *channels], channels):
            layers += [nn.Linear(a, b, bias=False), nn.BatchNorm1d(b), nn.ReLU()]
        self.edge = nn.Sequential(*layers)
        self.short = nn.Sequential(nn.Linear(width, channels[-1], bias=False), nn.BatchNorm1d(channels[-1]))

    def forward(self, x, where, real, place):
        """x: all real particles in one list; where: their places as (jets, slots, D); real: (jets, slots); place: (jets, slots) -> row in x"""
        with torch.no_grad(), torch.autocast(x.device.type, enabled=False):
            if where.shape[-1] == 2:
                far = (where[:, :, None] - where[:, None]).square().sum(-1)
            else:
                where = where.float(); size = where.square().sum(-1)
                far = torch.baddbmm(size[:, :, None] + size[:, None], where, where.mT, alpha=-2)
            far = far.masked_fill(~real[:, None], math.inf)
            far.diagonal(dim1=1, dim2=2).fill_(-1.)
            far, near = far.topk(min(self.k + 1, far.shape[-1]), largest=False)
            near, ok = place.gather(1, near.flatten(1)).view(near.shape)[real][:, 1:], far.isfinite()[real][:, 1:]
        a = x[:, None].expand(-1, near.shape[1], -1)[ok]
        e = self.edge(torch.cat([a, x[near[ok]] - a], -1)).float()
        row = torch.arange(len(x), device=x.device)[:, None].expand_as(near)[ok]
        mean = e.new_zeros(len(x), e.shape[-1]).index_add(0, row, e)/ok.sum(1).clamp_min(1)[:, None]
        return F.relu(mean + self.short(x))


class ParticleNet(Net):
    """A graph network whose graph is drawn anew in each layer: neighbours in angle first, then neighbours in what the layer before has learned."""
    enter = {"blocks.0.edge.0.weight": (1, 7), "blocks.0.short.0.weight": (1, 7)}

    def __init__(self, extra=0, beside=0, classes=2, k=16, blocks=((64,)*3, (128,)*3, (256,)*3), hidden=256, drop=.1):
        super().__init__(7, extra, beside, blocks[-1][-1], [hidden], classes, drop)
        self.blocks = nn.ModuleList(EdgeConv(k, a, b) for a, b in zip([7 + extra] + [b[-1] for b in blocks], blocks))

    def forward(self, p4, extra=None, beside=None):
        real, all7 = p4[..., 3] > 0, self.inputs(p4, extra)
        where, x = all7[..., :2], self.scale(all7)[real]
        place = (real.flatten().cumsum(0) - 1).clamp_min(0).view(real.shape)
        for i, block in enumerate(self.blocks):
            if i:
                where = x.new_zeros(*real.shape, x.shape[-1]); where[real] = (x - x.mean(0)).detach()
            x = block(x, where, real, place)
        jet = torch.arange(len(real), device=x.device)[:, None].expand_as(real)[real]
        return self.end(x.new_zeros(len(real), x.shape[-1]).index_add(0, jet, x)/real.sum(1).clamp_min(1)[:, None], beside)


def Lite(**settings):
    return ParticleNet(**{**dict(k=7, blocks=((32,)*3, (64,)*3), hidden=128), **settings})


class Attention(nn.Module):
    """One block of the transformer (NormFormer): attention with a bias for each pair, then two layers; a norm before and after each part."""
    def __init__(self, width, heads, drop):
        super().__init__()
        self.heads, self.drop = heads, drop
        self.before, self.after = nn.LayerNorm(width), nn.LayerNorm(width)
        self.q, self.kv, self.out = nn.Linear(width, width), nn.Linear(width, 2*width), nn.Linear(width, width)
        self.two = nn.Sequential(nn.LayerNorm(width), nn.Linear(width, 4*width), nn.GELU(), nn.Dropout(drop), nn.LayerNorm(4*width), nn.Linear(4*width, width), nn.Dropout(drop))

    def forward(self, x, bias, token=None):
        """bias is added to the attention before the softmax: (jets, heads or 1, 1 or particles, particles), minus infinity for an empty place"""
        z = self.before(x if token is None else torch.cat([token, x], 1))
        cut = lambda y: y.unflatten(-1, (self.heads, -1)).transpose(1, 2)
        k, v = map(cut, self.kv(z).chunk(2, -1))
        old, q = (x, z) if token is None else (token, z[:, :1])
        y = F.scaled_dot_product_attention(cut(self.q(q)), k, v, attn_mask=bias.to(k.dtype), dropout_p=self.drop if self.training else 0.)
        y = old + F.dropout(self.after(self.out(y.transpose(1, 2).flatten(2))), self.drop, self.training)
        return y + self.two(y)


class ParticleTransformer(Net):
    """Attention between all particles, with a learned bias from four quantities of each pair: ln of distance, kT, z and squared mass (Eq. 3)."""
    def __init__(self, extra=0, beside=0, classes=2, width=128, layers=8, heads=8, drop=.1):
        super().__init__(7, extra, beside, width, [], classes)
        steps = lambda sizes: [m for a, b in zip(sizes, sizes[1:]) for m in (nn.LayerNorm(a), nn.Linear(a, b), nn.GELU())]
        self.embed = nn.Sequential(nn.BatchNorm1d(7 + extra), *steps([7 + extra, width, 4*width, width]))
        sizes, pair = [4, 64, 64, 64, heads], [nn.BatchNorm1d(4)]
        for a, b in zip(sizes, sizes[1:]):
            pair += [nn.Linear(a, b), nn.BatchNorm1d(b), nn.GELU()]
        self.pair = nn.Sequential(*pair)
        self.blocks = nn.ModuleList(Attention(width, heads, drop) for _ in range(layers))
        self.ends = nn.ModuleList(Attention(width, heads, 0.) for _ in range(2))
        self.token, self.norm = nn.Parameter(torch.randn(1, 1, width)*.02), nn.LayerNorm(width)

    def pairs(self, p4, real):
        """For every pair of real particles i < j of a jet: jet, i, j and the four quantities"""
        jet, i, j = (real[:, :, None] & real[:, None]).triu(1).nonzero(as_tuple=True)
        pt, y, phi = polar(p4, rapidity=True)
        low, both = torch.minimum(pt[jet, i], pt[jet, j]), p4[jet, i] + p4[jet, j]
        r = torch.hypot(y[jet, i] - y[jet, j], around(phi[jet, i] - phi[jet, j]))
        m2 = both[:, 3]**2 - both[:, :3].square().sum(-1)
        return jet, i, j, torch.stack([r, low*r, low/(pt[jet, i] + pt[jet, j]), m2], -1).clamp_min(1e-8).log()

    def forward(self, p4, extra=None, beside=None):
        real = p4[..., 3] > 0
        x = self.embed[0](self.scale(self.inputs(p4, extra))[real])
        x = x.new_zeros(*real.shape, x.shape[-1]).masked_scatter(real[..., None], x)
        x = self.embed[1:](x)
        with torch.no_grad(), torch.autocast(p4.device.type, enabled=False):
            jet, i, j, four = self.pairs(p4, real)
        u = self.pair(four)
        bias = u.new_zeros(len(real), u.shape[-1], real.shape[1], real.shape[1])
        bias[jet, :, i, j] = u; bias[jet, :, j, i] = u
        empty = torch.zeros_like(real, dtype=bias.dtype).masked_fill(~real, -math.inf)[:, None, None]
        count, tokens = real.sum(1), []
        order = count.argsort()  # short jets apart from long ones: fewer empty places, the same numbers
        for rows in order.chunk(2):
            n = int(count[rows].max())
            y, gaps = x[rows, :n], empty[rows, :, :, :n]
            pull = bias[rows, :, :n, :n] + gaps
            for block in self.blocks:
                y = block(y, pull)
            token = self.token.expand(len(rows), -1, -1).to(y.dtype)
            for block in self.ends:
                token = block(y, F.pad(gaps, (1, 0)), token)
            tokens.append(token[:, 0])
        return self.end(self.norm(torch.cat(tokens)[order.argsort()]), beside)


class LorentzBlock(nn.Module):
    """Messages between all pairs from what no boost or rotation changes (Eq. 7); they move the four-vectors along each other (Eq. 8) and the scalars (Eq. 9)."""
    def __init__(self, width, scalars, c, move):
        super().__init__()
        self.c, self.move, self.width = c, move, width
        self.pair, self.phi_e = nn.Linear(2*width + 2, width), nn.Sequential(nn.BatchNorm1d(width), nn.ReLU(), nn.Linear(width, width), nn.ReLU())
        self.phi_h = nn.Sequential(nn.Linear(2*width + scalars, width), nn.BatchNorm1d(width), nn.ReLU(), nn.Linear(width, width))
        self.phi_m = nn.Sequential(nn.Linear(width, 1), nn.Sigmoid())
        if move:
            self.phi_x = nn.Sequential(nn.Linear(width, width), nn.ReLU(), nn.Linear(width, 1, bias=False))
            nn.init.xavier_uniform_(self.phi_x[-1].weight, gain=1e-3)

    def forward(self, h, x, s, i, j):
        w, a, b = self.pair.weight, x[i], x[j]
        with torch.autocast(x.device.type, enabled=False):  # the invariants keep all their digits
            h = h.float()
            both = F.linear(torch.cat([squash(square(a - b)), squash(square(a, b))], -1), w[:, 2*self.width:], self.pair.bias)
            both = both + F.linear(h, w[:, :self.width])[i] + F.linear(h, w[:, self.width:2*self.width])[j]  # = the layer on (h_i, h_j, two invariants)
        m = self.phi_e(both)
        if self.move:
            x = x + self.c*torch.zeros_like(x).index_add(0, i, self.phi_x(m).float()*b)
        m = (m*self.phi_m(m)).float()
        return h + self.phi_h(torch.cat([h, m.new_zeros(len(h), m.shape[-1]).index_add(0, i, m), s], -1)), x


def square(a, b=None):
    """The Minkowski product of (px, py, pz, E)"""
    b = a if b is None else b
    return a[..., 3:]*b[..., 3:] - (a[..., :3]*b[..., :3]).sum(-1, keepdim=True)


def squash(x):
    return x.sign()*(x.abs() + 1).log()


class LorentzNet(Net):
    """A graph network that sees the four-vectors only through what Lorentz transformations leave unchanged. The two beams are added as particles."""
    def __init__(self, extra=0, beside=0, classes=2, width=72, layers=6, c=5e-3, drop=.2, beams=True):
        super().__init__(0, extra, beside, width, [], classes)
        self.beams, scalars = beams, 2 + extra
        self.start = nn.Linear(scalars, width)
        self.blocks = nn.ModuleList(LorentzBlock(width, scalars, c, i < layers - 1) for i in range(layers))
        self.last = nn.Sequential(nn.Dropout(drop), nn.Linear(width + beside, width), nn.ReLU(), nn.Linear(width, classes))

    def inputs(self, p4, extra):
        return p4[..., :0] if extra is None else extra

    def forward(self, p4, extra=None, beside=None):
        n, more = len(p4), self.scale(self.inputs(p4, extra))
        if self.beams:
            beam = p4.new_tensor([[0., 0, 1, 1], [0, 0, -1, 1]]).expand(n, 2, 4)
            p4, more = torch.cat([beam, p4], 1), F.pad(more, (0, 0, 2, 0))
        real = p4[..., 3] > 0
        x, is_beam = p4[real], torch.zeros_like(real); is_beam[:, :2] = self.beams
        s = torch.cat([squash(square(x)), is_beam[real][:, None], more[real]], -1)
        place = (real.flatten().cumsum(0) - 1).view(real.shape)
        jet, i, j = (real[:, :, None] & real[:, None] & ~torch.eye(real.shape[1], dtype=torch.bool, device=x.device)).nonzero(as_tuple=True)
        i, j, h = place[jet, i], place[jet, j], self.start(s)
        for block in self.blocks:
            h, x = block(h, x, s, i, j)
        jet = torch.arange(n, device=x.device)[:, None].expand_as(real)[real]
        return self.end(h.new_zeros(n, h.shape[-1]).index_add(0, jet, h)/real.sum(1)[:, None], beside)


NETS = dict(pfn=PFN, lite=Lite, particlenet=ParticleNet, transformer=ParticleTransformer, lorentz=LorentzNet)

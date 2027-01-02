"""Procedural particle organs for Inner Numbers. Each organ: N points (surface first, then volume),
surface flag, a colour gradient, a cut-slice colouring (front half removed, slice = plane y=0),
labels for the slice, a pulse function and an optional view rotation."""
import math
import numpy as np
from heart3d import f_heart, surface_points as heart_surface, volume_points as heart_volume

N = 9000
NS = 5000

def _sample_implicit(f, n, box, rng):
    out = []
    lo, hi = np.array(box[0]), np.array(box[1])
    while sum(len(o) for o in out) < n:
        p = rng.uniform(lo, hi, (n * 3, 3)); out.append(p[f(p) < 0])
    return np.concatenate(out)[:n]

def _surface_from_implicit(f, n, rng, rmax=2.0, center=(0, 0, 0)):
    c = np.array(center, float)
    d = rng.normal(size=(n, 3)); d /= np.linalg.norm(d, axis=1, keepdims=True)
    lo = np.zeros(n); hi = np.full(n, rmax)
    for _ in range(30):
        m = (lo + hi) / 2; p = c + d * m[:, None]
        ins = f(p) < 0
        lo = np.where(ins, m, lo); hi = np.where(ins, hi, m)
    return c + d * lo[:, None]

class Organ:
    name = "organ"; pal = ((255, 70, 170), (140, 90, 255), (0, 230, 255)); view_rot = 0.0; view_tilt = 0.2; labels = []
    def __init__(self, rng):
        self.rng = rng; self.surf, self.vol = self.build(rng)
        self.P = np.concatenate([self.surf, self.vol]).astype(np.float32)
        self.is_vol = np.r_[np.zeros(len(self.surf), bool), np.ones(len(self.vol), bool)]
    def pulse(self, t): return 1.0
    def slice_colors(self, P): return np.tile(np.array([230, 80, 110.]), (len(P), 1))

# ------------------------------------------------------------------ heart
class Heart(Organ):
    name = "heart"
    labels = [("LEFT VENTRICLE", (0.3, -0.25), 1), ("RIGHT VENTRICLE", (-0.3, -0.2), -1), ("ATRIA", (0.0, 0.43), 0)]
    def build(self, rng): return heart_surface(NS, rng), heart_volume(N - NS, rng) * 0.97
    def pulse(self, t):
        ph = (t * 70 / 60) % 1.0
        return 1 + 0.06 * math.exp(-ph * 12) + 0.035 * math.exp(-max(0, ph - 0.25) * 12) * (ph > 0.25)
    def slice_colors(self, P):
        def ell(cx, cz, rx, rz): return ((P[:, 0] - cx) / rx) ** 2 + ((P[:, 2] - cz) / rz) ** 2
        e = np.minimum.reduce([ell(0.3, -0.25, 0.26, 0.42), ell(-0.3, -0.2, 0.22, 0.36), ell(0.32, 0.42, 0.22, 0.16), ell(-0.32, 0.44, 0.2, 0.15)])
        c = np.tile(np.array([255, 70, 100.]) * 1.7, (len(P), 1))
        c[(e >= 0.85) & (e < 1.15)] = np.array([255, 220, 235.]) * 2.0
        c[e < 0.85] = np.array([90, 0, 20.]) * 0.6
        return c

# ------------------------------------------------------------------ eye (optical axis = +x in slice view)
class Eye(Organ):
    name = "eye"; pal = ((200, 240, 255), (90, 180, 255), (40, 90, 255)); view_rot = -math.pi / 2
    labels = [("CORNEA", (1.02, 0.0), 1), ("LENS", (0.62, 0.0), 0), ("RETINA", (-0.9, -0.35), -1)]
    def build(self, rng):
        f = lambda p: (p ** 2).sum(1) - 1.0
        s = _surface_from_implicit(f, NS - 600, rng)
        # cornea bulge
        th = rng.uniform(0, 2 * np.pi, 600); r = np.sqrt(rng.uniform(0, 1, 600)) * 0.5
        cx = np.sqrt(np.maximum(0, 1.12 ** 2 - r ** 2)) - 0.1
        corn = np.stack([cx, r * np.cos(th), r * np.sin(th)], 1)
        v = _sample_implicit(f, N - NS, ([-1, -1, -1], [1, 1, 1]), rng) * 0.98
        return np.concatenate([s, corn]), v
    def surface_colors(self, P):
        r = np.sqrt(P[:, 1] ** 2 + P[:, 2] ** 2)
        c = np.tile(np.array([225, 235, 255.]), (len(P), 1))
        front = P[:, 0] > 0.75
        c[front & (r < 0.5)] = np.array([40, 170, 255.]) * 1.3   # iris
        c[front & (r < 0.2)] = np.array([10, 10, 25.])           # pupil
        return c
    def pulse(self, t): return 1.0
    def slice_colors(self, P):
        rad = np.sqrt((P ** 2).sum(1))
        c = np.tile(np.array([120, 190, 255.]) * 0.35, (len(P), 1))       # vitreous
        c[rad > 0.86] = np.array([255, 150, 60.]) * 1.4                     # retina
        c[rad > 0.92] = np.array([160, 30, 40.]) * 1.4                      # choroid
        c[rad > 0.96] = np.array([240, 245, 255.]) * 1.6                    # sclera
        lens = ((P[:, 0] - 0.62) / 0.16) ** 2 + (P[:, 2] / 0.42) ** 2 < 1
        c[lens] = np.array([120, 255, 255.]) * 1.8
        return c

# ------------------------------------------------------------------ lungs
class Lungs(Organ):
    name = "lungs"; pal = ((255, 120, 170), (180, 255, 120), (0, 220, 160))
    labels = [("TRACHEA", (0.0, 1.1), 0), ("BRONCHI", (0.32, 0.5), 1), ("AIR SACS", (-0.65, -0.35), -1)]
    def build(self, rng):
        def lung(p, side):
            x = (p[:, 0] - side * 0.58) / 0.48; y = p[:, 1] / 0.42; z = (p[:, 2] + 0.05) / (0.95 - 0.15 * (p[:, 2] > 0.4))
            med = np.where(side * p[:, 0] < 0.18, 3.0, 0)  # flatten medial side
            return x * x + y * y + z * z - 1 + med * (0.18 - side * p[:, 0]).clip(0)
        f = lambda p: np.minimum(lung(p, 1), lung(p, -1))
        sl = np.concatenate([_surface_from_implicit(lambda p: lung(p, 1), (NS - 900) // 2, rng, center=(0.6, 0, 0)),
                             _surface_from_implicit(lambda p: lung(p, -1), (NS - 900) // 2, rng, center=(-0.6, 0, 0))])
        tree = self._tree(rng, 900)
        v = _sample_implicit(f, N - NS - 1200, ([-1.2, -0.5, -1.1], [1.2, 0.5, 1.0]), rng)
        self.tree_inner = self._tree(rng, 1200, inner=True)
        return np.concatenate([sl, tree]), np.concatenate([v, self.tree_inner])
    def _tree(self, rng, n, inner=False):
        segs = [((0, 0, 1.45), (0, 0, 0.75), 0.06)]
        def branch(p, d, L, depth):
            if depth == 0: return
            q = (p[0] + d[0] * L, p[1], p[2] + d[1] * L); segs.append((p, q, 0.04 * depth / 4));
            for a in (-0.5, 0.5):
                nd = (d[0] * math.cos(a) - d[1] * math.sin(a), d[0] * math.sin(a) + d[1] * math.cos(a))
                branch(q, nd, L * 0.68, depth - 1)
        branch((0, 0, 0.75), (0.75, -0.66), 0.45, 4); branch((0, 0, 0.75), (-0.75, -0.66), 0.45, 4)
        segs = segs[:] if not inner else segs[1:]
        k = rng.integers(0, len(segs), n); u = rng.uniform(0, 1, n)
        a = np.array([segs[i][0] for i in k]); b = np.array([segs[i][1] for i in k]); w = np.array([segs[i][2] for i in k])
        p = a + (b - a) * u[:, None]; p += rng.normal(size=(n, 3)) * w[:, None] * 0.5
        return p
    def pulse(self, t): return 1 + 0.045 * math.sin(2 * math.pi * t / 4.0)
    def slice_colors(self, P):
        c = np.tile(np.array([255, 120, 160.]) * 1.0, (len(P), 1))
        c[len(P) - 1200:] = np.array([235, 255, 240.]) * 2.0   # airway tree
        dots = (np.sin(P[:, 0] * 38) * np.sin(P[:, 2] * 38)) > 0.6
        c[:len(P) - 1200][dots[:len(P) - 1200]] = np.array([255, 190, 210.]) * 1.6
        return c

# ------------------------------------------------------------------ red blood cell (disc facing camera)
class RBC(Organ):
    name = "rbc"; pal = ((255, 120, 120), (230, 30, 60), (140, 0, 60)); view_tilt = 1.0
    labels = [("NO NUCLEUS", (0.0, 0.0), 0), ("HEMOGLOBIN", (0.95, 0.0), 1)]
    def thick(self, rho):
        rho = np.clip(rho, 0, 1)
        return 0.5 * np.sqrt(1 - rho ** 2) * (0.21 + 2.0 * rho ** 2 - 1.12 * rho ** 4)
    def build(self, rng):
        R = 1.15
        rho = np.sqrt(rng.uniform(0, 1, NS)); th = rng.uniform(0, 2 * np.pi, NS); sgn = rng.choice([-1, 1], NS)
        y = sgn * self.thick(rho) * R * 0.95
        s = np.stack([rho * R * np.cos(th), y, rho * R * np.sin(th)], 1)
        nv = N - NS; rho = np.sqrt(rng.uniform(0, 1, nv)); th = rng.uniform(0, 2 * np.pi, nv)
        y = rng.uniform(-1, 1, nv) * self.thick(rho) * R * 0.9
        v = np.stack([rho * R * np.cos(th), y, rho * R * np.sin(th)], 1)
        return s, v
    def pulse(self, t): return 1.0
    def slice_colors(self, P):
        c = np.tile(np.array([255, 50, 70.]) * 1.6, (len(P), 1))
        r = np.sqrt(P[:, 0] ** 2 + P[:, 2] ** 2)
        c[r < 0.35] = np.array([255, 120, 140.]) * 0.9
        return c

# ------------------------------------------------------------------ skin block
class Skin(Organ):
    name = "skin"; pal = ((255, 200, 120), (255, 110, 60), (220, 40, 80)); view_rot = 0.5
    labels = [("EPIDERMIS", (0.9, 0.93), 1), ("DERMIS", (0.9, 0.55), 1), ("FAT", (0.9, -0.05), 1), ("MUSCLE", (0.9, -0.7), 1)]
    def build(self, rng):
        box_lo, box_hi = np.array([-1.0, -0.55, -0.95]), np.array([1.0, 0.55, 1.0])
        top = lambda x, y: 1.0 + 0.03 * np.sin(x * 9) * np.cos(y * 7)
        n = NS - 500; faces = rng.integers(0, 6, n); p = rng.uniform(box_lo, box_hi, (n, 3))
        for ax in range(3):
            p[faces == ax * 2, ax] = box_lo[ax]; p[faces == ax * 2 + 1, ax] = box_hi[ax]
        topm = faces == 5; p[topm, 2] = top(p[topm, 0], p[topm, 1])
        hair = []
        for _ in range(25):
            hx, hy = rng.uniform(-0.9, 0.9), rng.uniform(-0.5, 0.5); L = rng.uniform(0.25, 0.45); ang = rng.uniform(-0.4, 0.4)
            u = rng.uniform(0, 1, 20); hair.append(np.stack([hx + np.sin(ang) * L * u, np.full(20, hy), 1.0 + L * u * np.cos(ang)], 1))
        v = rng.uniform(box_lo, box_hi, (N - NS, 3))
        return np.concatenate([p, np.concatenate(hair)]), v
    def pulse(self, t): return 1.0
    def slice_colors(self, P):
        z = P[:, 2]; c = np.zeros((len(P), 3))
        c[:] = np.array([220, 40, 60.]) * (1.1 + 0.3 * np.sin(z * 60))[:, None]     # muscle striations
        fat = z > -0.45; c[fat] = np.array([255, 210, 90.]) * (1.0 + 0.5 * (np.sin(P[fat, 0] * 30) * np.sin(z[fat] * 30) > 0.3))[:, None]
        der = z > 0.25; c[der] = np.array([255, 120, 150.]) * 1.4
        fol = der & (np.abs(np.sin(P[:, 0] * 6)) > 0.97); c[fol] = np.array([255, 240, 220.]) * 1.8
        epi = z > 0.86; c[epi] = np.array([255, 220, 180.]) * 2.0
        return c

# ------------------------------------------------------------------ long bone
class Bone(Organ):
    name = "bone"; pal = ((255, 245, 225), (200, 220, 255), (120, 160, 255))
    labels = [("COMPACT BONE", (0.27, 0.2), 1), ("SPONGY BONE", (0.0, 0.95), 1), ("MARROW", (0.0, -0.1), -1)]
    def f(self, p):
        shaft = (p[:, 0] ** 2 + p[:, 1] ** 2) / 0.27 ** 2 - 1 + np.where(np.abs(p[:, 2]) > 1.0, 9, 0)
        e1 = ((p[:, 0] - 0.05) ** 2 + p[:, 1] ** 2 + (p[:, 2] - 1.05) ** 2) / 0.45 ** 2 - 1
        e2 = (p[:, 0] ** 2 + p[:, 1] ** 2 + (p[:, 2] + 1.05) ** 2) / 0.42 ** 2 - 1
        return np.minimum.reduce([shaft, e1, e2])
    def build(self, rng):
        s = np.concatenate([_surface_from_implicit(self.f, NS // 3, rng, center=(0, 0, 0)),
                            _surface_from_implicit(self.f, NS // 3, rng, center=(0.05, 0, 1.05)),
                            _surface_from_implicit(self.f, NS - 2 * (NS // 3), rng, center=(0, 0, -1.05))])
        v = _sample_implicit(self.f, N - NS, ([-0.5, -0.5, -1.5], [0.55, 0.5, 1.5]), rng)
        return s, v
    def pulse(self, t): return 1.0
    def slice_colors(self, P):
        r = np.sqrt(P[:, 0] ** 2 + P[:, 1] ** 2); z = P[:, 2]
        c = np.tile(np.array([255, 245, 225.]) * 1.8, (len(P), 1))       # compact
        ends = np.abs(z) > 0.8
        sp = ends & ((np.sin(P[:, 0] * 45) * np.sin(z * 45)) > 0.2); c[sp] = np.array([255, 150, 120.]) * 1.3
        c[ends & ~sp] = np.array([255, 235, 210.]) * 1.4
        marrow = (~ends) & (r < 0.17); c[marrow] = np.array([255, 40, 60.]) * 1.5
        return c

# ------------------------------------------------------------------ brain (side view, coronal slice)
class Brain(Organ):
    name = "brain"; pal = ((255, 120, 200), (170, 110, 255), (90, 200, 255)); view_rot = math.pi / 2.4
    labels = [("GRAY MATTER", (0.7, 0.55), 1), ("WHITE MATTER", (-0.25, 0.1), -1)]
    def f(self, p):
        x, y, z = p[:, 0] / 0.85, p[:, 1] / 1.15, (p[:, 2] - 0.1) / 0.8
        g = 0.05 * np.sin(p[:, 0] * 11 + np.sin(p[:, 1] * 9) * 2) * np.sin(p[:, 2] * 10 + p[:, 1] * 6)
        groove = 0.08 * np.exp(-(p[:, 0] / 0.05) ** 2) * (p[:, 2] > -0.1)
        cb = ((p[:, 0] / 0.55) ** 2 + ((p[:, 1] - 0.75) / 0.4) ** 2 + ((p[:, 2] + 0.6) / 0.28) ** 2) - 1
        return np.minimum(x * x + y * y + z * z - 1 + g + groove * 6, cb)
    def build(self, rng):
        s = _surface_from_implicit(self.f, NS, rng)
        v = _sample_implicit(self.f, N - NS, ([-0.9, -1.2, -0.9], [0.9, 1.2, 1.0]), rng)
        return s, v
    def pulse(self, t): return 1 + 0.01 * math.sin(t * 2)
    def slice_colors(self, P):
        x, z = P[:, 0], P[:, 2]
        rr = (x / 0.85) ** 2 + ((z - 0.1) / 0.8) ** 2
        c = np.tile(np.array([245, 240, 255.]) * 1.7, (len(P), 1))     # white matter
        gm = rr > 0.62 + 0.08 * np.sin(x * 25) * np.sin(z * 22); c[gm] = np.array([255, 110, 180.]) * 1.5
        vent = ((np.abs(x) - 0.12) / 0.07) ** 2 + ((z - 0.15) / 0.18) ** 2 < 1; c[vent] = np.array([40, 30, 80.])
        mid = np.abs(x) < 0.025; c[mid] = np.array([30, 20, 60.])
        return c

# ------------------------------------------------------------------ bacteria colony (rods + cocci)
class Bacteria(Organ):
    name = "bacteria"; pal = ((120, 255, 170), (40, 220, 200), (60, 140, 255)); view_tilt = 0.3
    def build(self, rng):
        pts_s, pts_v = [], []
        k = 46; ns_each = NS // k; nv_each = (N - NS) // k
        for i in range(k):
            c = rng.normal(0, 0.62, 3); c[1] *= 0.6
            d = rng.normal(size=3); d /= np.linalg.norm(d)
            rod = i % 3 != 0
            L = rng.uniform(0.18, 0.32) if rod else 0.0; r = rng.uniform(0.06, 0.09)
            def sample(n, surf):
                u = rng.uniform(-1, 1, n)[:, None] * L / 2
                q = rng.normal(size=(n, 3)); q /= np.linalg.norm(q, axis=1, keepdims=True)
                rr = r if surf else r * rng.uniform(0, 1, (n, 1)) ** (1 / 3)
                return c + u * d + q * rr
            pts_s.append(sample(ns_each, True)); pts_v.append(sample(nv_each, False))
        s = np.concatenate(pts_s); v = np.concatenate(pts_v)
        s = np.concatenate([s, s[: NS - len(s)]]) if len(s) < NS else s[:NS]
        v = np.concatenate([v, v[: (N - NS) - len(v)]]) if len(v) < N - NS else v[: N - NS]
        return s, v
    def pulse(self, t): return 1.0 + 0.02 * math.sin(t * 2.0)

# ------------------------------------------------------------------ DNA double helix (axis = z)
class DNA(Organ):
    name = "dna"; pal = ((120, 255, 220), (60, 160, 255), (190, 90, 255)); view_tilt = 0.15
    labels = [("BACKBONE", (0.45, 0.55), 1), ("BASE PAIRS", (0.0, -0.35), -1)]
    R0, TURNS, ZH = 0.42, 2.6, 1.45
    def _strand(self, rng, n, phase, jitter=0.03):
        z = rng.uniform(-self.ZH, self.ZH, n); a = z / (2 * self.ZH) * self.TURNS * 2 * np.pi + phase
        p = np.stack([self.R0 * np.cos(a), self.R0 * np.sin(a), z], 1)
        return p + rng.normal(size=(n, 3)) * jitter
    def _rungs(self, rng, n, k=34):
        zr = np.linspace(-self.ZH * 0.97, self.ZH * 0.97, k); i = rng.integers(0, k, n); z = zr[i]
        a = z / (2 * self.ZH) * self.TURNS * 2 * np.pi; u = rng.uniform(-1, 1, n)
        p = np.stack([self.R0 * np.cos(a) * u, self.R0 * np.sin(a) * u, z], 1)
        self._rung_u = u
        return p + rng.normal(size=(n, 3)) * 0.012
    def build(self, rng):
        ns = (NS - 1600) // 2
        s = np.concatenate([self._strand(rng, ns, 0), self._strand(rng, NS - 1600 - ns, np.pi), self._rungs(rng, 1600)])
        nv = N - NS
        v = np.concatenate([self._strand(rng, nv // 3, 0, 0.06), self._strand(rng, nv // 3, np.pi, 0.06), self._rungs(rng, nv - 2 * (nv // 3))])
        return s, v
    def pulse(self, t): return 1.0 + 0.015 * math.sin(t * 2.2)
    def surface_colors(self, P):
        rr = np.sqrt(P[:, 0] ** 2 + P[:, 1] ** 2)
        c = np.tile(np.array([90, 200, 255.]), (len(P), 1))
        rung = rr < self.R0 * 0.85
        side = (P[:, 0] * np.cos(P[:, 2] * 6) > 0)
        c[rung & side] = np.array([255, 90, 170.]); c[rung & ~side] = np.array([255, 210, 80.])
        return c * 1.2
    def slice_colors(self, P):
        rr = np.sqrt(P[:, 0] ** 2 + P[:, 1] ** 2)
        c = np.tile(np.array([120, 230, 255.]) * 1.8, (len(P), 1))
        rung = rr < self.R0 * 0.85
        c[rung] = np.where((np.floor(P[rung, 2] * 12) % 2 == 0)[:, None], np.array([255, 90, 170.]) * 1.7, np.array([255, 210, 80.]) * 1.7)
        return c

# ------------------------------------------------------------------ neuron (cell body top, axon down along -z)
class Neuron(Organ):
    name = "neuron"; pal = ((255, 200, 90), (255, 110, 200), (120, 140, 255)); view_tilt = 0.1
    labels = [("CELL BODY", (-0.15, 0.78), -1), ("MYELIN", (0.07, -0.12), 1), ("AXON", (-0.03, -0.55), -1)]
    SOMA = np.array([0.0, 0.0, 0.95])
    def _branches(self, rng, n):
        segs = []
        def br(p, d, L, depth, w):
            q = p + d * L; segs.append((p, q, w))
            if depth == 0: return
            for a in (-0.55, 0.5):
                c, s = math.cos(a), math.sin(a)
                nd = np.array([d[0] * c - d[2] * s, d[1] + rng.normal() * 0.2, d[0] * s + d[2] * c]); nd /= np.linalg.norm(nd)
                br(q, nd, L * 0.7, depth - 1, w * 0.7)
        for ang in np.linspace(-1.2, 1.2, 5):
            d = np.array([math.sin(ang), rng.normal() * 0.3, math.cos(ang) * 0.8 + 0.2]); d /= np.linalg.norm(d)
            br(self.SOMA + d * 0.2, d, 0.32, 3, 0.03)
        # axon terminals
        for ang in (-0.7, -0.25, 0.25, 0.7):
            d = np.array([math.sin(ang), 0, -math.cos(ang)]); br(np.array([0, 0, -1.25]), d, 0.22, 1, 0.02)
        k = rng.integers(0, len(segs), n); u = rng.uniform(0, 1, n)
        a = np.array([segs[i][0] for i in k]); b = np.array([segs[i][1] for i in k]); w = np.array([segs[i][2] for i in k])
        return a + (b - a) * u[:, None] + rng.normal(size=(n, 3)) * w[:, None] * 0.5
    def _axon(self, rng, n, r, z0=0.72, z1=-1.25):
        z = rng.uniform(z1, z0, n); th = rng.uniform(0, 2 * np.pi, n)
        rad = r * (1 + 0.9 * (self._myelin(z)))
        return np.stack([rad * np.cos(th), rad * np.sin(th), z], 1)
    def _myelin(self, z):
        return ((z < 0.55) & (z > -1.15) & (np.mod(z, 0.24) > 0.04)).astype(float)
    def build(self, rng):
        soma = self.SOMA + _surface_from_implicit(lambda p: (p ** 2).sum(1) - 0.23 ** 2, 1200, rng, rmax=0.5)
        s = np.concatenate([soma, self._axon(rng, 1500, 0.05), self._branches(rng, NS - 2700)])
        q = rng.normal(size=(1200, 3)); q /= np.linalg.norm(q, axis=1, keepdims=True)
        sv = self.SOMA + q * 0.22 * rng.uniform(0, 1, (1200, 1)) ** (1 / 3)
        ax = self._axon(rng, N - NS - 1200, 0.045); ax[:, :2] *= rng.uniform(0, 1, (len(ax), 1))
        return s * 0.8, np.concatenate([sv, ax]) * 0.8
    def pulse(self, t): return 1.0 + 0.02 * math.exp(-((t * 1.3) % 1.0) * 8)
    def slice_colors(self, P):
        P = P / 0.8
        c = np.tile(np.array([255, 200, 90.]) * 1.5, (len(P), 1))
        d = np.sqrt(((P - self.SOMA) ** 2).sum(1))
        c[d < 0.09] = np.array([255, 90, 170.]) * 1.8                       # nucleus
        rr = np.sqrt(P[:, 0] ** 2 + P[:, 1] ** 2); ax = (P[:, 2] < 0.72) & (d > 0.24)
        c[ax] = np.array([0, 220, 255.]) * 1.7
        my = ax & (self._myelin(P[:, 2]) > 0) & (rr > 0.03); c[my] = np.array([245, 245, 255.]) * 1.9
        return c

# ------------------------------------------------------------------ tongue (top view, papillae, taste buds everywhere)
class Tongue(Organ):
    name = "tongue"; pal = ((255, 150, 170), (240, 80, 120), (170, 40, 110)); view_tilt = 0.55
    labels = [("TASTE BUDS", (0.45, -0.55), 1), ("TASTE BUDS", (-0.45, 0.45), -1), ("MUSCLE", (0.0, 0.0), 0)]
    def f(self, p):
        x, y, z = p[:, 0], p[:, 1], p[:, 2]
        wx = 0.72 * (1 + 0.18 * np.clip(z, -1.2, 1.2))          # wider at the back, narrower tip
        th = 0.28 * (1 + 0.25 * np.clip(z, -1.2, 1.2))
        groove = 0.12 * np.exp(-(x / 0.07) ** 2) * (y < 0)        # median groove on the top surface
        bumps = 0.035 * np.sin(x * 38) * np.sin(z * 34)           # papillae
        return (x / wx) ** 2 + (y / th) ** 2 + (z / 1.2) ** 2 - 1 + groove + bumps
    def build(self, rng):
        s = _surface_from_implicit(self.f, NS, rng)
        v = _sample_implicit(self.f, N - NS, ([-0.95, -0.45, -1.25], [0.95, 0.45, 1.25]), rng)
        return s, v
    def pulse(self, t): return 1.0 + 0.012 * math.sin(t * 1.6)
    def slice_colors(self, P):
        x, z = P[:, 0], P[:, 2]
        c = np.array([220, 50, 80.])[None, :] * (1.1 + 0.25 * np.sin(z * 50))[:, None]
        wx = 0.72 * (1 + 0.18 * np.clip(z, -1.2, 1.2))
        edge = (x / wx) ** 2 + (z / 1.2) ** 2 > 0.72; c[edge] = np.array([255, 160, 180.]) * 1.5
        bud = (np.sin(x * 23 + 1.3) * np.sin(z * 19 + 0.7) > 0.8)          # buds scattered over the whole tongue
        c[bud] = np.array([255, 230, 120.]) * 2.6
        return c

# ------------------------------------------------------------------ spine segment (vertebral bodies + discs, side view)
class Spine(Organ):
    name = "spine"; pal = ((235, 240, 255), (150, 190, 255), (90, 140, 255)); view_rot = 0.35; view_tilt = 0.15
    K = 6; VH = 0.27; DH = 0.13; R = 0.42
    labels = [("VERTEBRA", (0.35, 0.6), 1), ("DISC", (-0.38, 0.0), -1), ("WATER-RICH CORE", (-0.03, -0.4), 1)]
    def _segments(self):
        z = -((self.K * (self.VH + self.DH)) - self.DH) / 2; out = []
        for k in range(self.K):
            out.append(("v", z, z + self.VH)); z += self.VH
            if k < self.K - 1: out.append(("d", z, z + self.DH)); z += self.DH
        return out
    def _curve(self, z): return 0.12 * np.sin(z * 1.8)
    def _cyl(self, rng, n, z0, z1, r, surf):
        th = rng.uniform(0, 2 * np.pi, n)
        if surf:
            cap = rng.uniform(0, 1, n) < 0.3; rr = np.where(cap, r * np.sqrt(rng.uniform(0, 1, n)), r)
            z = np.where(cap, np.where(rng.uniform(0, 1, n) < 0.5, z0, z1), rng.uniform(z0, z1, n))
        else:
            rr = r * np.sqrt(rng.uniform(0, 1, n)); z = rng.uniform(z0, z1, n)
        return np.stack([rr * np.cos(th) + self._curve(z), rr * np.sin(th) * 0.85, z], 1)
    def build(self, rng):
        segs = self._segments(); L = np.array([b - a for _, a, b in segs]); w = L / L.sum()
        ns = np.floor(w * NS).astype(int); ns[0] += NS - ns.sum()
        nv = np.floor(w * (N - NS)).astype(int); nv[0] += (N - NS) - nv.sum()
        S = [self._cyl(rng, n, a, b, self.R * (0.95 if t == "d" else 1.0), True) for (t, a, b), n in zip(segs, ns)]
        V = [self._cyl(rng, n, a, b, self.R * 0.95, False) for (t, a, b), n in zip(segs, nv)]
        return np.concatenate(S), np.concatenate(V)
    def pulse(self, t): return 1.0 + 0.01 * math.sin(t * 1.4)
    def slice_colors(self, P):
        x, z = P[:, 0] - self._curve(P[:, 2]), P[:, 2]
        c = np.tile(np.array([255, 245, 225.]) * 1.7, (len(P), 1))                       # cortical rim
        inner = np.abs(x) < self.R * 0.8
        sp = inner & ((np.sin(x * 40) * np.sin(z * 40)) > 0.15); c[sp] = np.array([255, 150, 120.]) * 1.3   # spongy bone
        c[inner & ~sp] = np.array([255, 225, 200.]) * 1.2
        for t, a, b in self._segments():
            if t != "d": continue
            m = (z >= a) & (z <= b); c[m] = np.array([200, 210, 255.]) * 1.6               # annulus
            core = m & (np.abs(x) < self.R * 0.5); c[core] = np.array([40, 170, 255.]) * 2.2  # nucleus (water-rich)
        return c

# ------------------------------------------------------------------ helpers for tube-shaped organs
def _tube(rng, path, n, r, surf=True, jitter=0.0):
    """points on (surf) or inside a tube of radius r (scalar or per-vertex array) around polyline path (k,3)."""
    path = np.asarray(path, float); seg = np.diff(path, axis=0); L = np.linalg.norm(seg, axis=1)
    rv = np.broadcast_to(np.asarray(r, float), (len(path),))
    i = rng.choice(len(seg), n, p=L / L.sum()); u = rng.uniform(0, 1, n)
    c = path[i] + seg[i] * u[:, None]; rad = rv[i] + (rv[i + 1] - rv[i]) * u
    d = seg[i] / L[i, None]
    a = np.cross(d, np.where(np.abs(d[:, 2:3]) < 0.9, [[0, 0, 1.]], [[1., 0, 0]])); a /= np.linalg.norm(a, axis=1, keepdims=True)
    b = np.cross(d, a); th = rng.uniform(0, 2 * np.pi, n)
    rr = rad if surf else rad * np.sqrt(rng.uniform(0, 1, n))
    p = c + (a * np.cos(th)[:, None] + b * np.sin(th)[:, None]) * rr[:, None]
    return p + rng.normal(size=(n, 3)) * jitter if jitter else p

# ------------------------------------------------------------------ kidney (bean, hilum on +x, coronal slice)
class Kidney(Organ):
    name = "kidney"; pal = ((255, 140, 110), (220, 60, 90), (150, 40, 120)); view_rot = 0.0; view_tilt = 0.12
    labels = [("CORTEX", (-0.5, 0.62), -1), ("MEDULLA", (-0.12, -0.38), -1), ("PELVIS", (0.32, 0.05), 1)]
    def f(self, p):
        xb = p[:, 0] + 0.15 * p[:, 2] ** 2                                   # bean bend
        ell = (xb / 0.62) ** 2 + (p[:, 1] / 0.36) ** 2 + (p[:, 2] / 1.05) ** 2 - 1
        dent = 1 - ((xb - 0.82) ** 2 + p[:, 1] ** 2 + (p[:, 2] / 1.2) ** 2) / 0.5 ** 2
        return np.maximum(ell, dent)
    def build(self, rng):
        s = _surface_from_implicit(self.f, NS, rng, center=(-0.15, 0, 0))
        v = _sample_implicit(self.f, N - NS, ([-0.65, -0.4, -1.1], [0.65, 0.4, 1.1]), rng)
        return s, v
    def pulse(self, t): return 1.0 + 0.012 * math.sin(t * 2.4)
    def slice_colors(self, P):
        x, z = P[:, 0], P[:, 2]
        rr = np.sqrt(((x + 0.05) / 0.6) ** 2 + (z / 1.0) ** 2)
        c = np.tile(np.array([255, 120, 90.]) * 1.5, (len(P), 1))                 # cortex
        ang = np.arctan2(z, x - 0.35); pyr = (rr < 0.78) & (np.cos(ang * 7) > 0.15)
        c[pyr] = np.array([190, 40, 90.]) * 1.4                                       # pyramids (medulla)
        c[(rr < 0.78) & ~pyr] = np.array([255, 170, 150.]) * 1.2
        pel = ((x - 0.3) / 0.28) ** 2 + (z / 0.5) ** 2 < 1; c[pel] = np.array([255, 230, 140.]) * 1.8
        return c

# ------------------------------------------------------------------ stapes (stirrup: head on top, two crura, footplate)
class Stapes(Organ):
    name = "stapes"; pal = ((255, 250, 235), (210, 225, 255), (140, 170, 255)); view_rot = 0.2; view_tilt = 0.05
    labels = [("HEAD", (0.12, 0.95), 1), ("CRURA", (-0.55, 0.1), -1), ("FOOTPLATE", (0.0, -1.0), 0)]
    def _paths(self):
        z = np.linspace(-0.85, 0.62, 40); w = 0.62 * np.sqrt(np.clip(1 - ((z + 0.85) / 1.5) ** 2, 0, 1)) + 0.05
        return [np.stack([s * w, np.zeros_like(z), z], 1) for s in (-1, 1)]
    def build(self, rng):
        cr = self._paths(); ns_c = 1500; nv_c = 1300
        foot = lambda n, surf: (lambda th, r: np.stack([0.72 * r * np.cos(th), 0.3 * r * np.sin(th),
                                 -0.92 + rng.uniform(-0.06, 0.06, n) * (1 if not surf else rng.choice([-1, 1], n))], 1))(
                                 rng.uniform(0, 2 * np.pi, n), (np.sqrt(rng.uniform(0, 1, n)) if not surf else np.where(rng.uniform(0, 1, n) < 0.4, 1.0, np.sqrt(rng.uniform(0, 1, n)))))
        head = lambda n, surf: (lambda q: np.array([0, 0, 0.85]) + q * (0.2 if surf else 0.2 * rng.uniform(0, 1, (n, 1)) ** (1 / 3)))(
            (lambda q: q / np.linalg.norm(q, axis=1, keepdims=True))(rng.normal(size=(n, 3))))
        neck = lambda n, surf: _tube(rng, [[0, 0, 0.55], [0, 0, 0.75]], n, 0.11, surf)
        s = np.concatenate([_tube(rng, cr[0], ns_c, 0.075), _tube(rng, cr[1], ns_c, 0.075), foot(NS - 2 * ns_c - 900, True), head(600, True), neck(300, True)])
        v = np.concatenate([_tube(rng, cr[0], nv_c, 0.07, False), _tube(rng, cr[1], nv_c, 0.07, False), foot(N - NS - 2 * nv_c - 600, False), head(400, False), neck(200, False)])
        return s * 1.15, v * 1.15
    def pulse(self, t): return 1.0 + 0.02 * math.sin(t * 9) * math.exp(-((t * 0.8) % 1.0) * 3)   # little vibration
    def slice_colors(self, P):
        z = P[:, 2] / 1.15
        c = np.tile(np.array([250, 245, 230.]) * 1.8, (len(P), 1))
        c[z < -0.8] = np.array([120, 220, 255.]) * 1.8
        c[z > 0.6] = np.array([255, 210, 150.]) * 1.7
        return c

# ------------------------------------------------------------------ gut (small intestine coils framed by the large intestine)
class Gut(Organ):
    name = "gut"; pal = ((255, 170, 150), (255, 100, 140), (190, 70, 160)); view_rot = 0.0; view_tilt = 0.18
    labels = [("LARGE INTESTINE", (0.95, 0.55), 1), ("SMALL INTESTINE", (-0.42, 0.12), -1), ("FOLDS + VILLI", (0.28, -0.55), 1)]
    def _small(self):
        pts = []; rows = np.linspace(0.62, -0.82, 7)
        for k, zz in enumerate(rows):
            xs = np.linspace(-0.68, 0.68, 30)[:: (1 if k % 2 == 0 else -1)]
            pts.append(np.stack([xs, 0.04 * np.sin(xs * 9), zz + 0.05 * np.sin(xs * 7 + k)], 1))
        return np.concatenate(pts)
    def _large(self):
        a = np.stack([np.full(20, -0.98), np.zeros(20), np.linspace(-0.95, 0.9, 20)], 1)
        b = np.stack([np.linspace(-0.98, 0.98, 30), np.zeros(30), 0.95 + 0.04 * np.sin(np.linspace(0, 6, 30))], 1)
        c = np.stack([np.full(20, 0.98), np.zeros(20), np.linspace(0.9, -0.95, 20)], 1)
        return np.concatenate([a, b, c])
    def build(self, rng):
        sm, lg = self._small(), self._large()
        s = np.concatenate([_tube(rng, sm, 3200, 0.085, jitter=0.008), _tube(rng, lg, NS - 3200, 0.15, jitter=0.01)])
        v = np.concatenate([_tube(rng, sm, 2400, 0.08, False), _tube(rng, lg, N - NS - 2400, 0.14, False)])
        return s, v
    def pulse(self, t): return 1.0 + 0.015 * math.sin(t * 1.7)
    def slice_colors(self, P):
        x, z = P[:, 0], P[:, 2]
        c = np.tile(np.array([255, 120, 150.]) * 1.4, (len(P), 1))
        lg = (np.abs(np.abs(x) - 0.98) < 0.2) | (z > 0.82); c[lg] = np.array([200, 120, 255.]) * 1.5
        vil = (~lg) & (np.sin(x * 70) * np.sin(z * 70) > 0.55); c[vil] = np.array([255, 230, 200.]) * 2.2
        return c

# ------------------------------------------------------------------ liver (big right lobe on screen-left, thin left lobe)
class Liver(Organ):
    name = "liver"; pal = ((200, 70, 60), (160, 40, 70), (110, 30, 90)); view_rot = 0.15; view_tilt = 0.3
    labels = [("RIGHT LOBE", (-0.55, 0.3), -1), ("LEFT LOBE", (0.8, 0.25), 1), ("LIVER CELLS", (0.0, -0.25), 1)]
    def f(self, p):
        x, y, z = p[:, 0], p[:, 1], p[:, 2]
        u = np.clip((x + 1.25) / 2.5, 0, 1)                       # 0 at right lobe, 1 at left tip
        hz = 0.78 - 0.5 * u; th = 0.5 - 0.32 * u; zc = 0.1 + 0.25 * u
        groove = 0.25 * np.exp(-((x - 0.2) / 0.08) ** 2) * (z < zc)
        return (x / 1.28) ** 2 + (y / th) ** 2 + ((z - zc) / hz) ** 2 - 1 + groove
    def build(self, rng):
        s = np.concatenate([_surface_from_implicit(self.f, NS // 2, rng, center=(-0.5, 0, 0.1)),
                            _surface_from_implicit(self.f, NS - NS // 2, rng, center=(0.55, 0, 0.3))])
        v = _sample_implicit(self.f, N - NS, ([-1.3, -0.55, -0.8], [1.3, 0.55, 1.0]), rng)
        return s, v
    def pulse(self, t): return 1.0 + 0.01 * math.sin(t * 1.5)
    def surface_colors(self, P):
        return np.tile(np.array([220, 80, 70.]), (len(P), 1)) * (1 + 0.15 * np.sin(P[:, 0] * 5))[:, None]
    def slice_colors(self, P):
        x, z = P[:, 0], P[:, 2]
        hx = np.sin(x * 22) + np.sin((x * 0.5 + z * 0.866) * 22) + np.sin((x * 0.5 - z * 0.866) * 22)   # hexagonal lobules
        c = np.tile(np.array([200, 50, 70.]) * 1.5, (len(P), 1))
        c[hx > 1.6] = np.array([255, 200, 120.]) * 2.0                       # central veins
        c[hx < -1.1] = np.array([140, 30, 80.]) * 1.2
        return c

# ------------------------------------------------------------------ molar tooth (crown on top, two roots)
class Tooth(Organ):
    name = "tooth"; pal = ((240, 248, 255), (200, 220, 255), (150, 180, 255)); view_rot = 0.4; view_tilt = 0.12
    labels = [("ENAMEL", (0.6, 0.8), 1), ("DENTIN", (-0.48, 0.25), -1), ("PULP", (0.06, 0.05), 1)]
    def crown(self, p):
        cusp = 0.09 * (np.cos(p[:, 0] * 6) * np.cos(p[:, 1] * 6)) * (p[:, 2] > 0.6)
        return (p[:, 0] / 0.68) ** 4 + (p[:, 1] / 0.58) ** 4 + ((p[:, 2] - 0.45) / 0.5) ** 4 - 1 - cusp
    def roots(self, p):
        out = []
        for sx in (-0.32, 0.32):
            k = np.clip((0.2 - p[:, 2]) / 1.5, 0, 1); r = 0.27 * (1 - 0.7 * k)
            xx = p[:, 0] - sx * (1 + 0.25 * k)
            out.append((xx ** 2 + p[:, 1] ** 2) / r ** 2 - 1 + np.where((p[:, 2] > 0.3) | (p[:, 2] < -1.3), 9, 0))
        return np.minimum(*out)
    def f(self, p): return np.minimum(self.crown(p), self.roots(p))
    def build(self, rng):
        s = np.concatenate([_surface_from_implicit(self.f, NS - 2400, rng, center=(0, 0, 0.45)),
                            _surface_from_implicit(self.f, 1200, rng, center=(-0.38, 0, -0.55)),
                            _surface_from_implicit(self.f, 1200, rng, center=(0.38, 0, -0.55))])
        v = _sample_implicit(self.f, N - NS, ([-0.75, -0.65, -1.35], [0.75, 0.65, 1.05]), rng)
        return s, v
    def pulse(self, t): return 1.0 + 0.008 * math.sin(t * 1.3)
    def slice_colors(self, P):
        p = P.copy(); p[:, 1] = 0
        c = np.tile(np.array([255, 225, 150.]) * 1.4, (len(P), 1))                       # dentin
        en = (self.crown(p) > -0.62) & (p[:, 2] > 0.12)
        c[en] = np.array([235, 245, 255.]) * 2.0                                           # enamel cap
        pulp = ((p[:, 0] / 0.26) ** 2 + ((p[:, 2] - 0.32) / 0.22) ** 2 < 1)
        for sx in (-0.32, 0.32):
            k = np.clip((0.2 - p[:, 2]) / 1.5, 0, 1)
            pulp |= (np.abs(p[:, 0] - sx * (1 + 0.25 * k)) < 0.06 * (1 - 0.6 * k)) & (p[:, 2] < 0.25) & (p[:, 2] > -1.2)
        c[pulp] = np.array([255, 70, 100.]) * 1.8
        return c

# ------------------------------------------------------------------ lungs, anatomical: smaller left lung with a cardiac notch + the heart in it
class LungsLR(Lungs):
    name = "lungs_lr"
    labels = [("RIGHT LUNG", (-0.62, 0.35), -1), ("LEFT LUNG", (0.66, 0.4), 1), ("HEART", (0.14, -0.4), -1)]
    HC = np.array([0.14, 0.02, -0.40]); HR = np.array([0.30, 0.26, 0.30])
    def build(self, rng):
        def right(p):   # patient's right = screen left (-x)
            x = (p[:, 0] + 0.58) / 0.48; y = p[:, 1] / 0.42; z = (p[:, 2] + 0.05) / (0.95 - 0.15 * (p[:, 2] > 0.4))
            return x * x + y * y + z * z - 1 + 3.0 * (p[:, 0] + 0.18).clip(0)
        def left(p):    # smaller, narrower, with the cardiac notch
            x = (p[:, 0] - 0.64) / 0.40; y = p[:, 1] / 0.40; z = (p[:, 2] + 0.02) / (0.88 - 0.14 * (p[:, 2] > 0.4))
            body = x * x + y * y + z * z - 1 + 3.0 * (0.24 - p[:, 0]).clip(0)
            notch = 1 - (((p[:, 0] - 0.30) / 0.36) ** 2 + (p[:, 1] / 0.6) ** 2 + ((p[:, 2] + 0.42) / 0.36) ** 2)
            return np.maximum(body, notch)
        heart = lambda p: (((p - self.HC) / self.HR) ** 2).sum(1) - 1
        f = lambda p: np.minimum(right(p), left(p))
        sl = np.concatenate([_surface_from_implicit(right, (NS - 1600) // 2 + 200, rng, center=(-0.6, 0, 0)),
                             _surface_from_implicit(left, (NS - 1600) // 2 - 200, rng, center=(0.66, 0, 0.1))])
        hs = _surface_from_implicit(heart, 700, rng, center=tuple(self.HC))
        tree = self._tree(rng, 900)
        v = _sample_implicit(f, N - NS - 1200, ([-1.2, -0.5, -1.1], [1.2, 0.5, 1.0]), rng)
        self.tree_inner = self._tree(rng, 1200, inner=True)
        return np.concatenate([sl, hs, tree]), np.concatenate([v, self.tree_inner])
    def _is_heart(self, P): return (((P - self.HC) / (self.HR * 1.05)) ** 2).sum(1) < 1
    def surface_colors(self, P):
        p0, p1, p2 = [np.array(c, float) for c in self.pal]
        tt = np.clip((P[:, 2] + 1.2) / 2.6, 0, 1)[:, None]
        c = np.where(tt < .5, p0 + (p1 - p0) * tt * 2, p1 + (p2 - p1) * (tt - .5) * 2)
        c[self._is_heart(P)] = np.array([255, 60, 80.])
        return c
    def slice_colors(self, P):
        c = Lungs.slice_colors(self, P)
        c[self._is_heart(P)] = np.array([255, 50, 70.]) * 2.0
        return c

# ------------------------------------------------------------------ cochlea (snail spiral seen face-on, hair-cell row on the inner edge)
class Cochlea(Organ):
    name = "cochlea"; pal = ((120, 200, 255), (150, 110, 255), (255, 120, 200)); view_rot = 0.0; view_tilt = 0.25
    labels = [("COCHLEA", (0.95, 0.0), 1), ("HAIR CELLS", (-0.66, 0.0), -1), ("NERVE", (0.0, 0.05), 0)]
    TH = 2.5 * 2 * np.pi
    def _r(self, th): return 0.95 - 0.75 * th / self.TH
    def _tr(self, th): return 0.12 * self._r(th) / 0.95 + 0.035
    def _path(self):
        th = np.linspace(0, self.TH, 220); r = self._r(th)
        return np.stack([r * np.cos(th), 0.45 * th / self.TH - 0.22, r * np.sin(th)], 1), self._tr(th)
    def build(self, rng):
        path, tr = self._path()
        nerve_s = _tube(rng, [[0, 0.3, 0], [0, 0.9, 0]], 500, 0.09)
        nerve_v = _tube(rng, [[0, 0.3, 0], [0, 0.9, 0]], 300, 0.08, False)
        s = np.concatenate([_tube(rng, path, NS - 500, tr), nerve_s])
        v = np.concatenate([_tube(rng, path, N - NS - 300, tr, False), nerve_v])
        return s * 1.1, v * 1.1
    def pulse(self, t): return 1.0 + 0.015 * math.sin(t * 7) * math.exp(-((t * 0.9) % 1.0) * 3)
    def slice_colors(self, P):
        x, z = P[:, 0] / 1.1, P[:, 2] / 1.1
        rho = np.sqrt(x ** 2 + z ** 2); th0 = np.mod(np.arctan2(z, x), 2 * np.pi)
        cand = th0[:, None] + 2 * np.pi * np.arange(3)[None, :]
        cand = np.clip(cand, 0, self.TH)
        dr = rho[:, None] - self._r(cand); k = np.argmin(np.abs(dr), 1)
        d = dr[np.arange(len(P)), k]; trr = self._tr(cand[np.arange(len(P)), k])
        c = np.tile(np.array([90, 150, 255.]) * 1.4, (len(P), 1))
        hair = (d < -0.25 * trr) & (d > -0.75 * trr); c[hair] = np.array([255, 230, 120.]) * 2.0
        c[rho < 0.12] = np.array([255, 140, 200.]) * 1.6
        return c

# ------------------------------------------------------------------ hand (finger bones + tendons; the muscles sit in the forearm)
class Hand(Organ):
    name = "hand"; pal = ((255, 200, 170), (255, 130, 150), (170, 110, 255)); view_rot = 0.0; view_tilt = 0.1
    labels = [("FINGER BONES", (0.33, 0.75), 1), ("TENDONS", (-0.07, -0.3), -1), ("FOREARM MUSCLES", (0.1, -0.7), 1)]
    FING = [(-0.36, 0.95), (-0.12, 1.12), (0.12, 1.05), (0.34, 0.82)]   # (x, length) of the 4 fingers
    def _bones(self):
        segs = []
        for x, L in self.FING:
            base = np.array([x * 0.9, 0, -0.55]); knuck = np.array([x, 0, 0.1])
            segs.append((base, knuck, 0.055))                               # metacarpal
            cuts = [0.0, 0.45, 0.75, 1.0]; top = np.array([x * 1.05, 0, 0.1 + L])
            for a, b in zip(cuts[:-1], cuts[1:]):
                p0 = knuck + (top - knuck) * (a + 0.03); p1 = knuck + (top - knuck) * (b - 0.03)
                segs.append((p0, p1, 0.06 - 0.01 * a))                        # 3 phalanges
        tb = np.array([0.42, 0, -0.6]); tk = np.array([0.66, 0, -0.22]); tt = np.array([0.98, 0, 0.3])
        segs.append((tb, tk, 0.06)); segs.append((tk + (tt - tk) * 0.03, tk + (tt - tk) * 0.5, 0.06)); segs.append((tk + (tt - tk) * 0.55, tt, 0.055))
        return segs
    def build(self, rng):
        segs = self._bones(); nb = 3600 // len(segs)
        bones = np.concatenate([_tube(rng, [a, b], nb, r) for a, b, r in segs])
        carp = rng.normal(size=(500, 3)) * [0.22, 0.05, 0.09] + [0, 0, -0.68]      # wrist bones
        sk = rng.normal(size=(NS - len(bones) - 500, 3)); sk /= np.linalg.norm(sk, axis=1, keepdims=True)
        skin = sk * [0.5, 0.14, 0.38] + [0.02, 0, -0.25]                             # palm shell
        s = np.concatenate([bones, carp, skin])
        nv = N - len(s); nt = int(nv * 0.6)
        tend = []
        for x, L in self.FING + [(0.8, 0.0)]:
            top = [x * 1.05, 0, 0.1 + L * 0.9] if L else [0.9, 0, 0.2]
            tend.append((np.array([top, [x * 0.85, 0, 0.1] if L else [0.62, 0, -0.25], [x * 0.35, 0, -0.62], [x * 0.25, 0, -0.85]]) + [0.055, 0, 0]).tolist())
        tt = np.concatenate([_tube(rng, p, nt // 5, 0.024, False) for p in tend])
        m = rng.normal(size=(nv - len(tt), 3)); m /= np.linalg.norm(m, axis=1, keepdims=True)
        mus = m * (rng.uniform(0, 1, (len(m), 1)) ** (1 / 3)) * [0.3, 0.2, 0.42] + [0, 0, -1.08]   # forearm muscle belly
        return s, np.concatenate([tt, mus])
    def pulse(self, t): return 1.0 + 0.01 * math.sin(t * 2.0)
    def slice_colors(self, P):
        def dseg(a, b):
            ab = b - a; u = np.clip(((P - a) @ ab) / (ab @ ab), 0, 1)
            return np.linalg.norm(P - (a + u[:, None] * ab), axis=1)
        db = np.min([dseg(a, b) for a, b, r in self._bones()], 0)
        c = np.tile(np.array([255, 215, 90.]) * 1.9, (len(P), 1))                      # tendons
        mus = ((P[:, 0] / 0.32) ** 2 + (P[:, 1] / 0.22) ** 2 + ((P[:, 2] + 1.08) / 0.44) ** 2) < 1.05
        c[mus] = np.array([255, 60, 90.]) * 1.6                                          # forearm muscle
        shell = np.abs(((P[:, 0] - 0.02) / 0.5) ** 2 + (P[:, 1] / 0.14) ** 2 + ((P[:, 2] + 0.25) / 0.38) ** 2 - 1) < 0.08
        c[shell] = np.array([150, 90, 200.]) * 0.7                                       # palm skin
        c[db < 0.08] = np.array([245, 245, 255.]) * 2.0                                  # bone
        carp = (np.abs(P[:, 0]) < 0.5) & (np.abs(P[:, 2] + 0.68) < 0.2) & ~mus & ~shell
        c[carp & (db >= 0.08)] = np.array([230, 235, 255.]) * 1.6
        return c

REGISTRY = {"heart": Heart, "eye": Eye, "lungs": Lungs, "rbc": RBC, "skin": Skin, "bone": Bone, "brain": Brain, "bacteria": Bacteria, "dna": DNA, "neuron": Neuron, "tongue": Tongue, "spine": Spine,
            "kidney": Kidney, "stapes": Stapes, "gut": Gut, "liver": Liver, "tooth": Tooth, "lungs_lr": LungsLR, "cochlea": Cochlea, "hand": Hand}
_cache = {}
def get(name, seed=7):
    if name not in _cache: _cache[name] = REGISTRY[name](np.random.default_rng(seed + hash(name) % 97))
    return _cache[name]

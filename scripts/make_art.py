#!/usr/bin/env python3
"""Editorial illustrations, drawn from mathematics in the line style of the logo.

    python scripts/make_art.py [name ...]        needs numpy and Pillow

One plate per research piece, engraved: many thin parallel lines, one emerald
accent. They are illustrations of an idea and contain no market data, no results
and no axes. Every chart on the site comes from charts.py or tools.js instead.
Run by hand when a plate changes; the image files are committed: AVIF in three
widths, and one WebP for browsers without it.
"""
import math
import os
import sys

import numpy as np
from PIL import Image, ImageDraw

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'assets', 'art')
W, H, K = 1280, 720, 3                                     # drawn at three times the size
BG, EM, WH = np.array([11, 14, 13.]), np.array([52, 200, 132.]), np.array([226, 234, 230.])
TAU = 2 * math.pi


class Plate:
    def __init__(self, glow=(.7, .35)):
        y, x = np.mgrid[0:90, 0:160]
        d = np.hypot((x / 160 - glow[0]) * 1.6, y / 90 - glow[1])
        g = np.clip(1 - d, 0, 1)[..., None] ** 1.5
        base = BG + g * np.array([13, 20, 17.])
        self.im = Image.fromarray(base.astype(np.uint8)).resize((W * K, H * K), Image.BICUBIC)
        self.d = ImageDraw.Draw(self.im)

    def line(self, x, y, c=WH, a=.6, w=1.0, fade=None):
        """A polyline. `fade` is an opacity per point, for lines that thin out."""
        p = np.column_stack([np.asarray(x) * K, np.asarray(y) * K])
        a, w = (a ** .74 if c is WH else a), w * 1.14
        if fade is None:
            self.d.line([tuple(q) for q in p], fill=self.mix(c, a), width=max(1, round(w * K)), joint='curve')
            return
        n = max(2, len(p) // 60)
        for i in range(0, len(p) - 1, n):
            f = float(np.mean(fade[i:i + n + 1]))
            if f > .02:
                self.d.line([tuple(q) for q in p[i:i + n + 2]], fill=self.mix(c, a * f), width=max(1, round(w * K)), joint='curve')

    def mask(self, x, y, floor):
        """Hide what is behind a curve, down to `floor`."""
        p = [(a * K, b * K) for a, b in zip(x, y)]
        self.d.polygon(p + [(p[-1][0], floor * K), (p[0][0], floor * K)], fill=tuple(int(v) for v in BG + 2))

    def dot(self, x, y, r, c=WH, a=1.):
        self.d.ellipse([(x - r) * K, (y - r) * K, (x + r) * K, (y + r) * K], fill=self.mix(c, a))

    @staticmethod
    def mix(c, a):
        a = min(1, max(0, a))
        return tuple(int(v) for v in BG * (1 - a) + np.asarray(c) * a)

    def save(self, name):
        os.makedirs(OUT, exist_ok=True)
        for w in (1280, 640, 320):
            im = self.im.resize((w, w * 9 // 16), Image.LANCZOS)
            if w == 320:                                   # lines melt into a tone at this size: lift it
                im = im.point([min(255, int(255 * (v / 255) ** .8)) for v in range(256)] * 3)
            im.save(f'{OUT}/{name}-{w}.avif', quality={1280: 52, 640: 56, 320: 60}[w], speed=3)
            if w == 640:
                im.save(f'{OUT}/{name}-{w}.webp', quality=66, method=6)


def smooth(t):
    t = np.clip(t, 0, 1)
    return t * t * (3 - 2 * t)


def noise(rng, n, octaves=4, base=2):
    """Smooth one-dimensional noise in about [-1, 1]."""
    x, out = np.linspace(0, 1, n), np.zeros(n)
    for o in range(octaves):
        k = base * 2 ** o + 2
        out += np.interp(x, np.linspace(0, 1, 400), np.convolve(np.interp(np.linspace(0, 1, 400), np.linspace(0, 1, k), rng.normal(size=k)), np.ones(25) / 25, 'same')) / 1.9 ** o
    return out / 1.6


def breadth_predict(p):
    """Many threads rise together; past a line their paths are unknown."""
    rng, x = np.random.default_rng(7), np.linspace(-20, W + 20, 900)
    cut, n = 770, 96
    swell = 150 * np.exp(-((x - 470) / 210) ** 2) - 70 * np.exp(-((x - 130) / 150) ** 2)
    for i in range(n):
        u = i / (n - 1)
        y = 118 + 505 * u - swell * (1 - u) ** .8 * (.55 + .45 * math.sin(3.1 * u)) + 7 * np.sin(x / 83 + u * 9)
        known, c = x <= cut, EM if u < .24 else WH
        p.line(x[known], y[known], c, .95 if u < .24 else .30 + .28 * (1 - u), 1.15 if u < .24 else .9)
        px, py, k = cut, y[known][-1], 0
        while px < W + 10:
            k += 1
            px += 5 + k * .55
            py += rng.normal() * (1.2 + k * .22)
            p.dot(px, py, 1.25, c, (.95 if u < .24 else .5) * max(.12, 1 - (px - cut) / 620))
    p.line([cut, cut], [46, 674], EM, .9, 1.4)


def signal_anatomy(p):
    """Thirty strands gather into nine cords; two of them were one all along."""
    sizes = [7, 5, 4, 4, 3, 3, 2, 1, 1]
    x, k, centre = np.linspace(-20, W + 20, 700), 0, 96
    gap = (H - 192) / (len(sizes) - 1)
    for b, size in enumerate(sizes):
        for j in range(size):
            y0, y1 = 52 + (H - 104) * k / 29, centre + gap * b + (j - (size - 1) / 2) * 6.2
            t = smooth((x - 170 - 11 * b) / 760)
            pair = b == 1 and j in (1, 2)
            for h in range(-3, 4):
                spread = (1 - t) * 2.6 + t * .95
                wave = (1 - t) * 9 * np.sin(x / 74 + k * 1.3)
                p.line(x, y0 * (1 - t) + y1 * t + h * spread + wave, EM if pair else WH, (1 if pair else .62) - abs(h) * .09, 1.2 if pair else .85)
            k += 1


def dsr_trials(p):
    """A hundred arches of chance. One has to be the highest."""
    rng = np.random.default_rng(21)
    xs = np.sort(rng.uniform(-60, W + 60, 100))
    hs = 120 + 62 * rng.gumbel(size=100).clip(-1.5, 3.1)
    top = int(np.argmin(abs(xs - 820)))
    hs[top] = 560
    t = np.linspace(0, math.pi, 160)
    for i in [*[i for i in np.argsort(-hs) if i != top], top]:
        for r in range(9 if i == top else 5):
            s = 1 - r * (.045 if i == top else .075)
            w = (128 if i == top else 92) * s
            p.line(xs[i] - np.cos(t) * w, 650 - np.sin(t) ** .9 * hs[i] * s, EM if i == top else WH, (1 - r * .09) if i == top else .34 - r * .045, 1.3 if i == top else .8)
    p.line([0, W], [650, 650], WH, .6, 1.2)


def vpin(p):
    """One-sided flow bends around equal buckets."""
    discs = [(300, 250, 84), (560, 470, 84), (830, 262, 84), (1075, 452, 84)]
    y = np.linspace(-120, H + 120, 104)
    x = np.full_like(y, -40.)
    path = [(x.copy(), y.copy())]
    for _ in range(1500):
        u, v = np.ones_like(x), np.zeros_like(x)
        for cx, cy, a in discs:
            dx, dy = x - cx, y - cy
            r2 = np.maximum(dx * dx + dy * dy, a * a * .97)
            u -= a * a * (dx * dx - dy * dy) / r2 ** 2
            v -= a * a * 2 * dx * dy / r2 ** 2
        sp = np.hypot(u, v) + .25
        x, y = x + 1.35 * u / sp, y + 1.35 * v / sp
        path.append((x.copy(), y.copy()))
    X, Y = np.array([q[0] for q in path]), np.array([q[1] for q in path])
    for i in range(X.shape[1]):
        buy = i % 13 in (3, 4, 5)
        p.line(X[:, i], Y[:, i], EM if buy else WH, .95 if buy else .42, 1.25 if buy else .85)
    t = np.linspace(0, TAU, 200)
    for cx, cy, a in discs:
        for r in range(0, 60, 5):
            p.line(cx + np.cos(t) * (a - 9 - r), cy + np.sin(t) * (a - 9 - r), WH, .5 - r * .007, .8)


def hrp(p):
    """A tree of clusters, read from the leaves inward."""
    rng, n, cx, cy = np.random.default_rng(5), 128, 800, 372
    nodes = [(i * TAU / n + .06, 1.0, i // 16 == 5) for i in range(n)]
    R = lambda d: 590 * d
    xy = lambda a, d: (cx + math.cos(a) * R(d), cy + math.sin(a) * R(d))
    lvl = [.80, .62, .47, .34, .22, .11, 0.0]
    for d in lvl:
        nxt = []
        for i in range(0, len(nodes), 2):
            (a, da, ea), (b, db, eb) = nodes[i], nodes[i + 1]
            d2, c, al = max(0, d + rng.uniform(-.03, .03)) if d else 0, EM if ea and eb else WH, .95 if ea and eb else .6
            for o in (-.006, 0, .006):
                arc = np.linspace(a, b, 60)
                p.line(cx + np.cos(arc) * R(d2 + o), cy + np.sin(arc) * R(d2 + o), c, al * .8, 1.)
                for ang, dd in ((a, da), (b, db)):
                    q = o * R(1) * .8 / max(.2, d2)
                    p.line(*zip(*[(v[0] - math.sin(ang) * q * .35, v[1] + math.cos(ang) * q * .35) for v in (xy(ang, dd), xy(ang, d2))]), c, al * .8, 1.)
            nxt.append(((a + b) / 2, d2, ea and eb))
        nodes = nxt
    for r in np.arange(1.03, 2.0, .028):
        t = np.linspace(0, TAU, 400)
        p.line(cx + np.cos(t) * R(r), cy + np.sin(t) * R(r), WH, max(.05, .30 - (r - 1) * .3), .8)


def psr(p):
    """A hill of plausible values, and the part beyond the benchmark."""
    u = np.linspace(-3.4, 3.4, 420)
    for j, v in enumerate(np.linspace(-2.6, 2.8, 62)):
        z = np.exp(-(u - .25) ** 2 / 1.25 - v * v / 1.5) * 395
        x, y = 640 + u * (168 + v * 17) - v * 30, 265 + (v + 2.6) * 66 - z
        p.mask(x, y, H + 10)
        past = u > .95 + .0 * v
        p.line(x[~past], y[~past], WH, .30 + .32 * (v + 2.6) / 5.4, .95)
        p.line(x[past], y[past], EM, .98, 1.25)


def spread(p):
    """Two walls of quotes and the gap between them."""
    x, rng = np.linspace(-10, W + 10, 800), np.random.default_rng(3)
    mid = 365 + 105 * np.sin(x / 300 + .4) * smooth(x / 600) + 26 * noise(rng, 800, 3)
    half = 13 + 46 * np.exp(-((x - 760) / 130) ** 2) + 9 * np.sin(x / 91) ** 2
    for side in (-1, 1):
        for i in range(52):
            off = i ** 1.24 * 3.1 + i * 2.2
            relax = math.exp(-i / 17)
            y = 365 + (mid - 365) * (.25 + .75 * relax) + side * (half * (.3 + .7 * relax) + off)
            p.line(x, y, EM if i < 2 else WH, 1 if i < 2 else .58 * math.exp(-i / 46), 1.7 if i == 0 else .95)


def slippage(p):
    """The signal is sent on time. The source has already moved."""
    t = np.linspace(0, TAU, 360)
    n = 58
    for i in range(n):
        r, cx = 6 + i * 15.5, 985 - i * 10.4
        lead = i % 10 == 0
        p.line(cx + np.cos(t) * r, 360 + np.sin(t) * r, EM if lead else WH, .98 if lead else .58 * (1 - i / n) ** .7 + .08, 1.5 if lead else .9)
    p.line([985 - n * 10.4, 985], [360, 360], EM, .6, 1.2)
    p.dot(985, 360, 7, EM)


def psr_uncertainty(p):
    """Twenty-four points and all the shapes they could have come from."""
    rng, t = np.random.default_rng(24), np.linspace(0, TAU, 420)
    for i in range(46):
        r = 30 + i * 11.5
        w = sum(rng.normal() * np.cos(k * t + rng.uniform(0, TAU)) / k ** 1.3 for k in range(2, 7)) * (5 + i * .62)
        p.line(690 + np.cos(t) * (r + w) * 1.42, 360 + np.sin(t) * (r + w), EM if i in (14, 15) else WH, .95 if i in (14, 15) else .55 * math.exp(-i / 34), 1.4 if i in (14, 15) else .9)
    for _ in range(24):
        a, r = rng.uniform(0, TAU), abs(rng.normal()) * 125
        p.dot(690 + math.cos(a) * r * 1.42, 360 + math.sin(a) * r, 5.2, WH, 1)


def hrp_drift(p):
    """The same ellipse, a little further round each time."""
    t, n = np.linspace(0, TAU, 360), 78
    for i in range(n):
        a, rx, ry = -.5 + i * .0385, 560 - i * 4.4, 168 + i * 1.1
        c, s = math.cos(a), math.sin(a)
        x, y = np.cos(t) * rx, np.sin(t) * ry
        last = i >= n - 3
        p.line(660 + x * c - y * s, 360 + x * s + y * c, EM if last else WH, .95 if last else .22 + .28 * i / n, 1.5 if last else .8)


def vpin_noise(p):
    """Two readings of one tape, and the pattern where they disagree."""
    t = np.linspace(0, TAU, 420)
    for i in range(74):
        r = 12 + i * 10.6
        p.line(560 + np.cos(t) * r, 380 + np.sin(t) * r, WH, .6 * math.exp(-i / 70), 1.)
        p.line(735 + np.cos(t) * r, 340 + np.sin(t) * r, EM, .85 * math.exp(-i / 60), 1.)


def degenerate(p):
    """A regular grid meets a point where the answer is undefined."""
    cx, cy = 790, 350
    def warp(x, y):
        dx, dy = x - cx, y - cy
        r = np.hypot(dx, dy) + 1e-6
        f = r / np.sqrt(r * r + 250 ** 2)
        a = 1.15 * np.exp(-r / 190)
        return cx + (dx * np.cos(a) - dy * np.sin(a)) * f ** 1.25, cy + (dx * np.sin(a) + dy * np.cos(a)) * f ** 1.25
    s = np.linspace(-500, 1900, 900)
    for v in np.arange(-900, 1500, 26):
        p.line(*warp(s, np.full_like(s, v)), WH, .5, .85)
    for v in np.arange(-600, 2100, 26):
        p.line(*warp(np.full_like(s, v), s - 300), WH, .38, .8)
    t = np.linspace(0, TAU, 200)
    for r in (17, 23, 29):
        p.line(cx + np.cos(t) * r, cy + np.sin(t) * r, EM, 1, 1.6)
    p.dot(cx, cy, 14, BG, 1)


def verify(p):
    """Laid over the known answer, the part that is out of step shows."""
    x, cx, cy, R = np.linspace(-10, W + 10, 1200), 770, 356, 232
    for i in range(70):
        y = 14 + i * 10.3 + 15 * np.sin(x / 205 + i * .035)
        inside = np.hypot(x - cx, y - cy) < R
        for seg in np.split(np.arange(len(x)), np.where(np.diff(inside))[0] + 1):
            if len(seg) < 2:
                continue
            if inside[seg[0]]:
                p.line(x[seg], y[seg] + 5.1 * np.sin(np.pi * (y[seg] - cy + R) / (2 * R)).clip(0, 1), EM, 1, 1.5)
                p.line(x[seg], y[seg], WH, .2, .7)
            else:
                p.line(x[seg], y[seg], WH, .46, .95)
    t = np.linspace(0, TAU, 400)
    for r in (R, R + 5):
        p.line(cx + np.cos(t) * r, cy + np.sin(t) * r, WH, .85, 1.1)


def breadth_twenty(p):
    """Twenty strokes drawn, sixty-five still to come."""
    y = np.linspace(70, 650, 300)
    for i in range(85):
        x0 = 70 + i * (W - 140) / 84
        for h in (-2.1, 0, 2.1):
            x = x0 + h * (1 + .5 * np.sin(y / 57 + i * .31)) + 7 * np.sin(y / 128 + i * .12)
            p.line(x, y, EM if i < 20 else WH, .98 if i < 20 else .17 + .12 * math.exp(-(i - 20) / 14), 1.25 if i < 20 else .8)


def rosette(n, k, seed, cx=650):
    """A guilloche seal, as on a certificate."""
    def draw(p):
        t, rng = np.linspace(0, TAU, 1600), np.random.default_rng(seed)
        ph = rng.uniform(0, TAU, 3)
        for ring, (r0, amp, m, lines) in enumerate([(305, 42, n, 15), (205, 46, n + k, 15), (106, 40, n - k, 13)]):
            for i in range(lines):
                f = i / lines * TAU
                r = r0 + amp * np.sin(m * t + f + ph[ring]) * (.62 + .38 * np.cos(k * t + f))
                p.line(cx + np.cos(t) * r, 360 + np.sin(t) * r, EM if ring == 1 else WH, .95 if ring == 1 else .55, 1.05 if ring == 1 else .85)
        for r in (*range(356, 1000, 11), 46, 40, 34):
            p.line(cx + np.cos(t) * r, 360 + np.sin(t) * r, WH, .34 * math.exp(-max(0, r - 356) / 330), .8)
    return draw


ART = {
    'breadth-predict': breadth_predict, 'breadth-twenty': breadth_twenty, 'signal-anatomy': signal_anatomy, 'dsr-trials': dsr_trials,
    'psr-uncertainty': psr_uncertainty, 'hrp-drift': hrp_drift, 'vpin-noise': vpin_noise, 'degenerate': degenerate, 'verify': verify,
    'vpin': vpin, 'hrp': hrp, 'psr': psr, 'spread': spread, 'slippage': slippage,
    'report-vpin': rosette(12, 2, 1), 'report-hrp': rosette(16, 3, 4), 'report-psr': rosette(9, 1, 8),
}

if __name__ == '__main__':
    for name in sys.argv[1:] or ART:
        plate = Plate()
        ART[name](plate)
        plate.save(name)
        print(name, *(f'{os.path.getsize(f"{OUT}/{name}-{w}.avif") / 1024:.0f} KB' for w in (1280, 640, 320)))

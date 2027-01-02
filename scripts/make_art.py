#!/usr/bin/env python3
"""Editorial illustrations, drawn from mathematics in the colours of the logo.

    python scripts/make_art.py [name ...]        needs numpy and Pillow

One plate per research piece. They share three colours and three grounds
(graphite, emerald, paper) and differ in how they are made: threads, dots, cells,
hatching, ribbons, seals. They illustrate an idea and contain no market data, no
results and no axes. Every chart on the site comes from charts.py or tools.js instead.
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


INK, LEAF = np.array([22, 32, 27.]), np.array([0, 122, 76.])            # graphite and emerald as they print on paper
GROUND = {'graphite': (BG, np.array([13, 20, 17.])), 'emerald': (np.array([7, 62, 42.]), np.array([8, 40, 27.])), 'paper': (np.array([214, 223, 218.]), np.array([14, 12, 13.]))}


class Plate:
    def __init__(self, ground='graphite', glow=(.7, .35)):
        self.bg, lift = GROUND[ground]
        y, x = np.mgrid[0:90, 0:160]
        d = np.hypot((x / 160 - glow[0]) * 1.6, y / 90 - glow[1])
        g = np.clip(1 - d, 0, 1)[..., None] ** 1.5
        self.im = Image.fromarray((self.bg + g * lift).astype(np.uint8)).resize((W * K, H * K), Image.BICUBIC)
        self.d = ImageDraw.Draw(self.im)

    def line(self, x, y, c=WH, a=.6, w=1.0):
        """A polyline."""
        p = np.column_stack([np.asarray(x) * K, np.asarray(y) * K])
        a, w = (a ** .74 if c is WH else a), w * 1.14
        self.d.line([tuple(q) for q in p], fill=self.mix(c, a), width=max(1, round(w * K)), joint='curve')

    def fill(self, pts, c=WH, a=1.):
        self.d.polygon([(float(x) * K, float(y) * K) for x, y in pts], fill=self.mix(c, a))

    def mask(self, x, y, floor):
        """Hide what is behind a curve, down to `floor`."""
        p = [(a * K, b * K) for a, b in zip(x, y)]
        self.d.polygon(p + [(p[-1][0], floor * K), (p[0][0], floor * K)], fill=tuple(int(v) for v in self.bg + 2))

    def dot(self, x, y, r, c=WH, a=1., ring=0):
        box = [(x - r) * K, (y - r) * K, (x + r) * K, (y + r) * K]
        if ring:
            self.d.ellipse(box, outline=self.mix(c, a), width=max(1, round(ring * K)))
        else:
            self.d.ellipse(box, fill=self.mix(c, a))

    def mix(self, c, a):
        a = min(1, max(0, a))
        return tuple(int(v) for v in self.bg * (1 - a) + np.asarray(c) * a)

    def save(self, name):
        os.makedirs(OUT, exist_ok=True)
        for w in (1280, 640, 320):
            im = self.im.resize((w, w * 9 // 16), Image.LANCZOS)
            if w == 320 and self.bg.sum() < 300:           # fine lines melt into the dark at this size: lift them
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
        p.line(x[known], y[known], c, 1 if u < .24 else .40 + .28 * (1 - u), 1.3 if u < .24 else 1.)
        px, py, k = cut, y[known][-1], 0
        while px < W + 10:
            k += 1
            px += 5 + k * .55
            py += rng.normal() * (1.2 + k * .22)
            p.dot(px, py, 1.25, c, (.95 if u < .24 else .5) * max(.12, 1 - (px - cut) / 620))
    p.line([cut, cut], [46, 674], EM, .9, 1.4)


def signal_anatomy(p):
    """Thirty strands gather into nine ribbons; two of them were one all along."""
    sizes = [7, 5, 4, 4, 3, 3, 2, 1, 1]
    x, k, edge = np.linspace(-20, W + 20, 260), 0, 74
    room = (H - 148 - 30 * 11.6) / (len(sizes) - 1)
    for b, size in enumerate(sizes):
        for j in range(size):
            y0, y1 = 46 + (H - 92) * k / 29, edge + 11.6 * (j + .5)
            t = smooth((x - 210 - 9 * b) / 700)
            y = y0 * (1 - t) + y1 * t + (1 - t) * 15 * np.sin(x / 88 + k * 1.3)
            half = 3.1 + 2.1 * t
            pair = b == 1 and j in (1, 2)
            c, a = (EM, 1) if pair else (WH, .30 + .40 * (j + 1) / size)
            p.fill([*zip(x, y - half), *zip(x[::-1], (y + half)[::-1])], p.bg, 1)
            p.fill([*zip(x, y - half + 1), *zip(x[::-1], (y + half - 1)[::-1])], c, a)
            k += 1
        edge += size * 11.6 + room


def dsr_trials(p):
    """A hundred fans, all drawn alike. One was picked out afterwards."""
    R, t, pick = 104, np.linspace(0, TAU, 240), (4, 5)
    order = [(c, r) for r in range(17) for c in range(8) if (c, r) != pick] + [pick]      # the chosen one goes on top, whole
    for col, row in order:
        cx, cy = col * 2 * R - 40 + (R if row % 2 else 0), row * R / 2 - 6
        hit = (col, row) == pick
        for k in range(6):
            r = R * (1 - k * .165)
            c, a = (WH if k % 2 == 0 else LEAF, 1) if hit else (EM, (.16, .40)[k % 2] + .010 * row)
            p.fill([*zip(cx + np.cos(t) * r, cy + np.sin(t) * r)], p.bg, 1)
            p.fill([*zip(cx + np.cos(t) * r, cy + np.sin(t) * r)], c, a)
        p.line(cx + np.cos(t) * R, cy + np.sin(t) * R, WH, .95 if hit else .34, 1.5)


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
    """A field split in two, and each part split again, seven times over."""
    rng, cells = np.random.default_rng(11), []
    def split(x0, y0, x1, y1, depth, branch):
        if depth == 7:
            cells.append((x0, y0, x1, y1, branch))
            return
        f = rng.uniform(.36, .64)
        if (x1 - x0) > (y1 - y0) * 1.05:
            m = x0 + (x1 - x0) * f
            split(x0, y0, m, y1, depth + 1, branch + '0'); split(m, y0, x1, y1, depth + 1, branch + '1')
        else:
            m = y0 + (y1 - y0) * f
            split(x0, y0, x1, m, depth + 1, branch + '0'); split(x0, m, x1, y1, depth + 1, branch + '1')
    split(0, 0, W, H, 0, '')
    for x0, y0, x1, y1, b in cells:
        x0, y0, x1, y1, k = x0 + 4, y0 + 4, x1 - 4, y1 - 4, int(b, 2)
        bright = b.startswith('10')
        c, style = EM if bright else WH, k * 7 % 5
        if style == 0:
            p.fill([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], c, .92 if bright else .30)
            continue
        step = (0, 5, 8, 12, 6.5)[style]
        if style in (1, 3):
            for y in np.arange(y0 + 1, y1, step):
                p.line([x0, x1], [y, y], c, .9 if bright else .5, 1.2)
        elif style == 2:
            for x in np.arange(x0 + 1, x1, step):
                p.line([x, x], [y0, y1], c, .9 if bright else .5, 1.2)
        else:
            for q in np.arange(x0 - (y1 - y0), x1, step):
                a, e = max(x0, q), min(x1, q + y1 - y0)
                if e > a:
                    p.line([a, e], [y1 - (a - q), y1 - (e - q)], c, .9 if bright else .5, 1.2)
        p.line([x0, x1, x1, x0, x0], [y0, y0, y1, y1, y0], c, .8 if bright else .42, 1.1)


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
    """Two walls of quotes, one solid and one ruled, and the gap between them."""
    y, rng = np.linspace(-10, H + 10, 700), np.random.default_rng(3)
    mid = 640 + 74 * np.sin(y / 150 + 1.1) + 34 * noise(rng, 700, 3)
    half = 16 + 74 * np.exp(-((y - 300) / 92) ** 2)
    right = mid + half
    p.fill([*zip(right, y), (W + 10, H + 10), (W + 10, -10)], EM, .88)
    for i in range(1, 40):
        relax = math.exp(-i / 13)
        p.line(640 + (right - 640) * (.2 + .8 * relax) + i ** 1.2 * 7.4 * (1 - .15 * relax), y, BG, .55, 2.3)
    for i in range(58):
        relax = math.exp(-i / 17)
        p.line(640 + (mid - half - 640) * (.25 + .75 * relax) - i ** 1.2 * 3.6 - i * 2.6, y, WH, 1 if i == 0 else .66 * math.exp(-i / 60), 2.8 if i == 0 else 1.15)


def slippage(p):
    """The signal is sent on time. The source has already moved."""
    t, n = np.linspace(0, TAU, 360), 25
    for i in reversed(range(n)):
        r, cx = 16 + i * 37, 1000 - i * 25
        p.fill([*zip(cx + np.cos(t) * r, 360 + np.sin(t) * r)], WH if i % 2 else p.bg, .05 + .62 * (1 - i / n) ** 1.5 if i % 2 else 1)
        p.line(cx + np.cos(t) * r, 360 + np.sin(t) * r, WH, .72 * (1 - i / n) + .16, 1.3)
    p.dot(1000, 360, 10, WH)


def psr_uncertainty(p):
    """Twenty-four points and all the shapes they could have come from."""
    rng, t = np.random.default_rng(24), np.linspace(0, TAU, 420)
    for i in range(46):
        r = 30 + i * 11.5
        w = sum(rng.normal() * np.cos(k * t + rng.uniform(0, TAU)) / k ** 1.3 for k in range(2, 7)) * (5 + i * .62)
        hit = i in (14, 15)
        p.line(690 + np.cos(t) * (r + w) * 1.42, 360 + np.sin(t) * (r + w), LEAF if hit else INK, 1 if hit else .62 * math.exp(-i / 40), 2.4 if hit else 1.05)
    for _ in range(24):
        a, r = rng.uniform(0, TAU), abs(rng.normal()) * 125
        p.dot(690 + math.cos(a) * r * 1.42, 360 + math.sin(a) * r, 9, INK, 1)


def hrp_drift(p):
    """The same square, turned a little further each time."""
    n, c = 27, (700, 360)
    for i in range(n):
        r, a = 830 * .872 ** i, math.radians(45 + i * 6.2)
        pts = [(c[0] + math.cos(a + k * TAU / 4) * r, c[1] + math.sin(a + k * TAU / 4) * r) for k in range(4)]
        if i % 2:
            p.fill(pts, p.bg + 3, 1)
        else:
            p.fill(pts, EM, .10 + .84 * (i / (n - 1)) ** .8)
        p.line(*zip(*(pts + pts[:1])), WH, .22, .9)


def vpin_noise(p):
    """Two readings of one tape: a lattice of dots, and the same lattice turned
    a little. Where they overlap a pattern appears that is in neither."""
    for turn, c, a in ((3.2, WH, .52), (-3.2, EM, 1)):
        s, k = math.sin(math.radians(turn)), math.cos(math.radians(turn))
        for i in range(-44, 45):
            for j in range(-30, 31):
                u, v = i * 21 + (10.5 if j % 2 else 0), j * 18.2
                x, y = 800 + u * k - v * s, 352 + u * s + v * k
                if -8 < x < W + 8 and -8 < y < H + 8 and (c is WH or math.hypot(x - 800, y - 352) < 318):
                    p.dot(x, y, 6.2, c, a)


def degenerate(p):
    """A regular pattern of cells meets a point where the answer is undefined."""
    cx, cy, n = 770, 352, 12
    def warp(x, y):
        dx, dy = x - cx, y - cy
        r = np.hypot(dx, dy) + 1e-6
        f, a = (r / np.sqrt(r * r + 300 ** 2)) ** 1.35, 1.25 * np.exp(-r / 230)
        return cx + (dx * np.cos(a) - dy * np.sin(a)) * f, cy + (dx * np.sin(a) + dy * np.cos(a)) * f
    s, e = 60, np.linspace(0, 1, n)
    for i in range(-14, 30):
        for j in range(-12, 25):
            if (i + j) % 2:
                continue
            x0, y0 = i * s + cx % s, j * s + cy % s
            xs = np.concatenate([x0 + e * s, np.full(n, x0 + s), x0 + s - e * s, np.full(n, x0)])
            ys = np.concatenate([np.full(n, y0), y0 + e * s, np.full(n, y0 + s), y0 + s - e * s])
            X, Y = warp(xs, ys)
            if X.max() > -5 and X.min() < W + 5 and Y.max() > -5 and Y.min() < H + 5:
                p.fill([*zip(X, Y)], LEAF if (i - j) % 6 == 0 else INK, .96 if (i - j) % 6 == 0 else .9)
    p.dot(cx, cy, 13, p.bg, 1)
    p.dot(cx, cy, 13, LEAF, 1, ring=3)


def verify(p):
    """Laid over the known answer, the part that is out of step shows."""
    x, cx, cy, R = np.linspace(-10, W + 10, 900), 770, 356, 236
    t = np.linspace(0, TAU, 400)
    p.fill([*zip(cx + np.cos(t) * R, cy + np.sin(t) * R)], WH, .97)
    for i in range(44):
        y = 4 + i * 17 + 19 * np.sin(x / 205 + i * .05)
        inside = np.hypot(x - cx, y - cy) < R - 3
        for seg in np.split(np.arange(len(x)), np.where(np.diff(inside))[0] + 1):
            if len(seg) > 1:
                if inside[seg[0]]:
                    p.line(x[seg], y[seg] + 8.5 * np.sin(np.pi * (y[seg] - cy + R) / (2 * R)).clip(0, 1), LEAF, 1, 4.6)
                else:
                    p.line(x[seg], y[seg], WH, .44, 2.6)
    for r in (R + 8, R + 15):
        p.line(cx + np.cos(t) * r, cy + np.sin(t) * r, WH, .9, 1.5)


def breadth_twenty(p):
    """Eighty-five places, twenty of them filled."""
    for i in range(85):
        x, y = 128 + (i % 17) * 64, 104 + (i // 17) * 128
        if i < 20:
            p.dot(x, y, 24, LEAF)
            for r in (17, 10):
                p.dot(x, y, r, p.bg, .55, ring=1.6)
        else:
            for r in (24, 17, 10):
                p.dot(x, y, r, INK, .62 if r == 24 else .28, ring=1.8 if r == 24 else 1.2)


def rosette(p):
    """A guilloche seal, as on a certificate."""
    t, n, k, cx = np.linspace(0, TAU, 1600), 12, 2, 650
    for ring, (r0, amp, m, lines) in enumerate([(305, 42, n, 15), (205, 46, n + k, 15), (106, 40, n - k, 13)]):
        for i in range(lines):
            f = i / lines * TAU
            r = r0 + amp * np.sin(m * t + f + ring) * (.62 + .38 * np.cos(k * t + f))
            p.line(cx + np.cos(t) * r, 360 + np.sin(t) * r, LEAF if ring == 1 else INK, .95 if ring == 1 else .72, 1.15)
    for r in (*range(356, 1000, 11), 46, 40, 34):
        p.line(cx + np.cos(t) * r, 360 + np.sin(t) * r, INK, .42 * math.exp(-max(0, r - 356) / 330), .9)


def chords(p):
    """Every point of a circle joined to twice its own number."""
    n, cx, R = 220, 650, 318
    at = lambda i: (cx + math.cos(i / n * TAU + math.pi) * R, 360 + math.sin(i / n * TAU + math.pi) * R)
    for i in range(1, n):
        (a, b), (c, d) = at(i), at(2 * i)
        p.line([a, c], [b, d], WH, .62, 1.15)
    t = np.linspace(0, TAU, 500)
    for r in (R, R + 8, R + 14):
        p.line(cx + np.cos(t) * r, 360 + np.sin(t) * r, WH, .95, 1.5)
    for r in range(350, 1000, 24):
        p.line(cx + np.cos(t) * r, 360 + np.sin(t) * r, WH, .26 * math.exp(-(r - 350) / 400), 1.)


def weave(p):
    """Waves crossing at regular knots, the border of a banknote."""
    x = np.linspace(-10, W + 10, 1400)
    for band, (y0, amp, per, n) in enumerate([(132, 62, 320, 13), (360, 104, 427, 21), (588, 62, 320, 13)]):
        for i in range(n):
            f = i / n * TAU
            y = y0 + amp * np.sin(x / per * TAU + f) * np.cos(x / per * TAU / 2 + f / 2)
            p.line(x, y, EM if band == 1 else WH, .95 if band == 1 else .55, 1.25)
    for y in (34, 42, 232, 488, 678, 686):
        p.line([0, W], [y, y], WH, .6, 1.3)


def pendulum(p):
    """A swing that looks as if it must come back, and does so in its own time."""
    cx, cy, L = 640, -60, 690
    for i, a in enumerate(np.linspace(-.82, .82, 61)):
        edge = abs(a) > .74
        x, y = cx + L * math.sin(a), cy + L * math.cos(a)
        p.line([cx, x], [cy, y], LEAF if edge else INK, .95 if edge else .26 + .3 * abs(a), 1.5 if edge else 1.)
        p.dot(x, y, 15 if edge else 11, LEAF if edge else INK, .95 if edge else .2 + .5 * abs(a), ring=0 if edge else 1.5)
    t = np.linspace(-.95, .95, 300)
    for r in range(L + 34, L + 300, 15):
        p.line(cx + r * np.sin(t), cy + r * np.cos(t), INK, .5 * math.exp(-(r - L) / 190), 1.)


def braid(p):
    """A quick line and a slow one, crossing again and again."""
    x = np.linspace(-20, W + 20, 1100)
    slow = 372 + 96 * np.sin(x / 236 + .5) + 26 * np.sin(x / 97)
    fast = slow + (52 * np.sin(x / 61) + 62 * np.sin(x / 143 + 1.1)) * (.62 + .38 * np.sin(x / 400))
    for k in range(34):
        u = k / 33
        p.line(x, slow + (fast - slow) * u, WH, .16 + .2 * abs(u - .5), .9)
    for k in range(1, 15):
        p.line(x, np.minimum(slow, fast) - 15 * k, WH, .3 * math.exp(-k / 6), .9)
        p.line(x, np.maximum(slow, fast) + 15 * k, WH, .3 * math.exp(-k / 6), .9)
    p.line(x, slow, WH, 1, 3.2)
    p.line(x, fast, EM, 1, 3.2)
    for i in np.flatnonzero(np.diff(np.sign(fast - slow))):
        p.dot(x[i], slow[i], 13, p.bg, 1)
        p.dot(x[i], slow[i], 13, WH, 1, ring=2.6)


def shifted(p):
    """One pattern of bars, and the same pattern slid along at random below it."""
    rng = np.random.default_rng(12)
    bars, x = [], 0
    while x < W:
        w, g = rng.choice([7, 12, 20, 34, 58]), rng.choice([8, 14, 24, 40])
        bars.append((x, min(w, W - x)))
        x += w + g
    h = 34
    for r in range(17):
        off = 0 if r == 3 else rng.integers(60, W - 60)
        for a, w in bars:
            for base in (a + off, a + off - W):
                if base < W and base + w > 0:
                    y = 24 + r * 40
                    p.fill([(base, y), (base + w, y), (base + w, y + h * .72), (base, y + h * .72)], WH, 1 if r == 3 else .17 + .1 * ((r * 7) % 3))


def galton(p):
    """Balls falling through a field of pins: one path is drawn, the heap is all of them."""
    rng, n, dx, dy, x0, y0 = np.random.default_rng(31), 15, 52, 27, 640, 40
    for r in range(n):
        for k in range(r + 1):
            p.dot(x0 + (k - r / 2) * dx, y0 + r * dy, 4.2, INK, .62)
    for t in range(46):
        k, xs, ys = 0, [x0], [y0 - 26]
        for r in range(n):
            k += rng.random() < .5
            xs.append(x0 + (k - (r + 1) / 2) * dx)
            ys.append(y0 + (r + .5) * dy)
        xs.append(xs[-1])
        ys.append(y0 + n * dy + 12)
        p.line(xs, ys, LEAF if t == 45 else INK, 1 if t == 45 else .17, 4 if t == 45 else 1.1)
    for k in range(n + 1):
        h = 232 * math.comb(n, k) / math.comb(n, n // 2)
        x = x0 + (k - n / 2) * dx
        for i in range(int(h // 9) + 1):
            p.line([x - 20, x + 20], [690 - 9 * i, 690 - 9 * i], LEAF if abs(k - n / 2) > 3.2 else INK, .9 if abs(k - n / 2) > 3.2 else .6, 3.4)


ART = {
    'monte-carlo': (galton, 'paper'),
    'rsi-swing': (pendulum, 'paper'), 'crossover': braid, 'random-entry': (shifted, 'emerald'),
    'breadth-predict': breadth_predict, 'breadth-twenty': (breadth_twenty, 'paper'), 'signal-anatomy': signal_anatomy, 'dsr-trials': (dsr_trials, 'emerald'),
    'psr-uncertainty': (psr_uncertainty, 'paper'), 'hrp-drift': hrp_drift, 'vpin-noise': vpin_noise, 'degenerate': (degenerate, 'paper'), 'verify': (verify, 'emerald'),
    'vpin': vpin, 'hrp': hrp, 'psr': psr, 'spread': spread, 'slippage': (slippage, 'emerald'),
    'report-vpin': (rosette, 'paper'), 'report-hrp': (chords, 'emerald'), 'report-psr': weave,
}

if __name__ == '__main__':
    for name in sys.argv[1:] or ART:
        draw, ground = ART[name] if isinstance(ART[name], tuple) else (ART[name], 'graphite')
        plate = Plate(ground)
        draw(plate)
        plate.save(name)
        print(name, *(f'{os.path.getsize(f"{OUT}/{name}-{w}.avif") / 1024:.0f} KB' for w in (1280, 640, 320)))

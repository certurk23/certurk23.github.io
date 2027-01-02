"""Static SVG figures. Standard library only.

The drawing is complete without JavaScript; assets/site.js only adds a read-out
from the data-points attribute. Colours come from CSS classes so both themes work.
Each figure is drawn twice, for wide and for narrow screens, and CSS shows one: a
single drawing scaled down to a phone has labels nobody can read.
"""
import html
import json
import math


def esc(s):
    return html.escape(str(s), quote=True)


def ticks(lo, hi, n=5):
    span = (hi - lo) or 1
    step = 10 ** math.floor(math.log10(span / n))
    e = span / n / step
    step *= 10 if e >= 7.5 else 5 if e >= 3.5 else 2 if e >= 1.5 else 1
    out, v = [], math.ceil(lo / step - 1e-9) * step
    while v <= hi + step * 1e-9:
        out.append(0 if abs(v) < step * 1e-9 else v)
        v += step
    return out


def figure(title, sub, svg, legend=''):
    leg = f'<div class="q-legend">{legend}</div>' if legend else ''
    return (f'<figure class="q-fig"><figcaption>{esc(title)}<span class="sub">{sub}</span></figcaption>'
            f'{leg}{svg}</figure>')


def both(draw, narrow):
    """draw() for wide screens, draw(**narrow) for phones."""
    return draw().replace('<svg ', '<svg class="wid" ', 1) + draw(**narrow).replace('<svg ', '<svg class="nar" ', 1)


def month_labels(dates, x):
    """One label at the first session of each month, skipping crowded ones."""
    out, seen, last = [], None, -1e9
    names = 'Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec'.split()
    for i, d in enumerate(dates):
        if d[:7] != seen:
            seen = d[:7]
            if x(i) - last > 44:
                out.append((x(i), names[int(d[5:7]) - 1] + (f" {d[:4]}" if d[5:7] == '01' or i == 0 else '')))
                last = x(i)
    return out


def time_line(dates, values, y0, y1, fmt, label, flags=(), refs=(), W=860, H=300, area=False, ends=False, n_ticks=5):
    """One series over sessions. `flags`: indexes drawn as open rings. `ends`
    writes the highest and lowest value on the line."""
    L, R, T, B = 46, 14, 20 if ends else 12, 30
    n = len(values)
    x = lambda i: L + i * (W - L - R) / max(1, n - 1)
    y = lambda v: T + (y1 - v) / (y1 - y0) * (H - T - B)
    s = []
    for v in ticks(y0, y1, n_ticks):
        s.append(f'<line class="grid" x1="{L}" x2="{W - R}" y1="{y(v):.1f}" y2="{y(v):.1f}"/>'
                 f'<text x="{L - 9}" y="{y(v) + 4:.1f}" text-anchor="end">{fmt(v)}</text>')
    for px, name in month_labels(dates, x):
        s.append(f'<text x="{px:.1f}" y="{H - 8}">{name}</text>')
    for v in refs:
        s.append(f'<line class="ref" x1="{L}" x2="{W - R}" y1="{y(v):.1f}" y2="{y(v):.1f}"/>')
    path = 'M' + 'L'.join(f'{x(i):.1f} {y(v):.1f}' for i, v in enumerate(values))
    if area:
        s.append(f'<path class="ar" d="{path}L{x(n - 1):.1f} {y(y0):.1f}L{x(0):.1f} {y(y0):.1f}Z"/>')
    s.append(f'<path class="l1" d="{path}"/>')
    for i in flags:
        s.append(f'<circle class="flag" r="4" cx="{x(i):.1f}" cy="{y(values[i]):.1f}"/>')
    if n - 1 not in flags:
        s.append(f'<circle class="dot" r="5" cx="{x(n - 1):.1f}" cy="{y(values[-1]):.1f}"/>')
    if ends:
        for i, dy in ((values.index(max(values)), -9), (values.index(min(values)), 17)):
            if i != n - 1:
                s.append(f'<text class="lb" x="{min(max(x(i), L + 20), W - R - 20):.1f}" y="{y(values[i]) + dy:.1f}" text-anchor="middle">{fmt(values[i])}</text>')
    s.append(f'<line class="cross" y1="{T}" y2="{H - B}"/>')
    fs = set(flags)
    pts = [[round(x(i), 1), round(y(v), 1), f'{dates[i]}: {fmt(v)}' + (' (recomputed)' if i in fs else '')]
           for i, v in enumerate(values)]
    return (f'<svg viewBox="0 0 {W} {H}" role="img" aria-label="{esc(label)}" '
            f'data-points="{esc(json.dumps(pts, separators=(",", ":")))}">{"".join(s)}</svg>')


def columns(labels, values, label, highlight=(), fmt=str, xl='', W=860, H=240):
    """Vertical bars with a value on each; highlighted bars use the accent."""
    L, R, T, B = 10, 10, 22, 40
    n, top = len(values), max(values) or 1
    slot = (W - L - R) / n
    bw = min(56, slot - 4)
    s = []
    for i, v in enumerate(values):
        h = v / top * (H - T - B)
        px, py = L + slot * i + (slot - bw) / 2, H - B - h
        r = min(4, h)
        cls = 'b1' if i in highlight or not highlight else 'b0'
        if h > 0:
            s.append(f'<path class="{cls}" d="M{px:.1f} {H - B}V{py + r:.1f}Q{px:.1f} {py:.1f} {px + r:.1f} {py:.1f}'
                     f'H{px + bw - r:.1f}Q{px + bw:.1f} {py:.1f} {px + bw:.1f} {py + r:.1f}V{H - B}Z"/>')
            if n <= 32:
                s.append(f'<text x="{px + bw / 2:.1f}" y="{py - 5:.1f}" text-anchor="middle">{fmt(v)}</text>')
        s.append(f'<text x="{px + bw / 2:.1f}" y="{H - B + 16}" text-anchor="middle">{esc(labels[i])}</text>')
    s.append(f'<line class="axis" x1="{L}" x2="{W - R}" y1="{H - B}" y2="{H - B}"/>')
    if xl:
        s.append(f'<text x="{W / 2}" y="{H - 5}" text-anchor="middle">{esc(xl)}</text>')
    return f'<svg viewBox="0 0 {W} {H}" role="img" aria-label="{esc(label)}">{"".join(s)}</svg>'


def bars(labels, values, label, highlight=(), W=360, RH=17):
    """The same counts as columns(), lying down: for narrow screens."""
    L, R, top = 26, 30, max(values) or 1
    s, H = [], RH * len(values) + 6
    for i, v in enumerate(values):
        cy, w = RH * i + RH / 2 + 2, v / top * (W - L - R)
        s.append(f'<text x="{L - 8}" y="{cy + 4:.1f}" text-anchor="end">{esc(labels[i])}</text>')
        if v:
            s.append(f'<rect class="{"b1" if i in highlight else "b0"}" x="{L}" y="{cy - RH / 2 + 2:.1f}" width="{w:.1f}" height="{RH - 4}" rx="1.5"/>'
                     f'<text x="{L + w + 7:.1f}" y="{cy + 4:.1f}">{v}</text>')
    return f'<svg viewBox="0 0 {W} {H}" role="img" aria-label="{esc(label)}">{"".join(s)}</svg>'


def scatter(points, xl, yl, label, W=860, H=340):
    """points: (x, y, text). Zero lines are drawn when they fall inside."""
    L, R, T, B = 52, 14, 12, 44
    xs, ys = [p[0] for p in points], [p[1] for p in points]
    x0, x1 = 0, max(xs) * 1.05
    pad = (max(ys) - min(ys)) * 0.06
    y0, y1 = min(ys) - pad, max(ys) + pad
    x = lambda v: L + (v - x0) / (x1 - x0) * (W - L - R)
    y = lambda v: T + (y1 - v) / (y1 - y0) * (H - T - B)
    s = []
    for v in ticks(y0, y1):
        s.append(f'<line class="{"axis" if v == 0 else "grid"}" x1="{L}" x2="{W - R}" y1="{y(v):.1f}" y2="{y(v):.1f}"/>'
                 f'<text x="{L - 7}" y="{y(v) + 4:.1f}" text-anchor="end">{v:+.0f}%</text>')
    for v in ticks(x0, x1, 6):
        s.append(f'<text x="{x(v):.1f}" y="{H - B + 17}" text-anchor="middle">{v:.0f}%</text>')
    s += [f'<circle class="dot" r="{5 if W > 500 else 4}" cx="{x(a):.1f}" cy="{y(b):.1f}" fill-opacity=".75"' + (f'><title>{esc(t)}</title></circle>' if W > 500 else '/>')
          for a, b, t in points]
    s.append(f'<text x="{(L + W - R) / 2}" y="{H - 6}" text-anchor="middle">{esc(xl)}</text>'
             f'<text x="{L}" y="{T - 1}">{esc(yl)}</text>')
    return f'<svg viewBox="0 0 {W} {H}" role="img" aria-label="{esc(label)}">{"".join(s)}</svg>'


def intervals(rows, lo, hi, xl, label, W=860, L=250, RH=36, fmt=None):
    """Horizontal estimates with intervals. rows: (name, low, point, high, css).
    With L=0 each name stands above its line instead of beside it."""
    over = not L
    L, R, T = L or 8, 20 if not over else 8, 8
    H = T + RH * len(rows) + 44
    x = lambda v: L + (v - lo) / (hi - lo) * (W - L - R)
    s = []
    for v in ticks(lo, hi, 6):
        s.append(f'<line class="{"axis" if v == 0 else "grid"}" x1="{x(v):.1f}" x2="{x(v):.1f}" y1="{T}" y2="{H - 40}"/>'
                 f'<text x="{x(v):.1f}" y="{H - 23}" text-anchor="middle">{fmt.format(v) if fmt else f"{v:+.1f}".replace("+0.0", "0").replace("-", "&minus;")}</text>')
    for i, (name, a, p, b, c) in enumerate(rows):
        cy = T + RH * i + RH * (.72 if over else .5)
        at = f'x="{L}" y="{cy - 12:.1f}"' if over else f'x="{L - 16}" y="{cy + 4:.1f}" text-anchor="end"'
        s.append(f'<text class="nm" {at}>{esc(name)}</text>'
                 f'<line class="{c}" x1="{x(a):.1f}" x2="{x(b):.1f}" y1="{cy:.1f}" y2="{cy:.1f}"/>'
                 f'<circle class="b{c[1]}" r="5" cx="{x(p):.1f}" cy="{cy:.1f}"><title>{esc(name)}: {p:+.2f} [{a:+.2f}, {b:+.2f}]</title></circle>')
    s.append(f'<text x="{(L + W - R) / 2}" y="{H - 5}" text-anchor="middle">{esc(xl)}</text>')
    return f'<svg viewBox="0 0 {W} {H}" role="img" aria-label="{esc(label)}">{"".join(s)}</svg>'


def curves(xs, series, xl, fx, fy, label, y0, y1, W=860, H=300, names=()):
    """Up to three lines over a numeric axis, with a read-out of all of them."""
    L, R, T, B = 48, 16, 12, 44
    x = lambda v: L + (v - xs[0]) / (xs[-1] - xs[0]) * (W - L - R)
    y = lambda v: T + (y1 - v) / (y1 - y0) * (H - T - B)
    s = []
    for v in ticks(y0, y1):
        s.append(f'<line class="grid" x1="{L}" x2="{W - R}" y1="{y(v):.1f}" y2="{y(v):.1f}"/><text x="{L - 8}" y="{y(v) + 4:.1f}" text-anchor="end">{fy(v)}</text>')
    for v in ticks(xs[0], xs[-1], 6):
        s.append(f'<text x="{x(v):.1f}" y="{H - 24}" text-anchor="middle">{fx(v)}</text>')
    s.append(f'<text x="{(L + W - R) / 2}" y="{H - 5}" text-anchor="middle">{esc(xl)}</text>')
    for k, ys in enumerate(series):
        s.append(f'<path class="l{k + 1}" d="M' + 'L'.join(f'{x(a):.1f} {y(b):.1f}' for a, b in zip(xs, ys)) + '"/>')
    s.append(f'<line class="cross" y1="{T}" y2="{H - B}"/>')
    pts = [[round(x(a), 1), round(y(series[0][i]), 1), f'{fx(a)}: ' + ', '.join(f'{names[k]} {ys[i]:.1f}' for k, ys in enumerate(series))] for i, a in enumerate(xs)]
    return (f'<svg viewBox="0 0 {W} {H}" role="img" aria-label="{esc(label)}" data-points="{esc(json.dumps(pts, separators=(",", ":")))}">{"".join(s)}</svg>')


def spark(values, label):
    lo, hi = min(values), max(values)
    span = (hi - lo) or 1
    pts = 'L'.join(f'{2 + i * 106 / max(1, len(values) - 1):.1f} {23 - (v - lo) / span * 20:.1f}' for i, v in enumerate(values))
    return f'<svg class="q-spark" viewBox="0 0 110 26" role="img" aria-label="{esc(label)}"><path d="M{pts}"/></svg>'

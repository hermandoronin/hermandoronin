#!/usr/bin/env python3
"""Build the profile README's SVG assets, each in a light and a dark version.

All text is converted to outlines, so the SVGs render the same everywhere and
need no web fonts. Typefaces: Geist and Geist Mono (SIL OFL 1.1), static
instances at weights 400/500/600 in --fonts.

    uv run --with fonttools --with uharfbuzz tools/build_assets.py --fonts DIR
"""
import argparse, math, os, random
import uharfbuzz as hb
from fontTools.ttLib import TTFont
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen

PAL = {
    "dark": dict(bg="#0a0b0d", panel="#0e1013", line="#24282e", ink="#f2f2ee",
                 mute="#9aa0a8", faint="#60666e", dot="#e9e9e4", acc="#ff5a1f", onacc="#0a0b0d"),
    "light": dict(bg="#f6f6f3", panel="#fbfbf9", line="#dfdfda", ink="#111215",
                  mute="#5b6068", faint="#9da1a7", dot="#17191c", acc="#e8490c", onacc="#ffffff"),
}


def n(v):
    s = f"{v:.1f}"
    s = s.rstrip("0").rstrip(".") if "." in s else s
    return "0" if s in ("-0", "") else s


class Face:
    def __init__(self, path):
        data = open(path, "rb").read()
        self.font = hb.Font(hb.Face(data))
        tt = TTFont(path)
        self.gs, self.order = tt.getGlyphSet(), tt.getGlyphOrder()
        self.upem = tt["head"].unitsPerEm

    def _shape(self, text):
        buf = hb.Buffer()
        buf.add_str(text)
        buf.guess_segment_properties()
        hb.shape(self.font, buf, {"kern": True, "liga": True})
        return buf.glyph_infos, buf.glyph_positions

    def width(self, text, size, track=0.0):
        _, pos = self._shape(text)
        return sum(p.x_advance for p in pos) * size / self.upem + track * max(len(pos) - 1, 0)

    def d(self, text, x, y, size, track=0.0):
        infos, pos = self._shape(text)
        s = size / self.upem
        pen = SVGPathPen(self.gs, ntos=n)
        cx = x
        for i, p in zip(infos, pos):
            tp = TransformPen(pen, (s, 0, 0, -s, cx + p.x_offset * s, y - p.y_offset * s))
            self.gs[self.order[i.codepoint]].draw(tp)
            cx += p.x_advance * s + track
        return pen.getCommands()


F = {}


def text(face, s, x, y, size, fill, anchor="start", track=0.0, op=None):
    f = F[face]
    if anchor != "start":
        w = f.width(s, size, track)
        x -= w if anchor == "end" else w / 2
    o = f' opacity="{op}"' if op is not None else ""
    return f'<path fill="{fill}"{o} d="{f.d(s, x, y, size, track)}"/>'


def wrap(face, s, size, maxw):
    lines, cur = [], ""
    for word in s.split():
        t = (cur + " " + word).strip()
        if cur and F[face].width(t, size) > maxw:
            lines.append(cur)
            cur = word
        else:
            cur = t
    if cur:
        lines.append(cur)
    return lines


def svg(w, h, body, title, extra_css=""):
    css = f"<style>{extra_css}</style>" if extra_css else ""
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" '
            f'role="img" aria-label="{title}"><title>{title}</title>{css}{body}</svg>\n')


def dots(buckets, color):
    """buckets: {(stroke_width, opacity): [(x, y), ...]} -> paths of round dots"""
    out = []
    for (sw, op), pts in sorted(buckets.items()):
        d = "".join(f"M{n(x)} {n(y)}h.01" for x, y in pts)
        out.append(f'<path stroke="{color}" stroke-width="{sw}" stroke-opacity="{op}" '
                   f'stroke-linecap="round" fill="none" d="{d}"/>')
    return "".join(out)


def add(b, x, y, sw, op):
    if op < 0.04:
        return
    b.setdefault((round(sw * 4) / 4, round(min(op, 1) * 20) / 20), []).append((x, y))


# ---------------------------------------------------------------- hero ------
W, H = 1100, 500
CX, YH, FOC, HC = 560, 272, 600, 2.0
SHIP = (3.3, 8.7, 196)  # midship X, Z and heading in degrees: bow towards camera-left
SHIP_L, SHIP_B = 6.0, 1.0
LIGHT = (-0.5, 0.82, -0.55)


def wave(X, Z):
    return (0.20 * math.sin(0.55 * X + 0.38 * Z) + 0.13 * math.sin(-0.31 * X + 0.92 * Z + 1.3)
            + 0.05 * math.sin(1.45 * X + 1.7 * Z + 0.4))


def proj(X, Y, Z):
    return CX + FOC * X / Z, YH + FOC * (HC - Y) / Z


def _unit(v):
    l = math.sqrt(sum(c * c for c in v)) or 1.0
    return tuple(c / l for c in v)


def to_local(X, Z):
    a = math.radians(SHIP[2])
    dx, dz = X - SHIP[0], Z - SHIP[1]
    return dx * math.cos(a) + dz * math.sin(a), -dx * math.sin(a) + dz * math.cos(a)


def sea_y(X, Z):
    """Sea surface, calmed close to the hull so the ship sits in the water."""
    x, z = to_local(X, Z)
    d = math.hypot(max(0.0, abs(x) - SHIP_L / 2), max(0.0, abs(z) - SHIP_B / 2))
    return wave(X, Z) * (1 - 0.85 * math.exp(-(d / 1.3) ** 2))


def ship_points():
    """Synthetic scan of a container ship: (hull, wake), each a list of (X, Y, Z, stroke, opacity)."""
    L, B, D = SHIP_L, SHIP_B, 0.5
    Xs, Zs = SHIP[0], SHIP[1]
    a = math.radians(SHIP[2])
    ca, sa = math.cos(a), math.sin(a)
    lt = _unit(LIGHT)
    cam = (0.0, HC, 0.0)
    rnd = random.Random(11)
    hull, wake = [], []

    def world(x, y, z):
        return Xs + x * ca - z * sa, y, Zs + x * sa + z * ca

    def wn(nrm):
        return _unit((nrm[0] * ca - nrm[2] * sa, nrm[1], nrm[0] * sa + nrm[2] * ca))

    def faces_cam(p, nrm):
        P, N = world(*p), wn(nrm)
        return sum(N[i] * (cam[i] - P[i]) for i in range(3)) > 0

    def emit(p, nrm=None, base=0.9, sw=1.25, occ=False):
        op = base
        if nrm is not None:
            if not faces_cam(p, nrm):
                return
            N = wn(nrm)
            op = base * (0.3 + 0.7 * max(0.0, sum(N[i] * lt[i] for i in range(3))))
        hull.append((*world(*p), sw, op, occ))

    def line(p, q, base=0.95, sw=1.45, step=0.02):
        k = max(1, int(math.dist(p, q) / step))
        for i in range(k + 1):
            emit(tuple(p[j] + (q[j] - p[j]) * i / k for j in range(3)), None, base, sw)

    def grid(o, u, v, nrm, base, step=0.03, margin=0.0, skip=None, occ=False):
        """Dots on the rectangle o + s*u + t*v, inset by margin."""
        lu, lv = math.hypot(*u), math.hypot(*v)
        if lu <= 2 * margin or lv <= 2 * margin:
            return
        nu, nv = max(1, round((lu - 2 * margin) / step)), max(1, round((lv - 2 * margin) / step))
        for i in range(nu + 1):
            for j in range(nv + 1):
                s = (margin + (lu - 2 * margin) * i / nu) / lu
                t = (margin + (lv - 2 * margin) * j / nv) / lv
                if skip and skip(t * lv):
                    continue
                emit(tuple(o[k] + u[k] * s + v[k] * t for k in range(3)), nrm, base, occ=occ)

    def block(x0, x1, y0, y1, z0, z1, base=0.9, skip=None, roof=True, step=0.03):
        sides = {(0, 0, -1): ((x0, y0, z0), (x1 - x0, 0, 0)), (0, 0, 1): ((x0, y0, z1), (x1 - x0, 0, 0)),
                 (-1, 0, 0): ((x0, y0, z0), (0, 0, z1 - z0)), (1, 0, 0): ((x1, y0, z0), (0, 0, z1 - z0))}
        c = ((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2)
        vis = {}
        for nrm, (o, u) in sides.items():
            cc = tuple(c[k] + nrm[k] * (abs(x1 - x0) if k == 0 else abs(z1 - z0)) / 2 for k in range(3))
            vis[nrm] = faces_cam(cc, nrm)
            if vis[nrm]:
                grid(o, u, (0, y1 - y0, 0), nrm, base, step, 0, skip, occ=True)
        if roof:
            grid((x0, y1, z0), (x1 - x0, 0, 0), (0, 0, z1 - z0), (0, 1, 0), base, step)
        for x, z, n1, n2 in ((x0, z0, (-1, 0, 0), (0, 0, -1)), (x1, z0, (1, 0, 0), (0, 0, -1)),
                             (x0, z1, (-1, 0, 0), (0, 0, 1)), (x1, z1, (1, 0, 0), (0, 0, 1))):
            if vis[n1] or vis[n2]:
                line((x, y0, z), (x, y1, z), base * 0.9, 1.3)
        for p, q in (((x0, y1, z0), (x1, y1, z0)), ((x0, y1, z1), (x1, y1, z1)),
                     ((x0, y1, z0), (x0, y1, z1)), ((x1, y1, z0), (x1, y1, z1))) if roof else ():
            line(p, q, base * 0.95, 1.35)

    # ---- hull: raked stem, fine entrance with flare, sheer rising to the bow, transom stern
    xf, xa = 0.9, -2.2
    stem = lambda y: L / 2 - 0.3 + 0.32 * y

    def deck(x):
        h = D
        if x > 0.5:
            h += 0.17 * ((x - 0.5) / 2.5) ** 2
        if x < -2.3:
            h += 0.05 * ((-2.3 - x) / 0.7) ** 2
        return h

    def half(x, y):
        s = stem(y)
        if x >= s:
            return 0.0
        f = 1.0
        if x > xf:
            f = max(0.0, 1 - ((x - xf) / (s - xf)) ** 1.8) ** 0.6
        elif x < xa:
            f = 1 - 0.14 * ((xa - x) / (xa + L / 2)) ** 2
        return B / 2 * f * (1 + 0.06 * y)

    st = 0.032
    x = -L / 2
    while x < stem(0.75):
        y = 0.0
        while y <= deck(x) + 1e-6:
            b = half(x, y)
            if b > 0.004:
                bx = (half(x + 0.01, y) - half(x - 0.01, y)) / 0.02
                by = (half(x, y + 0.01) - half(x, max(0.0, y - 0.01))) / (0.01 + min(0.01, y))
                tone = 0.6 if y < 0.1 else 1.0  # dark boot-topping band at the waterline
                emit((x, y, b), (-bx, -by, 1), 0.95 * tone)
                emit((x, y, -b), (-bx, -by, -1), 0.95 * tone)
            y += st
        x += st
    x = -L / 2
    while x < L / 2 + 0.5:
        yd = deck(x)
        if x < stem(yd):
            for side in (1, -1):
                if side < 0 and -2.7 < x < 2.1:
                    continue
                emit((x, yd, side * half(x, yd)), None, 0.98 if side > 0 else 0.55, 1.5)
                emit((x, 0.0, side * half(x, 0.0)), (0, 0, side), 1.0, 1.45)
        x += 0.016
    y = 0.0
    while y < deck(stem(0.7)):
        emit((stem(y), y, 0.0), None, 0.98, 1.5)
        y += 0.016
    bt = half(-L / 2, D)
    grid((-L / 2, 0, -bt), (0, 0, 2 * bt), (0, deck(-L / 2), 0), (-1, 0, 0), 0.9)
    for x0, x1 in ((2.12, stem(0.6) - 0.05), (-L / 2 + 0.03, -2.98)):
        x = x0
        while x < x1:
            hb = half(x, deck(x)) - 0.03
            z = -hb
            while z < hb:
                emit((x, deck(x), z), (0, 1, 0), 0.5)
                z += 0.05
            x += 0.05

    # ---- container stacks, each box sampled on its own so the seams read as gaps
    tiers = [5, 6, 7, 7, 8, 8, 8, 8, 7, 7, 6, 5]
    lc, gap, th, m = 0.3, 0.032, 0.074, 0.007
    x0 = -1.86
    bays = []
    for t in tiers:
        x1 = x0 + lc
        hw = min(B / 2 * 0.9, half(x1 + 0.02, D) - 0.035)
        bays.append((x0, x1, t, hw, max(deck(x0), deck(x1)) + 0.03))
        x0 = x1 + gap
    for i, (x0, x1, t, hw, y0) in enumerate(bays):
        rows = max(6, round(2 * hw / 0.082))
        rw = 2 * hw / rows
        tone = {(k, r): 0.5 + 0.5 * rnd.random() for k in range(t) for r in range(rows)}
        for k in range(t):
            ya, yb = y0 + k * th, y0 + (k + 1) * th
            for side, r in ((1, rows - 1), (-1, 0)):
                grid((x0, ya, side * hw), (lc, 0, 0), (0, th, 0), (0, 0, side), 0.95 * tone[k, r], 0.03, m, occ=True)
        ytop = y0 + t * th
        for r in range(rows):
            za = -hw + r * rw
            grid((x0, ytop, za), (lc, 0, 0), (0, 0, rw), (0, 1, 0), 0.95 * tone[t - 1, r], 0.03, m)
        nxt = bays[i + 1] if i + 1 < len(bays) else None
        kmin = 0 if nxt is None else max(0, round((nxt[4] + nxt[2] * th - y0) / th))
        for k in range(kmin, t):
            for r in range(rows):
                grid((x1, y0 + k * th, -hw + r * rw), (0, th, 0), (0, 0, rw), (1, 0, 0), 0.95 * tone[k, r], 0.03, m, occ=True)
        for p, q in (((x0, ytop, hw), (x1, ytop, hw)), ((x0, ytop, -hw), (x1, ytop, -hw)),
                     ((x1, ytop, -hw), (x1, ytop, hw)), ((x0, ytop, -hw), (x0, ytop, hw))):
            line(p, q, 0.75, 1.25)

    # ---- accommodation with window rows, bridge with wings, funnel, masts
    lev = 0.16
    win = lambda h: (h % lev) > 0.075 and (h % lev) < 0.112
    ya = deck(-2.35)
    block(-2.62, -2.08, ya, ya + 0.96, -0.38, 0.38, 0.92, win, roof=False)
    block(-2.42, -2.08, ya + 0.96, ya + 1.13, -0.56, 0.56, 0.95, lambda h: 0.045 < h < 0.115)
    block(-2.62, -2.42, ya + 0.96, ya + 1.06, -0.38, 0.38, 0.85)
    block(-2.99, -2.73, ya + 0.5, ya + 1.32, -0.14, 0.14, 0.85, lambda h: h > 0.74)
    line((-2.24, ya + 1.13, 0), (-2.24, ya + 1.5, 0), 0.95, 1.3)
    line((-2.24, ya + 1.4, -0.17), (-2.24, ya + 1.4, 0.17), 0.95, 1.3)
    line((2.6, deck(2.6), 0), (2.6, deck(2.6) + 0.32, 0), 0.9, 1.3)

    # ---- wake and bow wave on the sea surface
    for _ in range(1500):
        s = rnd.random() ** 1.5 * 8.0
        x = -L / 2 - s
        if rnd.random() < 0.55:
            z = (1 if rnd.random() < 0.5 else -1) * (B / 2 * 0.9 + 0.3 * s) + rnd.gauss(0, 0.03 + 0.02 * s)
        else:
            z = rnd.gauss(0, B / 2 * 0.5 + 0.06 * s)
        X, _, Z = world(x, 0, z)
        wake.append((X, sea_y(X, Z) + 0.02, Z, 1.5, 0.95 * math.exp(-s / 3.0) * (0.55 + 0.45 * rnd.random())))
    for _ in range(1100):
        x = xf + rnd.random() ** 0.45 * (stem(0) - xf)
        sd = 1 if rnd.random() < 0.8 else -1
        k = (x - xf) / (stem(0) - xf)
        z = sd * (half(x, 0) + abs(rnd.gauss(0, 0.03 + 0.16 * k * k)))
        X, _, Z = world(x, 0, z)
        wake.append((X, sea_y(X, Z) + 0.015 + 0.09 * k * k * rnd.random(), Z, 1.45, 0.35 + 0.6 * rnd.random()))
    return hull, wake


def hero(theme):
    p = PAL[theme]
    rnd = random.Random(7)
    hull, wake = ship_points()
    sb, wb, top, bottom, zmin, zb = {}, {}, {}, {}, {}, {}
    cell = 2.5
    for X, Y, Z, sw, op, occ in hull:
        if occ:
            x, y = proj(X, Y, Z)
            k = (int(x // cell), int(y // cell))
            zb[k] = min(zb.get(k, 1e9), Z)
    for X, Y, Z, sw, op, occ in hull:
        x, y = proj(X, Y, Z)
        if Z > zb.get((int(x // cell), int(y // cell)), 1e9) + 0.3:
            continue
        col = int(x // 2)
        top[col], bottom[col] = min(top.get(col, 1e9), y), max(bottom.get(col, -1e9), y)
        zmin[col] = min(zmin.get(col, 1e9), Z)
        add(sb, x, y, sw, op)
    sxs = [proj(X, Y, Z)[0] for X, Y, Z, *_ in hull]
    sys_ = [proj(X, Y, Z)[1] for X, Y, Z, *_ in hull]

    def behind(sx, sy, Z):
        col = int(sx // 2)
        return col in top and Z > zmin[col] and top[col] - 1 < sy < bottom[col] + 1

    for X, Y, Z, sw, op in wake:
        x, y = proj(X, Y, Z)
        if not behind(x, y, Z) and 18 < x < W - 18 and y < H - 14:
            add(wb, x, y, sw, op)

    sea = {}
    Z = 5.3
    while Z < 75:
        dx = max(0.15, 6.2 * Z / FOC)
        x0 = (-CX - 20) * Z / FOC
        X = x0 + (rnd.random() * dx)
        depth = max(0.0, min(1.0, 1.12 - Z / 48)) ** 1.35
        sw = 1.0 + 2.5 * max(0.0, min(1.0, (16 - Z) / 10))
        while True:
            Y = sea_y(X, Z)
            sx, sy = proj(X, Y, Z)
            if sx > W + 10:
                break
            if 18 < sx < W - 18 and YH < sy < H - 14 and not behind(sx, sy, Z):
                slope = (sea_y(X, Z + 0.06) - sea_y(X, Z - 0.06)) / 0.12
                shade = 0.62 + 0.38 * math.tanh(-slope * 2.2)
                edge = min(1.0, (sx - 18) / 120, (W - 18 - sx) / 120, (H - 14 - sy) / 40)
                add(sea, sx, sy, sw, depth * shade * max(edge, 0) * 1.15)
            X += dx
        Z *= 1.052

    pad = 14
    bx0, bx1, by0, by1 = min(sxs) - pad, max(sxs) + pad, min(sys_) - pad, max(sys_) + pad
    c = 14
    bracket = (f"M{n(bx0)} {n(by0 + c)}V{n(by0)}H{n(bx0 + c)}M{n(bx1 - c)} {n(by0)}H{n(bx1)}V{n(by0 + c)}"
               f"M{n(bx1)} {n(by1 - c)}V{n(by1)}H{n(bx1 - c)}M{n(bx0 + c)} {n(by1)}H{n(bx0)}V{n(by1 - c)}")
    label = "vessel 0.97"
    lw = F["mono5"].width(label, 13) + 14
    body = [f'<rect x=".5" y=".5" width="{W - 1}" height="{H - 1}" rx="18" fill="{p["bg"]}" stroke="{p["line"]}"/>',
            dots(sea, p["dot"]), dots(wb, p["dot"]), dots(sb, p["dot"]),
            f'<path d="{bracket}" stroke="{p["acc"]}" stroke-width="2" fill="none"/>',
            f'<rect x="{n(bx0)}" y="{n(by0 - 25)}" width="{n(lw)}" height="20" rx="3" fill="{p["acc"]}"/>',
            text("mono5", label, bx0 + 7, by0 - 10.5, 13, p["onacc"]),
            # prompt line, name, lede
            text("mono", "~/hermandoronin", 56, 74, 16, p["faint"]),
            text("mono", "$ whoami", 56 + F["mono"].width("~/hermandoronin ", 16), 74, 16, p["mute"]),
            text("sans6", "Hermann Doronin", 53, 152, 68, p["ink"], track=-1.6),
            ]
    nw = F["sans6"].width("Hermann Doronin", 68, -1.6)
    body.append(f'<rect class="cur" x="{n(53 + nw + 10)}" y="104" width="22" height="50" fill="{p["acc"]}"/>')
    lede = "Marine engineer building the AI — and now the silicon — that runs in the engine room."
    for i, line in enumerate(wrap("sans", lede, 23, 560)):
        body.append(text("sans", line, 56, 198 + i * 31, 23, p["mute"]))
    # top-right status
    st = "open to work · Germany"
    sw_ = F["mono"].width(st, 15)
    body.append(f'<circle cx="{n(W - 56 - sw_ - 14)}" cy="69" r="4.5" fill="{p["acc"]}"/>')
    body.append(text("mono", st, W - 56, 74, 15, p["mute"], anchor="end"))
    body.append(text("mono", "fig. 1 — synthetic point cloud", W - 34, H - 24, 12.5, p["faint"], anchor="end"))
    css = (".cur{animation:b 1.1s steps(1) infinite}@keyframes b{50%{opacity:0}}"
           "@media (prefers-reduced-motion:reduce){.cur{animation:none}}")
    return svg(W, H, "".join(body), "Hermann Doronin — marine engineer building the AI and the silicon that runs in the engine room", css)


# ---------------------------------------------------------------- motifs ----
def motif(kind, x0, y0, w, h, p):
    b, acc = {}, []
    rnd = random.Random(kind)
    if kind == "chip":
        s = min(w, h)
        ox, oy = x0 + (w - s) / 2, y0 + (h - s) / 2
        pads = 8
        for side in range(4):
            for i in range(pads):
                t = (i + 0.5) / pads
                px, py = [(ox + t * s, oy), (ox + s, oy + t * s), (ox + s - t * s, oy + s), (ox, oy + s - t * s)][side]
                add(b, px, py, 4.2, 0.9)
        cx, cy, R = ox + s / 2, oy + s / 2, s * 0.36
        golden = math.pi * (3 - math.sqrt(5))
        N = 420
        for i in range(N):
            r = R * math.sqrt((i + 0.5) / N)
            th = i * golden
            add(b, cx + r * math.cos(th), cy + r * math.sin(th), 1.2 + 1.6 * (1 - r / R), 0.35 + 0.6 * (1 - r / R))
        for i in range(0, N, 21):
            r = R * math.sqrt((i + 0.5) / N)
            acc.append((cx + r * math.cos(i * golden), cy + r * math.sin(i * golden)))
        frame = f'<rect x="{n(ox + 14)}" y="{n(oy + 14)}" width="{n(s - 28)}" height="{n(s - 28)}" rx="4" fill="none" stroke="{p["line"]}"/>'
        return frame + dots(b, p["dot"]) + dots({(3.2, 1): acc[1::2]}, p["acc"])
    if kind == "can":
        bits = [1, 0, 0, 1, 0, 1, 1, 0, 1, 0, 0, 0, 1, 1, 0, 1]
        bw = w / len(bits)
        for lane, base in ((0, y0 + h * 0.34), (1, y0 + h * 0.66)):
            for i, bit in enumerate(bits):
                for k in range(7):
                    x = x0 + i * bw + k * bw / 7
                    dy = (-1 if lane == 0 else 1) * (h * 0.15 if bit == 0 else 0)
                    add(b, x, base + dy, 2.0, 0.85)
                if i and bits[i - 1] != bit:
                    for k in range(1, 6):
                        add(b, x0 + i * bw, base + (-1 if lane == 0 else 1) * h * 0.15 * k / 6, 2.0, 0.85)
        err = [(x0 + 10 * bw + k * bw / 7, y0 + h * 0.34 - h * 0.15) for k in range(7)]
        return dots(b, p["dot"]) + dots({(2.6, 1): err}, p["acc"])
    if kind == "rul":
        thr = y0 + h * 0.82
        for k in range(0, int(w), 7):
            add(b, x0 + k, thr, 1.4, 0.5)
        pts = []
        for i in range(70):
            t = i / 69
            hp = y0 + h * 0.12 + (h * 0.6) * (t ** 2.2)
            x = x0 + t * w * 0.78
            if t < 0.82:
                add(b, x, hp + rnd.gauss(0, 4), 2.2, 0.9)
            else:
                pts.append((x, hp))
        tx = x0 + w * 0.78 * (0.82 ** (1 / 1)) + 0
        for k in range(14):
            t = 0.82 + (1.12 - 0.82) * k / 13
            add(b, x0 + t * w * 0.78, y0 + h * 0.12 + h * 0.6 * t ** 2.2, 1.6, 0.4)
        hit = (x0 + 1.12 * w * 0.78 - 0.0, y0 + h * 0.12 + h * 0.6 * 1.12 ** 2.2)
        return dots(b, p["dot"]) + dots({(5.5, 1): [hit]}, p["acc"])
    if kind == "alarms":
        cols, rows = 18, 9
        gx, gy = w / cols, h / rows
        hot = {(3, 2), (11, 6), (15, 1)}
        for i in range(cols):
            for j in range(rows):
                if (i, j) in hot:
                    acc.append((x0 + (i + .5) * gx, y0 + (j + .5) * gy))
                else:
                    add(b, x0 + (i + .5) * gx, y0 + (j + .5) * gy, 2.0, 0.22 + 0.35 * rnd.random())
        return dots(b, p["dot"]) + dots({(6, 1): acc}, p["acc"])
    if kind == "scan":
        ox, oy = x0 + 8, y0 + h * 0.5
        for a in range(-30, 31, 4):
            ang = math.radians(a)
            wall = x0 + w * 0.9 + 8 * math.sin(math.radians(a * 5))
            dist = (wall - ox) / math.cos(ang)
            for k in range(1, 9):
                r = dist * k / 9
                add(b, ox + r * math.cos(ang), oy + r * math.sin(ang), 1.2, 0.18)
            add(b, ox + dist * math.cos(ang), oy + dist * math.sin(ang), 2.6, 0.95)
            if a in (10, 14):
                acc.append((ox + dist * math.cos(ang), oy + dist * math.sin(ang)))
        add(b, ox, oy, 6, 1)
        return dots(b, p["dot"]) + dots({(6, 1): acc}, p["acc"])
    if kind == "graph":
        hubs = [(x0 + w * .25, y0 + h * .35), (x0 + w * .7, y0 + h * .3), (x0 + w * .5, y0 + h * .75)]
        lines, leaf = [], []
        for hx, hy in hubs:
            for k in range(16):
                a = rnd.random() * math.tau
                r = 18 + rnd.random() * 34
                lx, ly = hx + r * math.cos(a), hy + r * math.sin(a)
                lx, ly = min(max(lx, x0), x0 + w), min(max(ly, y0), y0 + h)
                leaf.append((lx, ly))
                lines.append(f"M{n(hx)} {n(hy)}L{n(lx)} {n(ly)}")
        for i in range(3):
            (ax, ay), (bx, by) = hubs[i], hubs[(i + 1) % 3]
            lines.append(f"M{n(ax)} {n(ay)}L{n(bx)} {n(by)}")
        for lx, ly in leaf:
            add(b, lx, ly, 2.6, 0.75)
        for hx, hy in hubs[:2]:
            add(b, hx, hy, 7, 1)
        return (f'<path d="{"".join(lines)}" stroke="{p["dot"]}" stroke-opacity=".22" fill="none"/>'
                + dots(b, p["dot"]) + dots({(8, 1): [hubs[2]]}, p["acc"]))
    if kind == "cube":
        cx, cy, s = x0 + w / 2, y0 + h / 2 + 4, min(w, h) * 0.3
        iso = lambda X, Y, Z: (cx + (X - Z) * s * 0.866, cy + (X + Z) * s * 0.5 - Y * s)
        g = 6
        for i in range(g + 1):
            for j in range(g + 1):
                for X, Y, Z in ((i / g * 2 - 1, j / g * 2 - 1, -1), (1, j / g * 2 - 1, i / g * 2 - 1), (i / g * 2 - 1, 1, j / g * 2 - 1)):
                    add(b, *iso(X, Y, Z), 2.2, 0.8)
        return dots(b, p["dot"]) + dots({(7, 1): [iso(1, 1, 1)]}, p["acc"])
    return ""


# ---------------------------------------------------------------- cards -----
PROJECTS = [
    dict(repo="POSEIDON-DIAG", status="active", motif="can",
         desc="Marine engine diagnostics in Rust: J1939-71 and NMEA 2000 decoding, DTC and lamp status.",
         stack="Rust · J1939-71 · NMEA 2000 · SocketCAN"),
    dict(repo="TRITON-ML", status="active", motif="rul",
         desc="Predictive maintenance for ship machinery: true condition instead of time-based part swaps.",
         stack="Python · XGBoost · PyTorch · SHAP · ONNX"),
    dict(repo="AEGIS-MONITOR", status="active", motif="alarms",
         desc="Ship systems dashboard: 3D hull view and prioritised alarms against 500+ parameter fatigue.",
         stack="React 19 · TypeScript · Three.js · Vite"),
    dict(repo="ARGOS", status="prototype", motif="scan",
         desc="Inspection robot for hulls and tanks: edge vision, CAN bridge to ship systems, TRIZ reasoning.",
         stack="Python · ONNX · OpenCV · CAN"),
    dict(repo="SYNIZ", status="prototype", motif="graph",
         desc="A swarm of TRIZ agents debates engineering contradictions over a Neo4j knowledge graph.",
         stack="Python · FastAPI · Neo4j · React"),
    dict(repo="arc-computer", status="experiment", motif="cube",
         desc="Engineering knowledge that works offline, with no subscription: the knowledge-base pipeline.",
         stack="Python · offline knowledge base"),
]


def card(pr, theme):
    p = PAL[theme]
    w, h = 500, 250
    body = [f'<rect x=".5" y=".5" width="{w - 1}" height="{h - 1}" rx="14" fill="{p["panel"]}" stroke="{p["line"]}"/>',
            text("mono", "~/" + pr["repo"].lower(), 26, 42, 14, p["faint"]),
            f'<rect x="{n(w - 26 - F["mono"].width(pr["status"], 14) - 16)}" y="32" width="8" height="8" fill="{p["acc"]}"/>',
            text("mono", pr["status"], w - 26, 42, 14, p["mute"], anchor="end"),
            text("sans6", pr["repo"], 25, 92, 31, p["ink"], track=-0.5)]
    lines = wrap("sans", pr["desc"], 16.5, 272)
    assert len(lines) <= 3, pr["repo"]
    for i, line in enumerate(lines):
        body.append(text("sans", line, 26, 126 + i * 23, 16.5, p["mute"]))
    body.append(f'<path d="M26 {h - 52}H{w - 26}" stroke="{p["line"]}"/>')
    body.append(text("mono", pr["stack"], 26, h - 24, 13.5, p["mute"]))
    body.append(f'<clipPath id="c"><rect x="314" y="60" width="164" height="124"/></clipPath><g clip-path="url(#c)">' + motif(pr["motif"], 318, 66, 156, 112, p) + "</g>")
    return svg(w, h, "".join(body), f'{pr["repo"]} — {pr["desc"]}')


def feature(theme):
    p = PAL[theme]
    w, h = 1100, 330
    body = [f'<rect x=".5" y=".5" width="{w - 1}" height="{h - 1}" rx="16" fill="{p["panel"]}" stroke="{p["line"]}"/>',
            text("mono", "~/nautilusquant", 36, 50, 15, p["faint"]),
            text("sans6", "NautilusQuant", 34, 112, 46, p["ink"], track=-1),
            ]
    x2 = 36 + F["sans6"].width("NautilusQuant", 46, -1) + 18
    body.append(text("sans", "NQX-S1", x2, 112, 46, p["faint"], track=-1))
    desc = ("An open-source KV-cache compression chip, from an algorithm idea to a signed-off 130 nm layout. "
            "Golden-angle Givens rotations replace the stored random matrix.")
    for i, line in enumerate(wrap("sans", desc, 20, 620)):
        body.append(text("sans", line, 36, 152 + i * 29, 20, p["mute"]))
    specs = [("process", "IHP SG13G2 130 nm"), ("die", "2.0 × 2.0 mm"), ("clock", "50 MHz"),
             ("power", "4.6 mW"), ("sign-off", "DRC · LVS · STA clean")]
    x = 36
    for k, v in specs:
        body.append(text("mono", k, x, 248, 13, p["faint"]))
        body.append(text("mono5", v, x, 272, 15, p["ink"]))
        x += max(F["mono5"].width(v, 15), F["mono"].width(k, 13)) + 30
    body.append(f'<rect x="36" y="294" width="8" height="8" fill="{p["acc"]}"/>')
    body.append(text("mono", "tape-out package ready · silicon not ordered", 52, 302, 13.5, p["mute"]))
    body.append(motif("chip", 790, 40, 260, 250, p))
    return svg(w, h, "".join(body), "NautilusQuant NQX-S1 — open-source KV-cache compression chip, signed-off IHP SG13G2 130 nm layout")


# ---------------------------------------------------------------- system ----
def system(theme):
    p = PAL[theme]
    w, h = 1100, 400
    nodes = {
        "AEGIS-MONITOR": (40, 165, "operator dashboard"),
        "ARGOS": (300, 165, "inspection robot"),
        "SYNIZ": (575, 40, "TRIZ reasoning"),
        "TRITON-ML": (575, 165, "predictive maintenance"),
        "POSEIDON-DIAG": (575, 290, "J1939 · NMEA 2000 · CAN"),
        "NautilusQuant": (850, 165, "compression → silicon"),
    }
    nw, nh = 210, 72
    edges = [
        f"M{40 + nw} {165 + nh / 2}H300",
        f"M{300 + nw} {165 + nh / 2}H575",
        f"M{300 + nw} {165 + nh / 2}H{542}Q552 {165 + nh / 2} 552 {165 + nh / 2 - 10}V{40 + nh / 2 + 10}Q552 {40 + nh / 2} 562 {40 + nh / 2}H575",
        f"M{300 + nw} {165 + nh / 2}H{542}Q552 {165 + nh / 2} 552 {165 + nh / 2 + 10}V{290 + nh / 2 - 10}Q552 {290 + nh / 2} 562 {290 + nh / 2}H575",
        f"M{575 + nw} {165 + nh / 2}H850",
    ]
    body = [f'<rect x=".5" y=".5" width="{w - 1}" height="{h - 1}" rx="16" fill="{p["panel"]}" stroke="{p["line"]}"/>']
    for e in edges:
        body.append(f'<path d="{e}" stroke="{p["faint"]}" stroke-width="1.5" fill="none"/>')
    for i, e in enumerate(edges):
        body.append(f'<circle class="m" r="3.5" fill="{p["acc"]}" style="offset-path:path(\'{e}\');animation-delay:-{i * 0.7:.1f}s"/>')
    for name, (x, y, role) in nodes.items():
        hl = name == "NautilusQuant"
        body.append(f'<rect x="{x}" y="{y}" width="{nw}" height="{nh}" rx="10" fill="{p["bg"]}" '
                    f'stroke="{p["acc"] if hl else p["line"]}" stroke-width="{1.5 if hl else 1}"/>')
        body.append(text("sans6", name, x + 18, y + 32, 19, p["ink"], track=-0.2))
        body.append(text("mono", role, x + 18, y + 55, 13, p["mute"]))
    lab = [("sees", 300 + nw / 2, 155), ("predicts", 575 + nw / 2, 155 + 0), ("decides", 40 + nw / 2, 155)]
    body.append(text("mono", "human in the loop: the system advises, the engineer decides", 40, h - 30, 13, p["faint"]))
    css = (".m{offset-rotate:0deg;animation:mv 2.8s linear infinite}@keyframes mv{from{offset-distance:0%}to{offset-distance:100%}}"
           "@media (prefers-reduced-motion:reduce){.m{animation:none;display:none}}")
    return svg(w, h, "".join(body), "How the projects connect: AEGIS-MONITOR, ARGOS, SYNIZ, TRITON-ML, POSEIDON-DIAG, NautilusQuant", css)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--fonts", required=True)
    ap.add_argument("--out", default=os.path.join(os.path.dirname(__file__), "..", "assets"))
    a = ap.parse_args()
    for key, fn in [("sans", "Geist-400.ttf"), ("sans6", "Geist-600.ttf"),
                    ("mono", "GeistMono-400.ttf"), ("mono5", "GeistMono-500.ttf")]:
        F[key] = Face(os.path.join(a.fonts, fn))
    os.makedirs(a.out, exist_ok=True)
    for theme in PAL:
        files = {f"hero-{theme}.svg": hero(theme), f"nautilusquant-{theme}.svg": feature(theme),
                 f"system-{theme}.svg": system(theme)}
        for pr in PROJECTS:
            files[f'{pr["repo"].lower()}-{theme}.svg'] = card(pr, theme)
        for name, data in files.items():
            with open(os.path.join(a.out, name), "w") as f:
                f.write(data)
            print(f"{name:32s} {len(data) // 1024:4d} KB")


if __name__ == "__main__":
    main()

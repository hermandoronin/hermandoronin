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
SHIP = (3.25, 9.6, -34)  # X, Z, heading in degrees


def wave(X, Z):
    return (0.20 * math.sin(0.55 * X + 0.38 * Z) + 0.13 * math.sin(-0.31 * X + 0.92 * Z + 1.3)
            + 0.05 * math.sin(1.45 * X + 1.7 * Z + 0.4))


def proj(X, Y, Z):
    return CX + FOC * X / Z, YH + FOC * (HC - Y) / Z


def ship_points():
    """Synthetic scan of a small cargo ship: (X, Y, Z, kind), kind 'e' = edge, 'f' = face."""
    L, B, D = 4.4, 0.8, 0.55
    Xs, Zs, a = SHIP[0], SHIP[1], math.radians(SHIP[2])
    Ys = wave(Xs, Zs) * 0.4
    ca, sa = math.cos(a), math.sin(a)
    cam = (0.0, HC, 0.0)

    def world(x, y, z):
        return Xs + x * ca - z * sa, Ys + y, Zs + x * sa + z * ca

    def visible(p, nrm):
        nx, ny, nz = nrm[0] * ca - nrm[2] * sa, nrm[1], nrm[0] * sa + nrm[2] * ca
        P = world(*p)
        return nx * (cam[0] - P[0]) + ny * (cam[1] - P[1]) + nz * (cam[2] - P[2]) > 0

    pts = []

    def seg(p, q, step, kind="e"):
        k = max(1, int(math.dist(p, q) / step))
        for i in range(k + 1):
            t = i / k
            pts.append((*world(*(p[j] + (q[j] - p[j]) * t for j in range(3))), kind))

    def quad(o, u, v, nrm, step):
        if not visible(o, nrm):
            return False
        lu, lv = math.hypot(*u), math.hypot(*v)
        for i in range(1, max(1, int(lu / step))):
            for j in range(1, max(1, int(lv / step))):
                s, t = i * step / lu, j * step / lv
                pts.append((*world(*(o[k] + u[k] * s + v[k] * t for k in range(3))), "f"))
        return True

    def box(x0, x1, y0, y1, z0, z1, step=0.075):
        faces = [((x0, y0, z0), (x1 - x0, 0, 0), (0, y1 - y0, 0), (0, 0, -1)),
                 ((x0, y0, z1), (x1 - x0, 0, 0), (0, y1 - y0, 0), (0, 0, 1)),
                 ((x0, y0, z0), (0, 0, z1 - z0), (0, y1 - y0, 0), (-1, 0, 0)),
                 ((x1, y0, z0), (0, 0, z1 - z0), (0, y1 - y0, 0), (1, 0, 0)),
                 ((x0, y1, z0), (x1 - x0, 0, 0), (0, 0, z1 - z0), (0, 1, 0))]
        vis = [quad(o, u, v, nr, step) for o, u, v, nr in faces]
        c = [(x, y, z) for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)]
        for i, p in enumerate(c):
            for q in c[i + 1:]:
                if sum(p[k] != q[k] for k in range(3)) == 1:
                    seg(p, q, 0.03)
        return vis

    # hull outline in plan, counter-clockwise in (x, z)
    xb = L / 2 - 1.35
    outline = [(-L / 2 + i * (xb + L / 2) / 20, -B / 2) for i in range(21)]
    outline += [(xb + 1.35 * t / 16, -B / 2 * math.cos(t / 16 * math.pi / 2)) for t in range(1, 17)]
    outline += [(x, -z) for x, z in reversed(outline[:-1])]
    deck_y = lambda x: D + 0.16 * max(0.0, (x - (L / 2 - 1.1)) / 1.1) ** 2
    for (x0, z0), (x1, z1) in zip(outline, outline[1:] + outline[:1]):
        nrm = (z1 - z0, 0, -(x1 - x0))
        seg((x0, deck_y(x0), z0), (x1, deck_y(x1), z1), 0.03)
        seg((x0, 0.0, z0), (x1, 0.0, z1), 0.035)
        if visible((x0, 0.2, z0), nrm):
            m = max(1, int(math.dist((x0, z0), (x1, z1)) / 0.075))
            for i in range(m):
                x, z = x0 + (x1 - x0) * i / m, z0 + (z1 - z0) * i / m
                for j in range(1, int(deck_y(x) / 0.075)):
                    pts.append((*world(x, j * 0.075, z), "f"))
    # deck plating, hatch coamings, accommodation, bridge wings, funnel, mast
    for i in range(int((L - 0.4) / 0.11)):
        x = -L / 2 + 0.2 + i * 0.11
        half = B / 2 - 0.05 if x < xb else (B / 2) * math.cos((x - xb) / 1.35 * math.pi / 2) - 0.05
        for j in range(int(2 * half / 0.11) + 1):
            pts.append((*world(x, deck_y(x), -half + j * 0.11), "f"))
    for k in range(4):
        x0 = -0.75 + k * 0.62
        box(x0, x0 + 0.5, D, D + 0.09, -0.27, 0.27, step=0.09)
    box(-L / 2 + 0.12, -L / 2 + 0.95, D, D + 0.82, -0.31, 0.31)
    box(-L / 2 + 0.62, -L / 2 + 0.95, D + 0.7, D + 0.82, -0.41, 0.41, step=0.06)
    box(-L / 2 + 0.22, -L / 2 + 0.52, D + 0.82, D + 1.18, -0.13, 0.13, step=0.06)
    seg((L / 2 - 0.55, deck_y(L / 2 - 0.55), 0), (L / 2 - 0.55, D + 0.95, 0), 0.025)
    seg((-L / 2 + 0.75, D + 0.82, 0), (-L / 2 + 0.75, D + 1.25, 0), 0.025)
    return pts


def hero(theme):
    p = PAL[theme]
    rnd = random.Random(7)
    ship = ship_points()
    sb, top, bottom = {}, {}, {}
    for X, Y, Z, kind in ship:
        x, y = proj(X, Y, Z)
        col = int(x // 3)
        top[col], bottom[col] = min(top.get(col, 1e9), y), max(bottom.get(col, -1e9), y)
        if kind == "e":
            add(sb, x, y, 1.6, 0.95)
        else:
            add(sb, x, y, 1.3, 0.5 + 0.12 * rnd.random())
    sxs = [proj(X, Y, Z)[0] for X, Y, Z, _ in ship]
    sys_ = [proj(X, Y, Z)[1] for X, Y, Z, _ in ship]
    ship_z = SHIP[1]

    sea = {}
    Z = 5.3
    while Z < 75:
        dx = max(0.15, 6.2 * Z / FOC)
        x0 = (-CX - 20) * Z / FOC
        X = x0 + (rnd.random() * dx)
        depth = max(0.0, min(1.0, 1.12 - Z / 48)) ** 1.35
        sw = 1.0 + 2.5 * max(0.0, min(1.0, (16 - Z) / 10))
        while True:
            sx, sy = proj(X, wave(X, Z), Z)
            if sx > W + 10:
                break
            if 18 < sx < W - 18 and YH < sy < H - 14:
                col = int(sx // 3)
                hidden = Z > ship_z - 0.6 and col in top and top[col] - 2 < sy < bottom[col] + 2
                if not hidden:
                    slope = (wave(X, Z + 0.06) - wave(X, Z - 0.06)) / 0.12
                    shade = 0.62 + 0.38 * math.tanh(-slope * 2.2)
                    edge = min(1.0, (sx - 18) / 120, (W - 18 - sx) / 120, (H - 14 - sy) / 40)
                    add(sea, sx, sy, sw, depth * shade * max(edge, 0) * 1.15)
            X += dx
        Z *= 1.052

    pad = 16
    bx0, bx1, by0, by1 = min(sxs) - pad, max(sxs) + pad, min(sys_) - pad, max(sys_) + pad
    c = 14
    bracket = (f"M{n(bx0)} {n(by0 + c)}V{n(by0)}H{n(bx0 + c)}M{n(bx1 - c)} {n(by0)}H{n(bx1)}V{n(by0 + c)}"
               f"M{n(bx1)} {n(by1 - c)}V{n(by1)}H{n(bx1 - c)}M{n(bx0 + c)} {n(by1)}H{n(bx0)}V{n(by1 - c)}")
    label = "vessel 0.97"
    lw = F["mono5"].width(label, 13) + 14
    body = [f'<rect x=".5" y=".5" width="{W - 1}" height="{H - 1}" rx="18" fill="{p["bg"]}" stroke="{p["line"]}"/>',
            dots(sea, p["dot"]), dots(sb, p["dot"]),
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

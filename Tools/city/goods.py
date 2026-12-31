"""The shapes of what is for sale: goods.txt says what there is, draw_goods.ps1 drew the labels, this gives each product its body.

put(m, k, x, d, z, n)      product k standing at (x, d, z), its label towards n = (x, d)
Round things have smooth sides (a normal at every corner). Materials: goods (paper), goods_shiny (plastic, glass, foil), goods_metal, steel.
"""
import math
import os

LIST = [dict(zip("group shape w h t brand name".split(), l.rstrip("\n").split("|"))) for l in open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "goods.txt"), encoding="utf-8") if l.strip() and l[0] != "#"]
for q in LIST:
    q.update({k: float(q[k]) / 100 for k in "wht"})
BY = {g: [i for i, q in enumerate(LIST) if q["group"] == g] for g in ("food", "drink", "drug", "candy")}
SIDES, PX = 16, 4096.0


def cell(k, a, b, back=False):
    """A point of product k's label: a to the right, b up, both 0..1. back: the panel with the small print."""
    x0, w = (k % 8 * 512 + (354 if back else 2)), (156 if back else 348)
    return (x0 + a * w) / PX, 1 - (k // 8 * 480 + 2 + (1 - b) * 476) / PX


def dye(k, cap=False):
    return (64 * k + 32) / PX, 1 - (4032 if cap else 3904) / PX


def face(m, mat, pts, uv, n):
    """Points (x, d, z) as in make_rooms.quad. n: one normal, or one for every corner."""
    o = n if isinstance(n[0], (int, float)) else [sum(v[i] for v in n) for i in range(3)]
    a, b = [pts[1][i] - pts[0][i] for i in range(3)], [pts[-1][i] - pts[0][i] for i in range(3)]
    c = (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])
    if sum(u * v for u, v in zip(c, o)) < 0:
        pts, uv, n = pts[::-1], uv[::-1], n if o is n else n[::-1]
    m.faces.setdefault(mat, []).append((pts, uv, n))
    m.count += len(pts) - 2


def turned(m, k, at, n, rings, flat=1.0, sides=SIDES):
    """A turned body. rings: (radius, height, material, look) from below; look: "label", "body" or "cap", for the band up to the next ring."""
    r = (-n[1], n[0])
    dirs = [(math.sin(t), math.cos(t)) for t in (2 * math.pi * i / sides - math.pi / 2 for i in range(sides + 1))]     # the front half first

    def P(i, ra, z):
        s, c = dirs[i][0] * ra, dirs[i][1] * ra * flat
        return at[0] + r[0] * s + n[0] * c, at[1] + r[1] * s + n[1] * c, at[2] + z

    def N(i, up):
        s, c = dirs[i][0], dirs[i][1] / flat
        q = math.sqrt(s * s + c * c + up * up)
        return (r[0] * s + n[0] * c) / q, (r[1] * s + n[1] * c) / q, up / q
    half = sides // 2
    for (r0, z0, mat, look), (r1, z1, _, _) in zip(rings, rings[1:]):
        up = (r0 - r1) / max(1e-4, abs(z1 - z0)) if abs(z1 - z0) > 1e-4 else 9.0
        for i in range(sides):
            if look == "label":
                back = i >= half
                u0, u1 = (i - half * back) / half, (i + 1 - half * back) / half
                uv = [cell(k, u0, 0, back), cell(k, u1, 0, back), cell(k, u1, 1, back), cell(k, u0, 1, back)]
            else:
                uv = [dye(k, look == "cap")] * 4
            pts = [P(i, r0, z0), P(i + 1, r0, z0), P(i + 1, r1, z1), P(i, r1, z1)]
            nn = [N(i, up), N(i + 1, up), N(i + 1, up), N(i, up)]
            if r1 < 1e-5:
                pts, uv, nn = pts[:3], uv[:3], nn[:3]
            face(m, mat, pts, uv, nn)


def block(m, k, at, n, w, h, t, gable=False):
    r = (-n[1], n[0])
    P = lambda a, b, c: (at[0] + r[0] * a * w / 2 + n[0] * b * t / 2, at[1] + r[1] * a * w / 2 + n[1] * b * t / 2, at[2] + c * h)
    top, L = (.80 if gable else 1), "goods_shiny" if gable else "goods"
    face(m, L, [P(-1, 1, 0), P(1, 1, 0), P(1, 1, top), P(-1, 1, top)], [cell(k, 0, 0), cell(k, 1, 0), cell(k, 1, 1), cell(k, 0, 1)], (n[0], n[1], 0))
    for s in (-1, 1):
        e = [cell(k, a, b, True) for a, b in ((0, 0), (1, 0), (1, 1), (0, 1))]
        face(m, L, [P(s, 1, 0), P(s, -1, 0), P(s, -1, top), P(s, 1, top)] if s > 0 else [P(s, -1, 0), P(s, 1, 0), P(s, 1, top), P(s, -1, top)], e, (r[0] * s, r[1] * s, 0))
    body = [dye(k)] * 4
    if not gable:
        face(m, L, [P(-1, -1, 1), P(1, -1, 1), P(1, 1, 1), P(-1, 1, 1)], body, (0, 0, 1))
        return
    for s in (-1, 1):                                # the folded roof of a milk carton, its crest, and a cap in front
        face(m, L, [P(-1, s, top), P(1, s, top), P(1, .06 * s, .93), P(-1, .06 * s, .93)], body, (n[0] * s, n[1] * s, .9))
        face(m, L, [P(-1, .06 * s, .93), P(1, .06 * s, .93), P(1, .06 * s, 1), P(-1, .06 * s, 1)], body, (n[0] * s, n[1] * s, 0))
        face(m, L, [P(s, 1, top), P(s, -1, top), P(s * .86, 0, .93)], body[:3], (r[0] * s, r[1] * s, .4))
    face(m, L, [P(-1, -.06, 1), P(1, -.06, 1), P(1, .06, 1), P(-1, .06, 1)], body, (0, 0, 1))
    c = P(0, .55, .85)
    turned(m, k, c, n, [(.013, 0, "goods_shiny", "cap"), (.013, .016, "goods_shiny", "cap"), (0, .016, "", "")], sides=10)


def bag(m, k, at, n, w, h, t):
    """A crisp bag: pillow-shaped, pinched and flat at both ends, a little crumpled."""
    r, A, C = (-n[1], n[0]), 6, 8
    for side in (1, -1):
        g = []
        for j in range(C + 1):
            for i in range(A + 1):
                a, c = i / A * 2 - 1, j / C
                puff = max(0, 1 - a * a) ** .6 * max(0, 1 - abs(c * 2 - 1) ** 4) ** .75
                crease = .05 * math.sin(a * 9 + k + c * 5) * (1 - puff) + .03 * math.sin(c * 21 + a * 4 + k)
                b = (puff * (.94 + crease)) * t / 2 * side + .002 * side
                wide = w / 2 * (1 - .07 * math.sin(math.pi * c))
                g.append((at[0] + r[0] * a * wide + n[0] * b, at[1] + r[1] * a * wide + n[1] * b, at[2] + c * h))
        I = lambda i, j: g[j * (A + 1) + i]

        def N(i, j):
            p, q, u, v = I(max(0, i - 1), j), I(min(A, i + 1), j), I(i, max(0, j - 1)), I(i, min(C, j + 1))
            a, b = [y - x for x, y in zip(p, q)], [y - x for x, y in zip(u, v)]
            c = (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])
            q = math.sqrt(sum(x * x for x in c)) or 1
            s = 1 if c[0] * n[0] * side + c[1] * n[1] * side > 0 else -1
            return tuple(x / q * s for x in c)
        for j in range(C):
            for i in range(A):
                ids = ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))
                uv = [cell(k, x / A if side > 0 else 1 - x / A, y / C, side < 0) for x, y in ids]
                face(m, "goods_shiny", [I(*q) for q in ids], uv, [N(*q) for q in ids])


def put(m, k, x, d, z, n, lie=False):
    q, S, M = LIST[k], "goods_shiny", "goods_metal"
    w, h, t, r, at, kind = q["w"], q["h"], q["t"], q["w"] / 2, (x, d, z), q["shape"]
    if kind in ("box", "bar"):
        block(m, k, at, n, w, h, t)
    elif kind == "carton":
        block(m, k, at, n, w, h, t, True)
    elif kind == "bag":
        bag(m, k, at, n, w, h, t)
    elif kind == "can":
        a, b = .035 * h, .965 * h
        turned(m, k, at, n, [(r, 0, "steel", "body"), (r, a, "steel", "body"), (r * .985, a, "goods", "label"), (r * .985, b, "steel", "body"), (r, b, "steel", "body"), (r, h, "steel", "body"), (r * .93, h, "steel", "body"), (r * .93, h - .004, "steel", "body"), (0, h - .004, "", "")])
    elif kind == "soda":
        turned(m, k, at, n, [(r * .8, 0, "steel", "body"), (r, .008, M, "label"), (r, h - .015, "steel", "body"), (r * .83, h - .003, "steel", "body"), (r * .83, h, "steel", "body"), (r * .77, h, "steel", "body"), (r * .75, h - .004, "steel", "body"), (0, h - .004, "", "")])
    elif kind == "jar":
        c = r * .86
        turned(m, k, at, n, [(r * .93, 0, S, "body"), (r, .006, S, "body"), (r, .12 * h, S, "body"), (r * 1.005, .12 * h, "goods", "label"), (r * 1.005, .68 * h, S, "body"), (r, .68 * h, S, "body"), (r, .76 * h, S, "body"), (c, .86 * h, M, "cap"), (c * 1.04, .86 * h, M, "cap"), (c * 1.04, h, M, "cap"), (0, h, "", "")])
    elif kind == "pill":
        c = r * .92
        turned(m, k, at, n, [(r * .96, 0, S, "body"), (r, .004, S, "body"), (r, .05 * h, S, "body"), (r * 1.005, .05 * h, "goods", "label"), (r * 1.005, .71 * h, S, "body"), (r, .74 * h, S, "body"), (c * .9, .79 * h, S, "cap"), (c, .79 * h, S, "cap"), (c, h - .003, S, "cap"), (c * .94, h, S, "cap"), (0, h, "", "")])
    elif kind == "pet":
        turned(m, k, at, n, [(r * .82, 0, S, "body"), (r, .02, S, "body"), (r * .97, .16 * h, S, "body"), (r, .30 * h, S, "body"), (r * 1.006, .30 * h, S, "label"), (r * 1.006, .60 * h, S, "body"), (r, .62 * h, S, "body"), (r * .86, .74 * h, S, "body"), (r * .52, .86 * h, S, "body"), (r * .38, .91 * h, S, "body"),
                                (.0145, .925 * h, S, "cap"), (.0145, h, S, "cap"), (0, h, "", "")])
    else:                                            # bottle, flask
        turned(m, k, at, n, [(r * .92, 0, S, "body"), (r, .008, S, "body"), (r, .1 * h, S, "body"), (r * 1.004, .1 * h, S, "label"), (r * 1.004, .66 * h, S, "body"), (r * .97, .72 * h, S, "body"), (r * .55, .82 * h, S, "body"), (.014, .86 * h, S, "body"),
                                (.0165, .86 * h, S, "cap"), (.0155 if kind == "flask" else .012, h, S, "cap"), (0, h, "", "")], t / w)


def tag(m, i, x, d, z, n, w=.052, h=.034):
    """Price tag i (of 32) on the edge of a shelf."""
    r, k = (-n[1], n[0]), 60 + i // 16
    x0, y0 = k % 8 * 512 + i % 4 * 128, k // 8 * 480 + i // 4 % 4 * 120
    sheet(m, (x0, y0, 128, 120), x, d, z, n, w, h)


def sheet(m, px, x, d, z, n, w, h, mat="goods"):
    """A rectangle of the drawing (left, top, width, height in pixels) as a flat piece; z is its lower edge."""
    r = (-n[1], n[0])
    P = lambda a, b: (x + r[0] * a * w / 2, d + r[1] * a * w / 2, z + b * h)
    U = lambda a, b: ((px[0] + 1.5 + a * (px[2] - 3)) / PX, 1 - (px[1] + 1.5 + (1 - b) * (px[3] - 3)) / PX)
    face(m, mat, [P(-1, 0), P(1, 0), P(1, 1), P(-1, 1)], [U(0, 0), U(1, 0), U(1, 1), U(0, 1)], (n[0], n[1], 0))

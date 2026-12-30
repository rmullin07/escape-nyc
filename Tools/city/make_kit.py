"""Generate the shared facade kit: one small mesh per part, reused all over the city.

    python -I make_kit.py        -> SourceAssets/Kit/*.obj + kit.json

Local axes: X along the wall, +Y out of it, Z up, origin at the part's foot
(cornice and coping hang from their origin). Nominal sizes match plan_area.py:
panels 2.35 x 3.2 m, shop bays 2.2 x 4.0 m, fire escapes 4.2 m wide.
The slot called "wall" is replaced by the building's own brick when placed.
"""
import json
import math
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from meshlib import Mesh, UP, Wall

OUT = os.path.join(HERE, "..", "..", "SourceAssets", "Kit")
PW, PH = 2.35, 3.2


def wall(m, w):
    return Wall(m, (-w / 2, 0.0), (w / 2, 0.0), (0.0, 1.0))


def grid(w, x, z, hole):
    us = sorted({0.0, w.w, hole[0], hole[1]})
    zs = sorted({0.0, z, hole[2], hole[3]})
    w.grid("wall", us, zs, [hole])


def sash(w, u0, u1, z0, z1, dep, wood="frame"):
    """Double-hung window: upper sash in front of the lower one."""
    fr, mid = 0.055, (z0 + z1) / 2
    for top, d in ((False, -dep + 0.03), (True, -dep + 0.07)):
        a, b = (mid - 0.03, z1) if top else (z0, mid + 0.03)
        w.box(wood, u0, u0 + fr, a, b, -dep, d)
        w.box(wood, u1 - fr, u1, a, b, -dep, d)
        w.box(wood, u0 + fr, u1 - fr, a, a + fr, -dep, d)
        w.box(wood, u0 + fr, u1 - fr, b - fr, b, -dep, d)
        w.rect("glass_room", u0 + fr, u1 - fr, a + fr, b - fr, d - 0.025)


def panel(kind):
    m = Mesh()
    w = wall(m, PW)
    ww, wh = (1.95, 2.2) if kind == "modern" else (1.05, 1.85)
    u0, u1, z0 = (PW - ww) / 2, (PW + ww) / 2, 0.62 if kind != "modern" else 0.5
    z1, dep = z0 + wh, 0.12 if kind in ("modern", "plain") else 0.22
    grid(w, PW, PH, (u0, u1, z0, z1))
    w.reveal("wall", u0, u1, z0, z1, dep)
    if kind == "modern":
        c = u0 + ww * 0.62
        for a, b in ((u0, c), (c, u1)):
            w.box("metal", a, a + 0.05, z0, z1, -dep, -dep + 0.05)
            w.box("metal", b - 0.05, b, z0, z1, -dep, -dep + 0.05)
            w.box("metal", a + 0.05, b - 0.05, z0, z0 + 0.05, -dep, -dep + 0.05)
            w.box("metal", a + 0.05, b - 0.05, z1 - 0.05, z1, -dep, -dep + 0.05)
            w.rect("glass_room", a + 0.05, b - 0.05, z0 + 0.05, z1 - 0.05, -dep + 0.02)
        return m
    sash(w, u0, u1, z0, z1, dep)
    w.box("stone", u0 - 0.1, u1 + 0.1, z0 - 0.12, z0, 0, 0.07)
    if kind == "lintel":
        w.box("stone", u0 - 0.14, u1 + 0.14, z1, z1 + 0.25, 0, 0.05)
    elif kind == "hood":
        w.box("stone", u0 - 0.14, u1 + 0.14, z1, z1 + 0.2, 0, 0.06)
        w.box("stone", u0 - 0.22, u1 + 0.22, z1 + 0.2, z1 + 0.31, 0, 0.18)
        for u in (u0 - 0.16, u1 + 0.04):
            w.box("stone", u, u + 0.12, z1 - 0.16, z1 + 0.2, 0, 0.13)
    elif kind == "arch":                        # brick header course under a shallow segmental arch
        n, r = 9, 0.2
        for i in range(n):
            a, b = u0 - 0.1 + (ww + 0.2) * i / n, u0 - 0.1 + (ww + 0.2) * (i + 1) / n
            lift = r * (1 - ((i + 0.5) / n * 2 - 1) ** 2)
            w.box("stone", a + 0.006, b - 0.006, z1 + lift * 0.4, z1 + 0.22 + lift, 0, 0.045)
    return m


def door_panel():
    m = Mesh()
    w = wall(m, PW)
    u0, u1, top = PW / 2 - 0.55, PW / 2 + 0.55, 2.65
    grid(w, PW, PH, (u0, u1, 0.0, top))
    w.door(u0, u1, 0, top, 0.35, "door", False)
    w.box("stone", u0 - 0.22, u0, 0, top, 0, 0.1)
    w.box("stone", u1, u1 + 0.22, 0, top, 0, 0.1)
    w.box("stone", u0 - 0.3, u1 + 0.3, top, top + 0.3, 0, 0.24)
    return m


def shop(kind):
    m, W, H, head = Mesh(), 2.2, 4.0, 3.15
    w = wall(m, W)
    w.rect("shoptrim", 0, W, head, H)
    e = 0.11
    w.box("shoptrim", 0, e, 0, head, -0.1, 0.03)
    w.box("shoptrim", W - e, W, 0, head, -0.1, 0.03)
    if kind == "shutter":
        w.rect("shutter", e, W - e, 0.06, head, -0.06)
        w.box("metal", e, W - e, 0, 0.06, -0.06, 0)
        w.box("metal", e, W - e, head - 0.3, head, -0.06, 0.08)
    elif kind == "window":
        w.box("shoptrim", e, W - e, 0, 0.5, -0.1, 0)
        w.box("metal", e, W - e, 0.5, 0.55, -0.1, -0.03)
        w.box("metal", e, W - e, head - 0.05, head, -0.1, -0.03)
        w.box("metal", W / 2 - 0.025, W / 2 + 0.025, 0.55, head - 0.05, -0.1, -0.03)
        w.rect("glass_shop", e, W - e, 0.55, head - 0.05, -0.08)
    else:
        d0, d1 = W / 2 - 0.52, W / 2 + 0.52
        for a, b in ((e, d0), (d1, W - e)):
            w.box("shoptrim", a, b, 0, 0.5, -0.1, 0)
            w.rect("glass_shop", a, b, 0.5, head, -0.08)
        w.door(d0, d1, 0, head, 0.5, "metal", True)
    return m


def flat(w, h):
    m = Mesh()
    wall(m, w).rect("wall", 0, w, 0, h)
    return m


def cornice():
    m, W = Mesh(), 2.4
    w = wall(m, W)
    w.box("cornice", 0, W, -0.95, -0.8, 0, 0.12)
    w.box("cornice", 0, W, -0.8, -0.3, 0, 0.05)
    for i in range(3):
        c = W * (i + 0.5) / 3
        w.box("cornice", c - 0.07, c + 0.07, -0.78, -0.3, 0.05, 0.38)
        w.box("cornice", c - 0.05, c + 0.05, -0.9, -0.78, 0.05, 0.22)
        w.box("cornice", c - 0.28, c - 0.14, -0.7, -0.4, 0.05, 0.075)
        w.box("cornice", c + 0.14, c + 0.28, -0.7, -0.4, 0.05, 0.075)
    w.box("cornice", 0, W, -0.3, -0.15, 0, 0.48)
    w.box("cornice", 0, W, -0.15, 0, 0, 0.6)
    return m


def simple(f):
    m = Mesh()
    f(m)
    return m


def escape(part):
    m = Mesh()
    w, r = wall(m, 4.2), random.Random(1)
    if part == "ladder":
        w.fire_escape_ladder(0, 4.2, 0.0)
    else:
        w.fire_escape(0, 4.2, [0.0] if part == "top" else [0.0, PH], r, 1 if part == "b" else 0, 1)
    return m


def main():
    os.makedirs(OUT, exist_ok=True)
    kit = {"panel_" + k: panel(k) for k in ("lintel", "hood", "arch", "plain", "modern")}
    kit.update(panel_door=door_panel(), shop_window=shop("window"), shop_door=shop("door"), shop_shutter=shop("shutter"),
               wall_blank=flat(1.0, 1.0), cornice=cornice(),
               shop_sign=simple(lambda m: wall(m, 1.0).box("sign", 0, 1, 0, 0.72, 0, 0.14)),
               coping=simple(lambda m: wall(m, 1.0).box("stone", 0, 1, -0.12, 0.02, -0.3, 0.05)),
               ac_unit=simple(lambda m: wall(m, 0.62).box("acunit", 0, 0.62, 0, 0.4, -0.18, 0.26)),
               stoop=simple(lambda m: wall(m, 1.1).stoop(0, 1.1, 0.95)),
               fire_escape=escape("a"), fire_escape_b=escape("b"), fire_escape_top=escape("top"), fire_escape_ladder=escape("ladder"))
    info, bad = {}, []
    for k, m in kit.items():
        m.save(os.path.join(OUT, "SM_Kit_%s.obj" % k))
        p = [q for fs in m.faces.values() for f in fs for q in f[0]]
        # file Y is negated, so undo that to report part space
        box = [round(v, 2) for v in (min(q[0] for q in p), max(q[0] for q in p), min(-q[1] for q in p), max(-q[1] for q in p), min(q[2] for q in p), max(q[2] for q in p))]
        info[k] = dict(tris=m.count, box=box, slots=sorted(m.faces))
        if k.startswith("panel") and (abs(box[1] - box[0] - PW) > 0.01 or abs(box[5] - PH) > 0.01):
            bad.append(k)
        print("%-20s %5d tris  x %.2f..%.2f  y %.2f..%.2f  z %.2f..%.2f  %s" % (k, m.count, *box, ",".join(sorted(m.faces))))
    json.dump(info, open(os.path.join(OUT, "kit.json"), "w"), indent=1)
    size = sum(os.path.getsize(os.path.join(OUT, f)) for f in os.listdir(OUT))
    print("kit files %.2f MB | wrong size: %s" % (size / 1e6, bad or "none"))


main()

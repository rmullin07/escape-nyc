"""Model a 40-foot city bus in a made-up livery: SourceAssets/Bus/SM_Bus_body.obj, SM_Bus_wheel.obj and bus.json.

    python -I make_bus.py

Seen in the game: forward is +Y, the doors are on the right (-X), Z is up, the middle of the bus stands on 0,0.
"""
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from meshlib import Mesh, UP

OUT = os.path.join(HERE, "..", "..", "SourceAssets", "Bus")
L, W, LOW, BELT, TOP, ROOF, R = 6.1, 1.27, .34, 1.13, 2.52, 3.08, .24      # half length, half width, then heights, corner radius
AXLES, WHEEL, ARCH = (3.75, -3.2), .49, .6
DOORS = ((4.5, 5.72), (-1.05, .3))
GLYPH = {"E": ("11111", "10000", "10000", "11110", "10000", "10000", "11111"), "2": ("01110", "10001", "00001", "00110", "01000", "10000", "11111"), "S": ("01111", "10000", "10000", "01110", "00001", "00001", "11110"),
         "O": ("01110", "10001", "10001", "10001", "10001", "10001", "01110"), "U": ("10001", "10001", "10001", "10001", "10001", "10001", "01110"), "T": ("11111", "00100", "00100", "00100", "00100", "00100", "00100"),
         "H": ("10001", "10001", "10001", "11111", "10001", "10001", "10001"), "F": ("11111", "10000", "10000", "11110", "10000", "10000", "10000"), "R": ("11110", "10001", "10001", "11110", "10100", "10010", "10001"),
         "Y": ("10001", "10001", "01010", "00100", "00100", "00100", "00100"), " ": ("00000",) * 7}


def P(f, r, z):
    """f forward, r to the right, z up."""
    return (-r, f, z)


def quad(m, mat, a, b, c, d, n):
    m.poly(mat, [P(*a), P(*b), P(*c), P(*d)], P(*n))


def side(m, mat, s, f0, f1, z0, z1, out=0.0):
    r = s * (W + out)
    quad(m, mat, (f0, r, z0), (f1, r, z0), (f1, r, z1), (f0, r, z1), (0, s, 0))


def block(m, mat, f0, f1, r0, r1, z0, z1):
    for f, n in ((f0, -1), (f1, 1)):
        quad(m, mat, (f, r0, z0), (f, r1, z0), (f, r1, z1), (f, r0, z1), (n, 0, 0))
    for r, n in ((r0, -1), (r1, 1)):
        quad(m, mat, (f0, r, z0), (f1, r, z0), (f1, r, z1), (f0, r, z1), (0, n, 0))
    for z, n in ((z0, -1), (z1, 1)):
        quad(m, mat, (f0, r0, z), (f1, r0, z), (f1, r1, z), (f0, r1, z), (0, 0, n))


def end(e, n=7):
    """Outline of the front (e = 1) or the back (-1) with rounded corners, from the right side to the left."""
    a = [(L - R + R * math.sin(math.pi / 2 * i / n), W - R + R * math.cos(math.pi / 2 * i / n)) for i in range(n + 1)]
    p = a + [(f, -r) for f, r in reversed(a)]
    return [(e * f, r) for f, r in p]


def around(m, mat, p, z0, z1, out=0.0, pick=None):
    """Wall over an outline; pick(i, n) may name another material for a part of it."""
    n = len(p) - 1
    for i in range(n):
        (f0, r0), (f1, r1) = p[i], p[i + 1]
        o = ((f0 + f1) / 2, (r0 + r1) / 2)
        d = (r0 - r1, f1 - f0)
        if d[0] * o[0] + d[1] * o[1] < 0:
            d = (-d[0], -d[1])
        w = math.hypot(*d)
        u = (d[0] / w * out, d[1] / w * out)
        k = pick(i, n) if pick else mat
        if k:
            quad(m, k, (f0 + u[0], r0 + u[1], z0), (f1 + u[0], r1 + u[1], z0), (f1 + u[0], r1 + u[1], z1), (f0 + u[0], r0 + u[1], z1), (*d, 0))


def disc(m, mat, f, r, z, rad, e, n=18):
    m.poly(mat, [P(f, r + rad * math.cos(2 * math.pi * i / n), z + rad * math.sin(2 * math.pi * i / n)) for i in range(n)], P(e, 0, 0))


def text(m, s, f, z, h, across, face):
    """Lit dots. across: +1 when the letters run towards -r (front of the bus)."""
    d = h / 7
    w = len(s) * 6 * d
    for i, c in enumerate(s):
        for y, row in enumerate(GLYPH[c]):
            for x, b in enumerate(row):
                if b == "1":
                    u, v = -w / 2 + (i * 6 + x) * d, z + h - y * d
                    if face == "front":
                        q = [(f, u, v), (f, u + d * .82, v), (f, u + d * .82, v - d * .82), (f, u, v - d * .82)]
                        q, n = [(a, across * b2, c2) for a, b2, c2 in q], (1, 0, 0)
                    else:                            # on the right side: letters run towards the front of the bus
                        q, n = [(f + u, W + .012, v), (f + u + d * .82, W + .012, v), (f + u + d * .82, W + .012, v - d * .82), (f + u, W + .012, v - d * .82)], (0, 1, 0)
                    m.poly("bus_led", [P(*k) for k in q], P(*n))


def body():
    m = Mesh()
    F = L - R                                        # the sides end where the corners begin
    for s in (1, -1):
        doors = DOORS if s == 1 else ()
        cuts = sorted([-F, F] + [a + v for a in AXLES for v in (-ARCH, ARCH)] + [v for d in doors for v in d])
        for a, b in zip(cuts, cuts[1:]):
            mid = (a + b) / 2
            if any(d[0] < mid < d[1] for d in doors):
                continue
            ax = next((x for x in AXLES if abs(mid - x) < ARCH - .01), None)
            if ax is None:
                side(m, "bus_green", s, a, b, LOW + .12, BELT - .1)
                side(m, "bus_black", s, a, b, LOW, LOW + .12)
                continue
            n = 18
            for i in range(n):                       # panel above the wheel arch
                t0, t1 = math.pi * i / n, math.pi * (i + 1) / n
                p0, p1 = (ax + ARCH * math.cos(t0), WHEEL + ARCH * math.sin(t0) * .9), (ax + ARCH * math.cos(t1), WHEEL + ARCH * math.sin(t1) * .9)
                top = BELT - .1
                quad(m, "bus_green", (p0[0], s * W, min(top, p0[1])), (p1[0], s * W, min(top, p1[1])), (p1[0], s * W, top), (p0[0], s * W, top), (0, s, 0))
                quad(m, "bus_black", (p0[0], s * W, p0[1]), (p1[0], s * W, p1[1]), (p1[0], s * (W - .45), p1[1]), (p0[0], s * (W - .45), p0[1]), (ax - (p0[0] + p1[0]) / 2, 0, WHEEL - (p0[1] + p1[1]) / 2))
            for v in (-ARCH, ARCH):
                side(m, "bus_black", s, ax + min(v, v * .985), ax + max(v, v * .985), LOW, WHEEL)
            quad(m, "bus_black", (ax - ARCH, s * (W - .45), LOW), (ax + ARCH, s * (W - .45), LOW), (ax + ARCH, s * (W - .45), BELT), (ax - ARCH, s * (W - .45), BELT), (0, s, 0))
        spans, at = [], -F
        for d in list(doors)[::-1]:
            spans.append((at, d[0]))
            at = d[1]
        spans.append((at, F))
        for a, b in spans:
            side(m, "bus_cream", s, a, b, BELT - .1, BELT)
            side(m, "bus_gold", s, a, b, BELT - .075, BELT - .045, .004)
            side(m, "bus_black", s, a, b, BELT, TOP)
            n = max(1, round((b - a) / 1.42))
            for i in range(n):
                u0, u1 = a + (b - a) * i / n + .035, a + (b - a) * (i + 1) / n - .035
                if u1 - u0 > .3:
                    side(m, "bus_glass", s, u0, u1, BELT + .05, TOP - .05, .006)
                    side(m, "bus_black", s, u0, u1, TOP - .42, TOP - .395, .009)
        for a, b in doors:
            z0 = LOW + .02
            quad(m, "bus_black", (a, s * (W - .06), z0), (b, s * (W - .06), z0), (b, s * (W - .06), TOP), (a, s * (W - .06), TOP), (0, s, 0))
            for f, nf in ((a, 1), (b, -1)):
                quad(m, "bus_black", (f, s * W, z0), (f, s * (W - .06), z0), (f, s * (W - .06), TOP), (f, s * W, TOP), (nf, 0, 0))
            quad(m, "bus_black", (a, s * W, z0), (b, s * W, z0), (b, s * (W - .06), z0), (a, s * (W - .06), z0), (0, 0, 1))
            c = (a + b) / 2
            for u0, u1 in ((a + .05, c - .02), (c + .02, b - .05)):
                r = s * (W - .05)
                for v0, v1 in ((z0 + .1, 1.0), (1.06, TOP - .1)):
                    quad(m, "bus_glass", (u0 + .05, r, v0), (u1 - .05, r, v0), (u1 - .05, r, v1), (u0 + .05, r, v1), (0, s, 0))
                h = u1 - .03 if u1 < c else u0 + .03
                block(m, "bus_gold", h - .014, h + .014, *sorted((s * (W - .045), s * (W - .015))), .95, 1.55)
            side(m, "bus_black", s, a, b, LOW - .02, z0)
        for f in (-5.2, -1.6, 1.9, 5.8):             # small side markers
            side(m, "bus_amber", s, f - .05, f + .05, BELT - .2, BELT - .165, .012)
    for e in (1, -1):
        p = end(e)
        around(m, "bus_black", p, LOW - .04, LOW + .27, .035)
        for z in (LOW - .04, LOW + .27):             # top and bottom of the bumper
            for i in range(len(p) - 1):
                (f0, r0), (f1, r1) = p[i], p[i + 1]
                k = 1.03
                quad(m, "bus_black", (f0, r0, z), (f1, r1, z), (f1 * 1.006, r1 * k, z), (f0 * 1.006, r0 * k, z), (0, 0, 1 if z > LOW else -1))
        around(m, "bus_green", p, LOW + .27, BELT - .1)
        around(m, "bus_cream", p, BELT - .1, BELT)
        around(m, "bus_gold", p, BELT - .075, BELT - .045, .004)
        n = len(p) - 1
        if e == 1:
            around(m, "bus_black", p, BELT, TOP)
            around(m, "", p, BELT + .05, TOP - .07, .006, lambda i, n: "bus_glass" if 2 <= i < n - 2 else "")
            quad(m, "bus_black", (L + .01, .02, BELT), (L + .01, -.02, BELT), (L + .01, -.02, TOP), (L + .01, .02, TOP), (1, 0, 0))
            for s in (1, -1):                        # wipers, lamps, mirrors
                quad(m, "bus_black", (L + .02, s * .08, BELT + .06), (L + .02, s * .1, BELT + .03), (L + .02, s * .78, BELT + .62), (L + .02, s * .76, BELT + .65), (1, 0, 0))
                block(m, "bus_black", L - .02, L + .015, *sorted((s * .62, s * 1.02)), .66, .9)
                disc(m, "bus_lamp", L + .02, s * .92, .78, .085, 1)
                disc(m, "bus_lamp", L + .02, s * .73, .78, .07, 1)
                block(m, "bus_amber", L - .01, L + .018, *sorted((s * .5, s * .59)), .7, .86)
                r = s * (W + .16)
                block(m, "bus_black", L - .05, L + .3, *sorted((s * (W - .12), s * (W - .08))), 2.4, 2.44)
                block(m, "bus_black", L + .25, L + .3, *sorted((s * (W - .12), r)), 2.4, 2.44)
                block(m, "bus_black", L + .2, L + .3, r - .12, r + .12, 1.92, 2.42)
                quad(m, "bus_mirror", (L + .195, r - .1, 1.95), (L + .195, r + .1, 1.95), (L + .195, r + .1, 2.39), (L + .195, r - .1, 2.39), (-1, 0, 0))
            quad(m, "bus_cream", (L + .038, .16, .4), (L + .038, -.16, .4), (L + .038, -.16, .55), (L + .038, .16, .55), (1, 0, 0))
        else:
            around(m, "bus_cream", p, BELT, TOP)
            quad(m, "bus_black", (-L - .008, .95, 1.2), (-L - .008, -.95, 1.2), (-L - .008, -.95, 1.75), (-L - .008, .95, 1.75), (-1, 0, 0))
            for i in range(9):
                block(m, "bus_black", -L - .03, -L - .004, -.9, .9, 1.235 + i * .056, 1.262 + i * .056)
            quad(m, "bus_glass", (-L - .008, .8, 1.9), (-L - .008, -.8, 1.9), (-L - .008, -.8, 2.4), (-L - .008, .8, 2.4), (-1, 0, 0))
            for s in (1, -1):
                for z, c in ((.8, "bus_red"), (.98, "bus_amber"), (1.3, "bus_red"), (2.44, "bus_red")):
                    disc(m, c, -L - .014, s * 1.02, z, .07 if z < 2 else .045, -1)
            quad(m, "bus_cream", (-L - .038, .16, .4), (-L - .038, -.16, .4), (-L - .038, -.16, .55), (-L - .038, .16, .55), (-1, 0, 0))
    # above the windows one closed ring, then a rounded edge into the roof
    ring = end(1) + end(-1)[::-1]
    ring.append(ring[0])
    around(m, "bus_cream", ring, TOP, ROOF - .2, 0, lambda i, n: "bus_black" if 1 <= i < len(end(1)) - 2 else "bus_cream")
    prev = [(f, r, ROOF - .2) for f, r in ring]
    for k in range(1, 6):
        t = math.pi / 2 * k / 5
        o, z = .22 * (1 - math.cos(t)), ROOF - .2 + .2 * math.sin(t)
        cur = [(f - math.copysign(min(o, abs(f)), f), r - math.copysign(min(o, abs(r)), r), z) for f, r in ring]
        for i in range(len(ring) - 1):
            a, b, c, d = prev[i], prev[i + 1], cur[i + 1], cur[i]
            n = (ring[i][0] + ring[i + 1][0], (ring[i][1] + ring[i + 1][1]) * 3, 2.0 * math.tan(min(1.45, t - .15)))
            flat = abs(ring[i][0] - ring[i + 1][0]) > 5      # a long side
            n = (0, ring[i][1], abs(ring[i][1]) * math.tan(min(1.45, t - .15))) if flat else (ring[i][0] / L * (1 if abs(ring[i][1]) < W - .02 else .3), ring[i][1] / W * (.1 if abs(ring[i][1] - ring[i + 1][1]) > 1 else .7), math.tan(min(1.45, t - .15)))
            m.poly("bus_cream", [P(*a), P(*b), P(*c)], P(*n))
            m.poly("bus_cream", [P(*a), P(*c), P(*d)], P(*n))
        prev = cur
    m.poly("bus_cream", [P(*q) for q in prev[:-1]], UP)
    block(m, "bus_cream", -5.1, -2.5, -.85, .85, ROOF - .01, ROOF + .2)       # cooling unit and hatches
    for i in range(3):
        block(m, "bus_black", -4.8 + i * .75, -4.3 + i * .75, -.3, .3, ROOF + .2, ROOF + .215)
    for f in (-.9, 2.9):
        block(m, "bus_cream", f - .35, f + .35, -.35, .35, ROOF - .01, ROOF + .05)
    text(m, "E2 SOUTH FERRY", L + .012, TOP + .08, .165, -1, "front")
    side(m, "bus_black", 1, 2.75, 4.35, TOP + .02, TOP + .26, .006)
    text(m, "E2 SOUTH FERRY", 3.55, TOP + .08, .115, 1, "side")
    quad(m, "bus_black", (-L + .1, W - .02, LOW), (L - .1, W - .02, LOW), (L - .1, -W + .02, LOW), (-L + .1, -W + .02, LOW), (0, 0, -1))
    return m


def wheel():
    """Turns about X. The rim faces both ways, so one wheel serves both sides."""
    m, n, w = Mesh(), 36, .15
    c = [(math.cos(2 * math.pi * i / n), math.sin(2 * math.pi * i / n)) for i in range(n + 1)]
    for (a, b), (d, e) in zip(c, c[1:]):
        o = (a + d, b + e)
        ring = lambda mat, x0, r0, x1, r1, nn: m.poly(mat, [(x0, a * r0, b * r0), (x0, d * r0, e * r0), (x1, d * r1, e * r1), (x1, a * r1, b * r1)], nn)
        ring("bus_tyre", -w + .02, WHEEL, w - .02, WHEEL, (0, *o))
        for s in (-1, 1):
            ring("bus_tyre", s * (w - .02), WHEEL, s * w, WHEEL - .03, (s, o[0], o[1]))
            ring("bus_tyre", s * w, WHEEL - .03, s * w, .31, (s, 0, 0))
            ring("bus_rim", s * w, .31, s * (w - .03), .285, (s, -o[0] * .3, -o[1] * .3))
            ring("bus_rim", s * (w - .03), .285, s * (w - .09), .16, (s, -o[0] * .1, -o[1] * .1))
            ring("bus_rim", s * (w - .09), .16, s * (w - .01), .1, (s, o[0] * .5, o[1] * .5))
            ring("bus_rim", s * (w - .01), .1, s * (w - .01), .0, (s, 0, 0))
    for s in (-1, 1):
        for i in range(8):                           # hand holes
            t = 2 * math.pi * (i + .5) / 8
            y, z, x = math.cos(t) * .225, math.sin(t) * .225, s * (w - .055)
            m.poly("bus_black", [(x, y + .032 * math.cos(q * math.pi / 5), z + .032 * math.sin(q * math.pi / 5)) for q in range(10)], (s, 0, 0))
    return m


def main():
    os.makedirs(OUT, exist_ok=True)
    b, w = body(), wheel()
    b.save(os.path.join(OUT, "SM_Bus_body.obj"))
    w.save(os.path.join(OUT, "SM_Bus_wheel.obj"))
    json.dump(dict(length=2 * L, wheels=[[a, -s * (W - .17), WHEEL, WHEEL] for a in AXLES for s in (1, -1)], slots=sorted(set(b.faces) | set(w.faces))), open(os.path.join(OUT, "bus.json"), "w"), indent=1)
    print("bus %d triangles, wheel %d" % (b.count, w.count))
    return b, w


if __name__ == "__main__":
    main()
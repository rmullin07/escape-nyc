"""Model the bicycles that people ride: SourceAssets/Bike/SM_Bike_<look>.obj, SM_Bike_wheel.obj, SM_Bike_crank.obj, bike.json.

    python -I make_bike.py

Forward is +Y, Z is up, the ground under the middle is 0,0. At rest the right pedal (-X) stands at the top.
"""
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from meshlib import Mesh
from plan_streets import box, tube

OUT = os.path.join(HERE, "..", "..", "SourceAssets", "Bike")
AXLE, R, BB, ARM, PEDAL = .52, .34, (-.06, .29), .17, .11      # wheels, crank centre (forward, up), crank length, pedal to the side
SADDLE, GRIP = (-.22, .92), (.36, 1.03, .27)
LOOKS = {"blue": ("bike_blue", False), "red": ("bike_red", False), "black": ("bike_black", True), "white": ("bike_white", True)}


def hoop(m, mat, y, z, r, t, x=0.0, n=28, k=6, a0=0.0, a1=2 * math.pi):
    p = [(x, y + r * math.cos(a0 + (a1 - a0) * i / n), z + r * math.sin(a0 + (a1 - a0) * i / n)) for i in range(n + 1)]
    for a, b in zip(p, p[1:]):
        tube(m, mat, a, b, t, t, k)


def body(paint, delivery):
    m = Mesh()
    rear, front, bb = (0, -AXLE, R), (0, AXLE, R), (0, *BB)
    seat, head, low = (0, -.19, .78), (0, .37, .86), (0, .40, .76)
    for a, b, t in ((bb, seat, .016), (bb, low, .019), (seat, head, .016), (head, low, .02)):
        tube(m, paint, a, b, t, t, 8)
    for s in (-1, 1):
        tube(m, paint, (s * .035, *rear[1:]), (s * .03, *BB), .009, .009, 6)
        tube(m, paint, (s * .035, *rear[1:]), (s * .012, *seat[1:]), .008, .008, 6)
        tube(m, paint, (s * .045, .42, .72), (s * .045, *front[1:]), .012, .009, 6)
        tube(m, "bike_grip", (s * .16, GRIP[0], GRIP[1]), (s * (GRIP[2] + .02), GRIP[0] - .03, GRIP[1]), .016, .016, 7)
    box(m, paint, -.05, .05, .405, .435, .71, .74)
    tube(m, "bike_metal", seat, (0, SADDLE[0], SADDLE[1] - .04), .012, .012, 7)
    tube(m, "bike_metal", head, (0, GRIP[0], GRIP[1]), .013, .013, 7)
    tube(m, "bike_metal", (-.17, GRIP[0], GRIP[1]), (.17, GRIP[0], GRIP[1]), .012, .012, 7)
    y, z = SADDLE
    m.poly("bike_grip", [(-.075, y - .13, z), (.075, y - .13, z), (.03, y + .03, z), (.018, y + .14, z - .005), (-.018, y + .14, z - .005), (-.03, y + .03, z)], (0, 0, 1))
    m.poly("bike_grip", [(-.075, y - .13, z - .045), (.075, y - .13, z - .045), (.03, y + .03, z - .04), (.018, y + .14, z - .035), (-.018, y + .14, z - .035), (-.03, y + .03, z - .04)], (0, 0, -1))
    q = [(-.075, y - .13), (.075, y - .13), (.03, y + .03), (.018, y + .14), (-.018, y + .14), (-.03, y + .03)]
    for a, b in zip(q, q[1:] + q[:1]):
        m.poly("bike_grip", [(*a, z - .04), (*b, z - .04), (*b, z), (*a, z)], (b[1] - a[1], a[0] - b[0], 0))
    for a, b in (((-.045, -AXLE, R + .035), (-.045, BB[0], BB[1] + .09)), ((-.045, -AXLE, R - .035), (-.045, BB[0], BB[1] - .09))):
        tube(m, "bike_grip", a, b, .005, .005, 4)         # chain
    hoop(m, "bike_grip", -AXLE, R, .37, .012, 0, 10, 5, math.radians(60), math.radians(175))
    hoop(m, "bike_grip", AXLE, R, .37, .012, 0, 8, 5, math.radians(50), math.radians(150))
    box(m, "bike_red_light", -.02, .02, -.31, -.29, .72, .76)
    box(m, "bike_lamp", -.02, .02, .40, .44, .95, .99)
    if delivery:
        for s in (-1, 1):
            tube(m, "bike_metal", (s * .06, -AXLE, R), (s * .1, -.5, .77), .006, .006, 5)
        box(m, "bike_metal", -.12, .12, -.78, -.33, .765, .785)
        box(m, "bike_bag", -.21, .21, -.80, -.39, .785, 1.19)
        box(m, "bike_grip", -.215, .215, -.805, -.385, 1.13, 1.15)
        box(m, "bike_strip", -.212, .212, -.803, -.387, .93, .955)
    return m


def wheel():
    """Turns about X."""
    m = Mesh()
    hoop(m, "bike_tyre", 0, 0, .322, .018)
    hoop(m, "bike_metal", 0, 0, .3, .009, 0, 28, 4)
    tube(m, "bike_metal", (-.035, 0, 0), (.035, 0, 0), .018, .018, 8)
    for i in range(16):
        a = 2 * math.pi * i / 16
        tube(m, "bike_metal", ((-1) ** i * .025, .015 * math.cos(a), .015 * math.sin(a)), (0, .3 * math.cos(a), .3 * math.sin(a)), .0014, .0014, 3)
    return m


def crank():
    m = Mesh()
    hoop(m, "bike_metal", 0, 0, .09, .005, -.045, 20, 4)
    for i in range(5):
        a = 2 * math.pi * i / 5
        tube(m, "bike_metal", (-.045, 0, 0), (-.045, .09 * math.cos(a), .09 * math.sin(a)), .006, .006, 4)
    for s, e in ((-1, 1), (1, -1)):
        tube(m, "bike_metal", (s * .06, 0, 0), (s * .065, 0, e * ARM), .011, .008, 6)
        box(m, "bike_grip", *sorted((s * .07, s * .155)), -.04, .04, e * ARM - .01, e * ARM + .01)
    tube(m, "bike_metal", (-.06, 0, 0), (.06, 0, 0), .014, .014, 7)
    return m


def main():
    os.makedirs(OUT, exist_ok=True)
    parts = {k: body(*v) for k, v in LOOKS.items()}
    parts.update(wheel=wheel(), crank=crank())
    for k, m in parts.items():
        m.save(os.path.join(OUT, "SM_Bike_%s.obj" % k))
    json.dump(dict(looks=list(LOOKS), wheels=[[AXLE, 0, R, R], [-AXLE, 0, R, R], [BB[0], 0, BB[1], R]], bb=BB, arm=ARM, pedal=PEDAL, grip=GRIP, saddle=SADDLE, gear=2.7), open(os.path.join(OUT, "bike.json"), "w"), indent=1)
    print({k: m.count for k, m in parts.items()})
    return parts


if __name__ == "__main__":
    main()
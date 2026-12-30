"""Cut the wheels out of the single-mesh cars so they can spin and steer.

    python -I split_cars.py

Reads SourceAssets/cars/*.glb, writes SourceAssets/cars/split/<name>_body.glb and
<name>_wheel<0-3>.glb in real metres (wheels centred on their axle) and split/wheels.json.
Wheels: 0 front left, 1 front right, 2 back left, 3 back right.
"""
import collections
import glob
import json
import math
import os
import struct

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "..", "..", "SourceAssets", "cars")
OUT = os.path.join(SRC, "split")
FMT = {5120: ("b", 1), 5121: ("B", 1), 5122: ("h", 2), 5123: ("H", 2), 5125: ("I", 4), 5126: ("f", 4)}
NUM = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}
# length, width, height in metres, the same as car_import.py
SIZE = {"hatchback": (4.2, 1.78, 1.48), "suv": (4.75, 1.92, 1.74), "van": (5.7, 2.03, 2.35), "taxi": (4.9, 1.86, 1.66), "sedan": (4.8, 1.84, 1.46)}


def read(path):
    b = open(path, "rb").read()
    n = struct.unpack_from("<I", b, 12)[0]
    g, off = json.loads(b[20:20 + n]), 28 + n

    def acc(i):
        a = g["accessors"][i]
        v, k, (c, z) = g["bufferViews"][a["bufferView"]], NUM[a["type"]], FMT[a["componentType"]]
        o, st = off + v.get("byteOffset", 0) + a.get("byteOffset", 0), v.get("byteStride", 0) or z * k
        return [struct.unpack_from("<%d%s" % (k, c), b, o + st * j) for j in range(a["count"])]
    P, N, U, T = [], [], [], []
    for m in g["meshes"]:
        for p in m["primitives"]:
            c, at = len(P), p["attributes"]
            P += acc(at["POSITION"])
            N += acc(at["NORMAL"])
            U += acc(at["TEXCOORD_0"])
            i = [q[0] + c for q in acc(p["indices"])]
            T += [i[k:k + 3] for k in range(0, len(i), 3)]
    return P, N, U, T


def write(path, P, N, U, tris):
    ids, order = {}, []
    idx = []
    for t in tris:
        for v in t:
            if v not in ids:
                ids[v] = len(order)
                order.append(v)
            idx.append(ids[v])
    lo, hi = [min(P[v][k] for v in order) for k in range(3)], [max(P[v][k] for v in order) for k in range(3)]
    data = [b"".join(struct.pack("<3f", *P[v]) for v in order), b"".join(struct.pack("<3f", *N[v]) for v in order),
            b"".join(struct.pack("<2f", *U[v]) for v in order), struct.pack("<%dI" % len(idx), *idx)]
    views, o = [], 0
    for d in data:
        views.append(dict(buffer=0, byteOffset=o, byteLength=len(d)))
        o += len(d)
    n = len(order)
    g = dict(asset=dict(version="2.0"), scene=0, scenes=[dict(nodes=[0])], nodes=[dict(mesh=0)],
             meshes=[dict(primitives=[dict(attributes=dict(POSITION=0, NORMAL=1, TEXCOORD_0=2), indices=3)])], buffers=[dict(byteLength=o)], bufferViews=views,
             accessors=[dict(bufferView=0, componentType=5126, count=n, type="VEC3", min=lo, max=hi), dict(bufferView=1, componentType=5126, count=n, type="VEC3"),
                        dict(bufferView=2, componentType=5126, count=n, type="VEC2"), dict(bufferView=3, componentType=5125, count=len(idx), type="SCALAR")])
    j = json.dumps(g).encode()
    j += b" " * (-len(j) % 4)
    body = b"".join(data)
    with open(path, "wb") as f:
        f.write(struct.pack("<4sII", b"glTF", 2, 28 + len(j) + len(body)) + struct.pack("<I4s", len(j), b"JSON") + j + struct.pack("<I4s", len(body), b"BIN\0") + body)


def pieces(P, T):
    ids, w = {}, []
    for p in P:
        w.append(ids.setdefault(tuple(round(v * 8000) for v in p), len(ids)))
    par = list(range(len(ids)))

    def find(x):
        while par[x] != x:
            par[x] = par[par[x]]
            x = par[x]
        return x
    for t in T:
        a = find(w[t[0]])
        for v in t[1:]:
            par[find(w[v])] = a
    out = collections.defaultdict(list)
    for t in T:
        out[find(w[t[0]])].append(t)
    return list(out.values())


os.makedirs(OUT, exist_ok=True)
info = {}
for f in sorted(glob.glob(os.path.join(SRC, "*.glb"))):
    name = os.path.splitext(os.path.basename(f))[0].replace("-", "_")
    P, N, U, T = read(f)
    lo, hi = [min(p[k] for p in P) for k in range(3)], [max(p[k] for p in P) for k in range(3)]
    L, W, H = next(v for k, v in SIZE.items() if k in name)
    k = (W / (hi[0] - lo[0]), H / (hi[1] - lo[1]), L / (hi[2] - lo[2]))
    mid = (lo[0] + hi[0]) / 2, (lo[2] + hi[2]) / 2
    P = [((p[0] - mid[0]) * k[0], (p[1] - lo[1]) * k[1], (p[2] - mid[1]) * k[2]) for p in P]
    n2 = []
    for n in N:
        n = [a / b for a, b in zip(n, k)]
        d = math.sqrt(sum(a * a for a in n)) or 1
        n2.append([a / d for a in n])
    N = n2
    # wheels that are pieces of their own
    found = {}
    for q in pieces(P, T):
        vs = [P[v] for t in q for v in t]
        a, b = [min(p[i] for p in vs) for i in range(3)], [max(p[i] for p in vs) for i in range(3)]
        c, s = [(u + v) / 2 for u, v in zip(a, b)], [v - u for u, v in zip(a, b)]
        if len(q) > 500 and s[0] < .45 and .5 < s[1] < .95 and .5 < s[2] < .95 and a[1] < .06:
            found[(c[2] < 0, c[0] < 0)] = dict(c=c, r=(s[1] + s[2]) / 4, ry=s[1] / 2, rz=s[2] / 2, x=(a[0], b[0]), tris=q)
    whole = len(found)
    for back in (True, False):
        for left in (True, False):
            if (back, left) in found:
                continue
            twin = found.get((back, not left)) or found.get((not back, left)) or found.get((not back, not left))
            # where this wheel stands: vertices on the ground at this corner
            g = [p for p in P if p[1] < .025 and (p[2] < 0) == back and (p[0] < 0) == left and abs(p[2]) > L * .2]
            cz = (min(p[2] for p in g) + max(p[2] for p in g)) / 2 if g else (-1 if back else 1) * L * .3
            if (back, not left) in found:
                cz = found[(back, not left)]["c"][2]
            if twin:
                ry, rz, half = twin["ry"], twin["rz"], (twin["x"][1] - twin["x"][0]) / 2
            else:
                ry = rz = .335
                half = .13
            side = [p for p in P if (p[0] < 0) == left and math.hypot((p[1] - ry) / ry, (p[2] - cz) / rz) < .95]
            edge = max((abs(p[0]) for p in side), default=W / 2 - .05)
            x = (-edge, -edge + 2 * half) if left else (edge - 2 * half, edge)
            inn = lambda p: x[0] - .02 <= p[0] <= x[1] + .02 and math.hypot((p[1] - ry) / ry, (p[2] - cz) / rz) < 1.015
            found[(back, left)] = dict(c=[(x[0] + x[1]) / 2, ry, cz], r=(ry + rz) / 2, ry=ry, rz=rz, x=x, tris=[t for t in T if all(inn(P[v]) for v in t)])
    used, wheels = set(), []
    for i, key in enumerate(((False, True), (False, False), (True, True), (True, False))):
        w = found[key]
        used |= {tuple(t) for t in w["tris"]}
        c, r = w["c"], w["r"]
        Q = {v: ((P[v][0] - c[0]), (P[v][1] - c[1]) * r / w["ry"], (P[v][2] - c[2]) * r / w["rz"]) for t in w["tris"] for v in t}
        write(os.path.join(OUT, "%s_wheel%d.glb" % (name, i)), Q, N, U, w["tris"])
        wheels.append([round(v, 4) for v in (c[2], c[0], c[1], r)] + [len(w["tris"])])
    write(os.path.join(OUT, name + "_body.glb"), P, N, U, [t for t in T if tuple(t) not in used])
    info[name] = dict(length=L, wheels=wheels)
    print("%-24s %d of 4 wheels were separate | [ahead, side, up, radius, triangles] %s" % (name, whole, wheels))
json.dump(info, open(os.path.join(OUT, "wheels.json"), "w"), indent=1)

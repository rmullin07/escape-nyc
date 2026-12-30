"""Rough CPU preview of the generated meshes, for checking geometry only (flat colours).
Back faces are culled, so inside-out walls show up as holes.
Usage: preview.py out.png camx camy camz lookx looky lookz fov   (metres, block axes)"""
import glob
import math
import os
import struct
import sys
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
GEN = os.path.join(HERE, "..", "SourceAssets", "Generated")
COL = dict(brick_red=(142, 74, 58), brick_red2=(158, 92, 70), brick_brown=(112, 84, 68), brick_yellow=(190, 164, 120),
           brick_painted=(176, 170, 160), brownstone=(120, 82, 66), plaster=(170, 166, 158), stone=(190, 184, 170),
           painttrim=(214, 208, 196), cornice=(92, 100, 88), frame=(50, 50, 52), glass=(70, 96, 118), door=(60, 40, 30),
           metal=(40, 42, 46), sign=(60, 90, 70), shoptrim=(70, 74, 80), roof=(90, 90, 92), asphalt=(66, 66, 68),
           sidewalk=(150, 148, 142), curb=(168, 166, 160), paint=(230, 230, 225))
W, H = 1000, 560
out, a = sys.argv[1], [float(v) for v in sys.argv[2:9]]
cam, look, fov = a[:3], a[3:6], a[6]
sun = (0.35, 0.55, 0.76)


def unit(v):
    n = math.sqrt(sum(c * c for c in v))
    return [c / n for c in v]


fw = unit([look[i] - cam[i] for i in range(3)])
rt = unit([-fw[1], fw[0], 0])          # Unreal-style left-handed: right of +X is +Y
up = [fw[1] * rt[2] - fw[2] * rt[1], fw[2] * rt[0] - fw[0] * rt[2], fw[0] * rt[1] - fw[1] * rt[0]]
if up[2] < 0:
    up = [-c for c in up]
foc = W / 2 / math.tan(math.radians(fov) / 2)
zb = [0.0] * (W * H)
px = bytearray((176, 200, 224) * (W * H))
for path in glob.glob(os.path.join(GEN, "*.obj")):
    v, n, mat = [], [], None
    for line in open(path):
        k = line.split()
        if k[0] == "v":
            v.append((float(k[1]) / 100, -float(k[2]) / 100, float(k[3]) / 100))
        elif k[0] == "vn":
            n = (float(k[1]), -float(k[2]), float(k[3]))
        elif k[0] == "usemtl":
            mat = k[1]
        elif k[0] == "f":
            P = [v[int(q.split("/")[0]) - 1] for q in k[1:]]
            # facing is taken from winding, not the stored normal, to catch flips
            e1, e2 = [P[1][i] - P[0][i] for i in range(3)], [P[2][i] - P[0][i] for i in range(3)]
            g = (e1[1] * e2[2] - e1[2] * e2[1], e1[2] * e2[0] - e1[0] * e2[2], e1[0] * e2[1] - e1[1] * e2[0])
            if sum(-g[i] * (cam[i] - P[0][i]) for i in range(3)) <= 0:
                continue
            C = []
            for p in P:
                d = [p[i] - cam[i] for i in range(3)]
                C.append([sum(d[i] * b[i] for i in range(3)) for b in (rt, up, fw)])
            Q = []
            for i in range(len(C)):
                s, t = C[i - 1], C[i]
                if (s[2] > 0.1) != (t[2] > 0.1):
                    r = (0.1 - s[2]) / (t[2] - s[2])
                    Q.append([s[j] + r * (t[j] - s[j]) for j in range(3)])
                if t[2] > 0.1:
                    Q.append(t)
            if len(Q) < 3:
                continue
            S = [(W / 2 + foc * c[0] / c[2], H / 2 - foc * c[1] / c[2], 1 / c[2]) for c in Q]
            lit = 0.5 + 0.5 * max(0.0, sum(n[i] * sun[i] for i in range(3)))
            c = [int(x * lit) for x in COL.get(mat, (255, 0, 255))]
            for i in range(1, len(S) - 1):
                A, B, D = S[0], S[i], S[i + 1]
                det = (B[0] - A[0]) * (D[1] - A[1]) - (D[0] - A[0]) * (B[1] - A[1])
                if abs(det) < 1e-6:
                    continue
                dzx = ((B[2] - A[2]) * (D[1] - A[1]) - (D[2] - A[2]) * (B[1] - A[1])) / det
                dzy = ((D[2] - A[2]) * (B[0] - A[0]) - (B[2] - A[2]) * (D[0] - A[0])) / det
                E = ((A, B), (B, D), (D, A))
                for y in range(max(0, math.ceil(min(A[1], B[1], D[1]) - .5)), min(H, math.ceil(max(A[1], B[1], D[1]) - .5))):
                    yc, xs = y + .5, []
                    for s, t in E:
                        if (s[1] <= yc) != (t[1] <= yc):
                            xs.append(s[0] + (yc - s[1]) * (t[0] - s[0]) / (t[1] - s[1]))
                    if len(xs) < 2:
                        continue
                    for x in range(max(0, math.ceil(min(xs) - .5)), min(W, math.ceil(max(xs) - .5))):
                        z = A[2] + (x + .5 - A[0]) * dzx + (yc - A[1]) * dzy
                        o = y * W + x
                        if z > zb[o]:
                            zb[o] = z
                            px[o * 3:o * 3 + 3] = bytes(c)


def chunk(t, d):
    return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d))


raw = b"".join(b"\0" + bytes(px[y * W * 3:(y + 1) * W * 3]) for y in range(H))
with open(out, "wb") as f:
    f.write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))
print("wrote", out)

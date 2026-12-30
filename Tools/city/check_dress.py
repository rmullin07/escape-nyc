"""Check the generated pieces: every face must be wound to match its normal, or the game does not draw it from the front.

    python -I check_dress.py       ends with an error if a face is inside out
"""
import glob
import os
import sys

SRC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "SourceAssets")
bad = faces = 0
for p in sorted(glob.glob(os.path.join(SRC, "Dress", "*.obj"))):
    v, n, mat, wrong = [], [], "", {}
    for l in open(p, encoding="ascii"):
        w = l.split()
        if not w:
            continue
        if w[0] == "v":
            v.append([float(q) for q in w[1:4]])
        elif w[0] == "vn":
            n.append([float(q) for q in w[1:4]])
        elif w[0] == "usemtl":
            mat = w[1]
        elif w[0] == "f":
            ids = [q.split("/") for q in w[1:]]
            pts, m, c = [v[int(q[0]) - 1] for q in ids], n[int(ids[0][2]) - 1], [0, 0, 0]
            for a, b in zip(pts[1:], pts[2:]):
                e, f = [a[k] - pts[0][k] for k in range(3)], [b[k] - pts[0][k] for k in range(3)]
                c = [c[0] + e[1] * f[2] - e[2] * f[1], c[1] + e[2] * f[0] - e[0] * f[2], c[2] + e[0] * f[1] - e[1] * f[0]]
            faces += 1
            if sum(c[k] * m[k] for k in range(3)) < 0:
                wrong[mat] = wrong.get(mat, 0) + 1
    if wrong:
        bad += sum(wrong.values())
        print(os.path.basename(p), wrong)
print("%d faces, %d inside out" % (faces, bad))
sys.exit(1 if bad else 0)
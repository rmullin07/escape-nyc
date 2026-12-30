"""Fixed eye-level spots for before and after pictures. Writes Saved/spots.txt: name|x y z pitch yaw roll in centimetres.

    python -I plan_spots.py
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import plan_area as P

EYE = 1.68
#        name             x      y     yaw  pitch
SPOTS = (("st_marks_east", 34, 6.2, -4, 2), ("st_marks_shops", 62, -5.6, 62, 4), ("second_ave_south", -4.5, 14, 84, 3), ("second_ave_shops", 12, -96, 158, 4),
         ("st_marks_stoops", 150, 6.0, -38, 5), ("second_ave_north", 21, 150, -97, 3))
a = P.Area("east_village")
with open(os.path.join(HERE, "..", "..", "Saved", "spots.txt"), "w") as f:
    for n, x, y, yaw, pitch in SPOTS:
        z = a.ground.at(x, y) - a.z0 + .15 + EYE
        f.write("%s|%d %d %d %d %d 0\n" % (n, x * 100, y * 100, z * 100, pitch, yaw))
print(open(os.path.join(HERE, "..", "..", "Saved", "spots.txt")).read())
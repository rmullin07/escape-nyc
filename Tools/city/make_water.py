"""One mesh for the rivers: 256 m tiles everywhere except well inside Manhattan. Writes SourceAssets/City/SM_Water.obj.

    python -I make_water.py <any finished area>
"""
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import plan_area as P
from make_ground import SEA, UP
from meshlib import Mesh
from shore import Shore

SIZE, REACH = 256, 6000


def main():
    a = P.Area(sys.argv[1])
    s, m, n = Shore(a), Mesh(), 0
    big = max(s.islands, key=lambda q: abs(P.area(q[0])))[1]
    for i in range(math.floor((big[0] - REACH) / SIZE), math.ceil((big[2] + REACH) / SIZE)):
        for j in range(math.floor((big[1] - REACH) / SIZE), math.ceil((big[3] + REACH) / SIZE)):
            if s.touches(i, j, SIZE) == "land":
                continue
            x, y = i * SIZE, j * SIZE
            m.poly("water", [(x, y, SEA), (x + SIZE, y, SEA), (x + SIZE, y + SIZE, SEA), (x, y + SIZE, SEA)], UP)
            n += 1
    m.save(os.path.join(HERE, "..", "..", "SourceAssets", "City", "SM_Water.obj"))
    print("water tiles", n)


main()

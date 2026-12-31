"""Watch the planned crowd round one corner on paper and count how often somebody goes through somebody.

    python -I watch_crowd.py <busy.json> [x y] [seconds] [--steer]

--steer adds the rule of the game (Content/Python/city/avoid.py): look ahead, step aside, slow down, wait.
Positions are looked at four times a second within 60 m (ten times with --steer); closer than 40 cm counts as going through.
"""
import bisect
import collections
import json
import math
import sys


def path(p, closed=True):
    q, c = p + [p[0]] if closed else p, [0]
    for u, v in zip(q, q[1:]):
        c.append(c[-1] + math.dist(u[:2], v[:2]))
    return q, c


def at(pc, s, wrap=True):
    q, c = pc
    s = s % c[-1] if wrap else min(max(s, 0), c[-1] - .01)
    i = min(len(q) - 2, bisect.bisect_right(c, s) - 1)
    f, w = (s - c[i]) / max(1e-6, c[i + 1] - c[i]), max(1e-6, c[i + 1] - c[i])
    return q[i][0] + (q[i + 1][0] - q[i][0]) * f, q[i][1] + (q[i + 1][1] - q[i][1]) * f, (q[i + 1][0] - q[i][0]) / w, (q[i + 1][1] - q[i][1]) / w


class Body:
    def __init__(self, kind, place, wide=0.0, side=0.0):
        self.kind, self.place, self.wide, self.side = kind, place, wide, side
        self.shift = self.goal = self.held = self.brake = self.lag = self.till = self.slide = 0.0


LOOK, ROOM, STOP, SLOW, SPRING = 6.0, .78, .7, 2.4, 3.4      # metres; the spring says how quickly a step aside is taken


def main():
    global LOOK, ROOM, STOP, SLOW, SPRING
    for v in sys.argv:
        if v.startswith("--set="):
            LOOK, ROOM, STOP, SLOW, SPRING = map(float, v[6:].split(","))
    arg = [v for v in sys.argv[1:] if not v.startswith("--")]
    b, steer = json.load(open(arg[0])), "--steer" in sys.argv
    ox, oy = (float(arg[1]), float(arg[2])) if len(arg) > 2 else (0, 0)
    T, dt, R = float(arg[3]) if len(arg) > 3 else 300, .1 if steer else .25, 60
    close = lambda p: any(math.hypot(q[0] - ox, q[1] - oy) < R + 130 for q in p)
    loops, all_ = [path(r["points"]) if close(r["points"]) else None for r in b["routes"]], []
    for w in b["walkers"]:
        l = loops[w[0]]
        if l:
            kind, side = (w[4], w[5]) if len(w) > 4 else ("one", 0)
            all_.append(Body(kind, (lambda t, l=l, s=w[1] * l[1][-1], v=w[2]: at(l, s + v * t)), .31 if kind == "two" else 0, side))
    for r in b["crossers"]:
        if math.hypot(r["at"][0] - ox, r["at"][1] - oy) < R + 130:
            l, legs, off = path(r["points"], False), r["legs"], (r["late"] * 90 - r["go"]) % r["period"]

            def place(t, l=l, legs=legs, off=off, per=r["period"], when=[q[0] for q in r["legs"]]):
                u = (t + off) % per
                j = max(0, bisect.bisect_right(when, u) - 1)
                return at(l, legs[j][1] if j >= len(legs) - 1 else legs[j][1] + (legs[j + 1][1] - legs[j][1]) * (u - legs[j][0]) / max(.01, legs[j + 1][0] - legs[j][0]), False)
            all_.append(Body("cross", place))
    stand = [(q[0], q[1]) for q in b.get("standing", []) if len(q) < 5 or q[4] < .9] + [(q[0], q[1]) for g in b.get("groups", []) for q in g["folk"]]
    stand = [q for q in stand if math.hypot(q[0] - ox, q[1] - oy) < R + 5]
    met, pairs, inside, moving, waits = collections.Counter(), collections.Counter(), set(), 0, 0
    for k in range(int(T / dt)):
        t, pts = k * dt, []
        for i, m in enumerate(all_):
            x, y, tx, ty = m.place(t - m.lag)
            if math.hypot(x - ox, y - oy) > R + 8:
                continue
            o = m.side + m.shift
            x, y = x - ty * o, y + tx * o            # sideways is to the right in the game, whose Y points the other way round
            m.at = (x, y, tx, ty)
            moving += math.hypot(x - ox, y - oy) < R
            waits += m.held > .5
            for e in ((-m.wide, m.wide) if m.wide else (0,)):
                pts.append((x - ty * e, y + tx * e, i, m.kind))
        pts += [(x, y, -1 - i, "stand") for i, (x, y) in enumerate(stand)]
        g = collections.defaultdict(list)
        for p in pts:
            g[(math.floor(p[0]), math.floor(p[1]))].append(p)
        now = set()
        for p in pts:
            if math.hypot(p[0] - ox, p[1] - oy) > R:
                continue
            for u in (-1, 0, 1):
                for v in (-1, 0, 1):
                    for q in g.get((math.floor(p[0]) + u, math.floor(p[1]) + v), ()):
                        if p[2] > q[2] and math.hypot(p[0] - q[0], p[1] - q[1]) < .4 and p[2] >= 0:
                            now.add((p[2], q[2], p[3], q[3]))
        for e in now - inside:
            met[" + ".join(sorted(e[2:]))] += 1
            pairs[e] += 1
        inside = now
        if steer:
            for i, m in enumerate(all_):
                if not hasattr(m, "at"):
                    continue
                if (k + i) % 2 == 0:                 # looks five times a second
                    x, y, tx, ty = m.at
                    best = None
                    for u in range(-5, 6):
                        for v in range(-5, 6):
                            for q in g.get((math.floor(x) + u, math.floor(y) + v), ()):
                                if q[2] == i:
                                    continue
                                a, s = (q[0] - x) * tx + (q[1] - y) * ty, -(q[0] - x) * ty + (q[1] - y) * tx
                                touch = math.hypot(a, s) < .52 + m.wide              # shoulder to shoulder: that one comes first
                                if (touch or .05 < a < LOOK and abs(s) < .56 + m.wide) and (best is None or (not touch, a) < best[2]):
                                    best = (a, s, (not touch, a))
                    if best:
                        a, s, _ = best
                        want = m.shift + (-1 if s >= 0 else 1) * (ROOM + m.wide - abs(s))
                        m.goal, m.till = max(-1.3, min(1.3, want)), t + 1.2
                        over = min(1, max(0, (ROOM + m.wide - abs(s)) / .45))         # someone already clear to the side slows nobody down
                        m.brake = 0 if a < .12 else over * (1 - min(1, max(0, (a - STOP) / (SLOW - STOP))))
                    else:
                        m.brake = 0
                        if t > m.till and m.goal:
                            m.goal = 0
                pull = SPRING ** 2 * (m.goal - m.shift) - 2 * SPRING * m.slide
                m.slide = max(-1.0, min(1.0, m.slide + pull * dt))
                m.shift += m.slide * dt
                m.held += (m.brake - m.held) * min(1, 4.5 * dt)
                m.lag += m.held * dt
    print("moving within %d m: %.0f | someone went through someone %d times in %.0f s | %s%s" % (R, moving * dt / T, sum(met.values()), T, "%d different pairs, most often %s, %s" % (len(pairs), pairs.most_common(3), dict(met.most_common(12))), " | waiting %.1f%%" % (100 * waits * dt / T / max(1, moving * dt / T)) if steer else ""))


main()

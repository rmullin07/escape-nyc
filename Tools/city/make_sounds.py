"""Make the sounds of the city from nothing: no recordings, so no licences. Loops at 32 kHz, 16 bit.

    python -I make_sounds.py       -> SourceAssets/Sounds/*.wav

street: traffic wash with tyres, far horns and a low rumble    siren: a wailing siren some blocks away     heli: rotor and turbine
fire: crackle over a low roar      wind: an empty street       engine: an idling petrol engine, pitched up with speed in the game      horn: a car horn, once
"""
import array
import math
import os
import random
import wave

OUT, SR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "SourceAssets", "Sounds"), 32000
TAU = 2 * math.pi


def noise(n, seed):
    r = random.Random(seed)
    return [r.random() * 2 - 1 for _ in range(n)]


def low(x, hz):
    a, y, out = 1 - math.exp(-TAU * hz / SR), 0.0, []
    for v in x:
        y += a * (v - y)
        out.append(y)
    return out


def high(x, hz):
    return [v - w for v, w in zip(x, low(x, hz))]


def band(x, lo, hi):
    return low(low(high(x, lo), hi), hi)


def loop(x, fade):
    """Blend the tail into the head, so the end meets the start."""
    n = int(fade * SR)
    m = len(x) - n
    return [x[i] * math.sin(i / n * math.pi / 2) + x[m + i] * math.cos(i / n * math.pi / 2) if i < n else x[i] for i in range(m)]


def room(x, taps):
    out = x[:]
    for t, g in taps:
        d = int(t * SR)
        for i in range(d, len(x)):
            out[i] += x[i - d] * g
    return out


def swell(n, seed, slow, lo, hi):
    """A slow wandering loudness between lo and hi."""
    r = random.Random(seed)
    k = int(n / (slow * SR)) + 3
    p = [r.random() for _ in range(k)]
    out, step = [], slow * SR
    for i in range(n):
        q = i / step
        j, f = int(q), q % 1
        f = f * f * (3 - 2 * f)
        out.append(lo + (hi - lo) * (p[j] * (1 - f) + p[j + 1] * f))
    return out


def save(name, chans, peak):
    m = max(max(abs(v) for v in c) for c in chans) or 1
    a = array.array("h", (int(max(-1, min(1, c[i] / m * peak)) * 32767) for i in range(len(chans[0])) for c in chans))
    with wave.open(os.path.join(OUT, name + ".wav"), "wb") as w:
        w.setnchannels(len(chans))
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(a.tobytes())
    print(name, "%.1f s" % (len(chans[0]) / SR), len(chans), "channels")


def horn(n, at, hz, length, gain):
    out = [0.0] * n
    for i in range(int(length * SR)):
        j = int(at * SR) + i
        if j < n:
            e = min(1, i / 600) * min(1, (length * SR - i) / 2500)
            t = i / SR
            out[j] = gain * e * sum(math.sin(TAU * f * k * t) / k for f in (hz, hz * 1.26) for k in (1, 2, 3, 5)) / 3
    return out


def street(seed):
    n = 34 * SR
    rumble = low(low(noise(n, seed), 90), 140)
    wash, w = band(noise(n, seed + 1), 250, 1100), swell(n, seed + 2, 2.6, .25, 1.0)
    hiss, h = band(noise(n, seed + 3), 1500, 4200), swell(n, seed + 4, 1.7, .0, .55)
    x = [r * 5.5 + a * b * 1.2 + c * d * .5 for r, a, b, c, d in zip(rumble, wash, w, hiss, h)]
    r = random.Random(seed + 9)
    for _ in range(5):
        q = low(horn(n, r.uniform(2, 29), r.choice((311, 349, 392, 415)), r.choice((.18, .25, .5, .9)), 1), 900)
        g = r.uniform(.05, .16)
        x = [u + v * g for u, v in zip(x, room(q, ((.09, .4), (.21, .28), (.37, .16))))]
    return loop(x, 2.5)


def siren():
    n, p, out = 14 * SR, 0.0, []
    for i in range(n):
        t = i / SR
        f = 560 + 760 * (.5 - .5 * math.cos(TAU * t / 3.5)) ** .8 if t % 14 < 10.5 else 560 + 760 * (.5 - .5 * math.cos(TAU * t / .36))
        p += TAU * f / SR
        out.append((math.sin(p) + .45 * math.sin(2 * p) + .3 * math.sin(3 * p)) * (.65 + .35 * math.sin(TAU * t / 9)))
    return loop(room(low(low(out, 1300), 1800), ((.13, .45), (.29, .35), (.47, .25), (.71, .15))), .5)


def heli():
    n = 10 * SR
    a, b, out = low(low(noise(n, 5), 220), 300), band(noise(n, 6), 500, 1800), []
    for i in range(n):
        t = i / SR
        ph = t * 12.8 % 1
        thump = math.exp(-ph * 9) * math.sin(TAU * 62 * ph / 12.8 * 1.3)
        out.append(thump * 1.4 + a[i] * 5 * (.35 + .9 * math.exp(-ph * 5)) + b[i] * .5 * (.4 + .6 * math.exp(-ph * 6)) + .03 * math.sin(TAU * 1130 * t))
    return loop(low(out, 2600), .625)


def fire():
    n, r = 12 * SR, random.Random(3)
    a, s = low(low(noise(n, 12), 260), 420), swell(n, 13, .45, .4, 1)
    x = [u * v * 4 for u, v in zip(a, s)]
    pops = [0.0] * n
    for _ in range(330):
        i, g, d = r.randrange(n - 4000), r.random() ** 3, r.uniform(60, 700)
        for k in range(int(d * 5)):
            pops[i + k] += g * math.exp(-k / d) * (r.random() * 2 - 1)
    return loop([u + v * .9 for u, v in zip(x, high(pops, 700))], .8)


def wind():
    n = 26 * SR
    a, s = band(noise(n, 21), 160, 520), swell(n, 22, 3.4, .12, 1)
    b, q = band(noise(n, 23), 700, 1000), swell(n, 24, 2.9, 0, .5)
    return loop([u * v + w * z * .5 for u, v, w, z in zip(a, s, b, q)], 3)


def engine():
    """Four cylinders at 27 firings a second: every loop holds whole cycles."""
    n, r = 4 * SR, random.Random(8)
    g = [r.uniform(.82, 1.12) for _ in range(4)]
    a, out = band(noise(n + SR, 31), 300, 1400), []
    for i in range(n):
        c = i / SR * 27
        ph, k = c % 1, int(c) % 4
        out.append(g[k] * math.exp(-ph * 5.5) * (math.sin(TAU * ph * 2.2) + .5 * math.sin(TAU * ph * 5.1)) + a[i] * .22 * math.exp(-ph * 4))
    return low(low(out, 520), 900)


def car_horn():
    """Two reeds a third apart, a short push on the wheel. Played once, not a loop."""
    n, out = int(.62 * SR), []
    for i in range(n):
        t = i / SR
        env = min(1, t / .018) * min(1, max(0, (.56 - t) / .05))
        v = sum(math.sin(TAU * f * t * k + k) / k ** .85 for f in (408.0, 512.0) for k in range(1, 12))
        out.append(math.tanh(v * .55) * env)
    return low(high(out, 280), 4200)


os.makedirs(OUT, exist_ok=True)
save("horn", [car_horn()], .75)
save("street", [street(101), street(202)], .55)
save("siren", [siren()], .7)
save("heli", [heli()], .8)
save("fire", [fire()], .7)
save("wind", [wind()], .6)
save("engine", [engine()], .8)

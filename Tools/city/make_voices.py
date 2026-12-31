"""Make the murmur of people talking from nothing: no recordings, no words, so no licences and nobody's voice.

    python -I make_voices.py       -> SourceAssets/Sounds/talk_a..d.wav

A buzz like that of vocal cords goes through three moving resonances (the vowels), with breath for the consonants. Pitch falls through
every sentence, syllables have uneven lengths, and speakers take turns with small pauses, a short "mhm" underneath and now and then a laugh.
a: a woman and a man     b: two men     c: two women     d: four people
"""
import math
import random

import os

_src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "make_sounds.py"), encoding="utf-8").read()
exec(_src[:_src.index("def horn(")])              # only the helpers: noise, filters, loop, room, save

VOWELS = ((730, 1090, 2440), (530, 1840, 2480), (390, 1990, 2550), (570, 840, 2410), (440, 1020, 2240), (300, 870, 2240), (640, 1190, 2390), (490, 1350, 1690), (660, 1720, 2410))


def speak(out, t0, t1, f0, size, r, gain):
    """Fill t0..t1 with syllables. f0: the voice's pitch. size: the length of the throat, 1 for a man, 1.17 for a woman."""
    y = [[0.0, 0.0] for _ in range(3)]
    t, ph, noise = t0, 0.0, 0.0
    said, stop = 0, r.randint(5, 13)
    span = t1 - t0
    f = list(r.choice(VOWELS))
    while t < t1 - .1:
        long = r.uniform(.09, .2) * (1.45 if said == stop - 1 else 1)
        v, hush = r.choice(VOWELS), r.uniform(.012, .045)
        loud = r.uniform(.45, 1) * gain
        lift = r.choice((0, 0, 0, .1, .2)) - .22 * said / stop
        hiss = r.random() < .45
        n = int(long * SR)
        for i in range(n):
            j = int(t * SR) + i
            if j >= len(out):
                break
            u = i / n
            for q in range(3):
                f[q] += (v[q] * size - f[q]) * .0011
            e = min(1, max(0, (i / SR - hush)) / .022) * min(1, (1 - u) / .3)
            hz = f0 * (1 + lift + .03 * math.sin(TAU * 5.1 * j / SR) * u)
            ph = (ph + hz / SR) % 1
            glot = (ph / .6) ** 2 * (3 - 2 * ph / .6) if ph < .6 else 0      # opens slowly, shuts at once
            s = (glot - .3) * e
            if hiss and i / SR < hush + .03:
                noise = r.random() * 2 - 1
                s += noise * .22 * min(1, i / 200)
            else:
                s += (r.random() - .5) * .05 * e
            total = 0.0
            for q, (bw, g) in enumerate(((85, 1), (110, .55), (170, .28))):
                a = math.exp(-math.pi * bw / SR)
                w = y[q]
                z = s * (1 - a) * g * 6 + 2 * a * math.cos(TAU * f[q] / SR) * w[0] - a * a * w[1]
                w[1], w[0] = w[0], z
                total += z
            out[j] += total * loud
        t += long + (.0 if r.random() < .8 else r.uniform(.02, .07))
        said += 1
        if said >= stop:                             # breathes
            t += r.uniform(.22, .6)
            said, stop = 0, r.randint(4, 13)


def laugh(out, t, f0, size, r, gain):
    y = [[0.0, 0.0] for _ in range(3)]
    ph = 0.0
    for k in range(r.randint(4, 8)):
        n = int(.095 * SR)
        for i in range(n):
            j = int((t + k * .185) * SR) + i
            if j >= len(out):
                return
            u = i / n
            ph = (ph + f0 * (1.5 - .06 * k - .12 * u) / SR) % 1
            s = ((ph / .6) ** 2 if ph < .6 else 0) * math.sin(math.pi * u) + (r.random() - .5) * .35 * math.sin(math.pi * u)
            for q, (hz, bw, g) in enumerate(((700, 100, 1), (1220, 130, .6), (2500, 190, .3))):
                a = math.exp(-math.pi * bw / SR)
                w = y[q]
                z = s * (1 - a) * g * 5 + 2 * a * math.cos(TAU * hz * size / SR) * w[0] - a * a * w[1]
                w[1], w[0] = w[0], z
                out[j] += z * gain * (1 - k * .08)


def talk(folk, seed, length=26.0):
    r, out = random.Random(seed), [0.0] * int((length + 1) * SR)
    t, who = .2, 0
    while t < length:
        who = r.choice([i for i in range(len(folk)) if i != who])
        n = min(r.uniform(2.6, 7.5), length + .8 - t)
        speak(out, t, t + n, *folk[who], r, 1.0)
        other = r.choice([i for i in range(len(folk)) if i != who])
        if n > 3.5 and r.random() < .6:
            speak(out, t + n * .55, t + n * .55 + .35, folk[other][0] * .95, folk[other][1], r, .45)
        t += n + r.uniform(-.15, .45)
        if r.random() < .3 and t < length - 2:
            for i in (who, other):
                laugh(out, t + r.uniform(0, .25), *folk[i], r, .8)
            t += r.uniform(.9, 1.5)
    out = low(low(band(out, 140, 3400), 3600), 4200)  # as heard across a pavement
    return loop(room(out, ((.011, .22), (.027, .14), (.049, .08))), .5)


M1, M2, F1, F2 = (112, 1.0), (134, 1.04), (196, 1.17), (221, 1.2)
for name, folk, seed in (("talk_a", (F1, M1), 5), ("talk_b", (M1, M2), 6), ("talk_c", (F1, F2), 7), ("talk_d", (M2, F2, M1, F1), 8)):
    save(name, [talk(folk, seed)], .6)

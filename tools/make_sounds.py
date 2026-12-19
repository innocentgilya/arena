"""Synthesise StudyArena's sound effects (original, no samples)."""
import math, random, struct, sys, wave

RATE = 22050
random.seed(7)


def note(freq, start, dur, vol=0.5, decay=6.0, harmonics=((1, 1), (2, .35), (3, .12), (4.2, .06)), attack=0.004):
    out = []
    for i in range(int(dur * RATE)):
        t = i / RATE
        env = min(1, t / attack) * math.exp(-decay * t)
        s = sum(a * math.sin(2 * math.pi * freq * m * t) for m, a in harmonics)
        out.append(vol * env * s)
    return start, out


def sparkle(start, dur, count=18, vol=0.12):
    parts = []
    for _ in range(count):
        f = random.choice([2093, 2349, 2637, 3136, 3520, 4186])
        parts.append(note(f, start + random.random() * dur, 0.25, vol, decay=18, harmonics=((1, 1), (2, .2))))
    return parts


def render(parts, length, name, dirs):
    buf = [0.0] * int(length * RATE)
    for start, samples in parts:
        o = int(start * RATE)
        for i, s in enumerate(samples):
            if o + i < len(buf):
                buf[o + i] += s
    peak = max(abs(x) for x in buf) or 1
    gain = 0.85 / peak
    # gentle fade-out
    fade = int(0.05 * RATE)
    for i in range(fade):
        buf[-1 - i] *= i / fade
    data = b''.join(struct.pack('<h', int(max(-1, min(1, x * gain)) * 32767)) for x in buf)
    for d in dirs:
        with wave.open(f'{d}/{name}.wav', 'wb') as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(RATE); w.writeframes(data)


C5, D5, E5, G5, A5, B5 = 523.25, 587.33, 659.25, 783.99, 880.0, 987.77
C6, E6, G6, A6, C7 = 1046.5, 1318.5, 1568.0, 1760.0, 2093.0
dirs = sys.argv[1:]

# a quick, bright two-note chime
render([note(E6, 0, .4, .5, 9), note(A6, .08, .5, .55, 8)], .55, 'correct', dirs)
# a soft, low "not quite" (no harsh buzzer)
render([note(330, 0, .3, .5, 10, ((1, 1), (2, .15))), note(262, .1, .35, .5, 9, ((1, 1), (2, .15)))], .45, 'wrong', dirs)
# a rising arpeggio for mastering a level / a new XP level
render([note(f, i * .09, .7, .45, 5) for i, f in enumerate([C5, E5, G5, C6, E6])] + sparkle(.35, .5, 10), 1.1, 'levelup', dirs)
# a short fanfare for a daily goal, streak or great exam
render([note(G5, 0, .18, .45, 7), note(G5, .16, .18, .45, 7), note(C6, .32, .9, .55, 3.5),
        note(E5, .32, .9, .3, 3.5), note(G5, .32, .9, .3, 3.5)] + sparkle(.4, .6, 12), 1.35, 'celebrate', dirs)
# the big one: unlocking a trophy
render([note(f, i * .1, .9, .42, 4) for i, f in enumerate([C5, E5, G5, C6])] +
       [note(C6, .45, 1.4, .5, 2.4), note(E6, .45, 1.4, .35, 2.4), note(G6, .45, 1.4, .3, 2.4), note(C7, .55, 1.2, .2, 3)] +
       sparkle(.5, 1.0, 26, .1), 2.0, 'trophy', dirs)
print('ok')

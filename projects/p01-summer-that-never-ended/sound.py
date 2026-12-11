"""PROJECT 1 — THE SUMMER THAT NEVER ENDED — sound design.

A seamless 20-second loop (the picture loops too). We synthesise three loops' worth of audio
and keep the middle one, so reverb tails and long notes wrap around the loop point invisibly.

Layers
  ambience   : enormous tiled hall air (very low, wide), water lapping against the gutters,
               ventilation far away, birdsong *outside* the glass (low-passed)
  effects    : sparse droplets near the camera, one soft splash ring from the floating ring
  music      : warm pad progression (Dmaj9 – Bm11 – Gmaj9 – A6sus, 5 s each) + a slow celesta
               figure that never resolves; huge reverb, lots of air, no drums
  transition : none — this is a single continuous take
"""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from audio.lib.dsp import *  # noqa

LOOP = 20.0
N_LOOPS = 3
DUR = LOOP * N_LOOPS


def ambience():
    hall_ir = make_ir(rt60=4.8, predelay=.05, damp_hz=5200, size=3.0, seed=11)
    air = lp(pink(DUR, 1), 420) * .5 + lp(brown(DUR, 2), 160) * .8
    air = to_stereo(air * .06)
    air[:, 1] = np.roll(air[:, 1], secs(.37))
    # water lapping in the overflow gutters: band-limited noise with slow, irregular swells
    lap = np.zeros(secs(DUR), np.float32)
    r = rng(5)
    t = 0.3
    while t < DUR:
        d = r.uniform(.5, 1.3)
        n = secs(d)
        g = bp(white(d, int(t * 100)), 250, 1600) * np.sin(np.linspace(0, np.pi, n)) ** 3
        g *= 1 + .7 * np.sin(np.linspace(0, r.uniform(6, 14) * np.pi, n))
        place(lap, g * r.uniform(.03, .07), t)
        t += r.uniform(.4, 1.1)
    lapL = reverb(to_stereo(lap, -.55), hall_ir, wet=.6)
    lap2 = np.roll(lap, secs(7.3))
    lapR = reverb(to_stereo(lap2, .6), hall_ir, wet=.6)
    vent = to_stereo(bp(pink(DUR, 9), 90, 700) * .02, .2)
    # birds beyond the glass: muffled, distant
    birds = np.zeros(secs(DUR), np.float32)
    for k, at in enumerate([1.2, 4.6, 5.1, 9.8, 13.4, 14.0, 17.7]):
        for L in range(N_LOOPS):
            place(birds, bird_call(seed=k + 1) * .5, at + L * LOOP)
    birds = lp(birds, 2600, 2)
    birds = reverb(to_stereo(birds, -.7), make_ir(rt60=1.6, predelay=.03, damp_hz=3000, seed=4), wet=.9, dry=.35)
    return air + lapL + lapR + vent + birds * .55, hall_ir


def effects(hall_ir):
    fx = np.zeros(secs(DUR), np.float32)
    drops = [(2.9, 1250), (3.25, 1500), (8.6, 1100), (12.2, 1650), (16.1, 1320), (16.5, 990)]
    for L in range(N_LOOPS):
        for i, (at, f) in enumerate(drops):
            place(fx, droplet(i, f) * .32, at + L * LOOP)
        # the ring rocks against the water as the camera passes it (~14 s)
        rock = bp(white(1.4, 77), 300, 2400) * np.sin(np.linspace(0, np.pi, secs(1.4))) ** 4 * .08
        place(fx, rock, 13.6 + L * LOOP)
    return reverb(to_stereo(fx, .25), hall_ir, wet=.75, dry=.5)


def music(hall_ir):
    # D major colour: Dmaj9, Bm11, Gmaj9, A6sus — four bars of 5 s, loop-perfect
    chords = [
        [50, 57, 61, 64, 66],      # D2 A2 C#3 E3 F#3  (Dmaj9)
        [47, 54, 61, 62, 64],      # B1 F#2 C#3 D3 E3  (Bm11)
        [43, 50, 57, 59, 66],      # G1 D2 A2 B2 F#3   (Gmaj9)
        [45, 52, 59, 62, 64],      # A1 E2 B2 D3 E3    (A6sus)
    ]
    bus = np.zeros((secs(DUR + 6), 2), np.float32)
    bar = LOOP / 4
    for L in range(N_LOOPS):
        for i, ch in enumerate(chords):
            at = L * LOOP + i * bar
            for j, m in enumerate(ch):
                v = pad_voice(midi(m + 12), bar + 3.0, seed=i * 10 + j, detune=.07, bright=900 + 120 * j,
                              attack=1.8, release=2.6, kind='saw' if j < 2 else 'tri')
                place(bus, v * (.10 if j < 2 else .075), at - .6)
    # celesta figure: a few notes, slightly behind the beat, never quite resolving
    motif = [(0.8, 78), (1.9, 73), (3.4, 76), (6.1, 81), (7.2, 78), (10.9, 74), (12.3, 76), (15.6, 73), (16.8, 71), (18.4, 69)]
    cel = np.zeros(secs(DUR + 6), np.float32)
    for L in range(N_LOOPS):
        for k, (at, m) in enumerate(motif):
            place(cel, bell(midi(m), 4.5, seed=k, bright=.7) * .11, at + L * LOOP)
    cel = to_stereo(lp(cel, 5200), .15)
    out = reverb(bus, hall_ir, wet=.55, dry=.75) + reverb(cel, hall_ir, wet=.9, dry=.45)
    return out[: secs(DUR)]


def middle_loop(x):
    return x[secs(LOOP): secs(2 * LOOP)]


def build(out_dir, ctx=None):
    amb, ir = ambience()
    fx = effects(ir)
    mus = music(ir)
    stems = {
        'ambience': middle_loop(amb) * db(-1),
        'effects': middle_loop(fx) * db(-2),
        'music': middle_loop(mus) * db(-3),
    }
    # equalise so the loop sits around -20 dBFS RMS before final loudness normalisation
    return save_stems(out_dir, stems)


if __name__ == '__main__':
    build(sys.argv[1] if len(sys.argv) > 1 else 'build/p01/audio')
    print('ok')

"""PROJECT 2 — WHY DOES THIS PLACE FEEL FAMILIAR? — sound design.

Driven by the same timeline as the picture (narration beats + door-crossing events exported by
the scene), so every room change is heard exactly when it is seen.

Rooms (each has its own acoustic and room tone; they crossfade at the doorways):
  A school corridor   long, hard, bright reverb; HVAC; muffled birds outside; one distant bell
  B waiting room      soft carpeted room; the clock is stopped, so there is no ticking (only absence);
                      an old two-tone PA chime, far away
  C stairwell         tall concrete reverb; a door closing several floors above
  D hotel corridor    dead, carpeted, warm low hum of an ice machine somewhere
  E the clouds        wind and air, no walls at all
Music: a slow F-lydian pad with a muted 'tape' electric piano, wow & flutter, ducked under the voice.
Transitions: soft air swells at each door; a reversed bloom into the portal.
"""
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from audio.lib.dsp import *  # noqa


def tape_wow(x, depth=.0028, rate=.42, flutter=.0004):
    n = len(x)
    t = np.arange(n) / SR
    d = depth * (1 + np.sin(2 * np.pi * rate * t)) / 2 + flutter * (1 + np.sin(2 * np.pi * 6.3 * t)) / 2
    idx = np.arange(n) - d * SR
    out = np.empty_like(x)
    for c in range(x.shape[1]):
        out[:, c] = np.interp(idx, np.arange(n), x[:, c])
    return out


def epiano(freq, dur, seed=0):
    """Soft, slightly detuned FM electric-piano tone."""
    n = secs(dur)
    t = np.arange(n) / SR
    mod = np.sin(2 * np.pi * freq * 1.0 * t) * 1.2 * np.exp(-t / .35)
    y = np.sin(2 * np.pi * freq * t + mod) * np.exp(-t / 1.6)
    y += .25 * np.sin(2 * np.pi * freq * 2.001 * t) * np.exp(-t / .5)
    a = secs(.006)
    y[:a] *= np.linspace(0, 1, a)
    return (y * .4).astype(np.float32)


def room_tone(dur, seed, lo, hi, level):
    return to_stereo(bp(pink(dur, seed), lo, hi) * level, 0)


def build(out_dir, ctx):
    """ctx: {'events': path, 'timing': path|None, 'vo': path|None, 'duration': float}"""
    ev = json.loads(Path(ctx['events']).read_text())['events']
    vo_path = ctx.get('vo')
    T = ev['duration']
    n = secs(T)
    zones = [(0.0, ev['doorAB']), (ev['doorAB'], ev['doorBC']), (ev['doorBC'], ev['doorCD']), (ev['doorCD'], ev['doorDE']), (ev['doorDE'], ev['portal']), (ev['portal'], T)]

    def zone_gain(i, xf=.9):
        a, b = zones[i]
        pts = [(0, 0), (max(a - xf / 2, 0), 0 if a > 0 else 1), (a + xf / 2, 1), (b - xf / 2, 1), (b + xf / 2, 0), (T, 0)]
        if a == 0:
            pts = [(0, 1), (b - xf / 2, 1), (b + xf / 2, 0), (T, 0)]
        pts = sorted(pts)
        return automation(T, pts)

    irA = make_ir(rt60=1.9, predelay=.02, damp_hz=7000, size=1.6, seed=21)
    irB = make_ir(rt60=.55, predelay=.008, damp_hz=4200, size=.8, seed=22)
    irC = make_ir(rt60=3.4, predelay=.03, damp_hz=5200, size=2.4, seed=23)
    irD = make_ir(rt60=.35, predelay=.005, damp_hz=3600, size=.6, seed=24)
    irE = make_ir(rt60=5.0, predelay=.06, damp_hz=3000, size=4.0, seed=25)

    # ------------------------------------------------------------------ ambience per room
    amb = np.zeros((n, 2), np.float32)
    gA, gB, gC, gD, gE, gA2 = (zone_gain(i) for i in range(6))
    gA = np.maximum(gA, gA2)  # the corridor again after the portal
    a_tone = room_tone(T, 1, 120, 900, .035) + room_tone(T, 2, 40, 140, .05)
    birds = np.zeros(n, np.float32)
    for k, at in enumerate([.8, 3.9, 6.6, 9.5, 52.4]):
        place(birds, bird_call(k + 30) * .45, at)
    birds = reverb(to_stereo(lp(birds, 2200), -.7), irA, wet=.5, dry=.5)
    bell_hit = np.zeros(n, np.float32)
    for k, f in enumerate([987.8, 1318.5]):  # a far-away school bell, once
        place(bell_hit, bell(f, 3.5, seed=k, bright=.4) * .12, 2.3 + k * .02)
    bell_hit = reverb(to_stereo(lp(bell_hit, 1800), .5), irA, wet=.9, dry=.2)
    amb += (a_tone + birds + bell_hit) * gA[:, None]
    b_tone = room_tone(T, 3, 80, 600, .03)
    chime = np.zeros(n, np.float32)
    for k, m in enumerate([76, 72]):  # old PA chime, far away, two tones
        place(chime, bell(midi(m), 2.5, seed=40 + k, bright=.3) * .16, ev['doorAB'] + 2.6 + k * .55)
    chime = reverb(to_stereo(lp(chime, 2500), .6), irC, wet=.7, dry=.15)
    amb += (b_tone * gB[:, None] + chime)
    c_tone = room_tone(T, 4, 60, 500, .04)
    door = np.zeros(n, np.float32)
    thud = lp(white(.5, 9), 300) * exp_decay(secs(.5), .06) * .5 + osc(52, .5) * exp_decay(secs(.5), .08) * .4
    place(door, thud, ev['doorBC'] + 3.4)
    door = reverb(to_stereo(lp(door, 900), -.3), irC, wet=1.0, dry=.0) * .7
    amb += reverb(c_tone, irC, wet=.4) * gC[:, None] + door
    hum = to_stereo(sum(osc(f, T) * a for f, a in [(55, .02), (110, .012), (165, .006)]) + lp(pink(T, 5), 300) * .012, .3)
    amb += (hum + room_tone(T, 6, 200, 1400, .012)) * gD[:, None]
    wind = pink(T, 7)
    t = t_axis(T)
    wind = tv_lowpass(wind, 500 + 400 * (1 + np.sin(2 * np.pi * .13 * t)) + 300 * np.sin(2 * np.pi * .041 * t + 1))
    wind = to_stereo(hp(wind, 60) * .09, 0)
    wind[:, 1] = np.roll(wind[:, 1], secs(.23))
    amb += wind * gE[:, None]

    # ------------------------------------------------------------------ transitions
    tr = np.zeros((n, 2), np.float32)
    for k, key in enumerate(['doorAB', 'doorBC', 'doorCD']):
        w = whoosh(1.6, seed=50 + k, lo=200, hi=2200, rise=.55)
        place(tr, to_stereo(w * .07, 0), ev[key] - .9)
    # opening onto the sky: wider, brighter air
    place(tr, to_stereo(whoosh(3.0, seed=60, lo=300, hi=5000, rise=.4) * .10, 0), ev['doorDE'] - 1.1)
    # into the portal: a reversed bloom that lands exactly on the crossing
    bloom = reverb_full(to_stereo(bell(midi(77), 2.0, seed=70, bright=.6) * .3), irE, wet=1, dry=1)[: secs(3.0)]
    bloom = bloom[::-1].copy()
    place(tr, bloom * .35, ev['portal'] - 3.0)

    # ------------------------------------------------------------------ music
    chords = [[53, 60, 64, 67, 71], [57, 64, 67, 72, 74], [50, 57, 62, 65, 69], [46, 53, 57, 62, 65],
              [53, 60, 64, 67, 71], [57, 64, 67, 72, 76], [50, 57, 60, 65, 69], [48, 55, 59, 62, 67]]
    bar = T / len(chords)
    mus = np.zeros((n + secs(8), 2), np.float32)
    for i, ch in enumerate(chords):
        for j, m in enumerate(ch):
            v = pad_voice(midi(m), bar + 2.5, seed=100 + i * 7 + j, detune=.06, bright=700 + 160 * j, attack=2.2, release=2.4, kind='tri' if j > 1 else 'saw')
            place(mus, v * (.07 if j < 2 else .05), i * bar - .4)
        # sparse electric piano: three notes per bar, late and soft
        r = rng(200 + i)
        for k in range(3):
            m = ch[2 + k % 3] + 12
            place(mus, to_stereo(epiano(midi(m), 3.0, seed=i * 3 + k) * .09, r.uniform(-.4, .4)), i * bar + .7 + k * bar / 3.2 + r.uniform(0, .25))
    mus = mus[:n]
    mus = tape_wow(lp(mus, 5200))
    mus = reverb(mus, irE, wet=.45, dry=.8)
    # thin the music out in the clouds' first seconds (let the wind breathe), swell back for the return
    mus *= automation(T, [(0, 1), (ev['doorDE'] - .5, 1), (ev['doorDE'] + .8, .55), (ev['portal'] - 4, .9), (T, 1)])[:, None]

    # ------------------------------------------------------------------ voice
    stems = {'ambience': amb, 'transitions': tr}
    if vo_path:
        vo = read(Path(vo_path) if Path(vo_path).is_absolute() else ROOT / vo_path)  # never modified on disk
        vo = fit(vo, n)
        vo = hp(vo, 75)
        vo = peak(vo, 3200, q=1.2, gain_db=2.0)
        vo = reverb(vo, irB, wet=.07, dry=1.0)
        vo = gain_to_rms(vo, -24)
        mus_d, _ = sidechain_duck(mus, vo, depth_db=-8, attack=.12, release=.8, thresh=.012)
        stems['voice'] = vo
        stems['music'] = mus_d * db(3)
    else:
        stems['music'] = mus
    stems['ambience'] = stems['ambience'] * db(1)
    return save_stems(out_dir, stems)


if __name__ == '__main__':
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument('out')
    ap.add_argument('--timing', required=True)
    ap.add_argument('--events', required=True)
    ap.add_argument('--vo')
    a = ap.parse_args()
    build(a.out, {'timing': a.timing, 'events': a.events, 'vo': a.vo})
    print('ok')

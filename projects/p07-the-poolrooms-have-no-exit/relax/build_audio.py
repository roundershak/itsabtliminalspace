"""P07 "relax" cut - ambient sound bed (no narration, no drones, no impacts, no suspense).
Everything is procedural (our own synthesis, no third-party audio): soft water lapping, a distant water inlet,
sparse drips, near-silent air, the long tiled reverb of the pool hall, and a very quiet warm pad.
python3 projects/p07-the-poolrooms-have-no-exit/relax/build_audio.py <seconds> <out.wav>"""
import sys
from pathlib import Path
import numpy as np
import soundfile as sf
from scipy.signal import fftconvolve
ROOT = Path(__file__).resolve().parents[3]; sys.path.insert(0, str(ROOT))
from audio.lib.dsp import SR, secs, to_stereo
from audio.studio import procedural as P, rooms, fx, music, qc

D = float(sys.argv[1]); OUT = Path(sys.argv[2]); n = secs(D)
db = lambda v: 10 ** (v / 20)


def room(x, name, wet, seed=1):
    x = to_stereo(x) if x.ndim == 1 else x
    ir = rooms.ir(name, seed)
    tail = np.stack([fftconvolve(x[:, c], ir[:, c])[:len(x)] for c in range(2)], 1)
    return (x * (1 - wet) + tail * wet).astype(np.float32)


def fit(x):
    x = to_stereo(x) if x.ndim == 1 else x
    return x[:n] if len(x) >= n else np.pad(x, ((0, n - len(x)), (0, 0)))


def slow_pan(x, rate=.03, depth=.35, phase=0.0):
    t = np.arange(len(x)) / SR; p = depth * np.sin(2 * np.pi * rate * t + phase)
    return np.stack([x[:, 0] * np.sqrt((1 - p) / 2) * 1.41, x[:, 1] * np.sqrt((1 + p) / 2) * 1.41], 1)


pre = 4.0   # render with a lead-in so reverb tails are already "running" at frame 0
L = D + pre
lap = sum(P.make('water_lapping', L, seed=s, density=.75, pitch=.85) * g for s, g in [(31, 1.0), (32, .7)])
lap = fx.process(room(lap, 'pool_hall', .45, 3), [{'hp': 90}, {'lp': 5200}])
lap = slow_pan(lap, .025, .3)
inlet = fx.process(room(P.make('water_flow', L, seed=33, pitch=.55), 'pool_hall', .8, 5), [{'hp': 180}, {'lp': 2400}])
drip = P.make('drips', L, seed=34, rate=.22, pitch=.9)
drip = slow_pan(room(drip, 'pool_hall', .7, 7), .05, .6, 1.0)
air = fx.process(P.make('ventilation', L, seed=35, size=1.6, pitch=.55), [{'hp': 60}, {'lp': 900}])
chords = [[50, 57, 62, 66, 69], [47, 54, 61, 62, 66], [43, 50, 57, 62, 66], [45, 52, 57, 61, 64]]   # Dmaj9 - Bm(add9) - Gmaj7 - A(sus)
pad = music.pad_progression(L, chords, level=.05, brightness=650, attack=3.5, release=5.0,
                            motif=[(pre + 2.5, 78), (pre + 9.5, 81), (pre + 16.0, 76), (pre + 22.0, 74)], motif_level=.035, seed=12)
pad = fx.process(room(pad, 'void', .55, 9), [{'hp': 70}, {'lp': 3800}])

mix = fit(lap[secs(pre):]) * db(0) + fit(inlet[secs(pre):]) * db(-13) + fit(drip[secs(pre):]) * db(-11) \
      + fit(air[secs(pre):]) * db(-24) + fit(pad[secs(pre):]) * db(-9)
mix = fx.fades(mix, 1.2, 2.0)
integ, _, lra = qc.loudness(mix)
mix = mix * db(-16.0 - integ)
mix = fx.limiter(mix, -1.5)
integ, _, lra = qc.loudness(mix)
sf.write(OUT, mix, SR, subtype='PCM_24')
print(f'{OUT}  {D:.2f}s  {integ:.1f} LUFS  LRA {lra:.1f}  TP {qc.true_peak_db(mix):.1f} dBTP')

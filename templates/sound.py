"""TEMPLATE sound design. build(out_dir, ctx) must write stems + mix.wav via save_stems.
ctx = {'events': path to the scene's exported events JSON, 'timing': voiceover timing JSON or None, 'vo': voice WAV or None}"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from audio.lib.dsp import *  # noqa


def build(out_dir, ctx):
    T = json.loads(Path(ctx['events']).read_text())['duration']
    ir = make_ir(rt60=1.5, predelay=.02, damp_hz=5000, seed=1)
    room = to_stereo(bp(pink(T, 1), 80, 700) * .05)
    pad = pad_voice(midi(57), T, seed=2, attack=3, release=3) * .12
    stems = {'ambience': reverb(room, ir, wet=.3), 'music': reverb(pad, ir, wet=.5)}
    if ctx.get('vo'):
        vo = gain_to_rms(fit(read(ctx['vo']), secs(T)), -24)
        stems['voice'] = vo
        stems['music'], _ = sidechain_duck(stems['music'], vo, depth_db=-8)
    return save_stems(out_dir, stems)

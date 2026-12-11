"""Voice: human-recording processing and swappable TTS backends.

Human recordings are NEVER modified. `process_human` decodes (WAV/MP3/M4A/FLAC via ffmpeg),
analyses, and writes a *processed copy* to audio/voiceover/<project>/human_processed.wav:
  trim leading/trailing silence (keeps a natural 0.15 s pad) → optional noise reduction →
  high-pass 75 Hz → gentle low-mid cleanup → presence lift → de-harsh → compression → level.
Every step can be switched off in project audio.json → "voice": {...}.

TTS backends (same interface: synthesize(text, voice, speed, lang) -> (float32 mono, sr)):
  kokoro-onnx   local CPU Kokoro-82M (Apache-2.0 weights) — default
  kokoro-http   any OpenAI-compatible /v1/audio/speech endpoint, e.g. the Hangry Labs KokoroTTS Docker image
"""
from __future__ import annotations

import io
import json
import shutil
import subprocess
from pathlib import Path

import numpy as np
import soundfile as sf

from audio.lib.dsp import SR, write
from audio.studio import fx, qc

ROOT = Path(__file__).resolve().parents[2]


def decode(path: Path) -> np.ndarray:
    """Any format ffmpeg understands -> float32 stereo 48 kHz (read-only on the source)."""
    r = subprocess.run(['ffmpeg', '-v', 'error', '-i', str(path), '-f', 'f32le', '-ac', '2', '-ar', str(SR), '-'], capture_output=True, check=True)
    return np.frombuffer(r.stdout, np.float32).reshape(-1, 2).copy()


def analyse_recording(x):
    m = qc.mono(x)
    win = int(.05 * SR)
    env = np.sqrt(np.convolve(m ** 2, np.ones(win) / win, mode='same')) + 1e-12
    env_db = 20 * np.log10(env)
    floor = float(np.percentile(env_db, 10))
    speech = float(np.percentile(env_db, 90))
    voiced = np.where(env_db > max(floor + 12, -50))[0]
    return {'duration_s': round(len(x) / SR, 3), 'noise_floor_db': round(floor, 1), 'speech_level_db': round(speech, 1),
            'snr_estimate_db': round(speech - floor, 1), 'first_voice_s': round(voiced[0] / SR, 3) if len(voiced) else 0.0,
            'last_voice_s': round(voiced[-1] / SR, 3) if len(voiced) else len(x) / SR, 'peak_dbfs': round(qc.peak_db(x), 2)}


DEFAULT_CHAIN = {'trim': True, 'denoise': 'auto', 'hp': 75, 'mud_cut': [280, -2.0, 1.0], 'presence': [3200, 2.0, .9],
                 'deharsh': [7200, -2.0, 2.0], 'comp': {'threshold': -22, 'ratio': 2.5, 'attack': 8, 'release': 140, 'makeup': 3}}


def process_human(src: Path, out: Path, opts: dict | None = None) -> dict:
    o = {**DEFAULT_CHAIN, **(opts or {})}
    x = decode(src)
    a = analyse_recording(x)
    lead = 0.0
    if o['trim']:
        s = max(0, int((a['first_voice_s'] - .15) * SR)); e = min(len(x), int((a['last_voice_s'] + .35) * SR))
        lead = s / SR
        x = x[s:e]
    steps = []
    if o['denoise'] == 'auto' and a['snr_estimate_db'] < 35 or o['denoise'] is True:
        steps.append({'denoise': .75})
    steps += [{'hp': o['hp']}, {'eq': [o['mud_cut'], o['presence'], o['deharsh']]}, {'comp': o['comp']}, {'limit': -2.0}]
    y = fx.process(x, steps)
    write(out, y)
    report = {'source': str(src), 'source_untouched': True, 'analysis': a, 'trimmed_lead_s': round(lead, 3),
              'processing': steps, 'output': str(out)}
    out.with_suffix('.json').write_text(json.dumps(report, indent=2))
    return report


# --------------------------------------------------------------------------- TTS
class KokoroOnnx:
    name = 'kokoro-onnx'

    def __init__(self, model: Path, voices: Path):
        from kokoro_onnx import Kokoro
        self.k = Kokoro(str(model), str(voices))

    def voices(self):
        return sorted(self.k.get_voices())

    def synthesize(self, text, voice='af_heart', speed=.92, lang='en-us', phonemes=None):
        if phonemes:
            a, sr = self.k.create(phonemes, voice=voice, speed=speed, lang=lang, is_phonemes=True)
        else:
            a, sr = self.k.create(text, voice=voice, speed=speed, lang=lang)
        return np.asarray(a, np.float32), sr


class OpenAICompatibleTTS:
    """e.g. docker run -p 7860:7860 hangrylabs/kokorotts:v1.0  →  base_url=http://localhost:7860"""
    name = 'kokoro-http'

    def __init__(self, base_url, model='kokoro'):
        self.base, self.model = base_url.rstrip('/'), model

    def voices(self):
        import urllib.request
        try:
            return json.loads(urllib.request.urlopen(f'{self.base}/v1/audio/voices', timeout=10).read()).get('voices', [])
        except Exception:
            return []

    def synthesize(self, text, voice='af_heart', speed=.92, lang='en-us', phonemes=None):
        import urllib.request
        body = json.dumps({'model': self.model, 'input': text, 'voice': voice, 'speed': speed, 'response_format': 'wav'}).encode()
        req = urllib.request.Request(f'{self.base}/v1/audio/speech', body, {'Content-Type': 'application/json'})
        data = urllib.request.urlopen(req, timeout=300).read()
        a, sr = sf.read(io.BytesIO(data), dtype='float32')
        return (a.mean(1) if a.ndim == 2 else a), sr


def tts_backend(cfg: dict | None = None):
    cfg = cfg or {}
    if cfg.get('backend', 'kokoro-onnx') == 'kokoro-http':
        return OpenAICompatibleTTS(cfg.get('base_url', 'http://localhost:7860'), cfg.get('model', 'kokoro'))
    return KokoroOnnx(ROOT / 'models' / 'kokoro-v1.0.onnx', ROOT / 'models' / 'voices-v1.0.bin')

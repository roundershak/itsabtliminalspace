"""Liminal Worlds — voiceover system.

Three modes (chosen per project in project.json -> voiceover.mode, or on the command line):

  human   Your own recording. Drop a WAV/MP3/M4A at voiceover/<project>/human/narration.<ext>.
          The file is NEVER modified. Beat timing comes from, in order of preference:
            1. voiceover/<project>/human/cues.txt  (Audacity "Export Labels": start<TAB>end<TAB>beat_id)
            2. automatic pause detection (the longest pauses become beat boundaries)
            3. proportional split by script length
          The edit (visual timeline) then stretches to the recording's real duration.
  kokoro  Local Kokoro TTS (kokoro-onnx, CPU). Voice, speed, pauses and pronunciation are configurable.
          Output: voiceover/<project>/kokoro/<voice>_<speed>.wav (never touches the human folder).
  none    Ambient only — no narration; the scene uses its own fixed timeline.

For every narrated build this writes: timing.json (beat + caption timing), an SRT and an ASS
subtitle file into subtitles/<project>/.
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from audio.lib.dsp import SR, read, write  # noqa: E402

MODELS = ROOT / 'models'
KOKORO_MODEL = MODELS / 'kokoro-v1.0.onnx'
KOKORO_VOICES = MODELS / 'voices-v1.0.bin'
KOKORO_URLS = {
    KOKORO_MODEL: 'https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/kokoro-v1.0.onnx',
    KOKORO_VOICES: 'https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/voices-v1.0.bin',
}


# ------------------------------------------------------------------------- helpers
def load_script(project_dir: Path) -> dict:
    return json.loads((project_dir / 'narration.json').read_text())


def apply_pronunciations(text: str, pron: dict) -> str:
    for k, v in (pron or {}).items():
        text = re.sub(re.escape(k), v, text, flags=re.IGNORECASE)
    return text


def trim_silence(x: np.ndarray, thresh=0.004, pad=0.04) -> np.ndarray:
    a = np.abs(x if x.ndim == 1 else x.mean(axis=1))
    idx = np.where(a > thresh)[0]
    if len(idx) == 0:
        return x
    s = max(0, idx[0] - int(pad * SR))
    e = min(len(x), idx[-1] + int(pad * 2 * SR))
    return x[s:e]


def caption_chunks(text: str, max_chars=32):
    """Readable caption chunks: one sentence per caption when it fits, otherwise split into
    balanced groups of words (never orphaning a single word on its own)."""
    import math
    KEEP = ['déjà vu', 'never to', 'far end']
    for k in KEEP:
        text = text.replace(k, k.replace(' ', '\u2060_\u2060'))
    out = []
    for sent in re.split(r'(?<=[.?!:])\s+', text.strip()):
        if not sent:
            continue
        if len(sent) <= max_chars:
            out.append(sent); continue
        words = sent.split()
        n = math.ceil(len(sent) / max_chars)
        target = len(sent) / n
        cur, acc = [], 0
        for i, w in enumerate(words):
            cur.append(w); acc += len(w) + 1
            remaining = len(words) - i - 1
            if acc >= target and remaining >= 2 and len(out) < 999:
                out.append(' '.join(cur)); cur, acc = [], 0
        if cur:
            if len(cur) == 1 and out:
                out[-1] += ' ' + cur[0]
            else:
                out.append(' '.join(cur))
    return [c.replace('\u2060_\u2060', ' ') for c in out]


def build_captions(segments):
    """Distribute caption chunks within each spoken segment, weighted by character count."""
    caps = []
    for seg in segments:
        chunks = caption_chunks(seg['text'])
        total = sum(len(c) + 4 for c in chunks)
        t = seg['start']
        span = seg['speech_end'] - seg['start']
        for c in chunks:
            d = span * (len(c) + 4) / total
            caps.append({'start': round(t, 3), 'end': round(t + d, 3), 'text': c, 'beat': seg['id']})
            t += d
    return caps


def fmt_srt(t):
    h, r = divmod(t, 3600); m, s = divmod(r, 60)
    return f'{int(h):02d}:{int(m):02d}:{int(s):02d},{int(round((s % 1) * 1000)):03d}'


def fmt_ass(t):
    h, r = divmod(t, 3600); m, s = divmod(r, 60)
    return f'{int(h)}:{int(m):02d}:{s:05.2f}'


def write_subtitles(caps, out_dir: Path, stem: str, width=1080, height=1920, style='outline'):
    """style: 'outline' (default, original look) or 'boxed' (translucent dark box: readable over bright and dark shots)."""
    out_dir.mkdir(parents=True, exist_ok=True)
    srt = []
    for i, c in enumerate(caps, 1):
        srt += [str(i), f"{fmt_srt(c['start'])} --> {fmt_srt(c['end'])}", c['text'], '']
    (out_dir / f'{stem}.srt').write_text('\n'.join(srt))
    vertical = height > width
    fs = 64 if vertical else 52
    margin_v = int(height * (0.30 if vertical else 0.09))
    style_line = (f"Style: Caption,Inter Display Medium,{fs},&H00F4F7FA,&H000000FF,&H50000000,&H64000000,0,0,0,0,100,100,1.5,0,1,2.2,1.6,2,90,90,{margin_v},1"
                  if style != 'boxed' else
                  f"Style: Caption,Inter Display SemiBold,{fs},&H00FFFFFF,&H000000FF,&H00101010,&H8C0A0A0A,0,0,0,0,100,100,1.0,0,4,14,0,2,110,110,{margin_v},1")
    ass = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {width}
PlayResY: {height}
WrapStyle: 0

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
{style_line}

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    for c in caps:
        ass += f"Dialogue: 0,{fmt_ass(c['start'])},{fmt_ass(c['end'])},Caption,,0,0,0,,{{\\fad(180,180)}}{c['text']}\n"
    (out_dir / f'{stem}_{"vertical" if vertical else "horizontal"}.ass').write_text(ass)


# -------------------------------------------------------------------------- kokoro
def ensure_kokoro_models():
    missing = [p for p in KOKORO_URLS if not p.exists()]
    if not missing:
        return
    MODELS.mkdir(exist_ok=True)
    for p in missing:
        print(f'downloading {p.name} ...')
        subprocess.run(['curl', '-fSL', '-o', str(p), KOKORO_URLS[p]], check=True)


def kokoro_render(project: str, script: dict, voice='af_heart', speed=0.92, lang='en-us', lead_in=0.6, backend_cfg=None):
    from audio.studio.voice import tts_backend
    if (backend_cfg or {}).get('backend', 'kokoro-onnx') == 'kokoro-onnx':
        ensure_kokoro_models()
    tts = tts_backend(backend_cfg)
    available = tts.voices()
    if available and voice not in available:
        sys.exit(f'unknown voice {voice}. Available: {", ".join(available)}')
    pron = script.get('pronunciations', {})
    pieces, segments = [], []
    t = lead_in
    pieces.append(np.zeros(int(lead_in * SR), np.float32))
    for seg in script['segments']:
        text = apply_pronunciations(seg['text'], pron)
        audio, sr = tts.synthesize(text, voice=voice, speed=seg.get('speed', speed), lang=lang, phonemes=seg.get('phonemes'))
        audio = np.asarray(audio, np.float32)
        if sr != SR:
            from scipy.signal import resample_poly
            audio = resample_poly(audio, SR // 1000, sr // 1000).astype(np.float32)
        audio = trim_silence(audio)
        d = len(audio) / SR
        pause = float(seg.get('pause_after', 0.6))
        segments.append({'id': seg['id'], 'text': seg['text'], 'start': round(t, 3), 'speech_end': round(t + d, 3), 'end': round(t + d + pause, 3)})
        pieces += [audio, np.zeros(int(pause * SR), np.float32)]
        t += d + pause
    vo = np.concatenate(pieces)
    vo = vo / (np.max(np.abs(vo)) + 1e-9) * 0.7
    out_dir = ROOT / 'voiceover' / project / 'kokoro'
    out = out_dir / f'{voice}_{speed:.2f}.wav'
    write(out, np.stack([vo, vo], axis=1))
    return out, segments, len(vo) / SR


# ---------------------------------------------------------------------------- human
def find_human_recording(project: str):
    d = ROOT / 'voiceover' / project / 'human'
    for ext in ('wav', 'flac', 'mp3', 'm4a', 'aif', 'aiff', 'ogg'):
        p = d / f'narration.{ext}'
        if p.exists():
            return p
    return None


def detect_pauses(path: Path, noise_db=-38, min_pause=0.35):
    r = subprocess.run(['ffmpeg', '-hide_banner', '-i', str(path), '-af', f'silencedetect=noise={noise_db}dB:d={min_pause}', '-f', 'null', '-'],
                       capture_output=True, text=True)
    starts = [float(x) for x in re.findall(r'silence_start: ([\d.]+)', r.stderr)]
    ends = [float(x) for x in re.findall(r'silence_end: ([\d.]+)', r.stderr)]
    return list(zip(starts, ends))


def human_timing(project: str, script: dict, path: Path, lead_trim=0.0):
    x = read(path)  # the processed copy (the original recording is never rewritten)
    dur = len(x) / SR
    segs = script['segments']
    cues = path.parent / 'cues.txt'
    bounds = None
    if cues.exists():
        rows = [l.split('\t') for l in cues.read_text().strip().splitlines() if l.strip()]
        by_id = {r[2].strip(): (float(r[0]) - lead_trim, float(r[1]) - lead_trim) for r in rows if len(r) >= 3}
        if all(s['id'] in by_id for s in segs):
            out = []
            for i, s in enumerate(segs):
                st, en = by_id[s['id']]
                nxt = by_id[segs[i + 1]['id']][0] if i + 1 < len(segs) else dur
                out.append({'id': s['id'], 'text': s['text'], 'start': st, 'speech_end': en, 'end': nxt})
            return out, dur, 'cues.txt'
    pauses = detect_pauses(path)
    a = np.abs(x.mean(axis=1))
    voiced = np.where(a > 0.01)[0]
    first = voiced[0] / SR if len(voiced) else 0.0
    last = voiced[-1] / SR if len(voiced) else dur
    inner = [(s, e) for s, e in pauses if s > first + 0.2 and e < last - 0.2]
    if len(inner) >= len(segs) - 1:
        chosen = sorted(sorted(inner, key=lambda p: p[1] - p[0], reverse=True)[: len(segs) - 1])
        starts = [first] + [e - 0.05 for _, e in chosen]
        ends_speech = [s + 0.05 for s, _ in chosen] + [last]
        method = 'pause-detection'
    else:
        w = np.array([len(s['text']) for s in segs], float)
        edges = first + np.concatenate([[0], np.cumsum(w / w.sum())]) * (last - first)
        starts, ends_speech = list(edges[:-1]), list(edges[1:])
        method = 'proportional'
    out = []
    for i, s in enumerate(segs):
        end = starts[i + 1] if i + 1 < len(segs) else dur
        out.append({'id': s['id'], 'text': s['text'], 'start': round(starts[i], 3), 'speech_end': round(ends_speech[i], 3), 'end': round(end, 3)})
    return out, dur, method


# ---------------------------------------------------------------------------- main
def run(project: str, mode: str, voice=None, speed=None, tail=None):
    pdir = ROOT / 'projects' / project
    cfg = json.loads((pdir / 'project.json').read_text())
    vcfg = cfg.get('voiceover', {})
    script = load_script(pdir)
    kcfg = vcfg.get('kokoro', {})
    voice = voice or kcfg.get('voice', 'af_heart')
    speed = float(speed or kcfg.get('speed', 0.92))
    tail = float(tail if tail is not None else vcfg.get('tail', 1.5))
    if mode == 'kokoro':
        wav, segs, dur = kokoro_render(project, script, voice=voice, speed=speed, lang=script.get('language', 'en-us'), backend_cfg=kcfg)
        method = f'kokoro:{voice}@{speed}'
    elif mode == 'human':
        src = find_human_recording(project)
        if not src:
            sys.exit(f'No human recording found. Put it at voiceover/{project}/human/narration.wav (or .mp3/.m4a/.flac).')
        from audio.studio.voice import process_human
        wav = ROOT / 'voiceover' / project / 'human_processed.wav'
        rep = process_human(src, wav, vcfg.get('human_processing'))
        print(f"processed copy -> {wav.relative_to(ROOT)} (trimmed {rep['trimmed_lead_s']}s lead, SNR≈{rep['analysis']['snr_estimate_db']} dB; original untouched)")
        segs, dur, method = human_timing(project, script, wav, rep['trimmed_lead_s'])
    else:
        sys.exit('mode must be kokoro or human')
    total = dur + tail
    segs[-1]['end'] = round(total, 3)
    caps = build_captions(segs)
    timing = {'project': project, 'mode': mode, 'method': method, 'audio': str(wav.relative_to(ROOT)),
              'voice_duration': round(dur, 3), 'duration': round(total, 3), 'beats': segs, 'captions': caps}
    tdir = ROOT / 'voiceover' / project
    (tdir / f'timing_{mode}.json').write_text(json.dumps(timing, indent=2))
    sub_dir = ROOT / 'subtitles' / project
    for w, h in ((1080, 1920), (1920, 1080)):
        write_subtitles(caps, sub_dir, f'{project}_{mode}', w, h, cfg.get('subtitles', {}).get('style', 'outline'))
    print(json.dumps({k: timing[k] for k in ('mode', 'method', 'audio', 'duration')}, indent=1))
    for b in segs:
        print(f"  {b['id']:<10} {b['start']:6.2f} – {b['end']:6.2f}  {b['text'][:60]}")
    return timing


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('project')
    ap.add_argument('--mode', choices=['kokoro', 'human'], required=True)
    ap.add_argument('--voice')
    ap.add_argument('--speed', type=float)
    ap.add_argument('--list-voices', action='store_true')
    ap.add_argument('--captions-only', action='store_true', help='rebuild captions/subtitles from an existing timing file')
    a = ap.parse_args()
    if a.captions_only:
        tf = ROOT / 'voiceover' / a.project / f'timing_{a.mode}.json'
        timing = json.loads(tf.read_text())
        timing['captions'] = build_captions(timing['beats'])
        tf.write_text(json.dumps(timing, indent=2))
        for w, h in ((1080, 1920), (1920, 1080)):
            write_subtitles(timing['captions'], ROOT / 'subtitles' / a.project, f'{a.project}_{a.mode}', w, h)
        print('\n'.join(f"{c['start']:6.2f}-{c['end']:6.2f}  {c['text']}" for c in timing['captions']))
    elif a.list_voices:
        from kokoro_onnx import Kokoro
        ensure_kokoro_models()
        print('\n'.join(sorted(Kokoro(str(KOKORO_MODEL), str(KOKORO_VOICES)).get_voices())))
    else:
        run(a.project, a.mode, a.voice, a.speed)

"""Hybrid build: narration (optional) -> shot timing from beats -> edit render -> audio studio mix -> mux.
   python3 -m edit.build <project> [--vo kokoro|human|none] [--preview]
Writes exports/<project>/<tag>/final_video.mp4 (+ audio bundle) and build/<project>/production_time.json."""
import json, subprocess, sys, time
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
from edit.editor import render
from audio.studio import run as studio


def main(pid, vo='none', preview=False):
    T = {}; t0 = time.time()
    P = ROOT / 'projects' / pid; B = ROOT / 'build' / pid; B.mkdir(parents=True, exist_ok=True)
    edl = json.loads((P / 'edit.json').read_text())
    fmt = edl.get('format', 'vertical'); tag = fmt + ('' if vo == 'none' else f'_{vo}')
    beats = []
    if vo != 'none':
        subprocess.run([sys.executable, str(ROOT / 'tools' / 'voiceover.py'), pid, '--mode', vo], check=True)
        beats = json.loads((ROOT / 'voiceover' / pid / f'timing_{vo}.json').read_text())['beats']
        T['voiceover_s'] = round(time.time() - t0, 1)
        bd = {b['id']: b['end'] - b['start'] for b in beats}; bd[beats[0]['id']] += beats[0]['start']
        for bid, d in bd.items():
            group = [s for s in edl['shots'] if s.get('beat') == bid]
            for s in group:
                s['dur'] = round(d * s.get('share', 1 / len(group)), 3)
    t1 = time.time()
    (B / 'edit_resolved.json').write_text(json.dumps(edl, indent=1))
    video = B / f'video_{tag}{"_preview" if preview else ""}.mp4'
    dur = render(B / 'edit_resolved.json', video, preview=preview)
    T['picture_render_s'] = round(time.time() - t1, 1)
    # events for the audio studio: shot starts (cuts) in output time
    ev, t = {}, 0.0
    for i, s in enumerate(edl['shots']):
        ev[f'shot{i}'] = round(t, 3); ev[s.get('id', f'shot{i}')] = round(t, 3); t += s['dur']
    (B / f'events_{tag}.json').write_text(json.dumps({'duration': round(dur, 3), 'events': {**ev, 'duration': dur}}))
    if not preview:
        (B / f'video_{tag}.mp4').exists() or video.rename(B / f'video_{tag}.mp4')
    t2 = time.time()
    studio.cmd_generate(pid)
    od = studio.cmd_mix(pid, fmt, vo)
    T['audio_s'] = round(time.time() - t2, 1)
    t3 = time.time()
    if preview:
        subprocess.run(['ffmpeg', '-y', '-v', 'error', '-i', str(video), '-i', str(od / 'final_mix.wav'), '-c:v', 'copy', '-c:a', 'aac', '-b:a', '192k', '-shortest', str(B / 'preview_with_audio.mp4')], check=True)
        out = B / 'preview_with_audio.mp4'
    else:
        bundle = studio.cmd_export(pid, fmt, vo); out = bundle / 'final_video.mp4'
        if vo != 'none':  # captions: separate SRT/ASS + a burned-in variant (picture re-encoded once, nothing re-rendered)
            import shutil
            sub = ROOT / 'subtitles' / pid
            for f in (f'{pid}_{vo}.srt', f'{pid}_{vo}_{fmt}.ass'):
                if (sub / f).exists():
                    shutil.copy(sub / f, bundle / f)
            ass = sub / f'{pid}_{vo}_{fmt}.ass'
            if ass.exists():
                subprocess.run(['ffmpeg', '-y', '-v', 'error', '-i', str(out), '-vf', f'ass={ass}:fontsdir=/usr/share/fonts', '-c:v', 'libx264',
                                '-preset', 'medium', '-crf', '18', '-pix_fmt', 'yuv420p', '-c:a', 'copy', '-movflags', '+faststart',
                                str(bundle / 'final_video_captioned.mp4')], check=True)
    T['mux_s'] = round(time.time() - t3, 1); T['total_machine_s'] = round(time.time() - t0, 1)
    (B / 'production_time.json').write_text(json.dumps(T, indent=1))
    print('production time:', T, '->', out)


if __name__ == '__main__':
    a = sys.argv[1:]
    main(a[0], a[a.index('--vo') + 1] if '--vo' in a else 'none', '--preview' in a)

"""One-step continuation once stock clips are in assets/stock/inbox/:
  python3 -m stock.autobuild [p04-the-pool-after-closing] [--preview]
1) imports new clips (sources.csv licence rows required)  2) writes projects/<id>/edit.json from the clips
present (DOWNLOAD_LIST.md naming)  3) runs the hybrid build (Kokoro narration -> edit -> audio studio -> mux).
Missing optional shots are skipped; missing required shots stop with a clear list."""
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from stock.library import load  # noqa: E402

# shot id, filename, beat, move, required
PLAN = [
    ('s_open', 'p04_01_pool_wide.mp4', 'hook', {'type': 'push', 'amount': 0.05}, True),
    ('s_water', 'p04_02_water_surface.mp4', 'quiet', {'type': 'drift', 'amount': 0.04, 'dir': [1, 0]}, True),
    ('s_ladder', 'p04_06_pool_detail.mp4', 'quiet', {'type': 'static'}, False),
    ('s_light', 'p04_04_window_light.mp4', 'memory', {'type': 'drift', 'amount': 0.03, 'dir': [-1, 0]}, True),
    ('s_corridor', 'p04_03_corridor.mp4', 'door', {'type': 'push', 'amount': 0.07}, True),
    ('s_lobby', 'p04_05_empty_lobby.mp4', 'door', {'type': 'rise', 'amount': 0.04}, True),
]
REVEAL = 'file:exports/p01-summer-that-never-ended/p01-summer-that-never-ended_vertical.mp4'


def main(pid='p04-the-pool-after-closing', preview=False):
    subprocess.run([sys.executable, '-m', 'stock.inbox'], cwd=ROOT, check=True)
    lib = load()
    by_name = {Path(v['file']).name: (k, v) for k, v in lib.items()}
    shots, missing = [], []
    for sid, fname, beat, move, req in PLAN:
        if fname not in by_name:
            (missing.append(fname) if req else None)
            continue
        aid, e = by_name[fname]
        if not e.get('commercial_ok'):
            sys.exit(f'{fname}: licence {e["license"]!r} not cleared for commercial use')
        dur = e['duration']
        shots.append({'id': sid, 'asset': aid, 'in': round(min(1.0, max(0.0, dur - 6) / 2), 2), 'beat': beat, 'dur': 4.0, 'move': move})
    if missing:
        sys.exit('missing required clips: ' + ', '.join(missing) + ' (see assets/stock/inbox/DOWNLOAD_LIST.md)')
    # beat groups share the beat's duration; the engine reveal (the pool that never ends) closes the film
    for beat in {s['beat'] for s in shots}:
        g = [s for s in shots if s['beat'] == beat]
        for s in g:
            s['share'] = 1 / len(g)
    shots.append({'id': 's_reveal', 'asset': REVEAL, 'in': 2.0, 'beat': 'reveal', 'dur': 6.0, 'move': {'type': 'static'},
                  'transition': {'type': 'dip', 'dur': 0.9, 'color': [1, 1, 1]}})
    edl = {'format': 'vertical', 'fps': 30, 'mode': 'peaceful', 'shots': shots, 'transition': {'type': 'dissolve', 'dur': 0.7},
           'finish': {'grain': 0.03, 'vignette': 0.22, 'halation': 0.12}}
    (ROOT / 'projects' / pid / 'edit.json').write_text(json.dumps(edl, indent=1))
    args = [sys.executable, '-m', 'edit.build', pid, '--vo', 'kokoro'] + (['--preview'] if preview else [])
    subprocess.run(args, cwd=ROOT, check=True)


if __name__ == '__main__':
    a = [x for x in sys.argv[1:] if not x.startswith('--')]
    main(*(a[:1] or []), preview='--preview' in sys.argv)

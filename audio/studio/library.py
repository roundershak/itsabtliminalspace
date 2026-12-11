"""Reusable sound library with provenance and licensing metadata.

  audio/library/index.json     one entry per sound id (selected take + all variations)
  audio/generated/<backend>/   the files (never overwritten; new variations get new names)

Entry: {id, category, tags, backend, prompt|recipe, params, seconds, variations:[{file, seed, score, analysis}],
        selected, license, created}
"""
from __future__ import annotations

import json
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

from audio.lib.dsp import SR, read, write
from audio.studio import procedural, qc

ROOT = Path(__file__).resolve().parents[2]
LIB = ROOT / 'audio' / 'library' / 'index.json'
GEN = ROOT / 'audio' / 'generated'
MODEL_DIR = ROOT / 'audio' / 'models'
MOSS_PY = MODEL_DIR / 'venv-moss' / 'bin' / 'python'
MOSS_WEIGHTS = MODEL_DIR / 'weights' / 'MOSS-SoundEffect-v2.0'

LICENSES = {
    'procedural': 'Original procedural synthesis (Liminal Worlds). Owned; no third-party rights.',
    'moss': 'Generated locally with OpenMOSS MOSS-SoundEffect-v2.0 (Apache-2.0 code and weights; '
            'commercial use permitted by the licence). Training-data provenance is not documented by the authors — see AUDIO_MODELS_AND_LICENSES.md.',
}


def load():
    return json.loads(LIB.read_text()) if LIB.exists() else {}


def save(idx):
    LIB.parent.mkdir(parents=True, exist_ok=True)
    LIB.write_text(json.dumps(idx, indent=1))


def get(sound_id):
    idx = load()
    e = idx.get(sound_id)
    if not e:
        raise KeyError(f'sound {sound_id} not in library — generate it first (lw.py sound generate <project>)')
    v = next(v for v in e['variations'] if v['file'] == e['selected'])
    return read(ROOT / v['file']), e


def backend_available(name):
    if name == 'procedural':
        return True
    if name == 'moss':
        return MOSS_PY.exists() and (MOSS_WEIGHTS / 'transformer' / 'diffusion_pytorch_model.safetensors').exists()
    return False


def generate(requests: list[dict], threads=4, force=False):
    """requests: [{id, backend, prompt|recipe, params, seconds, variations, seed, category, tags,
                   target_centroid, loop, fallback}] — generates missing takes, scores, selects."""
    idx = load()
    moss_jobs, pending = [], []
    for rq in requests:
        sid = rq['id']
        if sid in idx and not force and all((ROOT / v['file']).exists() for v in idx[sid]['variations']):
            continue
        backend = rq.get('backend', 'procedural')
        if backend == 'moss' and not backend_available('moss'):
            print(f'[library] MOSS not installed — {sid} falls back to procedural recipe {rq.get("fallback")}')
            if not rq.get('fallback'):
                raise RuntimeError(f'{sid}: no fallback recipe and MOSS unavailable')
            rq = {**rq, 'backend': 'procedural', 'recipe': rq['fallback']['recipe'], 'params': rq['fallback'].get('params', {})}
            backend = 'procedural'
        files = []
        for k in range(int(rq.get('variations', 1))):
            seed = int(rq.get('seed', 0)) + k
            f = GEN / backend / f'{sid}__v{k + 1}_s{seed}.wav'
            files.append((f, seed))
            if backend == 'procedural':
                if not f.exists():
                    x = procedural.make(rq['recipe'], rq['seconds'], seed=seed, **rq.get('params', {}))
                    write(f, x)
            else:
                moss_jobs.append({'id': f'{sid}_v{k + 1}', 'prompt': rq['prompt'], 'seconds': float(rq['seconds']), 'seed': seed,
                                  'steps': int(rq.get('steps', 40)), 'cfg': float(rq.get('cfg', 4.0)), 'negative': rq.get('negative', ''), 'out': str(f)})
        pending.append((rq, backend, files))
    if moss_jobs:
        spec = GEN / 'moss' / f'_jobs_{int(time.time())}.json'
        spec.parent.mkdir(parents=True, exist_ok=True)
        spec.write_text(json.dumps({'model_dir': str(MOSS_WEIGHTS), 'cache_dir': str(GEN / '.emb_cache'), 'threads': threads, 'jobs': moss_jobs}, indent=1))
        print(f'[library] MOSS: {len(moss_jobs)} generations (CPU; ~minutes each)…', flush=True)
        subprocess.run([str(MOSS_PY), str(ROOT / 'audio' / 'engines' / 'moss_worker.py'), str(spec)], check=True)
    for rq, backend, files in pending:
        vars_ = []
        for f, seed in files:
            x = read(f)
            sc, an = qc.score_variation(x, rq.get('target_centroid'), rq.get('expect_silence', False), rq.get('loop', False))
            vars_.append({'file': str(f.relative_to(ROOT)), 'seed': seed, 'score': sc,
                          'analysis': {k: an[k] for k in ('peak_dbfs', 'integrated_lufs', 'bands', 'clip_runs', 'silence_gaps_s')}})
        best = max(vars_, key=lambda v: v['score'])
        prev = idx.get(rq['id'], {})
        idx[rq['id']] = {'id': rq['id'], 'category': rq.get('category'), 'tags': rq.get('tags', []), 'backend': backend,
                         'prompt': rq.get('prompt'), 'recipe': rq.get('recipe'), 'params': rq.get('params', {}),
                         'seconds': rq['seconds'], 'variations': vars_,
                         'selected': prev.get('selected_manual') or best['file'], 'selected_manual': prev.get('selected_manual'),
                         'selection': 'manual' if prev.get('selected_manual') else 'auto: highest QC score',
                         'license': LICENSES[backend], 'created': time.strftime('%Y-%m-%d %H:%M:%S')}
        print(f"[library] {rq['id']}: {len(vars_)} take(s), selected {Path(idx[rq['id']]['selected']).name} (scores {[v['score'] for v in vars_]})")
    save(idx)
    return idx


def select(sound_id, variation_file):
    """Manual override of the chosen take."""
    idx = load(); idx[sound_id]['selected_manual'] = variation_file; idx[sound_id]['selected'] = variation_file
    idx[sound_id]['selection'] = 'manual'; save(idx)

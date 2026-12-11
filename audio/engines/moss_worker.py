"""MOSS-SoundEffect-v2.0 worker — runs inside audio/models/venv-moss (Python 3.12, CPU torch).

Low-memory CPU inference (the upstream loader peaks at ~11 GB because the DiT is materialised in fp32
twice). Here:
  phase 1  load only the Qwen3 text encoder, encode every prompt (+ negative), cache embeddings to disk,
           free the encoder;
  phase 2  build the DiT on the meta device and stream its safetensors weights straight to bf16
           (assign=True: no second copy), load the DAC VAE, generate.
Peak RSS ≈ 4.5–5 GB instead of ~11 GB.

Usage:  venv-moss/bin/python moss_worker.py jobs.json
jobs.json = {"model_dir": ..., "cache_dir": ..., "threads": 4,
             "jobs": [{"id", "prompt", "seconds", "seed", "steps", "cfg", "negative", "out"}]}
Writes each job's WAV (48 kHz mono, float) and a <out>.json with the exact generation parameters.
"""
import gc
import hashlib
import json
import os
import sys
import time
from pathlib import Path

os.environ.setdefault('TORCHDYNAMO_DISABLE', '1')
import torch  # noqa: E402


def key(s):
    return hashlib.sha1(s.encode()).hexdigest()[:16]


def fmt(prompt, seconds):
    return f"{prompt.strip()} duration: {round(float(seconds), 1):.1f}s"


def main(spec_path):
    spec = json.loads(Path(spec_path).read_text())
    model_dir = Path(spec['model_dir'])
    cache = Path(spec['cache_dir']); cache.mkdir(parents=True, exist_ok=True)
    torch.set_num_threads(int(spec.get('threads', 4)))
    jobs = [j for j in spec['jobs'] if spec.get('overwrite') or not Path(j['out']).exists()]
    if not jobs:
        print('nothing to do'); return
    from moss_soundeffect_v2.diffsynth.models.qwen3_text_encoder import Qwen3TextEncoder
    from moss_soundeffect_v2.diffsynth.prompters import WanPrompter

    # ---------------- phase 1: prompt embeddings (cached)
    texts = set()
    for j in jobs:
        texts.add(fmt(j['prompt'], j['seconds']))
        texts.add(j.get('negative', ''))
    # the upstream unit passes positive=None for both branches; encode exactly as it would
    todo = [t for t in texts if not (cache / f'emb_{key(t)}.pt').exists()]
    if todo:
        t0 = time.time()
        te = Qwen3TextEncoder(str(model_dir / 'text_encoder'), torch_dtype=torch.bfloat16)
        prompter = WanPrompter(tokenizer_path=str(model_dir / 'tokenizer'))
        prompter.fetch_models(te)
        with torch.no_grad():
            for t in todo:
                emb = prompter.encode_prompt(t, positive=None, device='cpu')
                torch.save(emb.to(torch.bfloat16).cpu(), cache / f'emb_{key(t)}.pt')
        del te, prompter; gc.collect()
        print(f'encoded {len(todo)} prompts in {time.time() - t0:.1f}s', flush=True)

    class CachedPrompter:
        def encode_prompt(self, prompt, positive=True, device='cpu'):
            if isinstance(prompt, (list, tuple)):
                return torch.cat([self.encode_prompt(p, positive, device) for p in prompt], 0)
            return torch.load(cache / f'emb_{key(prompt)}.pt').to(device)

    # ---------------- phase 2: DiT (meta init + streamed bf16) + VAE
    t0 = time.time()
    from safetensors import safe_open
    from moss_soundeffect_v2.diffsynth.pipelines import wan_audio as W
    from moss_soundeffect_v2.diffsynth.models.dac_vae import DAC
    from moss_soundeffect_v2.pipeline_moss_soundeffect import MossSoundEffectPipeline
    cfg = json.loads((model_dir / 'transformer' / 'config.json').read_text())
    sched = json.loads((model_dir / 'scheduler' / 'scheduler_config.json').read_text())
    sd = {}
    with safe_open(str(model_dir / 'transformer' / 'diffusion_pytorch_model.safetensors'), 'pt') as f:
        for k in f.keys():
            sd[k] = f.get_tensor(k).to(torch.bfloat16)
    sd = W._convert_hf_dit_state_dict(sd)
    with torch.device('meta'):
        dit = W.WanAudioModel(in_dim=cfg['in_dim'], out_dim=cfg['out_dim'], text_dim=cfg['text_dim'], freq_dim=cfg['freq_dim'],
                              eps=cfg['eps'], patch_size=tuple(cfg['patch_size']), has_image_input=cfg['has_image_input'],
                              dim=cfg['dim'], ffn_dim=cfg['ffn_dim'], num_heads=cfg['num_heads'], num_layers=cfg['num_layers'],
                              vae_type=cfg.get('vae_type', 'dac'))
    res = dit.load_state_dict(sd, assign=True, strict=False)
    if res.missing_keys:
        raise RuntimeError(f'missing keys: {res.missing_keys[:5]}')
    # non-persistent buffers (RoPE tables) are computed in __init__: take them from a tiny CPU instance
    small = W.WanAudioModel(in_dim=cfg['in_dim'], out_dim=cfg['out_dim'], text_dim=cfg['text_dim'], freq_dim=cfg['freq_dim'],
                            eps=cfg['eps'], patch_size=tuple(cfg['patch_size']), has_image_input=cfg['has_image_input'],
                            dim=cfg['dim'], ffn_dim=8, num_heads=cfg['num_heads'], num_layers=1, vae_type=cfg.get('vae_type', 'dac'))
    for name, buf in small.named_buffers():
        mod = dit.get_submodule(name.rsplit('.', 1)[0]) if '.' in name else dit
        mod._buffers[name.rsplit('.', 1)[-1]] = buf.clone()
    del small
    left = [n for n, t in list(dit.named_parameters()) + list(dit.named_buffers()) if t.is_meta]
    if left:
        raise RuntimeError(f'tensors still on meta: {left[:5]}')
    del sd; gc.collect()
    dit.eval()
    vae = DAC.load(str(model_dir / 'vae' / 'vae_128d_48k.pth')).eval()
    engine = W.WanAudioPipeline(device='cpu', torch_dtype=torch.bfloat16, flow_shift=sched.get('shift', 5.0))
    engine.prompter = CachedPrompter()
    engine.text_encoder = None
    engine.vae = vae; engine.dit = dit
    engine.audio_latent_dim = cfg['in_dim']; engine.num_samples_division_factor = vae.hop_length
    pipe = MossSoundEffectPipeline(engine=engine, sample_rate=48000, max_inference_seconds=30)
    print(f'models ready in {time.time() - t0:.1f}s', flush=True)

    import soundfile as sf
    for j in jobs:
        t0 = time.time()
        a = pipe(prompt=j['prompt'], seconds=j['seconds'], num_inference_steps=j.get('steps', 40), cfg_scale=j.get('cfg', 4.0),
                 seed=j.get('seed', 0), negative_prompt=j.get('negative', ''), progress_bar_cmd=lambda x: x)
        x = a[0].float().cpu().numpy().T  # (T, C)
        out = Path(j['out']); out.parent.mkdir(parents=True, exist_ok=True)
        sf.write(str(out), x, 48000, subtype='FLOAT')
        meta = {**j, 'model': 'OpenMOSS-Team/MOSS-SoundEffect-v2.0', 'model_license': 'Apache-2.0', 'sample_rate': 48000,
                'device': 'cpu-bf16', 'gen_seconds': round(time.time() - t0, 1)}
        out.with_suffix('.json').write_text(json.dumps(meta, indent=2))
        print(f"generated {j['id']} ({j['seconds']}s, {j.get('steps', 40)} steps) in {time.time() - t0:.1f}s", flush=True)


if __name__ == '__main__':
    main(sys.argv[1])

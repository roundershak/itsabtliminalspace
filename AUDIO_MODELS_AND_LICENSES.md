# Audio models, tools and licences

Researched **11 Dec 2026** from the upstream READMEs, LICENSE files and Hugging Face model cards (fetched
directly). The channel may be monetised, so **code licence and weights licence were checked
separately**, and nothing with non-commercial weights is used in the production pipeline.
This is an engineering summary, not legal advice. Re-check a licence before relying on it, because
licences change.

## Hardware this was chosen for

| | |
|---|---|
| OS | Linux 6.18 (cloud container) |
| CPU | Intel Xeon @ 2.1 GHz, **4 cores**, AVX-512, **AMX + AVX512-BF16** (fast bf16 matmul on CPU) |
| RAM | 15 GiB, shared with the video renderer (≈ 5 GB per renderer process) |
| GPU / CUDA | **none** |
| Disk | 59 GB free at start |
| Python | 3.13 system. Models that need older versions get their own venv (Python 3.12 via `uv`) |

Consequence: everything runs on CPU. A diffusion SFX model is usable but slow (minutes per clip), so
generated sounds are cached in a library and reused. Precisely synchronised events stay procedural.

## What is used in production

| Role | Tool | Version | Code licence | Weights licence | Commercial use | Runs here |
|---|---|---|---|---|---|---|
| Text-to-SFX / ambience | **OpenMOSS MOSS-SoundEffect v2.0** | HF `OpenMOSS-Team/MOSS-SoundEffect-v2.0` (Nov 2026), source `OpenMOSS/MOSS-TTS@6d24d68` | Apache-2.0 | **Apache-2.0** (ungated) | Permitted by licence ⚠ see caveat | ✅ CPU bf16, own venv, ≈ 4.5–6 GB RAM with our loader |
| Procedural SFX, ambience, music | `audio/lib/dsp.py`, `audio/studio/procedural.py`, `audio/studio/music.py` | in-repo | ours | — | ✅ owned | ✅ |
| TTS | **Kokoro-82M** via `kokoro-onnx` | kokoro-onnx 0.4.x, weights v1.0 | MIT (kokoro-onnx) | **Apache-2.0** (`hexgrad/Kokoro-82M`) | ✅ | ✅ CPU, ~1 s per sentence |
| TTS (alternative backend) | Hangry Labs **KokoroTTS** Docker image | `hangrylabs/kokorotts:v1.0` | Apache-2.0 | same Kokoro weights | ✅ | adapter `kokoro-http` (needs Docker; not running here) |
| Effects / dynamics | **Spotify Pedalboard** | 0.9.26 | **GPL-3.0** | — | ✅ (we use it as a tool; the GPL governs distributing the library, not the audio we render) | ✅ |
| Loudness | pyloudnorm (ITU-R BS.1770) | 0.1.x | MIT | — | ✅ | ✅ |
| Noise reduction | noisereduce | 3.x | MIT | — | ✅ | ✅ |
| Encode / decode / mux | FFmpeg | 6.1 | LGPL/GPL build | — | ✅ | ✅ |

**MOSS caveat.** The weights are Apache-2.0 and ungated. The model card does **not** describe the
training data. A permissive weights licence does not prove that the training data was licensed.
Treat generated sounds as low-risk but not risk-free. Every generated file is tagged `moss` in
`audio/library/index.json`, so it can be audited or swapped out later. If you want stronger data
provenance, use Stable Audio 3 small-sfx (below), whose training set is documented as licensed and CC.

## Evaluated and rejected for production

| Candidate | What it is | Code | **Weights** | Why not |
|---|---|---|---|---|
| [SonyResearch/Woosh](https://github.com/SonyResearch/Woosh) | SFX foundation model (T2A, V2A), CPU install supported | MIT / Apache-2.0 | **CC-BY-NC 4.0** | Non-commercial weights |
| [haoheliu/AudioLDM2](https://github.com/haoheliu/AudioLDM2) (`cvssp/audioldm2*`) | Text-to-audio/music/speech LDM; last checkpoints 2023 | **CC-BY-NC-SA 4.0** (repo) | **CC-BY-NC-SA 4.0** | Non-commercial; also stale |
| Meta AudioGen / MusicGen (`facebook/audiogen-medium`, `musicgen-*`) | Text-to-SFX / music | MIT | **CC-BY-NC 4.0** | Non-commercial. Third-party "GGUF" repackagings tagged Apache/MIT do **not** change the upstream licence |
| Tango 2 (`declare-lab/tango2`) | Text-to-audio | — | **CC-BY-NC-SA 4.0** | Non-commercial |
| TangoFlux (`declare-lab/TangoFlux`) | Text-to-audio | — | "non-commercial research use only" (card) | Non-commercial |
| MMAudio (`hkchengrex/MMAudio`) | Video-to-audio | MIT | **CC-BY-NC 4.0** | Non-commercial |
| AudioX (`HKUSTAudio/AudioX`) | Anything-to-audio | — | **CC-BY-NC 4.0** | Non-commercial |
| YuE / YuE2 (`m-a-p/*`) | Song generation | — | mixed (YuE-s1 Apache-2.0; **YuE2 CC-BY-NC**) | Vocal-song oriented, 7B, impractical on CPU |

## Strong alternatives, not installed (and why)

| Candidate | Licence | Notes | Status |
|---|---|---|---|
| **Stable Audio 3 small-sfx / medium** (`stabilityai/stable-audio-3-*`) | Stability AI **Community License**: commercial use free for individuals and organisations with **< US$1M annual revenue**, after **registering** at stability.ai/community-license. You must keep a "Powered by Stability AI" notice and the NOTICE file when distributing. Text encoder under Gemma Terms. | Training data documented: 806k recordings licensed from AudioSparx + 473k Freesound CC0/CC-BY/CC-Sampling+. A CPU runtime exists (`cpu-amx`, TFLite). | **Gated** (`gated: auto`). It needs your Hugging Face account to accept the terms, plus an access token. Ready to add as a second backend when you want it |
| Stable Audio Open 1.0 / small | Stability AI Community License (as above) | Older; 47 s / 11 s clips | Gated, superseded by SA3 |
| **ACE-Step 1.5** (`ACE-Music/Ace-Step1.5`) | **MIT** weights; card states training on licensed data and commercial-ready outputs | Best open music model for our use. ≈ 10 GB; designed for < 4 GB **VRAM** GPUs. On this 4-core CPU a minute of music would take far too long | Adapter stub `music.acestep`; install on a CUDA machine (instructions below) |
| Magenta RealTime (`google/magenta-realtime`) | Apache-2.0 code, **CC-BY-4.0** weights; Google claims no rights in outputs | Streaming music model, needs accelerator for real time | Not installed; attribution needed |
| ChatterBox (`ResembleAI/chatterbox`), VibeVoice-1.5B | MIT | Expressive TTS alternatives to Kokoro | Not needed; Kokoro is modular, so either can be added as a backend |
| Demucs / htdemucs | MIT code and weights | Source separation (e.g. pull voice out of a noisy take) | Not installed; noisereduce covers current cleanup needs |

## Installation (reproducible)

```bash
# main environment (Python 3.13)
pip install -r requirements.txt            # numpy scipy soundfile kokoro-onnx pedalboard pyloudnorm noisereduce matplotlib
npm install

# MOSS-SoundEffect v2.0 — isolated Python 3.12 venv, CPU-only torch (~1.7 GB) + weights (~11 GB)
pip install uv
cd audio/models
git clone --depth 1 https://github.com/OpenMOSS/MOSS-TTS.git moss-tts-src
uv venv --python 3.12 venv-moss
VIRTUAL_ENV=$PWD/venv-moss uv pip install --index-url https://download.pytorch.org/whl/cpu torch==2.9.0 torchaudio==2.9.0
VIRTUAL_ENV=$PWD/venv-moss uv pip install -e ./moss-tts-src/moss_soundeffect_v2
venv-moss/bin/python -c "from huggingface_hub import snapshot_download as d; d('OpenMOSS-Team/MOSS-SoundEffect-v2.0', local_dir='weights/MOSS-SoundEffect-v2.0')"
# on a CUDA machine: use the cu128 torch wheels instead (see the upstream README) — generation drops to seconds.
```

Model paths are configurable in `audio/studio/library.py` (`MODEL_DIR`, `MOSS_WEIGHTS`). If MOSS is
missing, every sound request falls back to its procedural recipe, so the pipeline never depends on one model.

**Memory note.** The upstream loader materialises the 1.3B DiT in fp32 twice (≈ 11 GB peak) and was
OOM-killed here. `audio/engines/moss_worker.py` works around this:
1. It encodes all prompts with the text encoder first, caches the embeddings, and frees the encoder.
2. It then builds the DiT on the meta device and streams the weights to bf16.

Peak RSS falls to ≈ 6 GB. The model always denoises a full 30 s latent, so one call costs about the
same for a 3 s effect as for a 30 s bed.

ACE-Step 1.5 (GPU machine): `git clone https://github.com/ace-step/ACE-Step-1.5`, follow its README
(`uv sync`), then implement `music.acestep()` to call its pipeline with `duration`, `prompt` and `seed`.

## Licence hygiene in the pipeline
- `audio/library/index.json` stores, for every sound: backend, prompt or recipe, seed, all variations
  with QC scores, the selected take, and the licence text.
- Human recordings are only ever read, and their processed copies are stored separately.
- No third-party recordings are used. To add Freesound or other library material, store its licence in
  the library entry and use only CC0 or CC-BY (credit it in the video description).

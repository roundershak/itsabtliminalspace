# LIMINAL WORLDS

*Places that feel familiar, even though you've never been there.*

A production system for an original liminal-space channel. Every location is built as a real 3D
environment, every camera move is choreographed, and every sound is synthesised. Nothing is a
slideshow of stills and nothing is stock. The system renders finished, loudness-normalised MP4s for
Shorts/Reels/TikTok (1080×1920) and YouTube (1920×1080).

| # | Video | Location | Mode | Length | Narration |
|---|---|---|---|---|---|
| 1 | **The Summer That Never Ended** | [The Halcyon Baths](locations/the-halcyon-baths.md) | A · Peaceful | 20 s loop | — |
| 2 | **Why Does This Place Feel Familiar?** | [The Threshold House](locations/the-threshold-house.md) | C · Dreamcore | 54.5 s loop | Kokoro TTS or your voice |
| 3 | **The Endless Yellow Hallway** | [The Meridian Annex](locations/the-meridian-annex.md) | B · Backrooms | 56 s | — (told by signage) |

Creative bible: [docs/universe.md](docs/universe.md) · shot lists: `projects/*/shotlist.md` · prompts for photoreal external plates: [prompts/](prompts/).

---

## How it works

```
narration.json ─► tools/voiceover.py ─► voice WAV + beat timing + SRT/ASS
                                             │
projects/<id>/scene.js ─► engine/render.mjs (headless Chromium, WebGL) ─► raw RGBA ─► x264 ─► video
          │  exports event times (doors, footsteps, flickers…)
          ▼
projects/<id>/sound.py ─► audio/lib/dsp.py ─► stems (ambience/effects/music/transitions/voice) + mix
                                             │
                                  lw.py mux ─► two-pass loudnorm −14 LUFS / −1.5 dBTP ─► exports/<id>/*.mp4
```

* **Picture.** Three.js scenes with hand-written GLSL. Sunlight is computed analytically through each
  building's real openings: roof lanterns, window mullions, door frames, column shadows. Shadows, caustics
  and volumetric light shafts therefore come from the same geometry. The engine also provides planar
  reflections (water, terrazzo), render-to-texture portals, instanced architecture, a ray-marched
  volumetric pass, bloom/halation and a film grade (ACES, lift/gamma/gain, grain, chromatic aberration).
  Rendering is deterministic: time comes from the frame index and randomness is seeded.
* **One timeline.** Narrated scenes read the voiceover's beat timing, so door crossings land on beat
  changes. Each scene exports its event times, and the sound design places every footstep, flicker,
  relay and transition from them.
* **Sound.** Synthesised from noise, oscillators, filters and synthetic convolution reverbs. Every room
  has its own acoustic. The layers are ambience, effects, music, transitions and voice, and each is
  written as its own stem. Music ducks under the voice. Silence is used on purpose.
* **Formats.** `--format vertical|horizontal` gives an independent composition: each scene sets its own
  FOV, framing and camera offsets per format. Nothing is cropped.

## Quick start

```bash
npm install                      # three.js
pip install -r requirements.txt  # numpy, scipy, soundfile, kokoro-onnx
python3 lw.py status

python3 lw.py build p01-summer-that-never-ended                     # 20 s, vertical
python3 lw.py build p01-summer-that-never-ended --format horizontal # 16:9 composition
python3 lw.py build p02-why-does-this-place-feel-familiar --vo kokoro
python3 lw.py build p03-endless-yellow-hallway

python3 lw.py stills p03-endless-yellow-hallway --at 0,27,33,50 --scale .5   # quick look-dev frames
python3 lw.py build <id> --preview                                           # half-res fast draft
```

Outputs go to `exports/<id>/`: the MP4, a captioned MP4 and SRT for narrated projects, and a JSON
sidecar. Intermediate stems and renders go to `build/<id>/`.

## Voiceover: three modes

| Mode | What happens |
|---|---|
| `--vo human` | Put your recording at `voiceover/<id>/human/narration.wav` (or mp3/m4a/flac). It is **read-only**: never trimmed, overwritten or deleted. Beat timing comes from an Audacity `cues.txt` if present, otherwise from detected pauses, otherwise from proportions. **The edit re-times itself to your recording.** |
| `--vo kokoro` | Local Kokoro TTS (`kokoro-onnx`, CPU). Configure the voice, speed, per-beat pauses, pronunciation respellings, or per-segment IPA phonemes in `narration.json`/`project.json`. Output goes to `voiceover/<id>/kokoro/<voice>_<speed>.wav`. |
| `--vo none` | Ambient only. |

Every narrated build writes `voiceover/<id>/timing_<mode>.json` (beats and caption timing) and
`subtitles/<id>/<id>_<mode>.srt`, plus `.ass` files for burned captions in both aspect ratios.

```bash
python3 tools/voiceover.py <id> --mode kokoro --list-voices
python3 lw.py voiceover p02-why-does-this-place-feel-familiar --vo kokoro --voice bf_emma --speed 0.9
python3 lw.py build     p02-why-does-this-place-feel-familiar --vo human
```

**About Kokoro.** The official `kokoro` PyTorch package only supports Python < 3.13, and this
environment runs Python 3.13. The pipeline therefore uses **`kokoro-onnx`** with the official
Kokoro v1.0 weights. The weights (≈ 350 MB) download into `models/` on first use and are not committed.
The default voice is `af_heart` at speed 0.92. Kokoro's phonemiser already pronounces "déjà vu"
correctly (`dˌeɪʒɑː vˈuː`), so `pronunciations` is empty for P2.

## Starting a new video

```bash
python3 lw.py new p04-the-hotel-that-was-always-checkout --title "The Hotel That Was Always Checkout" --mode dreamcore --narrated
```

This copies `templates/` into a working scene (a small sunlit room), a sound design, `project.json`,
`narration.json` and a shot-list skeleton. A scene module exports
`({duration, render(t, frame), events})`. The engine helpers are in `engine/lib/core.js`:
`surfaceFactory`, `Post`, `wallWithHoles`, `pchip`, `splinePath`, `textTexture` and more.

## Repository layout

```
lw.py                  pipeline CLI (status / new / voiceover / stills / render / audio / mux / build)
engine/                renderer (render.mjs, server.mjs, stage.html) and the shared GLSL/three.js core
audio/lib/dsp.py       synthesis, filters, convolution reverb, ducking, stems
tools/voiceover.py     human / Kokoro / none voiceover, timing, subtitles
projects/<id>/         project.json, scene.js, sound.py, shotlist.md (+ narration.json, script.md)
locations/             the location bible
prompts/               shot-by-shot prompts for external video-generation tools
voiceover/<id>/        human/ (your recordings, read-only), kokoro/ (generated), timing_*.json
subtitles/<id>/        SRT + ASS
templates/             scaffolding for new projects
docs/universe.md       brand, modes, house rules
exports/               final MP4s (gitignored; large)
```

## Environment notes

Verified in the build container: ffmpeg 6.1 (libx264, AAC, libass), Node 22, Playwright's Chromium,
Python 3.13 with numpy, scipy and soundfile, ImageMagick, and Kokoro via kokoro-onnx 0.4 with ONNX Runtime 1.29.

Not present: Blender, a GPU, sox and espeak. No Blender is needed. Without a GPU, Chromium renders WebGL
on the CPU with SwiftShader:

| Project | Frames | Render speed (4 CPU cores) |
|---|---|---|
| P1 | 600 | ≈ 0.55 fps (18 min) |
| P2 | 1634 | ≈ 0.28 fps (~100 min) |
| P3 | 1680 | see the render log |

The same renderer runs 50–100× faster on a machine with a GPU. To use one, launch Chromium with
hardware GL: remove `--use-angle=swiftshader` in `engine/render.mjs`.

**Long-form (5–30 min).** Long videos are supported by the same scene contract, because duration is
just a number. On CPU, a 10-minute 16:9 render takes about 10–20 h, so long-form realistically wants a
GPU machine. Build long-form as *continuous* journeys or slowly evolving loops (light changing,
weather, camera drift), never a repeated short loop or a still image.

**Exports are large.** The masters are encoded at CRF 16 with `tune=grain` (≈ 45 Mb/s) so that platform
re-encoding has clean source material. They are gitignored, because GitHub rejects files over 100 MB.

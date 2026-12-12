# Visual production plan — stock-first hybrid (Dec 2026)

Audience: United States. All narration, captions, titles and metadata are in natural US English.
`WhyDoesThisPlaceFeelFamiliar_vertical_captioned.mp4` (P2) is a disposable test. It is used only as a
pacing and visual reference and will not be published.

## 1. Audit (read-only, before any change)
- **Pipeline:**
  - `lw.py` orchestrates the WebGL engine (`engine/render.mjs` plus `projects/*/scene.js`), the optional Blender engine (`engine/blender/`), voiceover (`tools/voiceover.py`, Kokoro), the procedural audio and the cue-sheet audio studio (`audio/`), and the mux and loudness steps.
  - The hybrid stock editor is `edit/editor.py`, driven by `edit/build.py`, with the stock library in `stock/`.
  - Outputs go to `exports/<project>/`; intermediates go to `build/<project>/`.
  - The look standards are in `references/` (`VISUAL_BIBLE.md`, `visual_targets.json`, `tools/reference_tools.py check`).
- **Active work:** no render, encode or lock is running. The paused P5 Blender frames (`build/p05-impossible-staircase/video_vertical_once_frames/`) are left as they are.
- **Hardware:**
  - Cloud container: 4 CPU cores, 15 GB RAM, no GPU. WebGL renders at about 0.3 fps; Blender runs as `bpy` 5.3.1 on CPU only.
  - The user's RTX 3050 Ti laptop isn't reachable from this session, so no GPU work is planned here.
- **Test video, measured** (6 frames, `reference_tools.py check`): black point p5 0.49–0.67 (target 0.04–0.22), mean luma 0.66–0.80, saturation 0.05–0.09. The images are flat, milky and nearly colourless, and every location shares the same pastel haze.
- **Stock access** (probed earlier in this project):
  - Pexels and Pixabay put browser challenges on automated requests, so they're not used from this session (no bypassing).
  - Mixkit and Coverr pages are reachable.
  - The project's licence record is `stock/library.json` plus the new `assets/licenses/ASSET_LICENSES.md`.

## 2. Keep
Narration timing, caption generation, the cue-sheet audio studio, loudness and QC, the x264 export settings, and the editor's sub-pixel moves and transitions. **Already-rendered engine footage is reused, not re-rendered:**
- P1 Halcyon Baths: `exports/p01-…/…_vertical.mp4`
- P2 picture: `build/p02-…/video_vertical_kokoro.mp4` (school corridor, waiting room, stairwell, hotel corridor, clouds)

## 3. Visual direction
- **Stronger but controlled contrast.** Real blacks (p5 about 0.03–0.08), darker midtones (mean luma about 0.22–0.38), highlights held below clipping.
- **Texture and depth.** Mild clarity and local contrast, real grain, a vignette that guides the eye, and fog only *behind* the subject, never over it.
- **Distinct locations.** Each location gets its own grade (below) instead of one shared pastel wash.
- **Varied framing and motion.** Off-axis corridors, low pool-level frames and high wide frames, with a different move on every shot (push, lateral drift, rise, static hold). No two consecutive shots share a move.
- **Readable captions over dark and bright shots.** White text with a dark outline and a soft translucent box behind it, sitting in the lower third and clear of the bottom UI.

### Per-location identity (adapted to the story and footage)
| Location | Palette | Grade intent |
|---|---|---|
| Yellow office corridor | Sickly fluorescent green-yellow, amber practicals, olive shadows | Green push in the mids, amber highlights, crushed but detailed shadows |
| Poolrooms | Deep cyan and teal water, cool white tile, dark blue shadows | Teal or cyan split, high clarity on water reflections, darker deep end |
| Empty hotel | Cold slate-blue corridor, isolated warm sconces | Cool desaturated base; warm highlights kept warm (split tone), heavy vignette |
| Empty mall | Muted green-gray, amber signage and light | Low saturation, green-gray mids, amber highlights |
| Impossible staircase (custom) | Concrete gray, one warm lamp per floor | Neutral, high local contrast, fog to black above |

## 4. Shot sourcing (≈ 40 s preview, "The Places That Wait for You")
| Beat | Location | Source | Why |
|---|---|---|---|
| Hook | Yellow office corridor | **Stock** (real drop ceiling and fluorescents) or **engine fallback** | Real surfaces sell the opening |
| 2 | Poolrooms | **Stock** pool clip + **existing P1 render** regraded deep teal | Real water, then the impossible endless hall |
| 3 | Empty hotel | **Existing P2 hotel-corridor footage** regraded slate blue + warm sconces | Already rendered, story-specific |
| 4 | Empty mall | **Stock** | Hard to build convincingly; stock is cheap |
| Final | Impossible staircase | **Blender** (custom geometry, seamless loop) | No stock exists for an endless stairwell; 3.2k triangles, 4 s loop |

Blender is used for **one shot only**, because only that shot needs geometry that doesn't exist. On this CPU it renders at reduced resolution (432×768, then upscaled). On the RTX laptop it would render at full resolution with the same script.

## 5. Stock rules
- Only official sites, chosen and downloaded one item at a time. No APIs, no scraping, no bulk downloads, no watermarked previews.
- Mixkit: only items marked **Free License** on their own page.
- No logos, brands or recognisable people. No copying of specific creators' Backrooms images.
- Every item is recorded in `assets/licenses/ASSET_LICENSES.md` with filename, page URL, creator, date and licence, and imported into `stock/library.json`.
- If no suitable licensed clip can be verified for a location, the plan falls back to existing engine footage, and the summary says so.

## 6. Changes (additive; nothing is overwritten)
- `edit/editor.py`: optional per-shot `look` presets (named location grades), clarity and local contrast, split toning. Existing EDLs behave exactly as before.
- `edit/looks.py` (new): the location look presets.
- `tools/voiceover.py`: an optional caption box style (opaque backing for readability); existing styles unchanged.
- New project `projects/p06-the-places-that-wait/`: `project.json`, US-English `narration.json`, `edit.json`, `audio.json`.
- `assets/stock/files/…` (gitignored) and `assets/licenses/ASSET_LICENSES.md` (tracked).
- Outputs:
  - `build/p06-the-places-that-wait/` (intermediates)
  - `exports/p06-the-places-that-wait/` (preview MP4, SRT, report)
  - The Blender shot resumes into its own existing P5 frames folder, and its output is a new file.
- **Active-render safety:** nothing is running. New work only reads existing renders (P1 and P2 masters) and writes to new folders. Existing exports, voices and subtitles are checksum-verified before and after.

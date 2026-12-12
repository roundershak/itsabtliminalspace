# LIMINAL WORLDS — Visual Bible

> **Photorealistic, dreamlike, architecturally specific.**
> Every place must feel like it exists somewhere, and that you can almost remember being there.

This is the permanent creative standard for all Liminal Worlds productions. The companion documents
go deeper:
[COLOR_AND_LIGHTING_GUIDE](COLOR_AND_LIGHTING_GUIDE.md) ·
[ARCHITECTURE_GUIDE](ARCHITECTURE_GUIDE.md) ·
[CAMERA_LANGUAGE](CAMERA_LANGUAGE.md) ·
[VISUAL_QUALITY_CHECKLIST](VISUAL_QUALITY_CHECKLIST.md) ·
[REFERENCE_INDEX](REFERENCE_INDEX.md) ·
measurable targets in [`visual_targets.json`](00_MASTER_VISUAL_IDENTITY/visual_rules/visual_targets.json).

---

## 1. What the founding moodboards say
Two boards were supplied (31 images). They are kept whole in
`00_MASTER_VISUAL_IDENTITY/master_moodboard/`, and each tile is filed and annotated in its category.
Measured and observed together, they say:

| Dimension | Observation | Measured |
|---|---|---|
| **Light** | Almost every frame has **one dominant, motivated light source**: low sun through glazing, a skylight, a sconce, a fluorescent strip, a single lamp in fog. Light enters from *somewhere you can point to*. | — |
| **Tone** | Low contrast, **lifted but present blacks, no blown highlights**. The images feel remembered: soft, never punchy. | black point (p5) ≈ 0.11–0.18 · white point (p95) ≈ 0.38–0.63 · luma σ ≈ 0.09–0.14 · clipped highlights < 0.5 % |
| **Colour** | One warm and one cool family in tension: golden sun against teal water; pink window against grey room; amber lamp against lavender fog. Backrooms frames are the exception, being near-monochrome yellow-olive. | saturation: Backrooms 0.68 · Peaceful 0.41 · Night 0.36 · Dreamcore 0.28 |
| **Architecture** | Late-20th-century public buildings: pools, malls, hotels, schools, car parks, glasshouses. Real hardware (ladders, escalators, lockers, CRTs, sconces) anchors the realism. | — |
| **Surrealism** | Usually **one impossible element** in a believable world: a frame on a hill, a stair in the clouds, a flooded arcade, a window opening onto sky. | — |
| **Camera** | Eye height (1.5–1.7 m), wide but undistorted lenses, frequent one-point perspective, empty foregrounds. | — |
| **Emotion** | Calm isolation. Nothing threatens. The unease comes from *absence*: no people, no sound, no time. | — |

### What the boards get wrong (we do not inherit these)
- **Repetition.** Two of the 16 grid tiles are the same yellow corridor, and over a third of all tiles are centred one-point corridors.
- **Grade as design.** Several frames are pink or purple all over, so colour replaces specificity.
- **AI tells.** Over-polished floors, blob signage, oversized moons, perfectly arranged furniture, assets with no contact shadow.
- **Quotations.** A red-carpet hotel corridor (horror cliché), a neon MOTEL sign in rain (noir cliché), a stairway to a glowing door (literal heaven).

## 2. The four atmospheric modes
| Mode | The viewer feels | Light | Palette | Must have | Never |
|---|---|---|---|---|---|
| **Peaceful Liminal** | nostalgia, calm, safe isolation | warm low sun or bright overcast; light patches on floors; reflections | warm highlights / cool water or shade, mid-key | a sense of *afternoon*; water, glass or polished floors that hold reflections | horror beats, flicker, darkness |
| **Backrooms & Mystery** | curiosity → disorientation → quiet dread | flat fluorescent; per-fixture pools; dead or dying lamps | mustard, olive, nicotine white, one accent (EXIT red, daylight blue) | repetition with an *error* in it: wrong number, a door that shouldn't be there | monsters, figures, chase, pure black |
| **Dreamcore & Nature** | wonder, unreality, gentle déjà vu | soft golden hour or skylight haze; volumetrics used sparingly | pastels used as **accents**, not a filter | one impossible join between architecture and nature or sky | "everything pink", stock heaven imagery |
| **Night & Fog** | solitude, hush, distance | practical lights (sodium, sconce, window) in real fog; wet surfaces | cool fog + one warm practical | fog that *reveals* depth planes; wet reflections | darkness that only hides; crushed blacks |

## 3. Global rules (non-negotiable)
1. **Photoreal first, surreal second.** Materials, light falloff, reflections and scale must be believable. Impossibility is always intentional and singular.
2. **Motivated light.** Every light has a source the viewer could find.
3. **Restraint in post.** No excessive bloom, lens flares, random particles, faux-HDR or oversaturation. Haze must never erase the architecture.
4. **No default corridor.** A centred one-point corridor is allowed when the story needs it. It is never the opening frame and never in two consecutive videos.
5. **Each video owns its palette.** Do not force yellow, blue or purple everywhere. Decide the palette per location in its shot list.
6. **No text, logos, watermarks, HUDs or subtitles in reference images.** Diegetic signage inside a scene is allowed when it serves the story.
7. **Specific over generic.** Name the building, the decade, the fixtures. A "hotel corridor" is not enough; "4th floor, diamond carpet, brass numbers 401–412, one DO NOT DISTURB sign" is.
8. **Measured, not guessed.** Check frames with `python3 tools/reference_tools.py check <mode> <frames…>` against `visual_targets.json`.

## 4. Where our own renders stand (gap analysis, Dec 2026)
I measured frames from the first three videos against the reference language:

| Video | Black point p5 | Mean luma | Verdict |
|---|---|---|---|
| P1 The Halcyon Baths | 0.51–0.59 | 0.73–0.76 | **Too milky / bright**: haze and lift wash the shadows out |
| P2 The Threshold House | 0.51–0.68 | 0.70–0.81 | Too milky; the cloud section is almost shadowless |
| P3 The Meridian Annex | 0.30–0.40 | 0.57–0.62 | Too bright for Backrooms; 2.6–3 % clipped panel highlights |

**Fixes for the next pass.** Lower `grade.lift` to about 0 and exposure by 0.3–0.5 stop. Cut volumetric and fog density by about 40 %. Keep `white_point_p95` below about 0.8. Let shadows reach 0.05–0.15 with real colour in them.
Composition is the other gap: all three videos open on centred, symmetric frames. The next video should open off-axis (see CAMERA_LANGUAGE §2).

## 5. How to use the library
- Before designing a location, pull 3–6 references from its categories and write down **what to borrow and what to avoid**. Do not copy compositions.
- Add new references only through the workflow in [REFERENCE_INDEX.md](REFERENCE_INDEX.md): category, source, licence, observations.
- The supplied moodboard tiles are **internal inspiration only**. Their origin is unknown and they are likely AI-generated, so they are never published, traced, or used in a thumbnail.

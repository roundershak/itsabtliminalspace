# Colour & Lighting Guide

Numbers are from `tools/reference_tools.py measure` (sRGB frame statistics, 0–1). Machine-readable
targets: [`00_MASTER_VISUAL_IDENTITY/visual_rules/visual_targets.json`](00_MASTER_VISUAL_IDENTITY/visual_rules/visual_targets.json).
Measured palette sheets: `00_MASTER_VISUAL_IDENTITY/color_palette/*_palettes.png`.

## 1. Measured reference language
| Category (refs) | Mean luma | Black p5 | White p95 | Contrast σ | Saturation | Warm−cool |
|---|---|---|---|---|---|---|
| Peaceful (10) | 0.35 | 0.18 | 0.62 | 0.14 | 0.41 | +0.15 |
| Backrooms (5) | 0.29 | 0.17 | 0.44 | 0.10 | 0.68 | +0.26 |
| Dreamcore (7) | 0.36 | 0.18 | 0.59 | 0.12 | 0.28 | +0.01 |
| Night & Fog (6) | 0.23 | 0.11 | 0.38 | 0.09 | 0.36 | −0.02 |

**Reading:** the whole library lives in a compressed middle band. Blacks are lifted to about 0.1–0.2
but never vanish, highlights are held well below clipping, and contrast is soft. That *is* the
"memory" look. Get it from light and lens behaviour, not from a fog filter over everything.

## 2. Light, by mode
### Peaceful Liminal
- **Key:** low sun at 15–40° elevation through architecture (glazing bars, windows, skylights). It lays geometric patches on floors and walls.
- **Fill:** bright skylight or bounce. Shadows stay readable and slightly cool.
- **Signature:** reflections in water or polished floors double the key light. Caustics only where real sun hits real water.
- **Palette:** golden / honey highlights · teal / aqua water · chalk / cream architecture · sky blue.
- **Avoid:** orange everything, flare across the lens, haze above about 15 % frame veil.

### Backrooms & Mystery
- **Key:** ceiling fluorescents at a real spacing (e.g. 1.2 m panels every 2.4 m). Each makes a pool of light, with darker gaps between.
- **Colour:** fluorescent green-yellow (~4000 K with a green spike) on yellow surfaces gives the mustard-olive monochrome.
- **Accent (one only):** EXIT red, a sliver of daylight blue, or a dark doorway.
- **Behaviour:** light is a character. Flicker, failure and darkness spread *physically*, panel by panel.
- **Avoid:** pure black frames, clipped white panels (keep p95 under about 0.8), "horror green".

### Dreamcore & Nature
- **Key:** soft golden hour or diffused skylight. Volumetric shafts only where an aperture justifies them.
- **Palette:** pastels as **accents** against neutral architecture: a pink sky in one window, a mint wall, a peach horizon. Dreamcore measures as the *least* saturated mode (0.28). Pastel does not mean saturated.
- **Sky:** real cloud structure, with atmospheric perspective between camera and distant objects.
- **Avoid:** whole-frame pink or purple grades and over-sharp moons.

### Night & Fog
- **Key:** practicals only (sodium lamp, sconce, lit windows, moon through mist), each with a fog halo.
- **Fog:** exponential with distance, so near objects keep contrast while background planes stack. Fog colour sits *below* the brightness of the lights in it.
- **Surfaces:** wet asphalt and tiles reflect the practicals. This is where most night detail comes from.
- **Palette:** cool blue-grey or violet fog plus one warm practical (2000–2700 K).
- **Avoid:** darkness used to hide unfinished detail, and mud (p5 below 0.03).

## 3. Colour relationships that recur (and work)
| Pair | Example in library |
|---|---|
| warm sun ↔ teal water | `a_r1c1_pool_glass_dome_golden_hour`, `b_01_pool_tropical_hall_sunset`, LW Halcyon Baths |
| cool interior ↔ pink window | `a_r2c2_classroom_dusk`, `a_r3c2_empty_room_sky_window` |
| amber practical ↔ lavender fog | `a_r2c4_foggy_park_lamp_bench`, `b_04_motel_lot_fog_rain_neon` |
| mustard monochrome ↔ one red accent | `b_02_yellow_pillar_hall`, LW Meridian Annex (EXIT) |
| white architecture ↔ cumulus sky | `a_r2c1_door_frame_on_hill_clouds`, `a_r3c3_arch_stair_in_clouds` |

## 4. Grading recipe (engine `Post` grade)
Start here and adjust per location:

| Parameter | Peaceful | Backrooms | Dreamcore | Night |
|---|---|---|---|---|
| exposure | 0.75 | 0.85 | 0.8 | 0.7 |
| lift (RGB) | 0.00–0.01 | 0.005 | 0.01 | 0.00 |
| contrast | 1.02 | 1.05 | 0.98 | 1.0 |
| saturation | 1.0 | 0.85 | 0.9 | 0.85 |
| bloom strength / threshold | 0.15 / 1.8 | 0.2 / 1.2 | 0.25 / 1.4 | 0.3 / 1.0 |
| volumetric density | ≤ 0.03 | 0 | ≤ 0.04 | fog via scene, ≤ 0.02 |
| grain | 0.02–0.03 | 0.04–0.05 | 0.03 | 0.04 |

Then check the frames: `python3 tools/reference_tools.py check <mode> frame1.png frame2.png …`

## 5. Known gaps in current renders
P1–P3 measure far brighter and flatter than the references: p5 black point 0.30–0.68 against about
0.17, and mean luma 0.57–0.81 against about 0.30. The milky veil comes from fog colour, volumetric
density and grade lift stacking up. See VISUAL_BIBLE §4.

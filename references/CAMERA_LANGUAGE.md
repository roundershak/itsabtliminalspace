# Camera Language

## 1. Defaults
| | Vertical 9:16 | Horizontal 16:9 |
|---|---|---|
| Height | eye level 1.5–1.7 m (walking); water level 0.3–0.5 m (pools); deliberate high or overhead for reveals | same |
| Vertical FOV | 62–74° (≈ 15–18 mm full-frame equivalent across the short side) | 44–52° (≈ 24–28 mm) |
| Verticals | straight; no fisheye; barrel warp ≤ 0.03 | same |
| Speed | Peaceful 0.8–1.2 m/s · Backrooms walking 1.4–1.7 m/s · Dreamcore 1.2–1.8 m/s | same |

Compose each aspect ratio independently: a vertical frame stacks floor, subject and ceiling; a
horizontal frame uses the side walls and the horizon. Never crop one into the other.

## 2. Composition vocabulary (`05_CAMERA_AND_COMPOSITION`)
| Device | Use it for | Library |
|---|---|---|
| **Wide establishing** | scale and emptiness; the first understanding of the place | `wide_establishing_shots`, LW Meridian grid top view |
| **Symmetry** | formality, stillness, a "set" feeling; radial symmetry for rotundas | `symmetrical_compositions` |
| **Deep perspective** | infinity and repetition. Use rarely: it is the most overused liminal frame | `deep_perspective` |
| **Off-axis perspective** (⅓ wall, ⅔ depth) | the default for corridors; more natural and more uneasy than dead centre | *needs references* |
| **Reflections** | doubling, unreality, calm (water, terrazzo, wet asphalt) | `reflections`, `06/tiles_and_water` |
| **Frame within frame** | reveals and portals: a window onto sky, an arch onto landscape, a door onto another room | `framing_and_reveals` |
| **Foreground occlusion** | depth and discovery: a pillar, a plant or a door frame sliding past | *needs references* |

**Rule of variety.** Across any two consecutive videos, the opening frames must use different devices.

## 3. Movement vocabulary
| Move | Feeling | Mode | Used in |
|---|---|---|---|
| Slow glide forward | calm drift, being carried | Peaceful | P1 |
| Rise and fall (crane) | breathing, revealing the space above | Peaceful | P1 (water level → 2 m → water) |
| Handheld walk (bob 2–3 cm at step rate) | first-person presence, unease | Backrooms | P3 |
| One continuous take through doorways | dream logic, connected memory | Dreamcore | P2 |
| Pan to reveal | discovery inside a room | any | P2 waiting room |
| Vertical rise through a ceiling → top-down | architectural cutaway, "what this place really is" | Backrooms / Dreamcore | P3 |
| Dolly-zoom (move in while widening the FOV) | space stretching, impossible length | Backrooms | P3 |
| Locked-off static frame + environmental motion | long-form calm, study / sleep videos | Long-form | *planned* |
| Portal / match cut through a frame | seamless transition between places, loops | Dreamcore | P2 (lone door) |

Do **not** repeat the same movement as the main device in consecutive videos. Never use generic
drone orbits, random slow zooms, or a shaky cam without a reason.

## 4. Pacing
- **Shorts:** the first 1–2 s must already contain the location's discovery or a question. Peaceful videos then breathe; mystery videos escalate one architectural step at a time.
- **Loops:** end on, or one frame before, the first frame.
- **Long-form:** continuous, slow, environmental variation (light changing, weather, drift). No static images.

## 5. Library gaps for camera
There are no references yet for off-axis corridor framing, foreground occlusion, or overhead and plan
views of real buildings. `camera_movement/` should hold short clips or contact sheets showing motion,
and is currently empty.

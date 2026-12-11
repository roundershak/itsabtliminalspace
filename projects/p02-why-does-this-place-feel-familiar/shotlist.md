# P2 — Why Does This Place Feel Familiar?
**Location:** The Threshold House · **Mode:** C — Dreamcore / liminal mystery · **Format:** ~54 s, 9:16, narrated (EN)

## Concept
A single continuous take through five transitional spaces. Each door crossing lands exactly on a
narration beat change, so the building *is* the argument. The last door stands alone on the clouds
and opens onto the first corridor: the video loops frame-exactly.

## Beat-driven shot list (timings from the Kokoro take; a human take re-times everything automatically)
| Beat | Kokoro time | Space | Camera | Picture → idea |
|---|---|---|---|---|
| hook | 0.6–5.5 | A school corridor | glide down the centre at 1.6 m/s | sunlit terrazzo, lockers — "why does part of you remember it?" |
| threshold | 5.5–11.9 | A → door | approach WAITING ROOM sign, through the open double doors on the beat | "Hallways. Stairwells. Waiting rooms." — we pass through one |
| purpose | 11.9–20.3 | B waiting room | gaze drifts left to rows of empty chairs facing the windows, then back to STAIRS; clock stopped at 4:40, queue stuck on 07 | "a place without its purpose feels unfinished" |
| pattern | 20.3–29.5 | C stairwell | climb 29 steps toward the tall window; plate **4** | "Pale walls. Quiet light. A door at the far end." |
| match | 29.5–44.2 | D hotel corridor | long dolly down rooms 401–412 toward the open door at the far end, sunset pouring in | "your brain whispers: I know this" — the pattern repeats |
| sky | 44.2–47.8 | E clouds | step out onto the clouds; a lone door stands ahead | "Familiar. Without a memory to belong to." |
| return | 47.8–54.5 | E → A | approach the door: the school corridor is inside it; pass through — first frame | "you've been almost here. Many times." **loop** |

## Narration
See `narration.json` (the source of truth) and `script.md` (recording guide).
Fact check: "people felt déjà vu inside virtual rooms, simply because the layout echoed a room they had forgotten" —
Cleary et al., 2012, *Consciousness and Cognition*: déjà vu reports rose when a new virtual scene's spatial layout
matched a studied scene that participants could not recall.

## Audio direction
Room-specific acoustics and room tones, crossfaded at each door (events exported by the scene).
A soft air swell at every threshold, a brighter swell opening onto the sky, and a reversed bloom that lands on the portal.
Music ducks 8 dB under the voice. The waiting-room clock is stopped — no ticking.

## Export
`…_vertical_kokoro.mp4` (clean) and `…_vertical_kokoro_captioned.mp4` (burned-in captions, safe area 30 % from the bottom), plus `.srt`.
With your own voice: `python3 lw.py build p02-why-does-this-place-feel-familiar --vo human` → `…_vertical_human*.mp4`.

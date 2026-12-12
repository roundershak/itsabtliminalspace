# CURRENT PROGRESS (hybrid pipeline) — updated 2026-12-12

## Done
- **Hybrid pipeline code**:
  - `stock/library.py`: Commons/Pexels/Pixabay adapters, licence policy (CC0/PD/CC-BY OK; BY-SA flagged; NC/ND refused), de-duplicated cache `assets/stock/library.json`.
  - `stock/inbox.py`: imports files you download yourself, using `assets/stock/inbox/sources.csv`.
  - `edit/editor.py`: EDL → sub-pixel moves, grade-match to `visual_targets.json`, dissolve/dip, halation/vignette/grain.
  - `edit/build.py`: narration → beat-timed shots → render → audio studio → mux, with timing in `build/<id>/production_time.json`.
- Editor verified on our own P1 render (preview, 9 s in 26 s).
- Test project skeleton: `projects/p04-the-pool-after-closing/` (`project.json`, `narration.json`, `audio.json`). **`edit.json` is still to be written once the clips arrive.**

## Blocked / decisions
- Pexels key declined; Pixabay key not injectable; Mixkit terms forbid scripted downloads; Internet Archive licences unreliable.
- Wikimedia Commons is rate-limiting this IP (429 on both API and upload hosts). A background retry is downloading 2 clips (a PD indoor pool and a CC-BY Moscow metro corridor); they may or may not land.
- **The user will download clips** into `assets/stock/inbox/` (wishlist in its `README.md`).

## Next steps
1. `python3 -m stock.inbox` (import the clips; check licences).
2. Write `projects/p04-.../edit.json`: shot ids s_open, s_water, s_ladder, s_corridor, s_light, s_lobby, s_reveal. Use beats hook/quiet/memory/door/reveal. The final shot is the Halcyon Baths engine render (`file:exports/p01-.../..._vertical.mp4`).
3. `python3 -m edit.build p04-the-pool-after-closing --vo kokoro --preview`, review, then without `--preview`. Report `production_time.json`.

## Older open items
- P2 render: parts 0 and 2 need a re-render (`python3 lw.py render p02-why-does-this-place-feel-familiar --vo kokoro --jobs 3 --parallel 1` resumes).
- P3 and the P1 horizontal render are not done.
- P1 MOSS soundtrack: test clip OK (21.5 min per clip, 8.7 GB RSS); the six sounds are not generated.
- Our renders are too milky against the reference targets (see `references/VISUAL_BIBLE.md` §4); the editor's grade-match compensates for that in hybrid edits.

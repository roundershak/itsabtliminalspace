# Your recording goes here

Drop your narration as **`narration.wav`** (or `.flac`, `.mp3`, `.m4a`) in this folder.
The pipeline only ever *reads* this file. It is never trimmed, normalised, overwritten or deleted;
all processing (EQ, de-essing-style presence, loudness) happens on a copy in memory at mix time.

Optional: `cues.txt` — Audacity "Export Labels" format (`start<TAB>end<TAB>beat_id`), one label per beat
id from `projects/p02-why-does-this-place-feel-familiar/narration.json`. Without it, beat boundaries
are found from your pauses (leave ≥ 0.5 s between beats).

Then run:  `python3 lw.py build p02-why-does-this-place-feel-familiar --vo human`

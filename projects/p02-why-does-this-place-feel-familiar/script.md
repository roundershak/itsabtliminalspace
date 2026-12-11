# Narration script — Why Does This Place Feel Familiar?
Target length 50–58 s. Calm, close, slightly amused — like telling a secret, not presenting a documentary.
Leave a clear pause (≥ 0.5 s) between beats: the pipeline detects these pauses to cut the picture.

| Beat id | Line | Delivery |
|---|---|---|
| hook | You've never walked down this hallway. So why does some part of you remember it? | Soft. Land on "remember". |
| threshold | Hallways. Stairwells. Waiting rooms. Places built to be passed through, never to stay in. | Three beats, evenly spaced. |
| purpose | Full of people, you barely notice them. Empty, they lose their purpose. And a place without its purpose feels unfinished. | Slow down on "unfinished". |
| pattern | Your memory doesn't keep every corridor you've ever walked. It keeps the pattern. Pale walls. Quiet light. A door at the far end. | The list is a whisper-list. |
| match | So when a new place fits that pattern, your brain whispers: I know this. Even though you don't. In one study, people felt déjà vu inside virtual rooms, simply because the layout echoed a room they had forgotten. | "I know this" in a different, inner voice. |
| sky | Familiar. Without a memory to belong to. | Almost nothing. |
| return | Maybe you've never been here. But you've been almost here. Many times. | Warm; let "Many times" hang. |

## Recording your own voice (human mode)
1. Record the lines above in order, in one take or several (mono or stereo WAV/FLAC/MP3/M4A; 48 kHz WAV preferred).
2. Save it as `voiceover/p02-why-does-this-place-feel-familiar/human/narration.wav`. Your file is never modified or overwritten.
3. *(Optional, for exact control)* export labels from Audacity as `cues.txt` in the same folder — one label per beat,
   named with the beat ids above (`hook`, `threshold`, …). Without it, the pipeline finds the six longest pauses.
4. `python3 lw.py build p02-why-does-this-place-feel-familiar --vo human`
   The edit stretches to your timing, the subtitles follow your timing, and the music ducks under your voice.

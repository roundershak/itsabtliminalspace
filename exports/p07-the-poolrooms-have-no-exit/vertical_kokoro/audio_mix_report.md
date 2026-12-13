# Audio mix report — p07-the-poolrooms-have-no-exit [vertical_kokoro]
Generated 2026-12-13 09:45 · duration 29.533 s · linear · mode backrooms · narration kokoro · music on

## Automated QC
| Metric | Value |
|---|---|
| Integrated loudness | -14.05 LUFS (target -14) |
| True peak | -1.7 dBTP (ceiling -1.5) |
| Sample peak / clipped runs | -1.71 dBFS / 0 |
| Short-term loudness range (3 s) | -23.6 … -13.1 LUFS · LRA 1.9 LU |
| Spectral centroid | 1046 Hz |
| Energy < 40 Hz / < 120 Hz / > 10 kHz | 0.9% / 1.8% / 1.73% |
| Silence gaps (< −60 dBFS, ≥ 0.75 s) | [(np.float64(28.65), np.float64(29.53))] |
| End level (last 40 ms vs average) | -222.0 dB |


**Issues found:** none

- Voice vs everything else during speech: median **14.7 LU**, worst 3.3 LU (target ≥ 8 LU median)
- Voice vs music during speech: median 21.5 LU, worst 8.8 LU
- Speech-band (1–4 kHz) SNR during speech: **13.4 dB** (target ≥ 12 dB)

### Stems
| Stem | LUFS | Peak dBFS | Centroid Hz | < 120 Hz | > 10 kHz |
|---|---|---|---|---|---|
| voiceover | -13.39 | 1.82 | 998 | 0.1% | 1.60% |
| ambience | -31.58 | -16.58 | 642 | 40.4% | 0.01% |
| foley | -32.79 | -16.03 | 1578 | 0.0% | 0.00% |
| atmos | -29.9 | -19.11 | 673 | 1.6% | 0.00% |
| music | -33.55 | -18.7 | 40 | 100.0% | 0.00% |
| transitions | -42.44 | -32.07 | 1384 | 2.2% | 0.95% |

![spectrogram](final_mix_spectrogram.png)

## Cue sheet (resolved)
| Cue | Track | Start s | End s | Gain dB | Source | Intent |
|---|---|---|---|---|---|---|
| air | amb_main | 0.00 | 27.63 | -12 | library: p07_vent |  |
| water | amb_main | 0.00 | 27.63 | -3 | library: p07_lapping | warm water moving, as if someone just got out |
| drips | foley | 11.26 | 18.84 | -9 | library: p07_drips |  |
| drone | music | 15.55 | 28.63 | -12 | music: drone | tension builds from the count to the twist; stops dead at the end card |
| dip_air | transitions | 17.84 | 19.64 | -20 | recipe: wind |  |
| underwater | atmos | 27.33 | 28.63 | 2 | library: p07_under | the camera goes under: everything muffled |
| voice | dialogue | 0.00 | 29.53 | 0 | voice: True |  |

### Event-synchronised cues
| Cue | Expression | Resolved s |
|---|---|---|
| drips | `event:s_water` | 11.263 |
| drone | `event:s_count-0.6` | 15.554 |
| dip_air | `event:s_sign-1.0` | 17.845 |
| underwater | `event:s_end-1.3` | 27.327 |

## Sounds used (library provenance)
| Id | Backend | Take | Selection | Licence |
|---|---|---|---|---|
| p07_drips | procedural | p07_drips__v1_s23.wav | auto: highest QC score | Original procedural synthesis (Liminal Worlds). Owned; no third-party rights.… |
| p07_lapping | procedural | p07_lapping__v1_s22.wav | auto: highest QC score | Original procedural synthesis (Liminal Worlds). Owned; no third-party rights.… |
| p07_under | procedural | p07_under__v1_s24.wav | auto: highest QC score | Original procedural synthesis (Liminal Worlds). Owned; no third-party rights.… |
| p07_vent | procedural | p07_vent__v1_s21.wav | auto: highest QC score | Original procedural synthesis (Liminal Worlds). Owned; no third-party rights.… |

## Listening checklist (human)
The automated checks above verify levels, peaks, spectrum, gaps and timing. **They are not a listen.**
Before publishing, listen once on headphones and once on a phone speaker, and confirm:
- [ ] the space reads as the location (size, materials, distance) with eyes closed
- [ ] no artefacts in generated sounds (metallic smearing, pre-echo, garbled textures)
- [ ] every synced cue lands with its picture event
- [ ] the ending decays naturally
- [ ] narration is clear over everything, music never competes

Files: `final_mix.wav`, `preview_mix.mp3`, stems (`voiceover.wav`, `ambience.wav`, `foley.wav`, `atmos.wav`, `music.wav`, `transitions.wav`), `tracks/*.wav`, `audio_cue_sheet.json`.

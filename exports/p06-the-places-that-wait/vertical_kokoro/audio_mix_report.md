# Audio mix report — p06-the-places-that-wait [vertical_kokoro]
Generated 2026-12-12 12:49 · duration 27.933 s · linear · mode backrooms · narration kokoro · music on

## Automated QC
| Metric | Value |
|---|---|
| Integrated loudness | -14.07 LUFS (target -14) |
| True peak | -1.7 dBTP (ceiling -1.5) |
| Sample peak / clipped runs | -1.71 dBFS / 0 |
| Short-term loudness range (3 s) | -15.8 … -13.1 LUFS · LRA 2.1 LU |
| Spectral centroid | 900 Hz |
| Energy < 40 Hz / < 120 Hz / > 10 kHz | 0.8% / 6.6% / 1.19% |
| Silence gaps (< −60 dBFS, ≥ 0.75 s) | none |
| End level (last 40 ms vs average) | -40.2 dB |


**Issues found:** none

- Voice vs everything else during speech: median **12.8 LU**, worst 3.4 LU (target ≥ 8 LU median)
- Voice vs music during speech: median 16.7 LU, worst 6.7 LU
- Speech-band (1–4 kHz) SNR during speech: **14.1 dB** (target ≥ 12 dB)

### Stems
| Stem | LUFS | Peak dBFS | Centroid Hz | < 120 Hz | > 10 kHz |
|---|---|---|---|---|---|
| voiceover | -13.7 | 4.18 | 945 | 0.1% | 1.24% |
| ambience | -30.83 | -7.74 | 336 | 60.4% | 0.10% |
| foley | -28.93 | -9.31 | 2985 | 0.3% | 0.78% |
| music | -30.1 | -16.49 | 51 | 100.0% | 0.00% |
| transitions | -38.89 | -28.23 | 1670 | 1.2% | 1.46% |

![spectrogram](final_mix_spectrogram.png)

## Cue sheet (resolved)
| Cue | Track | Start s | End s | Gain dB | Source | Intent |
|---|---|---|---|---|---|---|
| vent_bed | amb_main | 0.00 | 27.93 | -12 | library: p06_vent |  |
| office_hum | amb_secondary | 0.00 | 5.70 | -10 | library: p06_hum |  |
| pool_water | amb_main | 5.10 | 11.07 | -4 | library: p06_lapping |  |
| pool_drips | foley | 7.81 | 10.77 | -10 | library: p06_drips |  |
| hotel_hush | amb_secondary | 10.47 | 15.38 | -6 | library: p06_hotel_tone |  |
| waiting_hum | amb_secondary | 14.78 | 18.66 | -16 | library: p06_hum |  |
| stairs_steps | foley | 18.96 | 21.96 | -19 | library: p06_steps | someone one floor above |
| end_water | amb_main | 22.15 | 27.93 | -6 | library: p06_lapping |  |
| drone | music | 0.00 | 27.93 | -11 | music: drone |  |
| swell_stairs | transitions | 17.16 | 19.76 | -20 | recipe: wind |  |
| voice | dialogue | 0.00 | 27.93 | 0 | voice: True |  |

### Event-synchronised cues
| Cue | Expression | Resolved s |
|---|---|---|
| pool_water | `event:s_pool-0.3` | 5.096 |
| pool_drips | `event:s_water` | 7.813 |
| hotel_hush | `event:s_hotel-0.3` | 10.467 |
| waiting_hum | `event:s_waiting-0.3` | 14.779 |
| stairs_steps | `event:s_stairs+0.6` | 18.956 |
| end_water | `event:s_end-0.6` | 22.149 |
| swell_stairs | `event:s_stairs-1.2` | 17.156 |

## Sounds used (library provenance)
| Id | Backend | Take | Selection | Licence |
|---|---|---|---|---|
| p06_drips | procedural | p06_drips__v1_s9.wav | auto: highest QC score | Original procedural synthesis (Liminal Worlds). Owned; no third-party rights.… |
| p06_hotel_tone | procedural | p06_hotel_tone__v1_s11.wav | auto: highest QC score | Original procedural synthesis (Liminal Worlds). Owned; no third-party rights.… |
| p06_hum | procedural | p06_hum__v1_s3.wav | auto: highest QC score | Original procedural synthesis (Liminal Worlds). Owned; no third-party rights.… |
| p06_lapping | procedural | p06_lapping__v1_s5.wav | auto: highest QC score | Original procedural synthesis (Liminal Worlds). Owned; no third-party rights.… |
| p06_steps | procedural | p06_steps__v2_s16.wav | auto: highest QC score | Original procedural synthesis (Liminal Worlds). Owned; no third-party rights.… |
| p06_vent | procedural | p06_vent__v1_s13.wav | auto: highest QC score | Original procedural synthesis (Liminal Worlds). Owned; no third-party rights.… |

## Listening checklist (human)
The automated checks above verify levels, peaks, spectrum, gaps and timing. **They are not a listen.**
Before publishing, listen once on headphones and once on a phone speaker, and confirm:
- [ ] the space reads as the location (size, materials, distance) with eyes closed
- [ ] no artefacts in generated sounds (metallic smearing, pre-echo, garbled textures)
- [ ] every synced cue lands with its picture event
- [ ] the ending decays naturally
- [ ] narration is clear over everything, music never competes

Files: `final_mix.wav`, `preview_mix.mp3`, stems (`voiceover.wav`, `ambience.wav`, `foley.wav`, `music.wav`, `transitions.wav`), `tracks/*.wav`, `audio_cue_sheet.json`.

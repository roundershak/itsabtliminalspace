"""Mode presets: the starting point for a new project's audio plan (audio.json). Everything here is a
default — every value can be overridden per project, per sound and per cue."""

COMMON_NEG = 'music, speech, voices, singing, distortion, clipping'

MODES = {
    'peaceful': {
        'music': True,
        'rooms': {'amb_main': 'pool_hall', 'foley': 'pool_hall', 'music': 'pool_hall'},
        'beds': [
            ('bed', 'Large empty indoor space on a quiet summer afternoon, soft natural room tone, distant gentle water, calm, no people', 'water_lapping'),
            ('detail', 'Soft distant birdsong heard through closed windows, warm and far away', 'birds_distant'),
        ],
        'music_cue': {'music': 'pad_progression', 'chords': [[50, 57, 61, 64, 66], [47, 54, 61, 62, 64], [43, 50, 57, 59, 66], [45, 52, 59, 62, 64]]},
    },
    'backrooms': {
        'music': False,
        'rooms': {'amb_main': 'office_corridor', 'foley': 'office_corridor', 'atmos': 'endless_corridor'},
        'beds': [
            ('bed', 'Steady fluorescent light hum and electrical buzz in an empty office corridor, low ventilation rumble, no people', 'fluorescent'),
            ('detail', 'Very distant muffled mechanical noise somewhere in a large empty building, low and indistinct', 'elevator_machinery'),
        ],
        'music_cue': {'music': 'drone', 'freqs': [36.71, 55.0, 73.4]},
    },
    'dreamcore': {
        'music': True,
        'rooms': {'amb_main': 'void', 'foley': 'glass_atrium', 'music': 'void'},
        'beds': [
            ('bed', 'Soft airy ambience of a vast empty space, gentle wind, faint distant shimmering tones, dreamlike, calm', 'wind'),
            ('detail', 'Distant soft water and faint echoes in a huge quiet hall', 'water_lapping'),
        ],
        'music_cue': {'music': 'tape_keys', 'notes': [[1.0, 72], [4.2, 76], [7.5, 79], [11.0, 74]]},
    },
}


def starter_plan(project_id, mode, narration, duration):
    m = MODES[mode]
    sounds, cues = [], []
    for key, prompt, fallback in m['beds']:
        sid = f'{project_id}_{key}'
        sounds.append({'id': sid, 'backend': 'moss', 'category': 'ambience', 'tags': [mode, key], 'prompt': prompt, 'negative': COMMON_NEG,
                       'seconds': 30, 'variations': 1, 'seed': 1, 'steps': 28, 'loop': True,
                       'fallback': {'recipe': fallback, 'params': {}}})
        cues.append({'id': f'{key}', 'track': 'amb_main' if key == 'bed' else 'amb_secondary', 'source': {'library': sid},
                     'start': 0, 'duration': duration, 'loop': True, 'gain_db': -4 if key == 'bed' else -12, 'fade_in': 1.0, 'fade_out': 1.5})
    if m['music']:
        cues.append({'id': 'music', 'track': 'music', 'source': dict(m['music_cue']), 'start': 0, 'duration': duration, 'gain_db': -8,
                     'fade_in': 2, 'fade_out': 3})
    if narration != 'none':
        cues.append({'id': 'voice', 'track': 'dialogue', 'source': {'voice': True}, 'start': 0, 'gain_db': 0})
    return {
        'notes': 'Starter plan generated from the mode preset. Add foley/atmos/transition cues at exact event times '
                 '("event:<name>±s" or "beat:<id>.start|end±s") after reviewing the picture.',
        'mode': mode, 'narration': narration, 'music': m['music'], 'loop': False, 'duration': duration,
        'master': {'lufs': -14, 'true_peak': -1.5},
        'sounds': sounds,
        'tracks': {t: {'room': r} for t, r in m['rooms'].items()},
        'cues': cues,
        'ducking': [{'key': ['dialogue'], 'targets': ['music', 'amb_main', 'amb_secondary', 'atmos'], 'depth_db': -8}] if narration != 'none' else [],
    }

"""Acoustic spaces. Every location gets its own decay, pre-delay, early-reflection pattern, damping and
stereo width — a pool hall, a carpeted corridor and a stairwell must not share a reverb.

Impulse responses are synthesised (audio/lib/dsp.make_ir) from these physical-ish parameters and
cached, so they are original and licence-free.
"""
from __future__ import annotations

from dataclasses import dataclass, asdict
from functools import lru_cache

import numpy as np

from audio.lib.dsp import make_ir, SR


@dataclass(frozen=True)
class Room:
    name: str
    rt60: float          # decay time (s)
    predelay: float      # s before the diffuse field
    early: int           # number of discrete early reflections
    size: float          # spreads early reflections in time (≈ room scale)
    damp_hz: float       # high-frequency absorption corner
    width: float         # 0 mono .. 1 fully decorrelated tail
    wet: float           # default send level for sources "in" the room
    hp_hz: float = 120   # tail high-pass (keeps low end dry and clean)
    description: str = ''


ROOMS = {r.name: r for r in [
    Room('pool_hall', 4.8, .055, 14, 3.2, 5200, 1.0, .55, 150, 'Enormous tiled natatorium: long bright decay, sparse slap from distant walls'),
    Room('glass_atrium', 3.6, .045, 12, 2.6, 6500, .95, .45, 150, 'Mall / atrium: glass and stone, long but airy'),
    Room('school_corridor', 1.9, .020, 10, 1.6, 7000, .8, .35, 140, 'Long hard corridor: terrazzo, lockers, flutter between parallel walls'),
    Room('waiting_room', .55, .008, 8, .8, 4200, .6, .18, 160, 'Carpeted, acoustic tiles: short and soft'),
    Room('stairwell', 3.4, .030, 16, 2.4, 5200, .9, .45, 120, 'Tall concrete shaft: dense early reflections, long ringing tail'),
    Room('hotel_corridor', .38, .005, 6, .6, 3600, .5, .15, 180, 'Carpet, wallpaper, padded doors: almost dead'),
    Room('office_corridor', .65, .006, 9, .7, 4200, .55, .22, 160, 'Narrow drop-ceiling corridor, carpet: short, boxy'),
    Room('small_office', .45, .004, 6, .5, 4000, .45, .15, 180, 'Small furnished room'),
    Room('endless_corridor', 3.8, .090, 4, 3.5, 3800, .85, .45, 130, 'A corridor too long to have an end: late, sparse, unnatural echo'),
    Room('service_tunnel', 2.6, .025, 18, 1.8, 3000, .7, .4, 90, 'Concrete tunnel: pipes, dense low-mid reflections'),
    Room('open_air', 1.2, .080, 0, 4.0, 3000, 1.0, .12, 200, 'Outdoors / sky: no walls, only a hint of distance'),
    Room('void', 7.0, .120, 2, 5.0, 2200, 1.0, .7, 60, 'Dreamcore / impossible scale: vast, dark, slowly blooming'),
]}


@lru_cache(maxsize=64)
def ir(name: str, seed: int = 1) -> np.ndarray:
    r = ROOMS[name]
    x = make_ir(rt60=r.rt60, predelay=r.predelay, damp_hz=r.damp_hz, early=r.early, size=r.size, seed=seed)
    # width: blend toward mid for narrow rooms
    mid = x.mean(axis=1, keepdims=True)
    x = mid + (x - mid) * r.width
    return x.astype(np.float32)


def describe():
    return {k: asdict(v) for k, v in ROOMS.items()}

import copy

import numpy as np

from .models import MAX_SECONDS
from .schema import in_range


def transform(spec, pitch, length, vary, seed):
    """Apply pitch, length and seeded variation to a validated spec."""
    rng = np.random.default_rng([seed, 7777])
    spec = copy.deepcopy(spec)
    factor = 2 ** ((pitch + rng.uniform(-4, 4) * vary) / 12)
    time = length * (1 if spec.loop else 1 + rng.uniform(-0.3, 0.3) * vary)
    if spec.loop:
        spec.loop = in_range(spec.loop * time, 0.05, MAX_SECONDS, "loop length")
    for l in spec.layers:
        l.freq = [(p, v * factor) for p, v in l.freq]
        colour = factor * 2 ** (rng.uniform(-6, 6) * vary / 12)
        for key in ("lowpass", "highpass", "bandpass"):
            if getattr(l, key):
                setattr(l, key, [(p, v * colour) for p, v in getattr(l, key)])
        level = 10 ** (rng.uniform(-6, 6) * vary / 20)
        l.gain = [(p, v * level) for p, v in l.gain]
        for key in ("start", "duration", "attack", "hold", "decay", "release", "arp_step"):
            if getattr(l, key) is not None:
                setattr(l, key, getattr(l, key) * time)
    return spec

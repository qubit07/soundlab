import math

import numpy as np

from ..models import SR


def envelope(l, n):
    dur = n / SR
    a, h, r = l.attack, l.hold, l.release
    if a + h + r > dur:
        a, h, r = (v * dur / (a + h + r) for v in (a, h, r))
    d = l.decay or max(dur - a - h - (r if l.sustain > 0 else 0), 0.001)
    t = np.arange(n) / SR
    fall = np.clip((t - a - h) / d, 0, 1)
    fall = (np.exp(-4 * fall) - math.exp(-4)) / (1 - math.exp(-4))
    env = l.sustain + (1 - l.sustain) * fall
    if a > 0:
        env *= np.minimum(t / a, 1)
    if r > 0:
        env *= np.clip((dur - t) / r, 0, 1)
    return env

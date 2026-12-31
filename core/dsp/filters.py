from itertools import repeat

import numpy as np

from ..models import SR


def svf(x, cutoff, resonance, mode):
    """State-variable filter (12 dB/octave), stable while the cutoff moves."""
    # Bound temporary Python lists even for multi-minute sounds.
    k = 1.42 * (1 - resonance) + 0.05
    out = np.empty_like(x, dtype=float)
    s1 = s2 = 0.0
    def coefficients(hz):
        g = np.tan(np.pi * np.clip(hz, 10, SR * 0.45) / SR)
        a1 = 1 / (1 + g * (g + k))
        a2 = g * a1
        return a1, a2, g * a2

    fixed = tuple(map(float, coefficients(cutoff))) if np.isscalar(cutoff) else None
    for start in range(0, len(x), 16384):
        block = slice(start, start + 16384)
        samples = x[block].tolist()
        if fixed:
            columns = (repeat(c) for c in fixed)
        else:
            columns = (c.tolist() for c in coefficients(cutoff[block]))
        for i, (v0, c1, c2, c3) in enumerate(zip(samples, *columns)):
            v3 = v0 - s2
            v1 = c1 * s1 + c2 * v3
            v2 = s2 + c2 * s1 + c3 * v3
            s1 = 2 * v1 - s1
            s2 = 2 * v2 - s2
            samples[i] = v2 if mode == "lowpass" else v1 * k if mode == "bandpass" else v0 - k * v1 - v2
        out[block] = samples
    return out

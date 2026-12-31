import math

import numpy as np

from ..models import SR


def reverb(x, r, rng):
    n_ir = int(r.time * SR)
    size = 1 << math.ceil(math.log2(x.shape[1] + n_ir))
    lp = 1 / (1 + 1j * np.fft.rfftfreq(size, 1 / SR) / r.damp)
    out = x.copy()
    for c in range(len(x)):  # each channel gets its own tail, which makes the reverb wide
        ir = rng.standard_normal(n_ir) * 10 ** (-3 * np.arange(n_ir) / n_ir)
        ir[:int(0.008 * SR)] = 0
        spectrum = np.fft.rfft(ir, size) * lp
        ir = np.fft.irfft(spectrum, size)
        spectrum /= np.sqrt(np.sum(ir ** 2)) + 1e-12
        out[c] += r.mix * np.fft.irfft(np.fft.rfft(x[c], size) * spectrum, size)[:x.shape[1]]
    return out


def echo_repeats(e):
    return 1 if e.feedback < 0.01 else min(60, math.ceil(math.log(0.003) / math.log(e.feedback)))

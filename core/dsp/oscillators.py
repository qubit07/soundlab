import math

import numpy as np

from ..models import SR
from .envelopes import envelope
from .filters import svf


def curve(points, pos, log=False):
    if len(points) == 1:
        return np.full(len(pos), points[0][1])
    xs, ys = zip(*points)
    return np.exp(np.interp(pos, xs, np.log(ys))) if log else np.interp(pos, xs, ys)


def shaped_noise(rng, n, power):
    """White noise tilted to 1/f^power above 60 Hz, RMS 0.3. Rolls off below 40 Hz, where it would only cost headroom."""
    size = 1 << max(1, math.ceil(math.log2(max(n, 2))))
    spectrum = np.fft.rfft(rng.standard_normal(size))
    f = np.fft.rfftfreq(size, 1 / SR)
    spectrum *= np.maximum(f, 60) ** (-power / 2) * f ** 4 / (f ** 4 + 40.0 ** 4)
    x = np.fft.irfft(spectrum, size)[:n]
    return 0.3 * x / (np.sqrt(np.mean(x ** 2)) + 1e-12)


def blep(p, dt):
    """Rounds off the step of saw and square so that high notes do not alias."""
    dt = np.minimum(dt, 0.5)
    lo, hi = p / dt, (p - 1) / dt
    return np.where(p < dt, 2 * lo - lo * lo - 1, np.where(p > 1 - dt, hi * hi + 2 * hi + 1, 0.0))


def wander(rng, n, rate):
    """Smooth random movement in -1..1."""
    knots = rng.uniform(-1, 1, int(n / SR * rate) + 3)
    x = np.arange(n) / SR * rate
    i = x.astype(int)
    f = x - i
    f = f * f * (3 - 2 * f)
    return knots[i] * (1 - f) + knots[i + 1] * f


def render_layer(l, rng, n, loop_n=None, offset=0):
    """Render n samples. With loop_n the layer repeats exactly every loop_n samples (noise excepted)."""
    looping = loop_n is not None
    period = loop_n or n
    if l.vibrato_depth or l.arp or l.tremolo_depth:
        t = np.arange(period) / SR
    pos = np.arange(period) / max(1, period - 1)

    def whole(rate):  # whole number of cycles per loop
        return max(1, round(rate * period / SR)) * SR / period if looping and rate > 0 else rate

    def spread(x):  # one period -> the full length, starting at the offset
        return x[(np.arange(n) - offset) % period] if looping else x

    def phase(f):
        if looping:
            f = f * (max(1, round(f.sum() / SR)) / (f.sum() / SR))
        f = spread(f)
        return np.cumsum(f) / SR, f

    wave = l.wave
    if wave in ("sine", "triangle", "saw", "square", "retro"):
        freq = curve(l.freq, pos, log=True)
        if l.vibrato_depth:
            freq = freq * 2 ** (l.vibrato_depth * np.sin(2 * np.pi * whole(l.vibrato_rate) * t) / 12)
        if l.arp:
            step = (t / l.arp_step).astype(int)
            step = step % len(l.arp) if looping else np.minimum(step, len(l.arp) - 1)
            freq = freq * 2 ** (np.array(l.arp)[step] / 12)
        freq = np.clip(freq, 0.1, SR * 0.45)
        ph, f = phase(freq)
        if any(v > 0 for _, v in l.fm_index):
            mod, _ = phase(np.clip(freq * l.fm_ratio, 0.1, SR * 0.45))
            ph = ph + spread(curve(l.fm_index, pos)) * np.sin(2 * np.pi * mod) / (2 * np.pi)
        p = ph % 1.0

    if wave == "sine":
        x = np.sin(2 * np.pi * p)
    elif wave == "triangle":
        x = 1 - 4 * np.abs((p + 0.25) % 1 - 0.5)
        x = -x
    elif wave == "saw":
        x = 2 * p - 1 - blep(p, f / SR)
    elif wave == "square":
        duty = spread(curve(l.duty, pos))
        x = np.where(p < duty, 1.0, -1.0) + blep(p, f / SR) - blep((p - duty) % 1, f / SR) - (2 * duty - 1)
    elif wave == "noise":
        x = shaped_noise(rng, n, 0)
    elif wave == "pink":
        x = shaped_noise(rng, n, 1)
    elif wave == "brown":
        x = shaped_noise(rng, n, 2)
    elif wave == "retro":
        steps = np.floor(np.cumsum(f) / SR).astype(int)
        x = rng.uniform(-1, 1, steps[-1] + 1)[steps]
    else:  # dust
        hits = rng.random(n) < l.density / SR
        x = np.where(hits, rng.uniform(0.2, 1, n) ** 2 * rng.choice([-1.0, 1.0], n), 0.0)

    move = wander(rng, n, l.wander_rate) if l.wander_rate else None
    for mode in ("highpass", "bandpass", "lowpass"):
        if getattr(l, mode):
            points = getattr(l, mode)
            cutoff = points[0][1] if len(points) == 1 else spread(curve(points, pos, log=True))
            if move is not None and l.wander_filter:
                cutoff = cutoff * 2 ** (move * l.wander_filter)
            x = svf(x, cutoff, l.resonance, mode)
    if wave == "dust":  # single impulses lose nearly all their level in the filters
        x = x / (np.max(np.abs(x)) + 1e-12)
    if l.drive:
        x = np.tanh(x * (1 + l.drive)) / math.tanh(1 + l.drive)
    x *= l.gain[0][1] if len(l.gain) == 1 else spread(curve(l.gain, pos))
    if l.tremolo_depth:
        lfo = 0.5 + 0.5 * np.cos(2 * np.pi * whole(l.tremolo_rate) * t)
        x = x * spread(1 - l.tremolo_depth * (1 - lfo))
    if move is not None:
        x = x * (1 - l.wander_gain * (0.5 - 0.5 * move))
    return x if looping else x * envelope(l, n)

import math

import numpy as np

from ..models import SR, MAX_SECONDS, SoundError, SoundSpec
from .effects import reverb, echo_repeats
from .filters import svf
from .oscillators import render_layer


def render_dimensions(spec: SoundSpec):
    """Check transformed event lengths and size the mix before allocating."""
    for layer in spec.layers:
        if layer.duration is not None and layer.duration > MAX_SECONDS:
            raise SoundError(f"layer duration exceeds {MAX_SECONDS} seconds")
    loop_n = round(spec.loop * SR) if spec.loop else None
    fade_n = min(SR, loop_n // 4) if loop_n else 0
    pre_n = 0
    if loop_n:
        # Run-up before the loop, so that reverb, echo and filters are settled when it starts.
        tail = (spec.reverb.time if spec.reverb else 0) + (spec.echo.time * echo_repeats(spec.echo) if spec.echo else 0)
        pre_n = int((0.5 + tail) * SR)
        total = pre_n + loop_n + fade_n
    else:
        end = max(l.start + l.duration for l in spec.layers)
        if spec.reverb:
            end += spec.reverb.time
        if spec.echo:
            end += spec.echo.time * echo_repeats(spec.echo)
        if end > MAX_SECONDS:
            raise SoundError(f"total length exceeds {MAX_SECONDS} seconds")
        total = int(end * SR) + 1
    if total > (MAX_SECONDS + 2) * SR:
        raise SoundError("Loop with effect pre-roll exceeds the render budget")
    return loop_n, fade_n, pre_n, total


def render(spec: SoundSpec, seed: int) -> np.ndarray:
    """Validated spec -> float array (channels, samples)."""
    loop_n, fade_n, pre_n, total = render_dimensions(spec)
    mix = np.zeros((spec.channels, total))
    for i, l in enumerate(spec.layers):
        rng = np.random.default_rng([seed, i])
        if l.duration is None:
            x, starts = render_layer(l, rng, total, loop_n, pre_n + round(l.start * SR)), [0]
        else:
            x = render_layer(l, rng, max(2, round(l.duration * SR)))
            first = pre_n + round(l.start * SR)
            if loop_n:
                # Fold long events once instead of mixing every overlap for every period.
                if len(x) > 2 * loop_n and total > 2 * loop_n:
                    periods, tail = divmod(len(x), loop_n)
                    folded = x[:periods * loop_n].reshape(periods, loop_n).sum(axis=0)
                    if tail:
                        folded[:tail] += x[-tail:]
                    x = folded
                starts = range(first - math.ceil((first + len(x)) / loop_n) * loop_n, total, loop_n)
            else:
                starts = [first]
        angle = (l.pan + 1) * math.pi / 4
        gains = [1.0] if spec.channels == 1 else [math.sqrt(2) * math.cos(angle), math.sqrt(2) * math.sin(angle)]
        for s in starts:
            a, b = max(s, 0), min(s + len(x), total)
            if b > a:
                for c, g in enumerate(gains):
                    mix[c, a:b] += g * x[a - s:b - s]

    if spec.drive:
        peak = np.max(np.abs(mix)) + 1e-12
        mix = np.tanh(mix / peak * (1 + spec.drive))
    for mode in ("highpass", "lowpass"):
        if getattr(spec, mode):
            mix = np.stack([svf(ch, getattr(spec, mode), 0.2, mode) for ch in mix])
    if spec.downsample:
        mix = mix[:, (np.floor(np.arange(total) * spec.downsample / SR) * SR / spec.downsample).astype(int)]
    if spec.bits:
        peak = np.max(np.abs(mix)) + 1e-12
        levels = 2 ** (spec.bits - 1)
        mix = np.round(mix / peak * levels) / levels
    if spec.echo:
        e, dry = spec.echo, mix.copy()
        for k in range(1, echo_repeats(e) + 1):
            d = round(k * e.time * SR)
            if d < total:
                mix[:, d:] += e.mix * e.feedback ** (k - 1) * dry[:, :total - d]
    if spec.reverb:
        mix = reverb(mix, spec.reverb, np.random.default_rng([seed, 9999]))

    if loop_n:
        mix = close_loop(mix[:, pre_n:], loop_n, fade_n)
        mix = mix - mix.mean(axis=1, keepdims=True)
    else:
        mix = trim(mix)
    peak = np.max(np.abs(mix))
    if not np.isfinite(peak) or peak < 1e-9:
        raise SoundError("The result is silent. Check gain, filters and duration.")
    return mix / peak * 10 ** (spec.peak_db / 20)


def close_loop(x, loop_n, fade_n):
    """Blend what would follow the loop end into the loop start, at constant loudness."""
    out = x[:, :loop_n].copy()
    head, tail = out[:, :fade_n], x[:, loop_n:loop_n + fade_n]
    up = np.linspace(0, 1, fade_n, endpoint=False)
    same = np.sum(head * tail) / (np.sqrt(np.sum(head ** 2) * np.sum(tail ** 2)) + 1e-12)
    norm = np.sqrt(up ** 2 + (1 - up) ** 2 + 2 * up * (1 - up) * max(0.0, same))
    out[:, :fade_n] = (head * up + tail * (1 - up)) / norm
    return out


def trim(x):
    """Cut the inaudible end (-60 dB below the peak) and fade the last 5 ms."""
    level = np.max(np.abs(x), axis=0)
    loud = np.flatnonzero(level > level.max() * 1e-3)
    if len(loud):
        x = x[:, :min(x.shape[1], loud[-1] + int(0.01 * SR))].copy()
    n = min(int(0.005 * SR), x.shape[1])
    x[:, -n:] *= np.linspace(1, 0, n)
    return x

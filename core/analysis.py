import math
import struct

import numpy as np

from .models import SoundError
from .wav import read_chunks, has_loop, recipe_from


def inspect(path):
    """Measurements that let a caller without ears judge a sound."""
    chunks = read_chunks(path)
    fmt = chunks.get(b"fmt ", b"")
    if len(fmt) < 16 or b"data" not in chunks:
        raise SoundError(f"{path}: damaged WAV file")
    code, channels, rate, _, _, bits = struct.unpack_from("<HHIIHH", fmt)
    if code != 1 or bits != 16 or not channels:
        raise SoundError(f"{path}: inspect only reads 16-bit PCM")
    if not rate:
        raise SoundError(f"{path}: invalid sample rate")
    raw = chunks[b"data"]
    x = np.frombuffer(raw[:len(raw) // (2 * channels) * 2 * channels], "<i2").reshape(-1, channels) / 32767
    if not len(x):
        raise SoundError(f"{path}: no audio data")
    db = lambda v: round(20 * math.log10(max(float(v), 1e-5)), 1)
    mono = x.mean(axis=1)
    power = np.abs(np.fft.rfft(mono * np.hanning(len(mono)))) ** 2
    f = np.fft.rfftfreq(len(mono), 1 / rate)
    total = power.sum() + 1e-20
    share = lambda lo, hi: round(float(power[(f >= lo) & (f < hi)].sum() / total), 3)
    info = {
        "file": path.resolve().as_posix(), "duration": round(len(x) / rate, 3), "channels": channels, "sample_rate": rate,
        "peak_db": db(np.abs(x).max()), "rms_db": db(np.sqrt(np.mean(x ** 2))),
        "clipped_samples": int((np.abs(x) >= 1).sum()),
        "time_of_peak": round(int(np.abs(x).max(axis=1).argmax()) / rate, 3),
        "dominant_hz": round(float(f[power.argmax()]), 1), "centroid_hz": round(float((f * power).sum() / total)),
        "energy_share": {"below_200hz": share(0, 200), "200_2000hz": share(200, 2000), "above_2000hz": share(2000, rate)},
        "envelope_db": [db(np.sqrt(np.mean(part ** 2))) for part in np.array_split(x, min(12, len(x)))],
        "loop": has_loop(chunks),
    }
    if info["loop"] and len(x) > 1:
        step = float(np.abs(x[0] - x[-1]).max())
        usual = float(np.quantile(np.abs(np.diff(x, axis=0)), 0.999)) + 1e-9
        info["loop_seam_ratio"] = round(step / usual, 2)  # up to about 1.5: no audible click
    recipe = recipe_from(chunks)
    if recipe is not None:
        info["recipe"] = recipe
    return info

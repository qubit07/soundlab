import difflib
import json
import math
import re

from .models import SR, MAX_SECONDS, SoundError, SoundSpec, Layer, Echo, Reverb

WAVES = ["sine", "triangle", "square", "saw", "noise", "pink", "brown", "retro", "dust"]

# name: (kind, default, min, max, description). kind: num | curve | list | wave
LAYER = {
    "wave": ("wave", "sine", None, None, "Source: " + ", ".join(WAVES) + ". retro = stepped 8-bit noise clocked by freq; dust = random impulses (rain, crackle), see density."),
    "freq": ("curve", 440, 0.1, 20000, "Pitch in Hz or note name. Ignored by noise, pink, brown, dust."),
    "start": ("num", 0, 0, MAX_SECONDS, "Start time in seconds."),
    "duration": ("num", None, 0.002, MAX_SECONDS, "Length in seconds. Required unless the sound loops; in a loop, a layer without duration runs through the whole loop and ignores the envelope."),
    "gain": ("curve", 1, 0, 10, "Linear volume."),
    "pan": ("num", 0, -1, 1, "-1 left, 1 right. Needs channels = 2."),
    "attack": ("num", 0.002, 0, MAX_SECONDS, "Fade-in, seconds."),
    "hold": ("num", 0, 0, MAX_SECONDS, "Time at full level after the attack, seconds."),
    "decay": ("num", None, 0.001, MAX_SECONDS, "Exponential fall to the sustain level, seconds. Default: the rest of the duration."),
    "sustain": ("num", 0, 0, 1, "Level after the decay."),
    "release": ("num", 0.01, 0, MAX_SECONDS, "Fade-out inside the end of the duration, seconds."),
    "duty": ("curve", 0.5, 0.02, 0.98, "Pulse width, square only."),
    "vibrato_rate": ("num", 0, 0, 200, "Pitch wobble, Hz."),
    "vibrato_depth": ("num", 0, 0, 48, "Pitch wobble, semitones."),
    "tremolo_rate": ("num", 0, 0, 200, "Volume wobble, Hz."),
    "tremolo_depth": ("num", 0, 0, 1, "Volume wobble amount."),
    "arp": ("list", None, -60, 60, "List of semitone offsets played one after the other; the last one is held (in a loop layer the list repeats)."),
    "arp_step": ("num", 0.06, 0.005, 10, "Seconds per arp entry."),
    "fm_ratio": ("num", 1, 0.01, 50, "FM modulator frequency as a multiple of freq. Non-integers sound metallic."),
    "fm_index": ("curve", 0, 0, 50, "FM depth. 0 = off."),
    "density": ("num", 30, 0.1, 5000, "Impulses per second, dust only."),
    "lowpass": ("curve", None, 20, 20000, "Low-pass cutoff, Hz."),
    "highpass": ("curve", None, 20, 20000, "High-pass cutoff, Hz."),
    "bandpass": ("curve", None, 20, 20000, "Band-pass centre, Hz."),
    "resonance": ("num", 0.2, 0, 1, "Resonance of this layer's filters."),
    "drive": ("num", 0, 0, 50, "Saturation. 0 = off."),
    "wander_rate": ("num", 0, 0, 50, "Speed of slow random movement, Hz (wind, fire)."),
    "wander_filter": ("num", 0, 0, 4, "Random movement of the filter cutoffs, octaves."),
    "wander_gain": ("num", 0, 0, 1, "Random movement of the volume."),
}
SOUND = {
    "loop": ("num", None, 0.05, MAX_SECONDS, "Loop length in seconds. Makes a seamless loop with loop points that Godot imports."),
    "channels": ("num", 1, 1, 2, "1 = mono (use this for AudioStreamPlayer2D/3D), 2 = stereo."),
    "peak_db": ("num", -1, -60, 0, "Peak level the file is normalised to, dBFS."),
    "drive": ("num", 0, 0, 50, "Saturation of the whole mix."),
    "lowpass": ("num", None, 20, 20000, "Low-pass over the whole mix, Hz."),
    "highpass": ("num", None, 20, 20000, "High-pass over the whole mix, Hz."),
    "bits": ("num", None, 2, 16, "Bit-crush to this many bits."),
    "downsample": ("num", None, 500, SR, "Lo-fi sample rate, Hz."),
}
REVERB = {
    "time": ("num", 0.8, 0.05, 10, "Decay time, seconds."),
    "mix": ("num", 0.2, 0, 2, "Reverb level."),
    "damp": ("num", 4000, 200, 20000, "Cutoff of the reverb tail, Hz."),
}
ECHO = {
    "time": ("num", 0.2, 0.01, 5, "Delay between repeats, seconds."),
    "feedback": ("num", 0.4, 0, 0.9, "Level of each repeat relative to the last."),
    "mix": ("num", 0.4, 0, 1, "Echo level."),
}
JOB = {
    "schema_version": "Recipe format version (optional).",
    "engine_version": "Rendering engine version (optional).",
    "variation": "Individual variation index for replaying an embedded recipe.",
    "name": "File name without extension: lower case, digits, underscores; folders with / (ui/click).",
    "preset": "Preset name. Give either preset or spec.",
    "spec": "Your own sound spec (object).",
    "set": "Object of path: value overrides on the spec, e.g. {\"layers.0.freq\": 300, \"reverb.mix\": 0.3}.",
    "seed": "Integer, default 0. Same input and seed give the same file.",
    "variations": "Number of files, default 1. Above 1 the files are name_01, name_02, ...",
    "vary": "0..1, random difference between seeds. Default 0, or 0.25 with several variations.",
    "pitch": "Semitones, shifts pitch and filters.",
    "length": "Time factor, 2 = twice as long.",
}

NOTE = re.compile(r"^([A-Ga-g])([#b]?)(-?\d)$")


def to_number(value, where):
    if isinstance(value, bool) or not isinstance(value, (int, float, str)):
        raise SoundError(f"{where}: expected a number, got {json.dumps(value)}")
    if isinstance(value, str):
        m = NOTE.match(value)
        if not m or not where.endswith("freq"):
            raise SoundError(f"{where}: expected a number{' or a note like C#4' if where.endswith('freq') else ''}, got {value!r}")
        semitone = {"c": 0, "d": 2, "e": 4, "f": 5, "g": 7, "a": 9, "b": 11}[m[1].lower()]
        semitone += {"#": 1, "b": -1, "": 0}[m[2]] + 12 * (int(m[3]) + 1)
        return 440.0 * 2 ** ((semitone - 69) / 12)
    if isinstance(value, int) and value.bit_length() > 1023:
        raise SoundError(f"{where}: number too large")
    if not math.isfinite(value):
        raise SoundError(f"{where}: must be finite")
    return float(value)


def check_keys(obj, allowed, where):
    if not isinstance(obj, dict):
        raise SoundError(f"{where}: expected an object")
    for key in obj:
        if key not in allowed:
            hint = difflib.get_close_matches(key, allowed, 1)
            raise SoundError(f"{where}: unknown key {key!r}" + (f", did you mean {hint[0]!r}?" if hint else "") + f" Allowed: {', '.join(allowed)}")


def in_range(value, lo, hi, where):
    if not lo <= value <= hi:
        raise SoundError(f"{where}: {value:g} is outside {lo:g}..{hi:g}")
    return value


def read_group(obj, table, where):
    """Validate one group of parameters and fill in the defaults."""
    out = {}
    for key, (kind, default, lo, hi, _) in table.items():
        value, path = obj.get(key, default), f"{where}.{key}"
        if value is None and default is None:
            out[key] = None
        elif kind == "wave":
            if value not in WAVES:
                raise SoundError(f"{path}: unknown wave {value!r}. Allowed: {', '.join(WAVES)}")
            out[key] = value
        elif kind == "num":
            out[key] = in_range(to_number(value, path), lo, hi, path)
            if key in ("channels", "bits"):
                if not out[key].is_integer():
                    raise SoundError(f"{path}: expected an integer")
                out[key] = int(out[key])
        elif kind == "list":
            if not isinstance(value, list) or not value:
                raise SoundError(f"{path}: expected a non-empty list of numbers")
            out[key] = [in_range(to_number(v, path), lo, hi, path) for v in value]
        else:
            out[key] = read_curve(value, lo, hi, path)
    return out


def read_curve(value, lo, hi, path):
    """number | [a, b, ...] evenly spaced | [[position, value], ...] -> list of (position, value)"""
    if not isinstance(value, list):
        return [(0.0, in_range(to_number(value, path), lo, hi, path))]
    if not value:
        raise SoundError(f"{path}: empty list")
    if not isinstance(value[0], list):
        value = [[i / max(1, len(value) - 1), v] for i, v in enumerate(value)]
    points = []
    for p in value:
        if not isinstance(p, list) or len(p) != 2:
            raise SoundError(f"{path}: every point must be [position 0..1, value]")
        pos = in_range(to_number(p[0], path + " position"), 0, 1, path + " position")
        if points and pos < points[-1][0]:
            raise SoundError(f"{path}: positions must be ascending")
        points.append((pos, in_range(to_number(p[1], path), lo, hi, path)))
    return points


def read_spec(spec) -> SoundSpec:
    check_keys(spec, [*SOUND, "layers", "reverb", "echo", "description", "category"], "spec")
    out = read_group(spec, SOUND, "spec")
    layers = spec.get("layers")
    if not isinstance(layers, list) or not layers:
        raise SoundError("spec.layers: expected a non-empty list of layers")
    out["layers"] = []
    for i, layer in enumerate(layers):
        check_keys(layer, LAYER, f"layers.{i}")
        parsed = read_group(layer, LAYER, f"layers.{i}")
        if parsed["duration"] is None and out["loop"] is None:
            raise SoundError(f"layers.{i}.duration: required, because the sound has no loop")
        out["layers"].append(Layer(**parsed))
    for key, table in (("reverb", REVERB), ("echo", ECHO)):
        out[key] = None
        if spec.get(key) is not None:
            check_keys(spec[key], table, key)
            out[key] = (Echo if key == "echo" else Reverb)(**read_group(spec[key], table, key))
    return SoundSpec(**out)


def describe(table):
    return {k: {"type": "integer" if k in ("channels", "bits") else {"num": "number", "curve": "curve", "list": "number list", "wave": "string"}[kind], "default": d,
                **({"min": lo, "max": hi} if lo is not None else {}), "about": about}
            for k, (kind, d, lo, hi, about) in table.items()}


def schema():
    return {
        "curve": "A curve is a number, or [a, b, ...] evenly spaced over the layer, or [[position 0..1, value], ...]. freq and filter curves glide exponentially. freq also takes note names such as \"C#4\".",
        "sound": {**describe(SOUND), "layers": "List of layer objects, mixed together. Required."},
        "layer": describe(LAYER), "reverb": describe(REVERB), "echo": describe(ECHO), "job": JOB,
        "batch": "{\"sounds\": [job, ...]} or a plain list of jobs.",
        "example": {"name": "laser_small", "spec": {"layers": [{"wave": "square", "freq": [1400, 200], "duration": 0.2, "duty": 0.3}], "reverb": {"time": 0.4, "mix": 0.1}}},
    }

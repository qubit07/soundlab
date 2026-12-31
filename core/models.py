from dataclasses import dataclass

SR = 44100
MAX_SECONDS = 120
SCHEMA_VERSION = 1
ENGINE_VERSION = "1.0.0"
Curve = list[tuple[float, float]]


class SoundError(Exception):
    """A problem the caller can fix; the message says how."""


@dataclass(slots=True)
class Layer:
    wave: str
    freq: Curve
    start: float
    duration: float | None
    gain: Curve
    pan: float
    attack: float
    hold: float
    decay: float | None
    sustain: float
    release: float
    duty: Curve
    vibrato_rate: float
    vibrato_depth: float
    tremolo_rate: float
    tremolo_depth: float
    arp: list[float] | None
    arp_step: float
    fm_ratio: float
    fm_index: Curve
    density: float
    lowpass: Curve | None
    highpass: Curve | None
    bandpass: Curve | None
    resonance: float
    drive: float
    wander_rate: float
    wander_filter: float
    wander_gain: float


@dataclass(slots=True)
class Echo:
    time: float
    feedback: float
    mix: float


@dataclass(slots=True)
class Reverb:
    time: float
    mix: float
    damp: float


@dataclass(slots=True)
class SoundSpec:
    loop: float | None
    channels: int
    peak_db: float
    drive: float
    lowpass: float | None
    highpass: float | None
    bits: int | None
    downsample: float | None
    layers: list[Layer]
    echo: Echo | None
    reverb: Reverb | None


@dataclass(frozen=True, slots=True)
class PlannedFile:
    stem: str
    seed: int
    recipe: dict
    spec: SoundSpec

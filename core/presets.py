import difflib
import json
from pathlib import Path

from .models import SoundError

PRESET_FILE = Path(__file__).resolve().parent.parent / "presets.json"


def presets():
    return json.loads(PRESET_FILE.read_text(encoding="utf-8"))


def get_preset(name, catalog=None):
    everything = presets() if catalog is None else catalog
    if name not in everything:
        hint = difflib.get_close_matches(str(name), everything, 3)
        raise SoundError(f"Unknown preset {name!r}." + (f" Similar: {', '.join(hint)}." if hint else "") + " See the list command.")
    return everything[name]

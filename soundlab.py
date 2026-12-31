"""soundlab - procedural game sounds for Godot (C#), made to be called by an AI.

Every command prints exactly one JSON object to stdout.
Success: {"ok": true, ...}, exit code 0. Failure: {"ok": false, "error": ...}, exit code 1.
Needs Python 3.10+ and numpy. Start with: python soundlab.py list
"""

import sys

from core.cli import main, run


if __name__ == "__main__":
    sys.exit(main())


# Preserve the original Python imports without loading NumPy for CLI metadata commands.
from core.analysis import inspect
from core.dsp.renderer import render
from core.godot import make_csharp
from core.jobs import prepare, run_jobs
from core.models import SR, SoundError
from core.presets import presets, get_preset
from core.schema import LAYER, read_spec, schema
from core.wav import read_chunks, write_wav

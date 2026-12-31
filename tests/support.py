"""Run with: python -m unittest"""
import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

import soundlab

TONE = {"layers": [{"freq": 440, "duration": 0.3, "sustain": 1}]}


class SoundlabCase(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)

    def call(self, *args, ok=True):
        text = io.StringIO()
        with redirect_stdout(text):
            code = soundlab.main([str(a) for a in args])
        result = json.loads(text.getvalue())
        self.assertEqual((result["ok"], code), (ok, 0 if ok else 1), result)
        return result

    def spec(self, spec, name="spec.json"):
        path = self.dir / name
        path.write_text(json.dumps(spec), encoding="utf-8")
        return path

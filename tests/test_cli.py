import io
from unittest.mock import patch
import soundlab
from tests.support import SoundlabCase


class CliTest(SoundlabCase):
    def test_errors_are_json_and_helpful(self):
        out = ["--out", self.dir / "out"]
        cases = [
            (["generate", "--preset", "explosoin", *out], "explosion"),
            (["generate", "--spec", self.spec({"layers": [{"frequency": 3, "duration": 1}]}, "a"), "--name", "x", *out], "freq"),
            (["generate", "--spec", self.spec({"layers": [{"freq": 300}]}, "b"), "--name", "x", *out], "duration"),
            (["generate", "--spec", self.spec({"layers": [{"freq": 99999, "duration": 1}]}, "c"), "--name", "x", *out], "outside"),
            (["generate", "--spec", self.spec({"layers": [{"gain": 0, "duration": 1}]}, "d"), "--name", "x", *out], "silent"),
            (["generate", "--spec", self.spec([1], "e"), "--name", "x", *out], "object"),
            (["generate", "--preset", "coin", "--name", "../x", *out], "name"),
            (["generate", "--preset", "coin", "--set", "layers.9.freq=1", *out], "index"),
            (["batch", self.spec([{"preset": "coin"}, {"preset": "coin"}], "f"), *out], "same file"),
            (["batch", self.dir / "missing.json", *out], "Cannot read"),
            (["inspect", self.spec({}, "g")], "not a WAV"),
            (["csharp", "--sounds", self.dir, "--out", self.dir / "Sfx.cs"], "project.godot"),
            (["fly"], "invalid choice"),
        ]
        for args, expected in cases:
            with self.subTest(expected):
                self.assertIn(expected, self.call(*args, ok=False)["error"])
        self.assertFalse((self.dir / "out").exists())

    def test_list_show_schema(self):
        listed = self.call("list")["presets"]
        self.assertEqual(set(listed), set(soundlab.presets()))
        self.assertTrue(listed["cave_loop"]["loop"])
        self.assertEqual(self.call("show", "coin")["spec"], soundlab.presets()["coin"])
        schema = self.call("schema")
        self.assertEqual(set(schema["layer"]), set(soundlab.LAYER))
        example = schema["example"]
        self.call("batch", self.spec([example]), "--out", self.dir)

    def test_batch_from_stdin(self):
        with patch("sys.stdin", io.StringIO('\ufeff[{"preset": "coin", "name": "ui/coin"}]')):
            files = self.call("batch", "-", "--out", self.dir)["files"]
        self.assertTrue(files[0]["file"].endswith("ui/coin.wav"))
        self.assertNotIn("res_path", files[0])

    def test_non_utf8_input_gives_json(self):
        path = self.dir / "bad.json"
        path.write_bytes(b"\xff\xfe\x00a")
        self.call("batch", path, "--out", self.dir, ok=False)

    def test_huge_number_gives_json(self):
        self.call("batch", self.spec([{"preset": "coin", "seed": 10 ** 400}]), "--out", self.dir, ok=False)

    def test_wrong_preset_type_gives_json(self):
        self.call("batch", self.spec([{"preset": ["coin"], "name": "x"}]), "--out", self.dir, ok=False)

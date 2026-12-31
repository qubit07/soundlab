import struct
from pathlib import Path
import soundlab
from tests.support import SoundlabCase


class WavTest(SoundlabCase):
    def test_damaged_wav(self):
        path = self.dir / "bad.wav"
        path.write_bytes(b"RIFF\x04\x00\x00\x00WAVE")
        self.assertIn("damaged", self.call("inspect", path, ok=False)["error"])

    def test_loop_points_cover_the_whole_file(self):
        file = self.call("generate", "--preset", "hum_loop", "--out", self.dir)["files"][0]["file"]
        chunks = soundlab.read_chunks(Path(file))
        start, end = struct.unpack_from("<II", chunks[b"smpl"], 44)
        self.assertEqual((start, end), (0, len(chunks[b"data"]) // 2 - 1))

    def test_recipe_in_file_reproduces_it(self):
        first = self.call("generate", "--preset", "laser", "--seed", 5, "--vary", 0.5, "--pitch", 3, "--set", "layers.0.duration=0.3", "--out", self.dir / "a")["files"][0]
        recipe = self.call("inspect", first["file"])["files"][0]["recipe"]
        second = self.call("batch", self.spec([recipe]), "--out", self.dir / "b")["files"][0]
        self.assertEqual(Path(first["file"]).read_bytes(), Path(second["file"]).read_bytes())

    def test_zero_sample_rate(self):
        file = Path(self.call("generate", "--preset", "coin", "--out", self.dir)["files"][0]["file"])
        data = bytearray(file.read_bytes())
        struct.pack_into("<I", data, 24, 0)
        file.write_bytes(data)
        self.call("inspect", file, ok=False)

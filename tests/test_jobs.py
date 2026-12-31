from pathlib import Path
from tests.support import SoundlabCase, TONE


class JobsTest(SoundlabCase):
    def test_seed_and_variations(self):
        a = self.call("generate", "--preset", "footstep_stone", "--variations", 3, "--out", self.dir / "a")["files"]
        b = self.call("generate", "--preset", "footstep_stone", "--variations", 3, "--out", self.dir / "b")["files"]
        data = [Path(f["file"]).read_bytes() for f in a]
        self.assertEqual(data, [Path(f["file"]).read_bytes() for f in b])
        self.assertEqual(len(set(data)), 3)
        self.assertTrue(a[2]["file"].endswith("footstep_stone_03.wav"))

    def test_length_pitch_and_set(self):
        spec = self.spec(TONE)
        base = ["generate", "--spec", spec, "--out", self.dir, "--name", "t"]
        info = lambda *extra: self.call("inspect", self.call(*base, *extra)["files"][0]["file"])["files"][0]
        self.assertAlmostEqual(info("--length", 2)["duration"], 0.6, delta=0.01)
        self.assertAlmostEqual(info("--pitch", 12)["dominant_hz"], 880, delta=4)
        self.assertAlmostEqual(info("--set", "layers.0.freq=A5")["dominant_hz"], 880, delta=4)
        self.assertGreater(info("--set", "reverb.time=1", "--set", "reverb.mix=1")["duration"], 0.6)

    def test_foreign_files_are_kept(self):
        foreign = self.dir / "coin.wav"
        foreign.write_bytes(b"mine")
        self.call("generate", "--preset", "coin", "--out", self.dir, ok=False)
        self.assertEqual(foreign.read_bytes(), b"mine")
        self.call("generate", "--preset", "coin", "--out", self.dir, "--force")
        self.call("generate", "--preset", "coin", "--out", self.dir)  # our own file: no --force needed

    def test_total_length_is_limited(self):
        spec = self.spec({"layers": [{"start": 100, "duration": 30}]})
        error = self.call("generate", "--spec", spec, "--name", "x", "--out", self.dir, ok=False)["error"]
        self.assertIn("total length", error)

    def test_batch_does_not_publish_partial_results(self):
        for spec in ({"layers": [{"start": 110, "duration": 20}]},
                     {"layers": [{"gain": 0, "duration": 0.1}]}):
            jobs = [{"preset": "coin"}, {"name": "bad", "spec": spec}]
            self.call("batch", self.spec(jobs), "--out", self.dir, ok=False)
            self.assertFalse((self.dir / "coin.wav").exists())
            self.assertFalse(list(self.dir.glob(".soundlab-*")))

    def test_rollback_on_publish_error(self):
        from unittest.mock import patch
        self.call("generate", "--preset", "coin", "--out", self.dir)
        before = (self.dir / "coin.wav").read_bytes()
        replace = Path.replace

        def fail_second(source, target):
            if source.suffix == ".tmp" and target.name == "hit.wav":
                raise OSError("test failure")
            return replace(source, target)

        jobs = [{"preset": "coin", "pitch": 2}, {"preset": "hit"}]
        with patch.object(Path, "replace", fail_second):
            self.call("batch", self.spec(jobs), "--out", self.dir, ok=False)
        self.assertEqual((self.dir / "coin.wav").read_bytes(), before)
        self.assertFalse((self.dir / "hit.wav").exists())

    def test_replacing_group_preserves_unrelated_numbered_files(self):
        self.call("generate", "--preset", "hit", "--name", "coin_10", "--out", self.dir)
        for count in (4, 2, 1, 3):
            self.call("generate", "--preset", "coin", "--variations", count, "--out", self.dir)
            expected = {"coin"} if count == 1 else {f"coin_{i+1:02d}" for i in range(count)}
            self.assertEqual({p.stem for p in self.dir.glob("*.wav")}, expected | {"coin_10"})

    def test_variation_replay(self):
        self.call("generate", "--preset", "coin", "--variations", 2, "--out", self.dir)
        source = self.dir / "coin_02.wav"
        recipe = self.call("inspect", source)["files"][0]["recipe"]
        self.assertEqual(recipe["variation"], 2)
        self.assertEqual(recipe["schema_version"], 1)
        self.call("batch", self.spec([recipe]), "--out", self.dir / "copy")
        self.assertEqual(source.read_bytes(), (self.dir / "copy" / source.name).read_bytes())
        recipe["engine_version"] = "future"
        self.call("batch", self.spec([recipe]), "--out", self.dir, ok=False)

    def test_loop_limits_after_transform(self):
        spec = {"loop": 1, "layers": [{"duration": 120}]}
        self.call("generate", "--spec", self.spec(spec), "--name", "test",
                  "--length", 20, "--out", self.dir, ok=False)

    def test_backup_survives_failed_rollback(self):
        from unittest.mock import patch
        self.call("generate", "--preset", "coin", "--out", self.dir)
        before = (self.dir / "coin.wav").read_bytes()
        replace = Path.replace

        def fail_install_and_restore(source, target):
            if target.name == "coin.wav":
                raise OSError("locked")
            return replace(source, target)

        with patch.object(Path, "replace", fail_install_and_restore):
            error = self.call("generate", "--preset", "coin", "--out", self.dir, ok=False)
        self.assertIn("Rollback incomplete", error["error"])
        backup, = self.dir.glob(".soundlab-*/*.bak")
        self.assertEqual(backup.read_bytes(), before)

from tests.support import SoundlabCase


class GodotTest(SoundlabCase):
    def test_csharp(self):
        (self.dir / "project.godot").touch()
        jobs = [{"preset": "coin", "name": "items/coin"}, {"preset": "footstep_wood", "variations": 2}, {"preset": "hum_loop"}]
        files = self.call("batch", self.spec({"sounds": jobs}), "--out", self.dir / "audio")["files"]
        self.assertEqual(files[0]["res_path"], "res://audio/items/coin.wav")
        result = self.call("csharp", "--sounds", self.dir / "audio", "--out", self.dir / "Sfx.cs", "--namespace", "My.Game")
        self.assertEqual(set(result["sounds"]), {"ItemsCoin", "FootstepWood", "HumLoop"})
        self.assertTrue(result["sounds"]["HumLoop"]["loop"])
        code = (self.dir / "Sfx.cs").read_text(encoding="utf-8")
        self.assertIn('[Sfx.FootstepWood] = (false, new[] { "res://audio/footstep_wood_01.wav", "res://audio/footstep_wood_02.wav" })', code)
        self.assertNotIn("@", code)

    def test_csharp_guards(self):
        sounds, out = self.dir / "audio", self.dir / "Sfx.cs"
        (self.dir / "project.godot").touch()
        sounds.mkdir()
        args = ["csharp", "--sounds", sounds, "--out", out]
        self.assertIn("No .wav", self.call(*args, ok=False)["error"])
        self.call("generate", "--preset", "coin", "--name", "8bit", "--out", sounds)
        self.assertIn("namespace", self.call(*args, "--namespace", "1x", ok=False)["error"])
        out.write_text("// mine", encoding="utf-8")
        self.assertIn("not made by soundlab", self.call(*args, ok=False)["error"])
        self.assertEqual(out.read_text(encoding="utf-8"), "// mine")
        self.assertEqual(set(self.call(*args, "--force")["sounds"]), {"S8bit"})
        self.assertNotIn("namespace", out.read_text(encoding="utf-8"))
        self.call("generate", "--preset", "coin", "--name", "s8bit", "--out", sounds)
        self.assertIn("both become", self.call(*args, ok=False)["error"])

    def test_numbered_names_are_not_variations(self):
        (self.dir / "project.godot").touch()
        jobs = [{"preset": "coin", "name": "level_10"}, {"preset": "hit", "name": "level_20"}]
        self.call("batch", self.spec(jobs), "--out", self.dir / "audio")
        result = self.call("csharp", "--sounds", self.dir / "audio", "--out", self.dir / "Sfx.cs")
        self.assertEqual(len(result["sounds"]), 2)

    def test_legacy_group_and_numbered_copy(self):
        import soundlab
        (self.dir / "project.godot").touch()
        audio = soundlab.render(soundlab.read_spec({"layers": [{"duration": 0.02}]}), 0)
        soundlab.write_wav(self.dir / "hit_01.wav", audio, False, {"name": "hit"})
        soundlab.write_wav(self.dir / "hit_02.wav", audio, False, {"name": "hit"})
        self.call("generate", "--preset", "coin", "--out", self.dir)
        (self.dir / "coin_10.wav").write_bytes((self.dir / "coin.wav").read_bytes())
        self.call("generate", "--preset", "coin", "--out", self.dir)
        result = self.call("csharp", "--sounds", self.dir, "--out", self.dir / "Sfx.cs")
        self.assertEqual(set(result["sounds"]), {"Hit", "Coin", "Coin10"})
        self.assertEqual(len(result["sounds"]["Hit"]["files"]), 2)

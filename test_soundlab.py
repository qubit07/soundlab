import soundlab
from tests.support import SoundlabCase


class IntegrationTest(SoundlabCase):
    def test_every_preset(self):
        for name, spec in soundlab.presets().items():
            with self.subTest(name):
                file = self.call("generate", "--preset", name, "--out", self.dir)["files"][0]
                info = self.call("inspect", file["file"])["files"][0]
                self.assertAlmostEqual(info["peak_db"], spec["peak_db"], delta=0.15)
                self.assertEqual(info["clipped_samples"], 0)
                self.assertEqual(info["loop"], "loop" in spec)
                self.assertGreater(info["centroid_hz"], 50)
                if info["loop"]:
                    self.assertLess(info["loop_seam_ratio"], 1.5)
                    self.assertAlmostEqual(info["duration"], spec["loop"], places=2)

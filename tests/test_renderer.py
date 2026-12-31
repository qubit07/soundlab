import numpy as np
import soundlab
from tests.support import SoundlabCase


class RendererTest(SoundlabCase):
    def test_pitch_is_exact(self):
        for value, hz in ((440, 440), ("C5", 523.25), ("Eb4", 311.13)):
            for wave in ("sine", "square", "saw", "triangle"):
                x = soundlab.render(soundlab.read_spec({"layers": [{"wave": wave, "freq": value, "duration": 1, "sustain": 1}]}), 0)[0]
                peak = np.abs(np.fft.rfft(x)).argmax() * soundlab.SR / len(x)
                self.assertAlmostEqual(peak, hz, delta=1.5, msg=wave)

    def test_tonal_loop_repeats_without_a_step(self):
        for wave in ("sine", "triangle", "saw"):
            spec = soundlab.read_spec({"loop": 1.3, "layers": [{"wave": wave, "freq": 101.7, "lowpass": 900, "vibrato_rate": 3.1, "vibrato_depth": 1, "fm_ratio": 1.37, "fm_index": 1}]})
            x = soundlab.render(spec, 0)[0]
            twice = np.concatenate([x, x])
            seam = np.abs(np.diff(twice, 2))[len(x) - 4:len(x) + 4].max()
            self.assertLessEqual(seam, np.abs(np.diff(x, 2)).max() * 1.05, wave)

    def test_start_shifts_a_continuous_loop_layer(self):
        def rendered(start):
            layer = {"freq": 200, "gain": [0, 1, 0], "start": start}
            return soundlab.render(soundlab.read_spec({"loop": 2, "layers": [layer]}), 0)[0]

        np.testing.assert_allclose(rendered(0.5), np.roll(rendered(0), soundlab.SR // 2), atol=1e-6)

    def test_loop_loudness_is_even(self):
        x = soundlab.render(soundlab.read_spec({"loop": 4, "layers": [{"wave": "noise"}]}), 1)[0]
        levels = [np.sqrt(np.mean(p ** 2)) for p in np.array_split(x, 20)]
        self.assertLess(max(levels) / min(levels), 1.15)

    def test_stereo(self):
        x = soundlab.render(soundlab.read_spec({"channels": 2, "layers": [{"duration": 0.2, "pan": -1}]}), 0)
        self.assertEqual(len(x), 2)
        self.assertLess(np.abs(x[1]).max(), 1e-6)

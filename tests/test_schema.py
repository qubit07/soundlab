from tests.support import SoundlabCase, TONE
from core.models import SoundSpec, Layer
from core.schema import read_spec


class SchemaTest(SoundlabCase):
    def test_model(self):
        spec = read_spec(TONE)
        self.assertIsInstance(spec, SoundSpec)
        self.assertIsInstance(spec.layers[0], Layer)

    def test_bad_values_are_json_errors(self):
        for override in ("channels=null", "channels=1.9", "bits=2.1", "layers.0.gain=null",
                         "layers.0.wave=null", "layers.0.freq=null", "echo.time=null"):
            with self.subTest(override):
                self.call("generate", "--preset", "coin", "--set", override,
                          "--out", self.dir, ok=False)

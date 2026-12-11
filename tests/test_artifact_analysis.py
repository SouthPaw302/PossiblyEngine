import hashlib
import json
import tempfile
import unittest
from pathlib import Path
import numpy as np
from PIL import Image
from possibly.artifact_analysis import analyze

class ArtifactAnalysisTests(unittest.TestCase):
    def test_constant_and_receipt(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            path = root/"constant.png"
            Image.new("RGB", (64, 48), (20,20,20)).save(path)
            r = analyze(path, root/"out")
            self.assertEqual(r["entropy_bits"], 0)
            self.assertIsNone(r["dominant_spectral_peak"])
            self.assertIsNone(r["gradient_coherence"])
            self.assertIsNone(r["mirror_correlation_fixed_midline"])
            self.assertEqual(r["source_sha256"], hashlib.sha256(path.read_bytes()).hexdigest())
            self.assertEqual(json.loads((root/"out"/r["source_sha256"]/"receipt.json").read_text()),r)
            self.assertEqual(Image.open(r["layers"]["negative"]).getpixel((0,0)),(235,235,235))

    def test_known_period(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            y,x = np.indices((128,128))
            data = np.uint8(127+100*np.cos(2*np.pi*x/16))
            path = root/"period.png"
            Image.fromarray(data).save(path)
            r = analyze(path,root/"out")
            self.assertAlmostEqual(r["dominant_spectral_peak"]["wavelength_source_px"],16,places=5)
            self.assertGreater(r["gradient_coherence"],0.99)
            self.assertEqual((r["width"],r["height"]),(128,128))

    def test_small_invalid(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td)
            path=root/"tiny.png"
            Image.new("RGB",(4,4)).save(path)
            with self.assertRaises(ValueError):
                analyze(path,root/"out")

if __name__ == "__main__":
    unittest.main()

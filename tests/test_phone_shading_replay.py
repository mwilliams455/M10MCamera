import sys
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from audit_lens_shading import GainMap
from replay_phone_shading import LINEAR_WHITE, compare_handset_jpeg, gain_for_sites, linear_planes, renderer_input


class PhoneShadingReplayTest(unittest.TestCase):
    def test_reencoded_scan_identifies_a_mapped_jpeg_even_with_marker_bytes_in_metadata(self):
        corrected = np.arange(256, dtype=np.uint8).reshape(16, 16)
        native = corrected // 2
        with TemporaryDirectory() as directory:
            path = Path(directory) / "capture.jpg"
            Image.fromarray(corrected).convert("RGB").save(path, quality=95, subsampling=2, optimize=True)
            data = path.read_bytes()
            comment = b"\xff\xfe\x00\x06A\xff\xdaB"
            path.write_bytes(data[:2] + comment + data[2:])
            result = compare_handset_jpeg(path, {"native": native, "mapped": corrected})
        self.assertEqual(result["decoded_pixels"], 256)
        self.assertEqual(result["trials"]["mapped"]["different_pixels"], 0)
        self.assertTrue(result["trials"]["mapped"]["scan_matches_saved"])
        self.assertGreater(result["trials"]["native"]["mean_absolute_grey_error"], 0)
        self.assertFalse(result["trials"]["native"]["scan_matches_saved"])

    def test_known_flat_field_recovers_each_phase_on_a_shifted_asymmetric_grid(self):
        h, w = 30, 42
        blacks, whites = [13, 25, 47, 81], [4021, 3793, 3262, 3884]
        raw = np.empty((h, w), dtype=np.uint16)
        maps = []
        # The four analytic gain surfaces have independent Bayer offsets, slopes
        # and black/white levels. Their grid stops inside the image on every side.
        def gain(y, x, phase):
            y_term = (0.50 + phase / 16) * np.clip(y, 0.125, 0.875)
            x_term = (0.375 + phase / 32) * np.clip(x, 0.25, 0.75)
            return 1 + phase / 8 + y_term + x_term

        for phase in range(4):
            row, col = divmod(phase, 2)
            y, x = np.mgrid[0:4, 0:3]
            nodes = gain(0.125 + 0.25 * y, 0.25 + 0.25 * x, phase)
            entry = GainMap((row, col, h, w), 0, 1, (2, 2), (0.25, 0.25), (0.125, 0.25), nodes[..., None])
            maps.append(entry)
            sy, sx = np.mgrid[row:h:2, col:w:2]
            expected = gain((sy + 0.5) / h, (sx + 0.5) / w, phase)
            np.testing.assert_allclose(gain_for_sites(entry, raw.shape), expected, rtol=0, atol=1e-12)
            raw[row::2, col::2] = np.rint(blacks[phase] + 0.4 * (whites[phase] - blacks[phase]) / expected)
        _, recovered = linear_planes(raw, (blacks, whites), list(reversed(maps)))
        np.testing.assert_allclose(recovered, 0.4, atol=0.0004, rtol=0)
        with self.assertRaisesRegex(ValueError, "four distinct"):
            linear_planes(raw, (blacks, whites), [maps[0], maps[0], *maps[2:]])

    def test_preserves_values_over_white_until_packing_for_display(self):
        plane = np.array([[30, 60], [80, 100]], dtype=np.uint16)
        maps = [GainMap((r, c, 2, 2), 0, 1, (2, 2), (1, 1), (0, 0), np.array([[[2.0]]]))
                for r, c in ((0, 0), (0, 1), (1, 0), (1, 1))]
        source, gained = linear_planes(plane, ([20] * 4, [100] * 4), maps)
        np.testing.assert_array_equal(source, [[0.125, 0.5], [0.75, 1]])
        np.testing.assert_array_equal(gained, [[0.25, 1], [1.5, 2]])
        np.testing.assert_array_equal(renderer_input(gained), [[LINEAR_WHITE // 4, LINEAR_WHITE], [LINEAR_WHITE] * 2])

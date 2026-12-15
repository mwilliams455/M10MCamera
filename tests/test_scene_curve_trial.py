from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from compare_editor_export import camera_raw_settings
from render_dng import DEFAULT_CURVES
from scene_curve_trial import SCALE, curve_packets, prepare, regions, score, verify_pair
from write_editable_dng import firmware_curve, write_dng


class SceneCurveTrialTest(unittest.TestCase):
    def test_packets_change_only_the_two_highlight_points(self):
        a, b = curve_packets()
        self.assertNotEqual(len(a), len(b))
        earlier, h1 = map(camera_raw_settings, (a, b))
        values = [s.pop("ToneCurvePV2012") for s in (earlier, h1)]
        self.assertEqual(earlier, h1)
        self.assertEqual(earlier["AlreadyApplied"], "False")
        self.assertEqual(earlier["Clarity2012"], "0")
        self.assertEqual(len(values[0]), 16)
        self.assertEqual([(x, y) for x, y in zip(*values) if x != y],
                         [("204, 204", "204, 207"), ("232, 232", "240, 245")])

    def test_sparse_scene_keeps_empty_bands_unscored_and_uses_two_references(self):
        target = np.full((32, 64), 185, dtype=np.uint8)
        target[:8, :8] = 208
        preview = np.full_like(target, 14)
        before = np.full_like(target, 194)
        after = np.full_like(target, 202)
        report = regions(target, preview, [before, after])
        self.assertEqual(report["8"][0]["closer"], 1)
        self.assertEqual(report["8"][0]["after_mae"], 6)
        self.assertEqual(report["8"][-2], {"range": [240, 256], "count": 0})
        self.assertEqual(report["32"][1]["count"], 2)
        self.assertEqual(report["32"][1]["farther"], 2)
        with self.assertRaisesRegex(ValueError, "upright"):
            regions(target, preview.T)

    def test_portrait_pair_verified_and_swapped_developments_rejected(self):
        curve = firmware_curve(DEFAULT_CURVES, "standard")
        shot = {"capture_tags": [(274, "H", 1, 6, False)], "model": "Test", "orientation": 6,
                "date": None, "nominal": 15000, "white": 60000, "stops": 2}
        plane = np.random.default_rng(9).integers(0, 14000, (256, 512), dtype=np.uint16)
        with TemporaryDirectory() as temp:
            paths = [Path(temp) / (name + ".dng") for name in ("A", "B")]
            packets = curve_packets()
            for path, packet in zip(paths, packets):
                write_dng(path, plane, shot, curve, "standard", shadow_scale=SCALE, description="Test", xmp=packet)
            standard, preview = verify_pair(paths, curve, plane)
            self.assertEqual(preview.shape, (512, 256))
            self.assertEqual(standard.shape, preview.shape)
            with self.assertRaisesRegex(ValueError, "curve"):
                verify_pair(paths[::-1], curve)
            exports = [path.with_suffix(".jpg") for path in paths]

            def decoded(filename):
                i = exports.index(filename)
                fields = camera_raw_settings(packets[i])
                fields.update(RawFileName=paths[i].name, AlreadyApplied="True")
                return Image.fromarray(preview), {"format": "JPEG", "camera_raw_settings": fields}

            for jpeg in exports:
                jpeg.write_bytes(b"mock")
            with patch("audit_standard_highlights.grey_image", side_effect=decoded):
                result = score(paths, exports)
                self.assertEqual(result["comparison_by_side"]["32"][0]["after_mae"], 0)
                with self.assertRaisesRegex(ValueError, "curve"):
                    score(paths, exports[::-1])
            with self.assertRaisesRegex(ValueError, "samples"):
                write_dng(paths[1], plane + 1, shot, curve, "standard",
                          shadow_scale=SCALE, description="Test", xmp=packets[1])
                verify_pair(paths, curve)

    def test_protect_existing_trials_and_reject_an_unrelated_jpeg(self):
        with TemporaryDirectory() as temp:
            out = Path(temp)
            occupied = out / "M10M_Test_B_H1.dng"
            occupied.write_bytes(b"prior")
            with self.assertRaises(FileExistsError):
                prepare(None, None, out, "Test")
            self.assertEqual(occupied.read_bytes(), b"prior")
            photo = out / "mismatch.jpg"
            Image.new("RGB", (256, 256), "white").save(photo)
            black = np.zeros((256, 256), dtype=np.uint16)
            with patch("scene_curve_trial.linear_image", return_value=(black, {"nominal": 15000})):
                with self.assertRaisesRegex(ValueError, "matching original"):
                    prepare(None, photo, out, "New")
            self.assertFalse((out / "M10M_New_A_First.dng").exists())

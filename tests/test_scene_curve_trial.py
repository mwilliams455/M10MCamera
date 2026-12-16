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

    def test_white_coverage_uses_reference_only_and_keeps_empty_groups(self):
        from scene_curve_trial import white_coverage

        ref = np.full((8, 24), 248, dtype=np.uint8)
        ref[0, 8] = 255
        ref[:, 16:] = 255
        before = np.full_like(ref, 255)
        after = np.full_like(ref, 247)
        fixed, scored = white_coverage(ref), white_coverage(ref, [before, after])
        self.assertEqual([r["count"] for r in fixed], [r["count"] for r in scored])
        self.assertEqual(scored[3], {"range": [220, 230], "standard_white": "none", "count": 0})
        self.assertEqual([r["count"] for r in scored[-3:]], [1, 1, 1])
        self.assertEqual(scored[-3]["bias_before_after"], [7, -1])
        self.assertEqual(scored[-1]["farther"], 1)
        with self.assertRaisesRegex(ValueError, "matching full frames"):
            white_coverage(ref, [before, after.T])

    def test_refined_pair_protects_both_destinations_and_skips_a(self):
        with TemporaryDirectory() as temp:
            out = Path(temp)
            a, b, c = [out / f"M10M_Day_{s}.dng" for s in ("A_First", "B_H1", "C_H2")]
            a.write_bytes(b"unrelated")
            for dest in (c, b):
                dest.write_bytes(b"existing")
                with self.assertRaises(FileExistsError) as caught:
                    prepare(None, None, out, "Day", refine=True)
                self.assertEqual(caught.exception.args[0], dest)
                self.assertEqual(dest.read_bytes(), b"existing")
                dest.unlink()
            self.assertEqual(a.read_bytes(), b"unrelated")

    def test_h2_retains_the_highlight_anchors_and_an_editable_sixteen_point_curve(self):
        from project_highlight_curve import cubic, transfers
        from scene_curve_trial import h2_points
        from standard_highlights import controls, trial_points

        h1 = trial_points(controls())
        h2 = h2_points()
        self.assertEqual(len(h2), 16)
        self.assertEqual(set(h2) - set(h1), {(224, 227)})
        self.assertEqual(set(h1) - set(h2), {(95, 85)})
        b, c = curve_packets(refine=True)
        self.assertEqual(b, curve_packets()[1])
        self.assertEqual(camera_raw_settings(c)["ToneCurvePV2012"], [f"{x}, {y}" for x, y in h2])
        np.testing.assert_allclose(cubic([(0, 0), (64, 64), (255, 255)]),
                                   np.linspace(0, 255, 65537), atol=1e-9)
        with self.assertRaises(ValueError):
            cubic([(0, 0), (20, 18), (20, 22), (255, 255)])
        for table in transfers():
            self.assertTrue(np.all(np.diff(table) > 0))
            np.testing.assert_allclose(table[[0, 255]], [0, 255])
        a_to_b, a_to_c, b_to_c = transfers()
        self.assertAlmostEqual(a_to_b[204], 207, delta=0.1)
        self.assertLess(a_to_c[222], a_to_b[222] - 2)
        self.assertLess(np.max(np.abs(b_to_c[:96] - np.arange(96))), 0.02)

    def test_h2_uses_the_original_b_plane_and_compares_with_b(self):
        from scene_curve_trial import refine_h1

        curve = firmware_curve(DEFAULT_CURVES, "standard")
        shot = {"capture_tags": [(274, "H", 1, 6, False), (272, "s", 0, "Test", False)],
                "model": "Test", "orientation": 6, "date": None, "nominal": 15000, "white": 60000, "stops": 2}
        plane = np.random.default_rng(20).integers(0, 14000, (256, 512), dtype=np.uint16)
        with TemporaryDirectory() as temp:
            a, b, c = [Path(temp) / (s + ".dng") for s in "ABC"]
            for path, packet in zip((a, b), curve_packets()):
                write_dng(path, plane, shot, curve, "standard", shadow_scale=SCALE, description="Test", xmp=packet)
            with self.assertRaisesRegex(ValueError, "B trial"):
                refine_h1(a, c)
            self.assertFalse(c.exists())
            refine_h1(b, c)
            with self.assertRaises(FileExistsError):
                refine_h1(b, c)
            standard, preview = verify_pair([b, c], curve, plane, refine=True)
            self.assertEqual(standard.shape, (512, 256))
            with self.assertRaisesRegex(ValueError, "curve"):
                verify_pair([b, c], curve)
            exports = [b.with_suffix(".jpg"), c.with_suffix(".jpg")]
            for path in exports:
                path.write_bytes(b"mock")

            def read_export(filename):
                i = exports.index(filename)
                fields = camera_raw_settings(curve_packets(refine=True)[i])
                fields.update(RawFileName=[b.name, c.name][i], AlreadyApplied="True")
                return Image.fromarray(preview), {"format": "JPEG", "camera_raw_settings": fields}

            with patch("audit_standard_highlights.grey_image", side_effect=read_export):
                result = score([b, c], exports, refine=True)
                self.assertEqual(result["comparison_by_side"]["32"][0]["after_mae"], 0)

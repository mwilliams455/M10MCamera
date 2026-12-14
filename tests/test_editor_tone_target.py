from fractions import Fraction
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

import numpy as np
from PIL import Image
import tifffile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from audit_editor_transfer import transfer_tables
from compare_editor_export import camera_raw_settings
from editor_tone_target import make_target, measure_target, patch_codes, target_plane
from prepare_lightroom_curve import RESEARCH, point_curve, prepare, settings_packet
from render_dng import DEFAULT_CURVES
from write_editable_dng import FIRMWARE_WHITE, display_codes, embedded_jpeg, firmware_curve, write_dng


class EditorToneTargetTest(unittest.TestCase):
    def test_editable_curve_preserves_both_control_settings_and_raw_samples(self):
        chart = json.loads((RESEARCH / "handset-lightroom-clarity-zero.json").read_text())
        photo = json.loads((RESEARCH / "handset-lightroom-zero-controls.json").read_text())
        points = point_curve(chart["patches"])
        self.assertEqual(points[0], (0, 0))
        self.assertEqual(points[-1], (255, 255))
        self.assertIn((66, 55), points)
        self.assertTrue(all(y <= x for x, y in points))
        curve = firmware_curve(DEFAULT_CURVES, "standard")
        samples = target_plane(patch_codes(curve))
        shot = {"capture_tags": [], "model": "Test", "orientation": 1,
                "date": None, "white": 60000, "nominal": FIRMWARE_WHITE, "stops": 2}
        with TemporaryDirectory() as tmp:
            control = Path(tmp) / "control.dng"
            trial = Path(tmp) / "trial.dng"
            write_dng(control, samples, shot, curve, "standard", description="test")
            for source in (chart, photo):
                baseline = source["export"]["camera_raw_settings"]
                packet = settings_packet(baseline, points)
                write_dng(trial, samples, shot, curve, "standard", description="test", xmp=packet)
                with tifffile.TiffFile(trial) as tif:
                    meta = camera_raw_settings(tif.pages[0].tags[700].value)
                    np.testing.assert_array_equal(tif.pages[0].asarray(), samples)
                self.assertEqual(meta["ToneCurvePV2012"], [f"{x}, {y}" for x, y in points])
                self.assertEqual(meta["AlreadyApplied"], "False")
                self.assertNotIn("RawFileName", meta)
                for key in ("Sharpness", "LuminanceSmoothing", "Clarity2012"):
                    self.assertEqual(meta[key], baseline[key])
                self.assertEqual(embedded_jpeg(trial), embedded_jpeg(control))
            previous = trial.read_bytes()
            with self.assertRaisesRegex(ValueError, "Expected the measured"):
                prepare(control, trial, DEFAULT_CURVES)
            self.assertEqual(previous, trial.read_bytes())

    def test_chart_prediction_preserves_headroom_and_inverse_only_darkens(self):
        patches = [
            {"linear_code": 0, "firmware": 0, "on_dark": 0, "on_light": 0},
            {"linear_code": 100, "firmware": 60, "on_dark": 74, "on_light": 66},
            {"linear_code": 200, "firmware": 180, "on_dark": 170, "on_light": 170},
            {"linear_code": 300, "firmware": 255, "on_dark": 240, "on_light": 240},
            {"linear_code": 400, "firmware": 255, "on_dark": 240, "on_light": 240},
            {"linear_code": 500, "firmware": 255, "on_dark": 255, "on_light": 255},
        ]
        forward, correction = transfer_tables(patches)
        np.testing.assert_allclose(forward[[50, 100, 150, 450]], [35, 70, 120, 247.5])
        np.testing.assert_allclose(correction[[0, 35, 70, 170, 240, 255]], [0, 30, 60, 170, 240, 255])
        self.assertTrue(np.all(np.diff(correction) >= 0))
        self.assertTrue(np.all(correction <= np.arange(256)))
        patches[2].update(on_dark=70, on_light=70)
        with self.assertRaisesRegex(ValueError, "increase"):
            transfer_tables(patches)

    def test_known_shift_on_one_surround_is_measured_after_resize(self):
        curve = firmware_curve(DEFAULT_CURVES, "standard")
        codes = patch_codes(curve)
        self.assertEqual((len(set(codes)), codes[0], codes[-1]), (96, 0, 60000))
        grey = display_codes(target_plane(codes), FIRMWARE_WHITE, curve)
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "target.png"
            Image.fromarray(grey).save(path)
            original = measure_target(path, curve)
            self.assertEqual(original["interior_levels"], 85)
            self.assertEqual(original["interior_mean_absolute_grey_error"], 0)
            self.assertEqual(original["interior_mean_absolute_surround_difference"], 0)

            grey[152:168, 536:552] += 8
            small = Image.fromarray(grey).resize((512, 384), Image.Resampling.NEAREST)
            small.save(path)
            shifted = measure_target(path, curve)
            patch = shifted["patches"][16]
            self.assertEqual((patch["firmware"], patch["on_dark"], patch["on_light"]), (48, 48, 56))
            self.assertEqual(shifted["interior_mean_absolute_grey_error"], round(8 / 170, 4))
            self.assertEqual(shifted["interior_mean_absolute_surround_difference"], round(8 / 85, 4))
            small.transpose(Image.Transpose.FLIP_LEFT_RIGHT).save(path)
            with self.assertRaisesRegex(ValueError, "orientation"):
                measure_target(path, curve)

    def test_target_copies_capture_identity_and_replaces_scene_and_orientation(self):
        curve = firmware_curve(DEFAULT_CURVES, "standard")
        shot = {"capture_tags": [(271, "s", 0, "Test make", False), (272, "s", 0, "Test model", False),
                                 (274, "H", 1, 6, False), (34855, "H", 1, 3204, False)],
                "model": "Test model", "orientation": 6, "date": "2026:01:01 00:00:00",
                "white": 60000, "nominal": FIRMWARE_WHITE, "stops": 2}
        with TemporaryDirectory() as tmp:
            template, target = (Path(tmp) / name for name in ("template.dng", "target.dng"))
            source = np.full((256, 256), 100, dtype=np.uint16)
            write_dng(template, source, shot, curve, "standard", description="test",
                      shadow_scale=Fraction(1, 2))
            make_target(template, target, curve)
            with tifffile.TiffFile(target) as tiff:
                p = tiff.pages[0]
                self.assertEqual([p.tags[key].value for key in (271, 272, 274, 34855, 50717, 50730, 50739)],
                                 ["Test make", "Test model", 1, 3204, 60000, (2, 1), (1, 2)])
                self.assertNotIn(306, p.tags)
                self.assertIn("Synthetic", p.description)
                np.testing.assert_array_equal(p.asarray(), target_plane(patch_codes(curve)))
            with self.assertRaisesRegex(ValueError, "separate"):
                make_target(template, template, curve)

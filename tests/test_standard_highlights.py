from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import numpy as np
from PIL import Image
import tifffile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from audit_standard_highlights import export, patch_values, predict, score
from compare_editor_export import camera_raw_settings
from editor_tone_target import paired_rows, patch_codes, target_plane
from render_dng import DEFAULT_CURVES
from standard_highlights import STEPS, add_steps, controls, trial_points, write_trial
from write_editable_dng import FIRMWARE_WHITE, display_codes, firmware_curve


class StandardHighlightsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.curve = firmware_curve(DEFAULT_CURVES, "standard")
        cls.chart = target_plane(patch_codes(cls.curve))
        cls.points = trial_points(controls())

    def test_gentle_curve_keeps_midtones_and_bright_steps_distinct(self):
        baseline = controls()
        self.assertEqual(len(self.points), 16)
        self.assertEqual(self.points[:13], baseline[:13])
        self.assertEqual(self.points[-1], baseline[-1])
        grey = np.arange(256, dtype=np.uint8)
        _, predicted = predict(self.points, grey, grey)
        np.testing.assert_array_equal(predicted[:185], grey[:185])
        self.assertTrue(np.all(np.diff(predicted) > 0))
        self.assertEqual(np.count_nonzero(predicted >= 254.5), 1)
        self.assertEqual(predicted[204], 207)
        self.assertEqual(predicted[240], 245)
        with self.assertRaises(ValueError):
            trial_points(self.points)

    def test_extension_is_outside_the_original_and_samples_new_codes(self):
        self.assertFalse(set(STEPS).intersection(patch_codes(self.curve)))
        self.assertTrue(np.all(np.diff(STEPS) > 0))
        for copies in (1, 3):
            source = np.tile(self.chart, (1, copies))
            extended = add_steps(source)
            np.testing.assert_array_equal(extended[:-256], source)
            values = patch_values(extended[-256:])
            np.testing.assert_array_equal(values, np.tile(STEPS, (2 * copies, 1)).T)
        for invalid in (self.chart[:, 1:], self.chart[1:]):
            with self.assertRaises(ValueError):
                add_steps(invalid)
        with self.assertRaises(ValueError):
            paired_rows(STEPS[:-1])

    def test_linear_samples_and_editable_curve_round_trip(self):
        shot = {"capture_tags": [], "model": "Test", "orientation": 1, "date": None,
                "nominal": FIRMWARE_WHITE, "white": 60000, "stops": 2}
        settings = {"ToneCurvePV2012": [f"{x}, {y}" for x, y in controls()],
                    "LuminanceSmoothing": "25", "Clarity2012": "0", "Sharpness": "50"}
        with TemporaryDirectory() as directory:
            output = Path(directory) / "test.dng"
            write_trial(output, self.chart, shot, "Test", settings, self.curve)
            with tifffile.TiffFile(output) as tif:
                pg = tif.pages[0]
                meta = camera_raw_settings(pg.tags[700].value)
                self.assertEqual(meta["ToneCurvePV2012"], [f"{x}, {y}" for x, y in self.points])
                self.assertEqual(meta["AlreadyApplied"], "False")
                self.assertEqual(meta["Sharpness"], "50")
                self.assertEqual(pg.tags[50720].value, (1024, 1024))
                np.testing.assert_array_equal(pg.asarray(), add_steps(self.chart))

    def test_export_rejects_old_curve_changed_clarity_and_missing_or_resized_strip(self):
        jpeg = Path("chart.jpg")
        expected = {"Clarity2012": "0"}
        settings = dict(expected, ToneCurveName2012="Custom", AlreadyApplied="True",
                        ToneCurvePV2012=[f"{x}, {y}" for x, y in self.points])
        header = {"format": "JPEG", "camera_raw_settings": settings}
        with patch("audit_standard_highlights.grey_image") as decode:
            for size in [(1024, 768), (512, 512)]:
                decode.return_value = Image.new("L", size), header
                with self.assertRaisesRegex(ValueError, "size"):
                    export(jpeg, (1024, 1024), expected, self.points)
            decode.return_value = Image.new("L", (1024, 1024)), header
            with self.assertRaisesRegex(ValueError, "curve"):
                export(jpeg, (1024, 1024), expected, controls())
            settings["Clarity2012"] = "8"
            with self.assertRaisesRegex(ValueError, "Clarity2012"):
                export(jpeg, (1024, 1024), expected, self.points)

    def test_report_excludes_test_strip_and_never_counts_simulation_as_export(self):
        grey = display_codes(self.chart, FIRMWARE_WHITE, self.curve)
        extended = display_codes(add_steps(self.chart), FIRMWARE_WHITE, self.curve)
        dummy = (self.chart, {}, "", {})
        with patch("audit_standard_highlights.read_control", return_value=dummy), \
             patch("audit_standard_highlights.embedded_jpeg", return_value=b""), \
             patch("audit_standard_highlights.upright", return_value=grey), \
             patch("audit_standard_highlights.export", return_value=(extended, {})):
            report = score(None, None, None, None, DEFAULT_CURVES, h1=True)
            self.assertEqual(len(report["additional_steps"]), 32)
            self.assertEqual(report["measured"]["tree_32px_mae"], 0)
            self.assertEqual(report["measured"]["tree_32px_regions"], 768)
            self.assertEqual(report["measured"]["chart_interior_mae"], 0)
            self.assertFalse(any(key.startswith("simulated") for key in report))
            extended[-256:] = 0
            with self.assertRaisesRegex(ValueError, "strip"):
                score(None, None, None, None, DEFAULT_CURVES, h1=True)

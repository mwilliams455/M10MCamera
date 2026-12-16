from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from editor_tone_target import paired_rows, patch_codes
from h2_checks import chart_metrics, detail, make
from render_dng import DEFAULT_CURVES
from standard_highlights import STEPS
from write_editable_dng import FIRMWARE_WHITE, display_codes, firmware_curve


class H2ChecksTest(unittest.TestCase):
    def test_fixed_regions_and_exact_one_boundary(self):
        ref = np.zeros((32, 64), dtype=np.uint8)
        ref[:, 32:] = 221
        before, after = ref.copy(), ref.copy()
        before[:8, 32:40] = 224
        after[:8, 32:40] = 222
        after[:8, 40:48] = 219
        after[8:16, 40:48] = 222
        report = detail(ref, ref, before, after)
        self.assertEqual(report["within_one_level_b_c"], [15, 15])
        self.assertEqual(report["improved_over_one"], 1)
        self.assertEqual(report["worsened_over_one"], 1)
        self.assertEqual(report["shadow_unchanged"], 1)
        with self.assertRaisesRegex(ValueError, "highlights"):
            detail(ref * 0, ref, before, after)

    def test_calibration_rows_do_not_enter_the_original_chart_score(self):
        curve = firmware_curve(DEFAULT_CURVES, "standard")
        target = display_codes(paired_rows(np.r_[patch_codes(curve), STEPS]), FIRMWARE_WHITE, curve)
        actual = target.copy()
        last = actual[-256:]
        last[(last >= 173) & (last < 255)] -= 2
        report = chart_metrics(target, actual, curve)
        self.assertEqual(report["original"]["levels_173_254"], 28)
        self.assertEqual(report["original"]["mae_173_254_b_c"], [0, 0])
        self.assertEqual(report["extra"]["mae_173_254_b_c"], [0, 2])
        self.assertEqual(report["original"]["brightness_210_239"]["tied"], 10)
        self.assertEqual(report["extra"]["brightness_210_239"]["farther"], 9)
        with self.assertRaisesRegex(ValueError, "chart"):
            chart_metrics(target, actual[:-256], curve)
        with self.assertRaisesRegex(ValueError, "chart"):
            chart_metrics(target, actual[::-1], curve)

    def test_do_not_replace_trials_or_accept_an_unverified_source(self):
        with TemporaryDirectory() as temp:
            out = Path(temp)
            source = out / "wrong.dng"
            source.write_bytes(b"unverified")
            with self.assertRaisesRegex(ValueError, "original"):
                make([source, source], out)
            self.assertFalse((out / "M10M_H2_Tree.dng").exists())
            chart = out / "M10M_H2_Chart.dng"
            chart.write_bytes(b"prior")
            with self.assertRaises(FileExistsError):
                make([source, source], out)
            self.assertEqual(chart.read_bytes(), b"prior")

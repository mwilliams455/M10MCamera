import sys
from pathlib import Path
import unittest

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from render_dng import DEFAULT_CURVES, render_full_bayer


def reference(plane, cfa, black, white, contrast):
    """Independently estimate R, G and B from same-colour neighbours around each sensor site."""
    h, w = plane.shape
    linear = np.empty((h, w), dtype=np.int64)
    for y in range(h):
        for x in range(w):
            p = (y % 2) * 2 + x % 2
            span = white[p] - black[p]
            value = max(0, min(span, int(plane[y, x]) - black[p]))
            linear[y, x] = (value * 60000 + span // 2) // span
    padded = np.pad(linear, 1, mode="reflect")
    lut = np.fromfile(DEFAULT_CURVES / f"{contrast}.u16le", dtype="<u2").astype(np.int32)
    out = np.empty((h, w), dtype=np.uint8)
    for y in range(h):
        for x in range(w):
            channels = []
            for name in "RGB":
                candidates = [(dy * dy + dx * dx, padded[y + 1 + dy, x + 1 + dx])
                              for dy in (-1, 0, 1) for dx in (-1, 0, 1)
                              if cfa[((y + dy) % 2) * 2 + (x + dx) % 2] == name]
                distance = min(d for d, _ in candidates)
                channels.append(np.mean([v for d, v in candidates if d == distance]))
            idx = int(np.floor((channels[0] + 2 * channels[1] + channels[2]) / 16 + 0.5))
            out[y, x] = (lut[idx] * 255 + 8191) // 16383
    return out


class FullBayerTest(unittest.TestCase):
    def test_all_phases_unequal_levels_odd_edges_and_preview(self):
        source = np.random.default_rng(8).integers(0, 4096, size=(9, 11), dtype=np.uint16)
        levels = [40, 64, 53, 180], [1000, 2023, 3037, 4095]
        for cfa in ("RGGB", "GRBG", "GBRG", "BGGR"):
            for contrast in ("low", "standard", "high"):
                with self.subTest(cfa=cfa, contrast=contrast):
                    expected = reference(source, cfa, *levels, contrast)
                    full = render_full_bayer(source, contrast, DEFAULT_CURVES, levels, cfa[0] == "G")
                    np.testing.assert_array_equal(full, expected)
                    for step in (2, 3, 7):
                        ys = np.minimum(np.arange(0, source.shape[0], step) + step // 2, source.shape[0] - 1)
                        xs = np.minimum(np.arange(0, source.shape[1], step) + step // 2, source.shape[1] - 1)
                        preview = render_full_bayer(source, contrast, DEFAULT_CURVES, levels, cfa[0] == "G", step)
                        np.testing.assert_array_equal(preview, full[np.ix_(ys, xs)])

    def test_individual_sensor_sites_survive_reconstruction(self):
        plane = np.full((8, 8), 64, dtype=np.uint16)
        plane[3, 4] = 1023
        full = render_full_bayer(plane, "standard", DEFAULT_CURVES, ([64] * 4, [1023] * 4), False)
        self.assertEqual(full.shape, plane.shape)
        self.assertGreater(full[3, 4], full[3, 5])
        self.assertGreater(full[3, 5], full[0, 0])

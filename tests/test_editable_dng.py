from fractions import Fraction
from io import BytesIO
from pathlib import Path
import struct
import sys
from tempfile import TemporaryDirectory
import unittest

import numpy as np
from PIL import Image
import rawpy
import tifffile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from audit_editor_shadows import balanced_grey_error, photo_signature
from compare_editor_export import grey_image, measure
from render_dng import DEFAULT_CURVES, render_full_bayer
from write_editable_dng import display_codes, embedded_jpeg, firmware_curve, identity_warp, reconstruct_mono, write_dng


class EditableDngTest(unittest.TestCase):
    def test_linear_codes_reproduce_native_render_at_odd_edges_for_both_green_phases(self):
        codes = np.random.default_rng(340).integers(0, 1024, (91, 137), dtype=np.uint16)
        levels = [64, 55, 46, 37], [1023, 997, 991, 1001]
        sites = np.empty(codes.shape, dtype=np.int32)
        for phase, (black, white) in enumerate(zip(*levels)):
            r, c = divmod(phase, 2)
            values = np.clip(codes[r::2, c::2].astype(np.int32), black, white) - black
            span = white - black
            sites[r::2, c::2] = (values * 60000 + span // 2) // span
        curve = firmware_curve(DEFAULT_CURVES, "standard")
        for green in (True, False):
            current = render_full_bayer(codes, "standard", DEFAULT_CURVES, levels, green)
            np.testing.assert_array_equal(display_codes(reconstruct_mono(sites, green), 15000, curve), current)

    def test_single_channel_round_trip_preserves_overrange_and_preview_orientation(self):
        with TemporaryDirectory() as tmp:
            raw = np.tile(np.arange(317, dtype=np.uint16) * 70, (169, 1))
            shot = {"capture_tags": [(271, "s", 0, "Test", False), (272, "s", 0, "Test", False),
                                     (274, "H", 1, 6, False)], "model": "Test", "orientation": 6,
                    "shading": True, "source_sha256": "00" * 32, "date": "2026:01:01 00:00:00",
                    "white": 60000, "nominal": 15000, "stops": 2}
            previews = []
            for name in ("low", "standard", "high"):
                path = Path(tmp) / (name + ".dng")
                jpeg = write_dng(path, raw, shot, firmware_curve(DEFAULT_CURVES, name), name)
                self.assertEqual(jpeg, embedded_jpeg(path))
                with Image.open(BytesIO(jpeg)) as preview:
                    self.assertEqual(preview.size, (317, 169))
                    self.assertEqual(preview.getexif()[274], 6)
                with tifffile.TiffFile(path) as tif, rawpy.imread(str(path)) as reader:
                    self.assertEqual(tif.pages[0].bitspersample, 16)
                    self.assertEqual(reader.num_colors, 1)
                    self.assertEqual(reader.white_level, 60000)
                    np.testing.assert_array_equal(reader.raw_image_visible, raw)
                previews.append(jpeg)
            self.assertEqual(len(set(previews)), 3)

    def test_only_identity_stage_three_geometry_can_be_consumed(self):
        def warp(k1):
            return struct.pack(">6I8d", 1, 1, 0x01030000, 1, 68, 1, 1, k1, 0, 0, 0, 0, 0.46, 0.49)

        self.assertTrue(identity_warp(warp(0)))
        self.assertFalse(identity_warp(warp(0.02)))

    def test_shadow_hint_only_changes_the_requested_tag(self):
        with TemporaryDirectory() as tmp:
            original, hinted = [Path(tmp) / name for name in ("original.dng", "hinted.dng")]
            raw = np.arange(65536, dtype=np.uint16).reshape(256, 256)
            shot = {"capture_tags": [], "model": "Test", "orientation": 1, "shading": False,
                    "source_sha256": "00" * 32, "date": None, "white": 65535, "nominal": 15000, "stops": 2}
            curve = firmware_curve(DEFAULT_CURVES, "standard")
            write_dng(original, raw, shot, curve, "standard")
            write_dng(hinted, raw, shot, curve, "standard", shadow_scale=Fraction(2, 4))
            self.assertEqual(photo_signature(original, None), photo_signature(hinted, Fraction(1, 2)))
            self.assertEqual(embedded_jpeg(original), embedded_jpeg(hinted))
            prior = hinted.read_bytes()
            for invalid in (-1, "1/0", Fraction(1, 1 << 32), 1 << 32):
                with self.assertRaises(ValueError):
                    write_dng(hinted, raw, shot, curve, "standard", shadow_scale=invalid)
            self.assertEqual(hinted.read_bytes(), prior)

    def test_ramp_score_weights_occupied_interior_greys_equally(self):
        target = np.array([0, 1, 1, 1, 1, 5, 255], dtype=np.uint8)
        measured = np.array([10, 3, 3, 3, 3, 0, 0], dtype=np.uint8)
        self.assertEqual(balanced_grey_error(measured, target), (2 + 5) / 2)

    def test_export_records_declared_processing_without_guessing_missing_settings(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "export.png"
            image = Image.new("L", (32, 32), 100)
            exif = Image.Exif()
            exif[305] = "Test editor"
            exif[700] = b"""<rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#"
                xmlns:crs="http://ns.adobe.com/camera-raw-settings/1.0/">
                <rdf:Description crs:RawFileName="/photos/test.dng" crs:Whites2012="+15">
                <crs:Blacks2012>-5</crs:Blacks2012>
                <crs:ToneCurvePV2012><rdf:Seq><rdf:li>0, 0</rdf:li><rdf:li>255, 255</rdf:li></rdf:Seq>
                </crs:ToneCurvePV2012><crs:Snapshots><rdf:Description crs:Whites2012="+99"/></crs:Snapshots>
                </rdf:Description></rdf:RDF>"""
            image.save(path, exif=exif)
            _, info = grey_image(path)
            self.assertEqual(info["software"], "Test editor")
            self.assertEqual(info["camera_raw_settings"], {"RawFileName": "test.dng", "Whites2012": "+15",
                             "Blacks2012": "-5", "ToneCurvePV2012": ["0, 0", "255, 255"]})
            exif[700] = b"incomplete XML"
            image.save(path, exif=exif)
            grey, info = grey_image(path)
            self.assertTrue(info["xmp_present"])
            self.assertNotIn("camera_raw_settings", info)
            self.assertEqual(grey.getpixel((1, 1)), 100)

    def test_export_is_measured_upright_at_its_own_size_with_signed_error(self):
        with TemporaryDirectory() as tmp:
            reference, export = [Path(tmp) / name for name in ("reference.png", "export.png")]
            pixels = np.random.default_rng(405).integers(20, 180, (384, 256), dtype=np.uint8)
            upright = Image.fromarray(pixels)
            exif = Image.Exif()
            exif[274] = 6
            upright.transpose(Image.Transpose.ROTATE_90).save(reference, exif=exif)
            small = np.asarray(upright.resize((128, 192), Image.Resampling.LANCZOS))
            Image.fromarray(small + 5).save(export)
            data = measure(export, [reference], {"middle": (32, 32, 96, 96)})
            row, = data["references"]
            self.assertEqual(row["mean_export_minus_reference"], 5)
            self.assertEqual(row["mean_absolute_block_error"], 5)
            self.assertEqual(row["edge_alignment"]["reference_offset_xy_pixels"], [0, 0])
            self.assertEqual(data["compared_blocks"], 24)
            patch = row["patches"]["middle"]
            self.assertAlmostEqual(patch["export"] - patch["reference"], 5)

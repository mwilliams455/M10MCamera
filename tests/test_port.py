from hashlib import sha256
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from extract_curves import GROUPS, PROFILES, Record, expand, select
from firmware import decode_chunk, read_image, symbol_table


class FirmwareTest(unittest.TestCase):
    def test_prefix_magnitudes_and_truncation(self):
        alphabet = bytes(range(256))
        lookup = symbol_table(alphabet)
        # Zero, +1, -1, -128. The last symbol uses the longest code.
        codes = "1100" + "1001" + "1000" + "1111101111111"
        packed = int(codes.ljust(32, "0"), 2).to_bytes(4, "big")
        self.assertEqual(decode_chunk(packed, 4, lookup), bytes([128, 129, 127, 0]))
        with self.assertRaises(ValueError):
            decode_chunk(packed[:-1], 4, lookup)

    def test_selection_is_by_key_and_rejects_ambiguity(self):
        low = Record(3, 28, ("_CONTRAST:LOW",), 123, memoryview(b"a"))
        high = Record(1, 28, ("_CONTRAST:HIGH",), 456, memoryview(b"b"))
        self.assertIs(select([high, low], 28, "_CONTRAST:LOW"), low)
        for records in ([high], [low, high, low]):
            with self.assertRaises(ValueError):
                select(records, 28, "_CONTRAST:LOW")

    def test_invalid_group_or_input(self):
        with self.assertRaises(ValueError):
            expand(b"\x01" + bytes(GROUPS * 16 - 1), bytes(GROUPS * 2))
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "other.FW"
            path.write_bytes(b"unrelated")
            with self.assertRaisesRegex(ValueError, "SHA-256"):
                read_image(path)


class PhotonTest(unittest.TestCase):
    curves = ROOT / "build" / "curves"
    classes = ROOT / "build" / "classes"

    def run_host(self, contrast, path, values, *extra):
        return subprocess.run(["java", "-cp", str(self.classes), "RenderPlane", contrast, str(path), *extra],
                              input=values, capture_output=True)

    def test_all_unsigned_coordinates_for_each_profile(self):
        report = json.loads((ROOT / "research" / "firmware.json").read_text())
        inputs = struct.pack("<65536H", *range(65536))
        for name in PROFILES:
            with self.subTest(contrast=name):
                path = self.curves / f"{name}.u16le"
                data = path.read_bytes()
                self.assertEqual(sha256(data).hexdigest(), report["curves"][name]["curve_sha256"])
                values = struct.unpack("<32768H", data)
                expected = bytes((values[min(i, 32767)] * 255 + 8191) // 16383 for i in range(65536))
                output = self.run_host(name, path, inputs)
                self.assertEqual(output.returncode, 0, output.stderr)
                self.assertEqual(output.stdout, expected)

    def test_rejects_wrong_truncated_extra_or_corrupted_curve(self):
        standard = self.curves / "standard.u16le"
        payload = standard.read_bytes()
        self.assertNotEqual(self.run_host("low", standard, b"\0\0").returncode, 0)
        with tempfile.TemporaryDirectory() as tmp:
            bad = Path(tmp) / "bad"
            for changed in [payload[:-1], payload + b"\0", payload[:200] + b"\xff\xff" + payload[202:]]:
                bad.write_bytes(changed)
                self.assertNotEqual(self.run_host("standard", bad, b"\0\0").returncode, 0)
        self.assertNotEqual(self.run_host("standard", standard, b"\x01").returncode, 0)

    def test_phase_levels_unsigned_values_and_odd_column(self):
        path = self.curves / "standard.u16le"
        # Three complete tiles and an ignored seventh column. Blue and green phases
        # have different offsets and spans. The last tile exercises unsigned RAW16.
        rows = (100, 200, 500, 800, 65535, 65535, 1000,
                300, 400, 1100, 1400, 65535, 65535, 0)
        out = self.run_host("standard", path, struct.pack("<14H", *rows), "7",
                            "100,200,300,400", "900,1400,1900,2400")
        expected = self.run_host("standard", path, struct.pack("<3H", 0, 7500, 15000))
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertEqual(out.stdout, expected.stdout)
        self.assertNotEqual(self.run_host("standard", path, b"\0", "7",
                                        "100,200,300,400", "900,1400,1900,2400").returncode, 0)

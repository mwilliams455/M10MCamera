#!/usr/bin/env python3
"""Measure the 28 mm shading tables and test them against four same-shot Leica JPEGs."""

import argparse
from dataclasses import dataclass
import json
from pathlib import Path
import struct

import numpy as np
from PIL import Image
import rawpy
import tifffile

from compare_pairs import CASES, block_means, verified_file
from extract_curves import REFERENCE, recover
from firmware import VERSION, digest, read_image, sections


LENS = "Summicron-M 1:2/28 ASPH."
SHADING_FILE = "M-2,0_28_ASPH_VIGF_28mm_SHDfile.shb"
RECORD = struct.Struct("<HBHBIf")
RAW_ORIGIN = (2, 2)  # Same JPEG registration as render_dng and compare_pairs.
JPEG_HEIGHT, JPEG_WIDTH = 5184, 7840


def read_profile(image):
    directory = list(sections(image))
    master, = [s for s in directory if s.name == "LENS-Master"]
    master_data = bytes(master.data)
    fields = [master_data[start:].split(b"\0", 1)[0].decode("ascii") for start in (0xEB2, 0xEE4, 0xF48)]
    if fields != [LENS, "28 f/2 ASPH. 11604", SHADING_FILE]:
        raise ValueError("Unexpected 28 mm lens master entry")
    asset, = [s for s in directory if s.name == "LENS-SHB-File" and
              bytes(s.data[0x15:0x15 + len(SHADING_FILE) + 1]) == SHADING_FILE.encode() + b"\0"]
    data = asset.data
    width, height = data[0x48:0x4A]
    count = data[0x53]
    cursor = 0x56
    maps = {}
    records = []
    for _ in range(count):
        av, n_focal, focal, n_focus, focus, soft = RECORD.unpack_from(data, cursor)
        cursor += RECORD.size
        if (n_focal, focal, n_focus) != (1, 28, 1) or av in maps:
            raise ValueError("Unexpected focal or aperture entries in the 28 mm asset")
        planes = np.frombuffer(data, dtype="<u2", count=3 * width * height, offset=cursor).reshape(3, height, width)
        grid = planes[0]
        cy, cx = height // 2, width // 2
        centre = int(grid[cy, cx])
        if (not np.all(planes == grid) or not np.array_equal(grid, grid[::-1])
                or not np.array_equal(grid, grid[:, ::-1]) or centre != grid.min() or centre == 0):
            raise ValueError("Expected three identical symmetric maps with a positive centre minimum")
        corner = int(grid[0, 0])
        maps[av] = grid.astype(np.float64) / centre
        records.append({
            "av_code": av, "first_coefficient_offset": hex(cursor),
            "f_number_from_av": round(2 ** (av / 512), 4), "focal_mm": focal,
            "focus_code": focus, "soft_factor": soft, "centre": centre,
            "top_midpoint": int(grid[0, cx]), "side_midpoint": int(grid[cy, 0]),
            "corner": corner, "corner_gain_ev": round(float(np.log2(corner / centre)), 5),
        })
        cursor += planes.nbytes
        if bytes(data[cursor:cursor + 4]) != b"\xff\x7f" * 2:
            raise ValueError("Unexpected end of 28 mm shading record")
        cursor += 4
    if count != 5 or bytes(data[cursor:cursor + 2]) != b"\xff\x7f":
        raise ValueError("Unexpected end of full-frame aperture records")
    profile = {"lens": LENS, "master_label": fields[1], "asset": SHADING_FILE,
               "section": asset.index, "bytes": len(data), "sha256": digest(data),
               "grid_width_height": [width, height], "aperture_records": records}
    return profile, maps


def render_blocks(plane, table, grid=None, inverse=False):
    # For this counterfactual only, place the outer grid nodes on the first and
    # last visible sensor pixel. Render the same registered JPEG window each time.
    y0, x0 = RAW_ORIGIN
    if grid is not None:
        x = (np.arange(JPEG_WIDTH) + x0) * (grid.shape[1] - 1) / (plane.shape[1] - 1)
        columns = np.arange(grid.shape[1])
        row_gains = np.array([np.interp(x, columns, row) for row in grid])
    result = np.empty((JPEG_HEIGHT // 32, JPEG_WIDTH // 32))
    for start in range(0, JPEG_HEIGHT, 128):
        stop = min(start + 128, JPEG_HEIGHT)
        tile = plane[y0 + start:y0 + stop, x0:x0 + JPEG_WIDTH]
        if grid is not None:
            y = (np.arange(start, stop) + y0) * (grid.shape[0] - 1) / (plane.shape[0] - 1)
            lower = y.astype(int)
            upper = np.minimum(lower + 1, grid.shape[0] - 1)
            weight = (y - lower)[:, None]
            gain = row_gains[lower] * (1 - weight) + row_gains[upper] * weight
            tile = np.rint(tile / gain if inverse else tile * gain).astype(np.int32)
        result[start // 32:stop // 32] = block_means(table[np.minimum(tile, len(table) - 1)])
    return result


def corner_band(length):
    centres = (np.arange(length) + 0.5) / length
    return (centres < 0.1) | (centres > 0.9)


def exif_ratio(exif, key):
    if key not in exif:
        return None
    numerator, denominator = exif[key]
    return numerator / denominator


def replay(dng, jpeg, table, maps):
    with tifffile.TiffFile(dng) as tiff, Image.open(jpeg) as photo:
        tags = tiff.pages[0].tags
        exif = tags[34665].value
        if (exif["LensModel"] != LENS or tags[272].value != "LEICA M10 MONOCHROM"
                or int(tags[274].value) != 1 or photo.getexif().get(274, 1) != 1
                or exif["DateTimeOriginal"] != photo.getexif().get_ifd(34665)[36867]
                or exif["Contrast"] != 0 or photo.size != (JPEG_WIDTH, JPEG_HEIGHT)):
            raise ValueError(f"Unexpected lens, registration or reference pair for {dng.name}")
        reference = block_means(np.asarray(photo.convert("L")))
        raw_ifd = tiff.pages[0]
        ifds = [raw_ifd, *(raw_ifd.pages or ())]
        opcode_tags = [key for key in (51008, 51009, 51022) if any(key in page.tags for page in ifds)]
        shot = {"dng": dng.name, "jpeg": jpeg.name, "firmware": tags[305].value,
                "f_number_exif": exif_ratio(exif, "FNumber"), "aperture_value_apex": exif_ratio(exif, "ApertureValue"),
                "shutter_seconds": exif_ratio(exif, "ExposureTime"), "iso": exif["ISOSpeedRatings"],
                "opcode_list_tags": opcode_tags}
    corners = corner_band(reference.shape[0])[:, None] & corner_band(reference.shape[1])[None, :]
    shot["corner_block_count"] = int(np.count_nonzero(corners))
    shot["total_block_count"] = int(reference.size)
    errors = {}
    weakest = min(maps, key=lambda key: maps[key][0, 0])
    trials = [("standard_only", None, False)]
    trials.extend((f"apply_av_{av}", grid, False) for av, grid in maps.items())
    trials.append((f"invert_av_{weakest}", maps[weakest], True))
    with rawpy.imread(str(dng)) as raw:
        plane = raw.raw_image_visible
        if raw.num_colors != 1 or raw.black_level_per_channel[0] != 0 or plane.shape != (5208, 7872):
            raise ValueError(f"Unexpected linear input geometry or black level for {dng.name}")
        for name, grid, inverse in trials:
            diff = render_blocks(plane, table, grid, inverse) - reference
            errors[name] = {"mean_absolute_all": round(float(np.abs(diff).mean()), 4),
                            "mean_absolute_corners": round(float(np.abs(diff[corners]).mean()), 4),
                            "mean_signed_corners": round(float(diff[corners].mean()), 4)}
    shot["errors"] = errors
    return shot


@dataclass(frozen=True)
class GainMap:
    bounds: tuple
    plane: int
    plane_count: int
    pitch: tuple
    spacing: tuple
    origin: tuple
    values: np.ndarray


def bayer_ifd(tiff):
    pages = [*tiff.pages, *(tiff.pages[0].pages or ())]
    raw, = [p for p in pages if int(p.photometric) == 32803]
    return raw


def read_phone_maps(dng):
    """Read the actual DNG GainMap arrays and their geometry on the Bayer image."""
    with tifffile.TiffFile(dng) as tiff:
        primary = tiff.pages[0]
        raw = bayer_ifd(tiff)
        tag = raw.tags.get(51009)
        result = {"source_sha256": digest(dng.read_bytes()), "model": primary.tags[272].value,
                  "raw_width_height": [raw.imagewidth, raw.imagelength], "opcode_list_2": tag is not None}
        if tag is None:
            return result, [], []
        opcodes = tag.value
    count, = struct.unpack_from(">I", opcodes)
    cursor = 4
    maps, ids = [], []
    for _ in range(count):
        opcode, _, _, size = struct.unpack_from(">4I", opcodes, cursor)
        ids.append(opcode)
        cursor += 16
        payload = opcodes[cursor:cursor + size]
        if len(payload) != size:
            raise ValueError("Truncated DNG opcode")
        cursor += size
        if opcode != 9:
            continue
        top, left, bottom, right, plane, n_planes, row_pitch, col_pitch, rows, cols = struct.unpack_from(">10I", payload)
        dy, dx, y0, x0 = struct.unpack_from(">4d", payload, 40)
        planes, = struct.unpack_from(">I", payload, 72)
        gains = np.frombuffer(payload, dtype=">f4", offset=76).reshape(rows, cols, planes)
        maps.append(GainMap((top, left, bottom, right), plane, n_planes, (row_pitch, col_pitch),
                            (dy, dx), (y0, x0), gains))
    if cursor != len(opcodes):
        raise ValueError("Unexpected trailing data in DNG OpcodeList2")
    return result, maps, ids


def phone_gain_maps(dng):
    result, maps, _ = read_phone_maps(dng)
    result["gain_maps"] = []
    for entry in maps:
        gains = entry.values
        rows, cols, _ = gains.shape
        result["gain_maps"].append({
            "bounds_tlbr": list(entry.bounds), "pitch_yx": list(entry.pitch),
            "grid_width_height": [cols, rows], "centre_node": gains[rows // 2, cols // 2].tolist(),
            "corners_tl_tr_bl_br": gains[[0, 0, -1, -1], [0, -1, 0, -1]].tolist(),
        })
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("firmware", type=Path, help="original .FW or checksum-verified decoded image")
    parser.add_argument("directory", type=Path, help="original pairs named in research/reference-pairs.json")
    parser.add_argument("--phone-dng", type=Path, help="also inspect a source Bayer DNG's own gain maps")
    args = parser.parse_args()
    image = read_image(args.firmware)
    profile, maps = read_profile(image)
    _, curves = recover(image)
    if digest(curves["standard"]) != json.loads(REFERENCE.read_text())["curves"]["standard"]["curve_sha256"]:
        raise ValueError("Standard tone curve failed verification")
    curve = np.frombuffer(curves["standard"], dtype="<u2").astype(np.uint32)
    table = ((curve * 255 + 8191) // 16383).astype(np.uint8)
    pairs = []
    for pair in json.loads(CASES.read_text()):
        dng, jpeg = [verified_file(args.directory, pair[k], pair[k + "_sha256"], False) for k in ("dng", "jpeg")]
        pairs.append(replay(dng, jpeg, table, maps))
    output = {"profile_firmware": VERSION, "profile": profile, "error_unit": "8-bit grey levels",
              "block_side_pixels": 32, "corner_band_fraction_per_axis": 0.1, "pairs": pairs}
    if args.phone_dng:
        output["phone"] = phone_gain_maps(args.phone_dng)
    print(json.dumps(output, indent=2))


if __name__ == "__main__":
    main()

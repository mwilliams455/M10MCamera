#!/usr/bin/env python3
"""Make a known-input monochrome DNG for Lightroom, or score a development against firmware Standard."""

import argparse
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path

import numpy as np
import tifffile

from compare_editor_export import grey_image
from render_dng import DEFAULT_CURVES
from write_editable_dng import FIRMWARE_WHITE, display_codes, firmware_curve, write_dng


CELL = 64
COLS_PER_PANEL = 8
ROWS = 12
PANEL_WIDTH = COLS_PER_PANEL * CELL
WIDTH, HEIGHT = 2 * PANEL_WIDTH, ROWS * CELL


def patch_codes(curve):
    ramp = display_codes(np.arange(FIRMWARE_WHITE + 1), FIRMWARE_WHITE, curve)
    white_14bit = int(np.searchsorted(curve, 16383))
    codes = np.r_[np.searchsorted(ramp, np.arange(0, 253, 3)), np.searchsorted(ramp, [254, 255]),
                  white_14bit - 1, white_14bit, 14999, 15000, 18000, 22500, 30000, 45000, 60000]
    if codes.size != ROWS * COLS_PER_PANEL or np.any(np.diff(codes) <= 0):
        raise ValueError("The target requires the measured M10M Standard transfer curve")
    return codes.astype(np.uint16)


def centres(rows=ROWS):
    for row in range(rows):
        for col in range(COLS_PER_PANEL):
            yield col * CELL + CELL // 2, row * CELL + CELL // 2


def target_plane(codes):
    if len(codes) != ROWS * COLS_PER_PANEL:
        raise ValueError("Expected one linear code per cell in each panel")
    return paired_rows(codes)


def paired_rows(codes):
    rows, remainder = divmod(len(codes), COLS_PER_PANEL)
    if not rows or remainder:
        raise ValueError("Expected complete rows of paired patches")
    raw = np.full((rows * CELL, WIDTH), 150, dtype=np.uint16)
    raw[:, PANEL_WIDTH:] = 5400
    for code, (x, y) in zip(codes, centres(rows)):
        for cx in (x, x + PANEL_WIDTH):
            raw[y - 24:y + 24, cx - 24:cx + 24] = code
    return raw


def make_target(template, destination, curve):
    if template.resolve() == destination.resolve() or destination.suffix.lower() != ".dng":
        raise ValueError("Choose a separate .dng destination for the chart")
    with tifffile.TiffFile(template) as tiff:
        p = tiff.pages[0]
        tags = p.tags
        required = (271, 272, 34855, 50708, 50714, 50717, 50730, 50739)
        if (int(p.photometric) != 34892 or p.samplesperpixel != 1 or p.bitspersample != 16
                or any(tag not in tags for tag in required)
                or tags[50714].value != 0 or tags[50717].value != 60000
                or Fraction(*tags[50730].value) != 2
                or Fraction(*tags[50739].value) != Fraction(1, 2)
                or tags[50708].value != tags[272].value + " M10M derived mono"):
            raise ValueError("Expected the editable shadow-test DNG with the tree capture's encoding")
        capture = [(k, t.dtype, t.count, t.value, False) for k in (271, 272, 33434, 33437, 34855, 37386, 42036)
                   if (t := tags.get(k)) is not None]
        shot = {"capture_tags": capture + [(274, "H", 1, 1, False)], "model": tags[272].value,
                "orientation": 1, "date": None, "white": 60000, "nominal": FIRMWARE_WHITE, "stops": 2}
    description = ("Synthetic tone calibration target. Each of 96 linear levels appears on two surrounds. "
                   "Camera and exposure tags from the shadow-test DNG are retained for editor import settings.")
    write_dng(destination, target_plane(patch_codes(curve)), shot, curve, "standard",
              shadow_scale=Fraction(1, 2), description=description)


def measure_target(export, curve):
    image, info = grey_image(export)
    if abs(image.width * HEIGHT - image.height * WIDTH) > WIDTH / 2 or image.width < 128:
        raise ValueError("Expected the complete landscape 4:3 patch chart")
    sx, sy = image.width / WIDTH, image.height / HEIGHT

    def sample(x, y, radius):
        box = (round((x - radius) * sx), round((y - radius) * sy),
               round((x + radius) * sx), round((y + radius) * sy))
        return float(np.asarray(image.crop(box)).mean())

    # Sample the central 16 pixels per axis of each 48-pixel patch to avoid edges and JPEG ringing.
    values = np.array([[sample(x, y, 8), sample(x + PANEL_WIDTH, y, 8)] for x, y in centres()])
    if not (sample(PANEL_WIDTH + 4, 4, 4) > sample(4, 4, 4) and values[-1].min() > values[0].max()):
        raise ValueError("Check target orientation, cropping and the two backgrounds")
    codes = patch_codes(curve)
    target = display_codes(codes, FIRMWARE_WHITE, curve)
    interior = (target > 0) & (target < 255)
    interior_values = values[interior]
    grey_error = np.abs(interior_values - target[interior, None]).mean()
    surround_error = np.abs(interior_values[:, 0] - interior_values[:, 1]).mean()
    info.update(upright_size=list(image.size), sha256=sha256(export.read_bytes()).hexdigest())
    return {"export": info, "interior_levels": int(interior.sum()),
            "interior_mean_absolute_grey_error": round(float(grey_error), 4),
            "interior_mean_absolute_surround_difference": round(float(surround_error), 4),
            "patches": [{"linear_code": int(code), "firmware": int(grey), "on_dark": round(dark, 4),
                         "on_light": round(light, 4)} for code, grey, (dark, light) in zip(codes, target, values)]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--curves", type=Path, default=DEFAULT_CURVES)
    sub = parser.add_subparsers(dest="action", required=True)
    make = sub.add_parser("make", help="create the diagnostic DNG from the shadow-test metadata")
    make.add_argument("template", type=Path)
    make.add_argument("destination", type=Path)
    measure = sub.add_parser("measure", help="read the patch centres from an exported JPEG or TIFF")
    measure.add_argument("export", type=Path)
    args = parser.parse_args()
    curve = firmware_curve(args.curves, "standard")
    if args.action == "make":
        make_target(args.template, args.destination, curve)
    else:
        print(json.dumps(measure_target(args.export, curve), indent=2))


if __name__ == "__main__":
    main()

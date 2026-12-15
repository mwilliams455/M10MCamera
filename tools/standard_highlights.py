#!/usr/bin/env python3
"""Make two full-resolution Standard highlight trials with the same extra RAW step chart."""

import argparse
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
import rawpy
import tifffile

from compare_editor_export import camera_raw_settings
from editor_tone_target import CELL, WIDTH, paired_rows
from prepare_lightroom_curve import RESEARCH, point_curve, settings_packet
from render_dng import DEFAULT_CURVES
from write_editable_dng import FIRMWARE_WHITE, capture_metadata, firmware_curve, write_dng


# Byte-identical inputs keep the first test's camera, exposure, orientation and RAW order.
CONTROLS = {
    "Chart": "39d1100ee8d5122be6bce43635cafa731d13f061b38b15ab86be7a62b9171a9b",
    "Tree": "e37c0bfd2ac7f47c8fade8ccae7852dd7fd921147d5de7f0136e5b29c0cbaa41",
}
# New samples outside the original 96. Bracket the two white thresholds and
# retain a few dark and midtone controls to detect changes in the renderer.
STEPS = (65, 510, 1150, 2050, 2650, 2950, 3200, 3570,
         3850, 4150, 4350, 4650, 4975, 5400, 5750, 6100,
         6400, 6850, 7300, 7800, 8250, 8800, 9350, 10100,
         10900, 11800, 12347, 12349, 12400, 16000, 24000, 40000)


def controls():
    previous = json.loads((RESEARCH / "handset-lightroom-clarity-zero.json").read_text())
    return point_curve(previous["patches"])


def trial_points(baseline):
    if baseline[-4:] != [(184, 184), (204, 204), (232, 232), (255, 255)]:
        raise ValueError("Unexpected Standard highlight anchors")
    return baseline[:-3] + [(204, 207), (240, 245), (255, 255)]


def read_control(path, kind):
    if sha256(path.read_bytes()).hexdigest() != CONTROLS[kind]:
        raise ValueError(f"Use the first editable {kind} trial (tree with mug on the left)")
    with tifffile.TiffFile(path) as tiff:
        page = tiff.pages[0]
        shot = capture_metadata(page.tags)
        shot.update(white=page.tags[50717].value, nominal=FIRMWARE_WHITE, stops=2)
        return page.asarray(), shot, page.description, camera_raw_settings(page.tags[700].value)


def add_steps(raw):
    h, w = raw.shape
    if w % WIDTH or h % CELL:
        raise ValueError("Expected whole charts across the frame and an aligned lower edge")
    strip = np.tile(paired_rows(STEPS), (1, w // WIDTH))
    return np.vstack((raw, strip))


def write_trial(path, raw, shot, description, settings, curve):
    points = controls()
    if settings.get("ToneCurvePV2012") != [f"{x}, {y}" for x, y in points]:
        raise ValueError("The previous editable point curve is missing")
    packet = settings_packet(settings, trial_points(points))
    extended = add_steps(raw)
    description += f" Standard highlight test. The last {extended.shape[0] - len(raw)} rows are calibration patches."
    write_dng(path, extended, shot, curve, "standard", shadow_scale=Fraction(1, 2),
              description=description, xmp=packet)
    with tifffile.TiffFile(path) as tiff:
        page = tiff.pages[0]
        if (page.tags[700].value != packet or page.tags[50739].value != (1, 2)
                or not np.array_equal(page.asarray(), extended)):
            raise ValueError("Unexpected RAW samples or development settings after writing")
    with rawpy.imread(str(path)) as reader:
        if not np.array_equal(reader.raw_image_visible, extended):
            raise ValueError("LibRaw could not recover all original and calibration samples")


def make_pair(chart, tree, directory, curves=DEFAULT_CURVES):
    curve = firmware_curve(curves, "standard")
    directory.mkdir(parents=True, exist_ok=True)
    # Keep both outputs private until both input and output checks pass.
    with TemporaryDirectory(dir=directory) as tmp:
        stages = []
        for kind, source in (("Chart", chart), ("Tree", tree)):
            dest = directory / f"M10M_H1_{kind}.dng"
            if dest.exists():
                raise FileExistsError(dest)
            staged = Path(tmp) / dest.name
            write_trial(staged, *read_control(source, kind), curve)
            stages.append((staged, dest))
        for staged, dest in stages:
            staged.replace(dest)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("chart", type=Path, help="M10M_Standard_Curve_Chart.dng")
    parser.add_argument("tree", type=Path, help="M10M_Tree_Curve_Left.dng")
    parser.add_argument("directory", type=Path)
    parser.add_argument("--curves", type=Path, default=DEFAULT_CURVES)
    args = parser.parse_args()
    make_pair(args.chart, args.tree, args.directory, args.curves)

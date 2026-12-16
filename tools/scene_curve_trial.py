#!/usr/bin/env python3
"""Prepare and measure a strip-free Lightroom curve pair from a new phone exposure."""

import argparse
from fractions import Fraction
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from PIL import Image
import rawpy
import tifffile

from audit_editable_dng import upright
from audit_editor_shadows import photo_signature
from audit_lens_shading import bayer_ifd
from audit_standard_highlights import average_regions, export, rounded
from compare_editor_export import camera_raw_settings, edge_alignment
from highlight_crossover import band_comparison, scene_checks
from prepare_lightroom_curve import RESEARCH, settings_packet
from render_dng import DEFAULT_CURVES, ORIENT
from replay_phone_shading import compare_handset_jpeg
from standard_highlights import controls, trial_points
from write_editable_dng import (FIRMWARE_WHITE, capture_metadata, display_codes, embedded_jpeg, firmware_curve,
                                jpeg_preview, linear_image, write_dng)


SCALE = Fraction(1, 2)
# As in the first tree trial, highlights use uncompressed Standard and
# whole-frame/shadow measurements use the embedded Standard JPEG.
BANDS = {
    8: [(200, 256), (200, 210), (210, 220), (220, 230), (230, 240), (240, 256), (250, 256)],
    32: [(0, 256), (0, 16), (16, 32), (32, 96), (96, 173), (173, 256)],
}


def h2_points():
    """Keep 16 points. Move the nearly interpolated 95/85 knot to the bright fabric range."""
    h1 = trial_points(controls())
    if h1[8] != (95, 85) or h1[-3:] != [(204, 207), (240, 245), (255, 255)]:
        raise ValueError("Unexpected H1 control points")
    return sorted([p for p in h1 if p != (95, 85)] + [(224, 227)])


def curve_packets(refine=False):
    prior = json.loads((RESEARCH / "handset-lightroom-zero-controls.json").read_text())
    settings = prior["export"]["camera_raw_settings"]
    first = controls()
    a = settings_packet(settings, first)
    b = settings_packet(settings, trial_points(first))
    # Distinct file lengths for import, with no change to capture time, geometry or pixels.
    b = b.replace(b'<?xpacket end=', b' ' * 2048 + b'\n<?xpacket end=')
    if refine:
        c = settings_packet(settings, h2_points())
        c = c.replace(b'<?xpacket end=', b' ' * 4096 + b'\n<?xpacket end=')
        return b, c
    return a, b


def orient(plane, orientation):
    if orientation in ORIENT:
        return np.asarray(Image.fromarray(plane).transpose(ORIENT[orientation]))
    return plane


def regions(standard, preview, pair=None):
    """Count even empty intervals. Never treat a missing band as a zero-error match."""
    if standard.shape != preview.shape or (pair is not None and
            (len(pair) != 2 or any(x.shape != standard.shape for x in pair))):
        raise ValueError("All images must cover the full upright frame")
    result = {}
    for side, bands in BANDS.items():
        ref = average_regions(standard if side == 8 else preview, side)
        if pair is not None:
            a, b = (average_regions(x, side) for x in pair)
        rows = []
        for lo, hi in bands:
            count = int(((ref >= lo) & (ref < hi)).sum())
            row = {"range": [lo, hi], "count": count}
            if pair is not None and count:
                row = band_comparison(ref, a, b, lo, hi)
            rows.append(row)
        result[str(side)] = rows
    return result


def white_coverage(standard, pair=None):
    """Distinguish rendered white in Standard from sensor saturation or an exported white pixel."""
    ref = average_regions(standard, 8)
    fraction = average_regions(standard == 255, 8)
    masks = (("none", fraction == 0), ("some", (fraction > 0) & (fraction < 1)), ("all", fraction == 1))
    if pair is not None:
        if len(pair) != 2 or any(v.shape != standard.shape for v in pair):
            raise ValueError("Use two matching full frames")
        before, after = [average_regions(v, 8) for v in pair]
    rows = []
    for lo, hi in ((200, 256), (220, 230), (240, 256)):
        band = (ref >= lo) & (ref < hi)
        for label, mask in masks:
            use = band & mask
            row = {"range": [lo, hi], "standard_white": label, "count": int(use.sum())}
            if pair is not None and use.any():
                row.update(band_comparison(ref[use], before[use], after[use], lo, hi))
                row["bias_before_after"] = [rounded((v[use] - ref[use]).mean()) for v in (before, after)]
            rows.append(row)
    return rows


def verify_pair(paths, curve, expected=None, *, refine=False):
    return verify_packets(paths, curve_packets(refine), curve, expected)


def verify_packets(paths, packets, curve, expected=None):
    """Verify two versions of one DNG against their exact XMP packets."""
    if len(paths) != 2 or len(packets) != 2:
        raise ValueError("Supply two files in trial order")
    previous = None
    for path, packet in zip(paths, packets):
        tags, tiles = photo_signature(path, SCALE)
        if tags[0].pop(700, None) != (tifffile.DATATYPE.BYTE, len(packet), packet):
            raise ValueError("Unexpected curve or imported controls")
        jpeg = embedded_jpeg(path)
        if previous is not None and (tags, tiles, jpeg) != previous:
            raise ValueError("Capture metadata, compressed samples or preview differ")
        previous = tags, tiles, jpeg
        with tifffile.TiffFile(path) as tiff:
            page = tiff.pages[0]
            orientation = page.tags[274].value if 274 in page.tags else 1
            if (int(page.photometric) != 34892 or page.samplesperpixel != 1 or page.bitspersample != 16
                    or page.tags[50717].value != 60000 or page.tags[50730].value != (2, 1)):
                raise ValueError("Unexpected encoding for the calibrated curve")
            raw = page.asarray()
        if expected is not None and not np.array_equal(raw, expected):
            raise ValueError("The DNG changed the input samples")
        with rawpy.imread(str(path)) as reader:
            if reader.num_colors != 1 or not np.array_equal(reader.raw_image_visible, raw):
                raise ValueError("LibRaw could not recover the linear plane")
    standard = display_codes(raw, FIRMWARE_WHITE, curve)
    if jpeg != jpeg_preview(standard, orientation):
        raise ValueError("The preview differs from the firmware rendering")
    return orient(standard, orientation), upright(BytesIO(jpeg))


def prepare(source, jpeg, directory, label, curves=DEFAULT_CURVES, *, refine=False):
    if not label.isalnum():
        raise ValueError("Use a short scene label containing letters or numbers")
    suffixes = ("B_H1", "C_H2") if refine else ("A_First", "B_H1")
    output = [directory / f"M10M_{label}_{suffix}.dng" for suffix in suffixes]
    for path in output:
        if path.exists():
            raise FileExistsError(path)
    curve = firmware_curve(curves, "standard")
    native, base = linear_image(source, apply_shading=False)
    original = display_codes(native, base["nominal"], curve)
    replay = compare_handset_jpeg(jpeg, {"standard": original})["trials"]["standard"]
    with Image.open(jpeg) as image:
        if (not replay["scan_matches_saved"] or replay["different_pixels"]
                or image.getexif().get(274, 1) != base["orientation"]):
            raise ValueError("Expected the matching original 0.2.4 Standard JPEG and orientation")
    with tifffile.TiffFile(source) as tiff:
        sensor = bayer_ifd(tiff)
        clipped = sensor.asarray() >= sensor.tags[50717].value
    raw, shot = linear_image(source)
    if raw.shape[0] % 32 or raw.shape[1] % 32:
        raise ValueError("Expected a frame of complete 32-pixel regions")
    if (shot["nominal"], shot["white"], shot["stops"]) != (FIRMWARE_WHITE, 60000, 2):
        raise ValueError("The trial requires the original two-stop encoding")
    directory.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=directory) as tmp:
        stages = [Path(tmp) / path.name for path in output]
        for path, packet in zip(stages, curve_packets(refine)):
            write_dng(path, raw, shot, curve, "standard", shadow_scale=SCALE, xmp=packet)
        standard, preview = verify_pair(stages, curve, expected=raw, refine=refine)
        white_codes = orient(raw, shot["orientation"])[standard == 255]
        minus_one = display_codes(white_codes, FIRMWARE_WHITE, curve, ev=-1)
        report = {
            "source_sha256": shot["source_sha256"], "jpeg_sha256": sha256(jpeg.read_bytes()).hexdigest(),
            "unmapped_standard_replay": replay, "upright_size": list(preview.shape[::-1]),
            "editable_mono_le16_sha256": sha256(raw.astype("<u2")).hexdigest(),
            "preview_sha256": sha256(embedded_jpeg(stages[0])).hexdigest(),
            "dng_sha256": {p.name: sha256(p.read_bytes()).hexdigest() for p in stages},
            "nominal_white": shot["nominal"], "linear_peak": int(raw.max()),
            "unmapped_grey_mean": rounded(original.mean()), "mapped_grey_mean": rounded(standard.mean()),
            "sensor_sites_at_white": int(clipped.sum()),
            "saturated_2x2_tiles": int(clipped.reshape(clipped.shape[0] // 2, 2, -1, 2).all((1, 3)).sum()),
            "mapped_white_count": int(white_codes.size),
            "distinct_linear_values_at_display_white": int(np.unique(white_codes).size),
            "below_white_at_minus_one_ev": int((minus_one < 255).sum()),
            "peak_mean_8px": rounded(average_regions(standard, 8).max()),
            "fixed_regions_by_side": regions(standard, preview),
        }
        if refine:
            report["standard_white_8x8"] = white_coverage(standard)
        for staged, dest in zip(stages, output):
            staged.replace(dest)
        return report


def refine_h1(source, destination, curves=DEFAULT_CURVES):
    """Write one new candidate, checking every compressed tile and the original Standard preview."""
    return write_h2(source, destination, curve_packets(refine=True), curves)


def write_h2(source, destination, packets, curves=DEFAULT_CURVES):
    if destination.exists():
        raise FileExistsError(destination)
    if destination.suffix.lower() != ".dng":
        raise ValueError("Choose a new DNG destination")
    curve = firmware_curve(curves, "standard")
    b, c = packets
    with tifffile.TiffFile(source) as tiff:
        page = tiff.pages[0]
        if 700 not in page.tags or page.tags[700].value != b:
            raise ValueError("Expected the strip-free B trial from this scene")
        shot = capture_metadata(page.tags)
        shot.update(white=60000, nominal=FIRMWARE_WHITE, stops=2)
        raw, description = page.asarray(), page.description
    destination.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=destination.parent) as tmp:
        staged = Path(tmp) / destination.name
        write_dng(staged, raw, shot, curve, "standard", shadow_scale=SCALE, description=description, xmp=c)
        verify_packets([source, staged], packets, curve, expected=raw)
        receipt = {"source_sha256": sha256(source.read_bytes()).hexdigest(),
                   "candidate_sha256": sha256(staged.read_bytes()).hexdigest(),
                   "linear_le16_sha256": sha256(raw.astype("<u2")).hexdigest(),
                   "preview_sha256": sha256(embedded_jpeg(staged)).hexdigest(),
                   "points": h2_points()}
        staged.replace(destination)
    return receipt


def score(paths, exports, curves=DEFAULT_CURVES, *, refine=False):
    standard, preview = verify_pair(paths, firmware_curve(curves, "standard"), refine=refine)
    data, info = [], []
    for source, jpeg, packet in zip(paths, exports, curve_packets(refine)):
        settings = camera_raw_settings(packet)
        points = [tuple(map(int, p.split(","))) for p in settings["ToneCurvePV2012"]]
        image, item = export(jpeg, standard.shape, settings, points)
        if item["camera_raw_settings"].get("RawFileName") != source.name:
            raise ValueError("The JPEG metadata identifies a different source DNG")
        match = edge_alignment(Image.fromarray(image), Image.fromarray(preview))
        if not match or match["reference_offset_xy_pixels"] != [0, 0] or match["correlation"] < 0.9:
            raise ValueError("The photograph does not align with the embedded preview")
        item["registration"] = match
        item["checks"] = scene_checks(standard, preview, image)
        data.append(image)
        info.append(item)
    report = {"exports": info, "comparison_by_side": regions(standard, preview, data)}
    if refine:
        report["standard_white_8x8"] = white_coverage(standard, data)
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    make = sub.add_parser("make")
    make.add_argument("--refine", action="store_true", help="Prepare H1 and H2 directly from one capture")
    make.add_argument("source", type=Path)
    make.add_argument("jpeg", type=Path)
    make.add_argument("directory", type=Path)
    make.add_argument("label")
    refine = sub.add_parser("refine", help="Generate C from the previous B file")
    refine.add_argument("source", type=Path)
    refine.add_argument("destination", type=Path)
    compare = sub.add_parser("score")
    compare.add_argument("--refine", action="store_true", help="Compare B and C in that order")
    compare.add_argument("dngs", nargs=2, type=Path, help="Two trial DNGs in order")
    compare.add_argument("jpegs", nargs=2, type=Path, help="Two matching Lightroom JPEGs")
    args = parser.parse_args()
    if args.command == "make":
        result = prepare(args.source, args.jpeg, args.directory, args.label, refine=args.refine)
    elif args.command == "refine":
        result = refine_h1(args.source, args.destination)
    else:
        result = score(args.dngs, args.jpegs, refine=args.refine)
    print(json.dumps(result, indent=2))

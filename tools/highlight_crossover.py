#!/usr/bin/env python3
"""Isolate the Lightroom highlight curve from the calibration strip on the same tree RAW."""

import argparse
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path

import numpy as np
from PIL import Image
import tifffile

from audit_editable_dng import upright
from audit_standard_highlights import average_regions, export, rounded
from compare_editor_export import camera_raw_settings, edge_alignment
from prepare_lightroom_curve import RESEARCH, settings_packet
from render_dng import DEFAULT_CURVES
from standard_highlights import CONTROLS, controls, read_control, trial_points
from write_editable_dng import FIRMWARE_WHITE, display_codes, embedded_jpeg, firmware_curve


def plain_bytes(source):
    """Replace only fixed-width digits within the first trial's TIFF XMP tag."""
    if sha256(source).hexdigest() != CONTROLS["Tree"]:
        raise ValueError("Expected the original strip-free M10M_Tree_Curve_Left.dng")
    with tifffile.TiffFile(BytesIO(source)) as tif:
        tag = tif.pages[0].tags[700]
        packet, offset = tag.value, tag.valueoffset
    baseline = controls()
    settings = camera_raw_settings(packet)
    end = offset + len(packet)
    if packet != settings_packet(settings, baseline) or packet != source[offset:end]:
        raise ValueError("Unexpected baseline XMP packet")
    edited = settings_packet(settings, trial_points(baseline))
    changes = [(a, b) for a, b in zip(packet, edited) if a != b]
    if len(packet) != len(edited) or len(changes) != 5 or not all(
            48 <= a <= 57 and 48 <= b <= 57 for a, b in changes):
        raise ValueError("Only the five expected point-curve digits may change")
    return source[:offset] + edited + source[end:]


def make_plain(original, destination):
    if destination.suffix.lower() != ".dng":
        raise ValueError("Choose a new .dng destination")
    payload = plain_bytes(original.read_bytes())
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open("xb") as output:
        output.write(payload)


def band_comparison(ref, before, after, lower, upper):
    """Select regions once from firmware and compare exactly the same regions."""
    mask = (ref >= lower) & (ref < upper)
    if not mask.any():
        raise ValueError("Empty reference band")
    a, b = before[mask] - ref[mask], after[mask] - ref[mask]
    ae, be = np.abs(a), np.abs(b)
    return {
        "range": [lower, upper], "count": int(a.size),
        "before_mae": rounded(ae.mean()), "after_mae": rounded(be.mean()),
        "mean_change": rounded((b - a).mean()),
        "closer": int((be < ae).sum()), "farther": int((be > ae).sum()), "tied": int((ae == be).sum()),
    }


def compare_images(standard, preview, first, second):
    if not (first.shape == second.shape == preview.shape == standard.shape):
        raise ValueError("Compare the photographic area alone at native resolution")
    ref, a, b = (average_regions(image, 8) for image in (standard, first, second))
    regions = [band_comparison(ref, a, b, lo, hi) for lo, hi in (
        (200, 256), (200, 240), (240, 256), (200, 210), (210, 220),
        (220, 230), (230, 240), (240, 250), (250, 256))]
    whole = [average_regions(image, 32) for image in (preview, first, second)]
    return {
        "bright_8x8": regions, "whole_32x32": band_comparison(*whole, 0, 256),
        "peak_grey": [int(image.max()) for image in (first, second)],
        "white_pixels": [int((image == 255).sum()) for image in (first, second)],
    }


def scene_checks(standard, preview, image):
    """Cross-check the fixed bright mask at other scales and count white locations."""
    if image.shape != standard.shape or image.shape != preview.shape:
        raise ValueError("Remove all calibration rows before checking the scene")
    scales = []
    for side in (4, 8, 16):
        reference = average_regions(standard, side)
        delta = average_regions(image, side) - reference
        for lower in (200, 240):
            selected = delta[reference >= lower]
            if selected.size:
                scales.append({"side": side, "lower": lower, "regions": int(selected.size),
                               "mae": rounded(np.abs(selected).mean()),
                               "bias": rounded(selected.mean())})
    white = image == 255
    firmware_white = standard == 255
    whole = average_regions(preview, 32)
    error = average_regions(image, 32) - whole
    lower_mid = error[(whole >= 32) & (whole < 96)]
    return {
        "firmware_white": int(firmware_white.sum()),
        "export_white": int(white.sum()),
        "export_white_outside_firmware_white": int((white & ~firmware_white).sum()),
        "whole_32px_p95": rounded(np.percentile(np.abs(error), 95)),
        "lower_mid_32px_count": int(lower_mid.size),
        "lower_mid_32px_mae": rounded(np.abs(lower_mid).mean()) if lower_mid.size else None,
        "highlights_by_scale": scales,
    }


def load_tree(path, shape, settings, points, preview, expected=None):
    image, info = export(path, shape, settings, points)
    if expected and info["sha256"] != expected:
        raise ValueError("The earlier JPEG differs from the measured export")
    scene = image[:len(preview)]
    registration = edge_alignment(Image.fromarray(scene), Image.fromarray(preview))
    if not registration or registration["reference_offset_xy_pixels"] != [0, 0] or registration["correlation"] < 0.9:
        raise ValueError("Tree does not match the reference")
    info["registration"] = registration
    return scene, info


def compare(original, earlier, h1, plain=None, curves=DEFAULT_CURVES):
    first = json.loads((RESEARCH / "handset-lightroom-highlights.json").read_text())
    second = json.loads((RESEARCH / "handset-lightroom-h1.json").read_text())
    raw, _, _, settings = read_control(original, "Tree")
    preview = upright(BytesIO(embedded_jpeg(original)))
    standard = display_codes(raw, FIRMWARE_WHITE, firmware_curve(curves, "standard"))
    baseline = controls()
    candidate = trial_points(baseline)
    before, _ = load_tree(earlier, raw.shape, settings, baseline, preview, first["tree"]["sha256"])
    extended_shape = tuple(second["tree"]["upright_size"][::-1])
    extended, _ = load_tree(h1, extended_shape, settings, candidate, preview, second["tree"]["sha256"])
    steps = second["additional_steps"]
    bright = [p for p in steps if p["standard"] >= 240]
    gap = [abs(np.mean(p["tree"]) - np.mean(p["chart"])) for p in bright]
    result = {
        "ranges": "Lower inclusive, upper exclusive. MAE is in 8-bit grey levels.",
        "tree_raw_max": int(raw.max()), "strip_raw_max": max(p["raw"] for p in steps),
        "bright_strip_comparison": {"codes": len(gap), "mean_abs_difference": rounded(np.mean(gap)),
                                    "largest_abs_difference": rounded(max(gap))},
        "curve_and_strip": compare_images(standard, preview, before, extended),
    }
    if plain:
        middle, result["plain_export"] = load_tree(plain, raw.shape, settings, candidate, preview)
        result["curve_only"] = compare_images(standard, preview, before, middle)
        result["strip_with_h1"] = compare_images(standard, preview, middle, extended)
        result["scene_checks"] = {
            name: scene_checks(standard, preview, image)
            for name, image in (("earlier", before), ("h1_plain", middle), ("h1_strip", extended))
        }
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    build = sub.add_parser("make", help="Change five XMP digits in a copy of the original tree")
    build.add_argument("original", type=Path)
    build.add_argument("destination", type=Path)
    check = sub.add_parser("compare", help="Compare the original tree, H1 and optional strip-free H1")
    check.add_argument("original", type=Path, help="M10M_Tree_Curve_Left.dng")
    check.add_argument("earlier", type=Path, help="First left-mug JPEG with the original curve")
    check.add_argument("h1", type=Path, help="M10M_H1_Tree.jpg including the extra rows")
    check.add_argument("--plain", type=Path, help="Full-size M10M_H1_Plain.jpg")
    check.add_argument("--curves", type=Path, default=DEFAULT_CURVES)
    args = parser.parse_args()
    if args.command == "make":
        make_plain(args.original, args.destination)
    else:
        print(json.dumps(compare(args.original, args.earlier, args.h1, args.plain, args.curves), indent=2))

#!/usr/bin/env python3
"""Score a paired Lightroom export and separate measured results from highlight simulations."""

import argparse
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path

import numpy as np
from PIL import Image

from audit_editable_dng import upright
from compare_editor_export import edge_alignment, grey_image
from editor_tone_target import CELL, COLS_PER_PANEL, PANEL_WIDTH, WIDTH, centres, patch_codes
from render_dng import DEFAULT_CURVES
from standard_highlights import STEPS, controls, read_control, trial_points
from write_editable_dng import FIRMWARE_WHITE, display_codes, embedded_jpeg, firmware_curve


def rounded(number):
    return round(float(number), 4)


def export(path, shape, expected, points):
    image, info = grey_image(path)
    settings = info.get("camera_raw_settings", {})
    if (image.size[::-1] != shape or info["format"] != "JPEG"
            or settings.get("ToneCurveName2012") != "Custom"
            or settings.get("ToneCurvePV2012") != [f"{x}, {y}" for x, y in points]
            or settings.get("AlreadyApplied") != "True"):
        raise ValueError(f"Check size, metadata and imported curve for {path.name}")
    for key, value in expected.items():
        if key not in ("AlreadyApplied", "ToneCurvePV2012") and settings.get(key) != value:
            raise ValueError(f"Different {key} in {path.name}")
    info.update(sha256=sha256(path.read_bytes()).hexdigest(), upright_size=list(image.size))
    return np.asarray(image), info


def patch_values(grey):
    """Two backgrounds per chart, with three repetitions across the tree strip."""
    h, w = grey.shape
    if h % CELL or w % WIDTH or min(h, w) == 0:
        raise ValueError("Incomplete calibration grid")
    return np.array([[grey[y - 8:y + 8, offset + x - 8:offset + x + 8].mean()
                      for offset in range(0, w, PANEL_WIDTH)] for x, y in centres(h // CELL)])


def average_regions(plane, side):
    h, w = plane.shape
    return plane.reshape(h // side, side, w // side, side).mean(axis=(1, 3))


def measure(samples, targets, image, preview, standard):
    # Photo masks come from firmware output only. The test cannot change the selection.
    interior = (targets > 0) & (targets < 255)
    error = np.abs(samples - targets[:, None])
    upper = (targets >= 173) & interior
    regular = average_regions(preview, 32)
    delta = average_regions(image, 32) - regular
    light = average_regions(standard, 8)
    bright = light >= 200
    bright_delta = (average_regions(image, 8) - light)[bright]
    if not bright.any():
        raise ValueError("No bright regions to compare")
    low = (regular >= 32) & (regular < 96)
    return {
        "chart_interior_mae": rounded(error[interior].mean()),
        "chart_32_95_mae": rounded(error[(targets >= 32) & (targets < 96)].mean()),
        "chart_173_254_mae": rounded(error[upper].mean()),
        "first_standard_white": rounded(samples[np.flatnonzero(targets == 255)[0]].mean()),
        "tree_32px_regions": int(delta.size),
        "tree_32px_mae": rounded(np.abs(delta).mean()),
        "tree_32px_p95": rounded(np.percentile(np.abs(delta), 95)),
        "tree_32px_32_95_mae": rounded(np.abs(delta[low]).mean()),
        "tree_bright_8px_regions": int(bright.sum()),
        "tree_bright_8px_mae": rounded(np.abs(bright_delta).mean()),
        "tree_bright_8px_bias": rounded(bright_delta.mean()),
        "tree_pixels_rounding_to_white": int((image >= 254.5).sum()),
    }


def predict(points, samples, image):
    # Reuse the already developed midtones exactly. Interpolate upper control
    # points in sRGB export space. No claim about Lightroom's internal spline.
    knots = [(x, y) for x, y in points if x >= 173]
    if knots[0] != (173, 173) or knots[-1] != (255, 255):
        raise ValueError("Expected a correction anchored at 173 and 255")
    x, y = np.array(knots).T
    table = np.arange(256, dtype=float)
    table[173:] = np.interp(table[173:], x, y)
    return np.interp(samples, np.arange(256), table), table[image]


def score(chart_dng, tree_dng, chart_jpeg, tree_jpeg, curves, h1=False):
    curve = firmware_curve(curves, "standard")
    chart_raw, _, _, chart_settings = read_control(chart_dng, "Chart")
    raw, _, _, tree_settings = read_control(tree_dng, "Tree")
    original = controls()
    candidate = trial_points(original)
    points = candidate if h1 else original
    extra = CELL * (len(STEPS) // COLS_PER_PANEL) if h1 else 0
    report = {"trial": "H1" if h1 else "first 16-point trial"}
    chart, report["chart"] = export(chart_jpeg, (len(chart_raw) + extra, WIDTH), chart_settings, points)
    tree, report["tree"] = export(tree_jpeg, (len(raw) + extra, raw.shape[1]), tree_settings, points)
    if h1:
        # Read the additional steps only after import. They do not inform the fit.
        strips = [patch_values(array[-extra:]) for array in (chart, tree)]
        if any(values[0].max() >= 30 or values[-1].min() <= 240 for values in strips):
            raise ValueError("Invalid strip order or missing highlight test steps")
        nominal = display_codes(np.array(STEPS), FIRMWARE_WHITE, curve)
        report["additional_steps"] = [
            {"raw": int(code), "standard": int(target), "chart": a.round(4).tolist(), "tree": b.round(4).tolist()}
            for code, target, a, b in zip(STEPS, nominal, *strips)]
        chart, tree = chart[:-extra], tree[:-extra]
    samples = patch_values(chart)
    codes = patch_codes(curve)
    targets = display_codes(codes, FIRMWARE_WHITE, curve)
    preview = upright(BytesIO(embedded_jpeg(tree_dng)))
    standard = display_codes(raw, FIRMWARE_WHITE, curve)
    registration = edge_alignment(Image.fromarray(tree), Image.fromarray(preview))
    if not registration or registration["reference_offset_xy_pixels"] != [0, 0] or registration["correlation"] < 0.9:
        raise ValueError("Tree does not line up with the left-mug control")
    report["registration"] = registration
    if samples[0].max() > 4 or samples[-1].min() < 250 or np.any(np.diff(samples[targets < 255], axis=0) < -1):
        raise ValueError("Check chart order and crop")
    report["chart_patches"] = [
        {"raw": int(code), "standard": int(target), "dark": rounded(pair[0]), "light": rounded(pair[1])}
        for code, target, pair in zip(codes, targets, samples)]
    report["measured"] = measure(samples, targets, tree, preview, standard)
    if not h1:
        # The second model deliberately flattens the tail, as a control only.
        for key, anchors in (("H1", candidate), ("early_white", original[:-4] + [
                (197, 200), (229, 238), (241, 255), (255, 255)])):
            chart_estimate, photo_estimate = predict(anchors, samples, tree)
            report["simulated_" + key] = {
                "upper_anchors": [(x, y) for x, y in anchors if x >= 173],
                **measure(chart_estimate, targets, photo_estimate, preview, standard)}
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("chart_dng", type=Path, help="Original M10M_Standard_Curve_Chart.dng")
    parser.add_argument("tree_dng", type=Path, help="Original M10M_Tree_Curve_Left.dng")
    parser.add_argument("chart_jpeg", type=Path)
    parser.add_argument("tree_jpeg", type=Path)
    parser.add_argument("--h1", action="store_true", help="Measure the longer H1 JPEGs, including the extra steps")
    parser.add_argument("--curves", type=Path, default=DEFAULT_CURVES)
    args = parser.parse_args()
    print(json.dumps(score(args.chart_dng, args.tree_dng, args.chart_jpeg, args.tree_jpeg,
                           args.curves, args.h1), indent=2))

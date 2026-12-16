#!/usr/bin/env python3
"""Replay the measured H1 shift and estimate a candidate from two independent JPEG starting points."""

import argparse
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path

import numpy as np
import tifffile

from audit_editable_dng import upright
from audit_standard_highlights import average_regions as blocks, rounded
from compare_editor_export import grey_image
from prepare_lightroom_curve import RESEARCH
from render_dng import DEFAULT_CURVES
from scene_curve_trial import h2_points, orient
from standard_highlights import CONTROLS, controls, trial_points
from write_editable_dng import FIRMWARE_WHITE, display_codes, embedded_jpeg, firmware_curve


# Same upright photo areas as the pre-export preview comparison. Right and bottom are exclusive.
AREAS = {
    "Blinds": (216, 128, 552, 512), "White fabric": (1120, 1760, 1248, 1824),
    "Reflections": (16, 936, 504, 1104), "Sofa weave": (2496, 1328, 2832, 1656),
    "Cat fur": (1624, 2552, 1992, 2768), "Foreground": (1264, 3328, 2112, 3824),
}


def read(name):
    return json.loads((RESEARCH / f"handset-lightroom-{name}.json").read_text())


def check(path, digest):
    if sha256(path.read_bytes()).hexdigest() != digest:
        raise ValueError(f"Use the original measured file for {path.name}")


def cubic(points):
    """Natural cubic with zero second derivatives at the two endpoints. This is a model."""
    x, y = np.asarray(points, dtype=float).T
    h = np.diff(x)
    if (x[0], y[0], x[-1], y[-1]) != (0, 0, 255, 255) or np.any(h <= 0) or np.any(np.diff(y) <= 0):
        raise ValueError("Expected increasing points from black through white")
    matrix = np.diag(2 * (h[1:] + h[:-1])) + np.diag(h[1:-1], -1) + np.diag(h[1:-1], 1)
    curvature = np.zeros_like(x)
    curvature[1:-1] = np.linalg.solve(matrix, 6 * np.diff(np.diff(y) / h))
    grid = np.linspace(0, 255, 65537)
    i = np.clip(np.searchsorted(x, grid) - 1, 0, len(h) - 1)
    b = (grid - x[i]) / h[i]
    a = 1 - b
    out = a * y[i] + b * y[i + 1] + h[i] ** 2 / 6 * (
        (a ** 3 - a) * curvature[i] + (b ** 3 - b) * curvature[i + 1])
    if not np.all(np.diff(out) > 0):
        raise ValueError("Non-invertible spline")
    return out


def transfers():
    first = controls()
    a, b, c = map(cubic, [first, trial_points(first), h2_points()])
    grey = np.arange(256)
    return [np.interp(grey, src, dst) for src, dst in ((a, b), (a, c), (b, c))]


def differences(reference, candidate):
    return rounded(np.abs(candidate - reference).mean())


def analyse(standard, preview, a, b, *, evening=False):
    if not (standard.shape == preview.shape == a.shape == b.shape):
        raise ValueError("Use upright full-size input planes")
    s8, p32 = blocks(standard, 8), blocks(preview, 32)
    bright, fabric_band, near, shadow = s8 >= 200, (s8 >= 220) & (s8 < 230), s8 >= 240, p32 < 32
    a8, b8 = blocks(a, 8), blocks(b, 8)
    a32, b32 = blocks(a, 32), blocks(b, 32)
    to_b, a_to_c, b_to_c = transfers()

    def metrics(v):
        y, x = blocks(v, 8), blocks(v, 32)
        return {
            "bright_mae": differences(s8[bright], y[bright]),
            "grey_220_229_mae": differences(s8[fabric_band], y[fabric_band]),
            "near_white_mae": differences(s8[near], y[near]) if near.any() else None,
            "whole_mae": differences(p32, x), "shadow_mae": differences(p32[shadow], x[shadow]),
        }

    # Keep the predicted greys fractional through averaging. No sharpening or spatial processing is simulated.
    result = {
        "measured_a": metrics(a), "measured_b": metrics(b),
        "b_from_a_model_vs_actual_b_bright_mae": differences(b8[bright], blocks(to_b[a], 8)[bright]),
        "c_estimate_from_a": metrics(a_to_c[a]), "c_estimate_from_b": metrics(b_to_c[b]),
        "observed_220_229": {
            "regions": int(fabric_band.sum()), "b_brighter_than_standard": int((b8[fabric_band] > s8[fabric_band]).sum()),
            "a_bias": rounded((a8 - s8)[fabric_band].mean()), "b_bias": rounded((b8 - s8)[fabric_band].mean()),
        },
        "observed_shadow": {"regions": int(shadow.sum()), "same_mean": int((a32[shadow] == b32[shadow]).sum()),
                            "max_change": rounded(np.abs(b32[shadow] - a32[shadow]).max())},
        "observed_white_in_both": int(((a == 255) & (b == 255)).sum()),
    }
    if evening:
        patches = {}
        for name, box in AREAS.items():
            l, t, r, bottom = box
            region = np.s_[t:bottom, l:r]
            patches[name] = {
                "box_ltrb": list(box), "standard": rounded(standard[region].mean()),
                "preview": rounded(preview[region].mean()), "a": rounded(a[region].mean()),
                "b": rounded(b[region].mean()), "changed_pixels": int((a[region] != b[region]).sum()),
                "estimate_c_from_a": rounded(a_to_c[a[region]].mean()),
                "estimate_c_from_b": rounded(b_to_c[b[region]].mean()),
            }
        result["areas"] = patches
    return result


def chart(first, second):
    # Both files include the same original patch set, but only the second includes calibration rows.
    p, q = first["chart_patches"], second["chart_patches"]
    if [(r["raw"], r["standard"]) for r in p] != [(r["raw"], r["standard"]) for r in q]:
        raise ValueError("Unmatched chart targets")
    t = np.array([r["standard"] for r in p])
    mask = (t >= 173) & (t < 255)
    a, b = (np.array([(r["dark"] + r["light"]) / 2 for r in rows])[mask] for rows in (p, q))
    to_b, a_to_c, b_to_c = transfers()
    return {"patch_levels": int(mask.sum()), "measured_a": differences(t[mask], a),
            "measured_b": differences(t[mask], b),
            "b_from_a_model_vs_actual_b": differences(b, np.interp(a, np.arange(256), to_b)),
            "c_estimate_from_a": differences(t[mask], np.interp(a, np.arange(256), a_to_c)),
            "c_estimate_from_b": differences(t[mask], np.interp(b, np.arange(256), b_to_c))}


def evaluate(tree, evening):
    first, h1, plain = read("highlights"), read("h1"), read("h1-comparison")
    inputs, exports = read("evening-inputs"), read("evening-results")["exports"]
    curve = firmware_curve(DEFAULT_CURVES, "standard")
    report = {"grey_units": "0-255", "h2_points": h2_points(), "chart_173_254": chart(first, h1)}
    for key, paths, hashes in [
        ("evening", evening, [inputs["dng_sha256"]["M10M_Evening_A_First.dng"], *(e["sha256"] for e in exports)]),
        ("tree", tree, [CONTROLS["Tree"], first["tree"]["sha256"], plain["plain_export"]["sha256"]]),
    ]:
        for path, digest in zip(paths, hashes):
            check(path, digest)
        dng, a, b = paths
        with tifffile.TiffFile(dng) as tif:
            page = tif.pages[0]
            samples = orient(page.asarray(), page.tags[274].value)
        standard = display_codes(samples, FIRMWARE_WHITE, curve)
        preview = upright(BytesIO(embedded_jpeg(dng)))
        pair = [np.asarray(grey_image(p)[0]) for p in (a, b)]
        report[key] = analyse(standard, preview, *pair, evening=key == "evening")
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for scene in ("tree", "evening"):
        parser.add_argument("--" + scene, type=Path, required=True, nargs=3, metavar=("FIRST_DNG", "FIRST_JPG", "H1_JPG"))
    args = parser.parse_args()
    print(json.dumps(evaluate(args.tree, args.evening), indent=2, allow_nan=False))

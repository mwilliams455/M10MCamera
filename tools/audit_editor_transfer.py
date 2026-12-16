#!/usr/bin/env python3
"""Check a measured patch response against the independently exported shadow-test photograph."""

import argparse
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path

import numpy as np
from PIL import Image
import tifffile

from audit_editable_dng import upright
from compare_editor_export import grey_image
from compare_pairs import block_means, verified_file
from editor_tone_target import measure_target
from render_dng import DEFAULT_CURVES, ORIENT, ROOT
from write_editable_dng import embedded_jpeg, firmware_curve


def transfer_tables(patches):
    """Use the chart alone to predict an editor output and model a display-space correction."""
    codes = np.array([p["linear_code"] for p in patches])
    standard = np.array([p["firmware"] for p in patches])
    measured = np.array([(p["on_dark"] + p["on_light"]) / 2 for p in patches])
    forward = np.interp(np.arange(codes[-1] + 1), codes, measured)

    # Headroom patches can share the same white target. End the inverse at the
    # first white and only lower tones the editor lifts above the reference.
    end = int(np.searchsorted(standard, 255)) + 1
    if np.any(np.diff(measured[:end]) <= 0):
        raise ValueError("The paired patch means must increase through the first Standard white")
    grey = np.arange(256)
    inverse = np.interp(grey, measured[:end], standard[:end])
    return forward, np.minimum(grey, inverse)


def check_photo(patches, dng, export):
    forward, correction = transfer_tables(patches)
    # Pin the scene and its original Lightroom settings to the previous native test.
    prior = json.loads((ROOT / "research/handset-lightroom-zero-controls.json").read_text())
    shadow = json.loads((ROOT / "research/handset-shadow-scale.json").read_text())
    digest = shadow["handset_photo"]["selected"]["dng_sha256"]
    verified_file(dng.parent, dng.name, digest, download=False)
    verified_file(export.parent, export.name, prior["export"]["sha256"], download=False)
    with tifffile.TiffFile(dng) as tif:
        page = tif.pages[0]
        raw = page.asarray()
        orientation = page.tags[274].value
    if orientation in ORIENT:
        raw = np.asarray(Image.fromarray(raw).transpose(ORIENT[orientation]))
    reference = upright(BytesIO(embedded_jpeg(dng)))
    photo = np.asarray(grey_image(export)[0])
    prior_ref = prior["references"][0]
    if (photo.shape != raw.shape or reference.shape != raw.shape
            or sha256(reference).hexdigest() != prior_ref["aligned_grey_sha256"]):
        raise ValueError("The full-size photograph and its Standard reference must align")

    target = block_means(reference)
    observed = block_means(photo)
    prediction_error = block_means(forward[raw]) - observed
    low = (target >= 32) & (target < 96)
    corrected = correction[photo]
    before = observed - target
    after = block_means(corrected) - target
    changed = np.flatnonzero(correction != np.arange(256))

    def error_stats(error):
        return {
            "mean_absolute_block_error": round(float(np.abs(error).mean()), 4),
            "p95_absolute_block_error": round(float(np.percentile(np.abs(error), 95)), 4),
            "mean_signed_error_in_standard_32_to_95": round(float(error[low].mean()), 4),
        }

    regions = {}
    for name, patch in prior_ref["patches"].items():
        left, top, right, bottom = patch["box_ltrb"]
        regions[name] = round(float(corrected[top:bottom, left:right].mean()), 4)
    return {
        "dng_sha256": digest,
        "export_sha256": prior["export"]["sha256"],
        "block_size": 32,
        "compared_blocks": int(target.size),
        "standard_32_to_95_blocks": int(low.sum()),
        "predicted_from_raw_vs_lightroom": error_stats(prediction_error),
        "lightroom_vs_standard": error_stats(before),
        "offline_darkening_only_vs_standard": error_stats(after),
        "offline_patch_means": regions,
        "blocks_closer": int((np.abs(after) < np.abs(before)).sum()),
        "blocks_further": int((np.abs(after) > np.abs(before)).sum()),
        "changed_grey_count": int(changed.size),
        "changed_grey_bounds": [int(changed[0]), int(changed[-1])] if changed.size else None,
        "white_pixels_before": int((photo == 255).sum()),
        "white_pixels_after": int((corrected == 255).sum()),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("chart", type=Path, help="full Lightroom export of the paired target")
    parser.add_argument("dng", type=Path, help="the tree shadow-test DNG")
    parser.add_argument("export", type=Path, help="the tree JPEG with Whites, Blacks and Clarity at zero")
    parser.add_argument("--curves", type=Path, default=DEFAULT_CURVES)
    args = parser.parse_args()
    report = measure_target(args.chart, firmware_curve(args.curves, "standard"))
    report["photo_check"] = check_photo(report["patches"], args.dng, args.export)
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Measure the evening H2 export, then test the same curve on matched tree and chart controls."""

import argparse
from io import BytesIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
import tifffile

from audit_editable_dng import upright
from audit_standard_highlights import average_regions as blocks, export, patch_values, rounded
from compare_editor_export import camera_raw_settings, grey_image
from editor_tone_target import patch_codes
from highlight_crossover import band_comparison, compare_images, load_tree, scene_checks
from prepare_lightroom_curve import settings_packet
from project_highlight_curve import AREAS, check, read, transfers
from render_dng import DEFAULT_CURVES
from scene_curve_trial import h2_points, orient, score, verify_packets, white_coverage, write_h2
from standard_highlights import STEPS, controls, trial_points
from write_editable_dng import FIRMWARE_WHITE, display_codes, embedded_jpeg, firmware_curve


# Tree is the photographic frame alone. Only the chart includes the extra calibration rows.
H1 = {
    "Tree": "6587410563bca248c5bd9e6253dc6ecb858c9ff133e498e8db0c97e032a9ec23",
    "Chart": "bbf69c29eada5ef4a8fe714f7bd6b732641cad5e61ef515f3394bf9dc782ac86",
}


def detail(standard, preview, b, c):
    ref, first, second = [blocks(arr, 8) for arr in (standard, b, c)]
    bright = ref >= 200
    if not bright.any():
        raise ValueError("Missing highlights")
    e1, e2 = [np.abs(arr - ref)[bright] for arr in (first, second)]
    gain = e1 - e2
    base, before, after = [blocks(arr, 32) for arr in (preview, b, c)]
    shadow = base < 32
    change = (after - before)[shadow]
    if not change.size:
        raise ValueError("Missing shadows")
    return {
        "within_one_level_b_c": [int((e <= 1).sum()) for e in (e1, e2)],
        "improved_over_one": int((gain > 1).sum()), "worsened_over_one": int((gain < -1).sum()),
        "shadow_regions": int(change.size), "shadow_unchanged": int((change == 0).sum()),
        "shadow_max_change": rounded(np.abs(change).max()),
        "shadow_mae_b_c": [rounded(np.abs(arr - base)[shadow].mean()) for arr in (before, after)],
        "white_in_both": int(((b == 255) & (c == 255)).sum()),
    }


def evening(dngs, jpegs):
    inp, previous, model = read("evening-inputs"), read("evening-results"), read("h2-model")
    check(dngs[0], inp["dng_sha256"]["M10M_Evening_B_H1.dng"])
    check(jpegs[0], previous["exports"][1]["sha256"])
    result = score(dngs, jpegs, refine=True)
    if result["exports"][0] != previous["exports"][1] or model["h2_points"] != list(map(list, h2_points())):
        raise ValueError("The measured baseline or predicted curve changed")
    curve = firmware_curve(DEFAULT_CURVES, "standard")
    with tifffile.TiffFile(dngs[1]) as tif:
        p = tif.pages[0]
        standard = orient(display_codes(p.asarray(), FIRMWARE_WHITE, curve), p.tags[274].value)
    preview = upright(BytesIO(embedded_jpeg(dngs[1])))
    b, c = [np.asarray(grey_image(f)[0]) for f in jpegs]
    result["detail"] = detail(standard, preview, b, c)
    ref = blocks(standard, 8)
    predicted = blocks(transfers()[2][b], 8)
    result["predicted_from_b_vs_actual_c_bright_mae"] = rounded(
        np.abs(predicted - blocks(c, 8))[ref >= 200].mean())
    result["areas"] = {}
    for name, box in AREAS.items():
        left, top, right, bottom = box
        region = np.s_[top:bottom, left:right]
        row = {"box_ltrb": list(box)}
        for label, plane in (("standard", standard), ("b", b), ("c", c)):
            crop = plane[region]
            row[label] = rounded(crop.mean())
            row[label + "_stddev_8px_means"] = rounded(blocks(crop, 8).std())
            if label != "c" and row[label] != model["evening"]["areas"][name][label]:
                raise ValueError("Patch measurements disagree with the projection inputs")
        result["areas"][name] = row
    return result


def packets(source, name):
    check(source, H1[name])
    with tifffile.TiffFile(source) as tif:
        packet = tif.pages[0].tags[700].value
    settings = camera_raw_settings(packet)
    if packet != settings_packet(settings, trial_points(controls())):
        raise ValueError("The H1 control must have its original settings")
    # Keep the chart's zero sharpening and denoising, and the tree's photographic controls.
    c = settings_packet(settings, h2_points())
    return packet, c.replace(b'<?xpacket end=', b' ' * 4096 + b'\n<?xpacket end=')


def make(sources, directory):
    destinations = [directory / f"M10M_H2_{name}.dng" for name in H1]
    if len(sources) != len(destinations):
        raise ValueError("Supply the H1 tree and chart")
    for dest in destinations:
        if dest.exists():
            raise FileExistsError(dest)
    directory.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=directory) as temp:
        stages = [Path(temp) / dest.name for dest in destinations]
        report = {name: write_h2(path, stage, packets(path, name))
                  for name, path, stage in zip(H1, sources, stages)}
        for stage, dest in zip(stages, destinations):
            stage.replace(dest)
    return report


def chart_metrics(b, c, curve):
    # Match the model's mean of the two surrounds at each level. Keep the extra steps separate.
    original = patch_codes(curve)
    codes = np.r_[original, STEPS]
    target = display_codes(codes, FIRMWARE_WHITE, curve)
    patches = [patch_values(image) for image in (b, c)]
    if any(values.shape != (len(codes), 2) or values[0].max() > 4 or values[-1].min() < 250 or
           np.any(np.diff(values[:len(original)], axis=0) < -2) for values in patches):
        raise ValueError("Check chart orientation, calibration rows and crop")
    results = {}
    for name, mask in (("original", np.arange(len(codes)) < len(original)),
                       ("extra", np.arange(len(codes)) >= len(original))):
        group = mask & (target >= 173) & (target < 255)
        results[name] = {"levels_173_254": int(group.sum()),
                         "mae_173_254_b_c": [rounded(np.abs(p.mean(axis=1) - target)[group].mean())
                                            for p in patches]}
        # Exploratory check for the narrower range that lost accuracy on the original levels.
        results[name]["brightness_210_239"] = band_comparison(
            target[mask], patches[0][mask].mean(axis=1), patches[1][mask].mean(axis=1), 210, 240
        )
    results["patches"] = [{"raw": int(code), "standard": int(value),
                            "b": u.round(4).tolist(), "c": v.round(4).tolist()}
                           for code, value, u, v in zip(codes, target, *patches)]
    return results


def compare(sources, candidates, earlier, later):
    baseline = [read("h1-comparison")["plain_export"], read("h1")["chart"]]
    curve = firmware_curve(DEFAULT_CURVES, "standard")
    results = {}
    points = (trial_points(controls()), h2_points())
    for n, name in enumerate(H1):
        pair = [sources[n], candidates[n]]
        xmp = packets(sources[n], name)
        standard, preview = verify_packets(pair, xmp, curve)
        frames, exports = [], []
        for i, path in enumerate([earlier[n], later[n]]):
            settings = camera_raw_settings(xmp[i])
            if name == "Tree":
                image, info = load_tree(path, standard.shape, settings, points[i], preview)
            else:
                image, info = export(path, standard.shape, settings, points[i])
            if info["camera_raw_settings"].get("RawFileName") != pair[i].name:
                raise ValueError("JPEG source DNG does not match")
            if i == 0 and info["sha256"] != baseline[n]["sha256"]:
                raise ValueError("The H1 export has changed")
            frames.append(image)
            exports.append(info)
        if name == "Tree":
            result = compare_images(standard, preview, *frames)
            result["h2_checks"] = scene_checks(standard, preview, frames[1])
            result["standard_white_8x8"] = white_coverage(standard, frames)
            result["detail"] = detail(standard, preview, *frames)
        else:
            result = chart_metrics(*frames, curve)
        results[name] = {"exports": exports, "measurements": result}
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    measure = sub.add_parser("evening")
    measure.add_argument("dngs", nargs=2, type=Path, help="Evening B and C DNGs")
    measure.add_argument("jpegs", nargs=2, type=Path, help="Evening B and C JPEGs")
    build = sub.add_parser("make")
    build.add_argument("sources", nargs=2, type=Path, metavar="H1_DNG", help="Plain tree, then square chart")
    build.add_argument("directory", type=Path)
    verify = sub.add_parser("compare")
    for key in ("sources", "candidates", "earlier", "later"):
        verify.add_argument("--" + key, nargs=2, required=True, type=Path, metavar=("TREE", "CHART"))
    args = parser.parse_args()
    if args.action == "evening":
        data = evening(args.dngs, args.jpegs)
    elif args.action == "make":
        data = make(args.sources, args.directory)
    else:
        data = compare(args.sources, args.candidates, args.earlier, args.later)
    print(json.dumps(data, indent=2, allow_nan=False))

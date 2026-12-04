#!/usr/bin/env python3
"""Check an Android capture triplet against its original RAW samples."""
import argparse
import json
from pathlib import Path

import numpy as np
from PIL import Image
import rawpy
import tifffile

from render_dng import DEFAULT_CURVES, render_full_bayer, render_plane


def verify(dng, jpeg, measurement, curves, *, max_mean_error=4):
    info = json.loads(measurement.read_text())
    if any(p.stem != info["stem"] for p in (dng, jpeg, measurement)) or info["sourceFrames"] != 1:
        raise ValueError("Expected three files from the same shutter press")
    with tifffile.TiffFile(dng) as tiff:
        dng_orientation = int(tiff.pages[0].tags[274].value)
    with rawpy.imread(str(dng)) as raw:
        plane = raw.raw_image
        if plane.shape != (info["rawHeight"], info["rawWidth"]):
            raise ValueError("DNG and recorded sensor dimensions differ")
        patch = info["centrePatch"]
        x, y, side = patch["x"], patch["y"], patch["side"]
        phases = patch["sites"]
        if len(phases) != 4 or side <= 0 or side % 2:
            raise ValueError("Invalid measurement tile")
        for i, site in enumerate(phases):
            samples = plane[y + i // 2:y + side:2, x + i % 2:x + side:2]
            if samples.shape != (side // 2, side // 2) or abs(samples.mean() - site["rawMean"]) > 1e-6:
                raise ValueError(f"DNG and JSON differ at site {i}")
            if abs((samples >= site["white"]).mean() - site["clippedFraction"]) > 1e-6:
                raise ValueError(f"DNG and JSON disagree about clipping at site {i}")
        left, top, right, bottom = info["cropLTRB"]
        levels = [site["black"] for site in phases], [site["white"] for site in phases]
        visible = plane[top:bottom, left:right]
        contrast = info["contrast"].lower()
        method = info.get("jpegReconstruction", "bayer-tile-average")
        if method == "bilinear-bayer-luma-v1":
            first_green = info["cfa"][2 * (top % 2) + left % 2] == "G"
            expected = render_full_bayer(visible, contrast, curves, levels, first_green)
        elif method == "bayer-tile-average":
            expected = render_plane(visible, contrast, curves, levels)
        else:
            raise ValueError(f"Unrecognised JPEG reconstruction {method}")
    with Image.open(jpeg) as image:
        if image.getexif().get(274, 1) != dng_orientation:
            raise ValueError("JPEG and DNG have different EXIF orientations")
        if image.size != (info["jpegWidth"], info["jpegHeight"]) or image.size != expected.shape[::-1]:
            raise ValueError("JPEG and rendered RAW dimensions differ")
        rgb = np.asarray(image.convert("RGB"))
    if np.any(rgb[:, :, 0] != rgb[:, :, 1]) or np.any(rgb[:, :, 0] != rgb[:, :, 2]):
        raise ValueError("JPEG contains non-neutral pixels")
    error = np.abs(rgb[:, :, 0].astype(np.int16) - expected)
    summary = {"contrast": info["contrast"], "rawDimensions": [info["rawWidth"], info["rawHeight"]],
               "jpegDimensions": list(expected.shape[::-1]), "iso": info.get("iso"), "exposureNs": info.get("exposureNs"),
               "exifOrientation": dng_orientation, "centreSitesMatched": len(phases),
               "meanAbsoluteJpegError": round(float(error.mean()), 4), "p99AbsoluteJpegError": float(np.percentile(error, 99))}
    if max_mean_error is not None and error.mean() > max_mean_error:
        raise ValueError(f"JPEG differs from the host RAW render by {error.mean():.2f} grey levels on average")
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dng", type=Path)
    parser.add_argument("jpeg", type=Path)
    parser.add_argument("measurements", type=Path)
    parser.add_argument("--curves", type=Path, default=DEFAULT_CURVES)
    args = parser.parse_args()
    print(json.dumps(verify(args.dng, args.jpeg, args.measurements, args.curves), indent=2))


if __name__ == "__main__":
    main()

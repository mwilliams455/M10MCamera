#!/usr/bin/env python3
"""Measure firmware tone against four same-exposure Leica JPEGs."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import shutil
import tempfile
import urllib.request

import numpy as np
from PIL import Image, ImageOps
import tifffile

from render_dng import DEFAULT_CURVES, PROFILES, ROOT, render_dng


CASES = ROOT / "research" / "reference-pairs.json"
BASE_URL = "https://img.photographyblog.com/reviews/leica_m10_monochrom/sample_images/leica_m10_monochrom_"


def verified_file(directory, name, fingerprint, download):
    path = directory / name
    if download and not path.is_file():
        with tempfile.TemporaryDirectory(dir=directory) as tmp:
            candidate = Path(tmp) / name
            with urllib.request.urlopen(BASE_URL + name, timeout=90) as response, candidate.open("wb") as out:
                shutil.copyfileobj(response, out)
            if sha256(candidate.read_bytes()).hexdigest() != fingerprint:
                raise ValueError(f"download hash mismatch for {name}")
            candidate.replace(path)
    if sha256(path.read_bytes()).hexdigest() != fingerprint:
        raise ValueError(f"source hash mismatch for {name}")
    return path


def block_means(plane):
    h, w = plane.shape
    return plane.reshape(h // 32, 32, w // 32, 32).mean(axis=(1, 3))


def compare_case(dng, jpeg, curves):
    with tifffile.TiffFile(dng) as tiff:
        tags = tiff.pages[0].tags
        raw_exif = tags[34665].value
        model, software = tags[272].value, tags[305].value
    with Image.open(jpeg) as image:
        primary = image.getexif()
        exif = primary.get_ifd(34665)
        num, den = raw_exif["ExposureTime"]
        if (model != primary[272] or software != primary[305]
                or raw_exif["DateTimeOriginal"] != exif[36867]
                or raw_exif["ISOSpeedRatings"] != exif[34855]
                or abs(num / den - float(exif[33434])) > 1e-6
                or raw_exif["Contrast"] != 0 or exif[41992] != 0):
            raise ValueError(f"capture metadata mismatch or non-Normal contrast for {jpeg.name}")
        reference = np.asarray(ImageOps.exif_transpose(image).convert("L"))
    block_reference = block_means(reference)
    metrics = {}
    for contrast in PROFILES:
        actual = np.asarray(render_dng(dng, contrast, curves))
        if actual.shape != reference.shape:
            raise ValueError(f"geometry mismatch for {jpeg.name}")
        block_error = np.abs(block_means(actual) - block_reference)
        pixel_error = np.abs(actual.astype(np.int16) - reference)
        metrics[contrast] = {
            "mean_absolute_32x32_block_error": round(float(block_error.mean()), 4),
            "p95_absolute_32x32_block_error": round(float(np.percentile(block_error, 95)), 4),
            "mean_absolute_pixel_error": round(float(pixel_error.mean()), 4),
        }
    return {"dng": dng.name, "jpeg": jpeg.name, "camera_firmware": software,
            "capture_time": raw_exif["DateTimeOriginal"], "iso": raw_exif["ISOSpeedRatings"],
            "shutter_seconds": num / den, "block_count": block_reference.size, "metrics": metrics}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--download", action="store_true", help="fetch missing originals from the review gallery")
    parser.add_argument("--curves", type=Path, default=DEFAULT_CURVES)
    args = parser.parse_args()
    args.directory.mkdir(parents=True, exist_ok=True)
    results = []
    for case in json.loads(CASES.read_text()):
        dng, jpeg = [verified_file(args.directory, case[k], case[k + "_sha256"], args.download)
                     for k in ("dng", "jpeg")]
        results.append(compare_case(dng, jpeg, args.curves))
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()

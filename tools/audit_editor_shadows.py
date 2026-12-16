#!/usr/bin/env python3
"""Measure a DNG shadow hint on the firmware Standard ramp and a separate handset photo."""

import argparse
from fractions import Fraction
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

import numpy as np
from PIL import Image
import rawpy
import tifffile

from audit_editable_dng import compare_greys, sdk_development, upright
from render_dng import DEFAULT_CURVES, ORIENT
from write_editable_dng import display_codes, embedded_jpeg, firmware_curve, jpeg_preview, linear_image, write_dng


def balanced_grey_error(rendered, target):
    """Weight every occupied interior 8-bit firmware grey equally, excluding black and white."""
    counts = np.bincount(target, minlength=256)[1:255]
    errors = np.abs(rendered.astype(np.int16) - target)
    totals = np.bincount(target, weights=errors, minlength=256)[1:255]
    used = counts > 0
    return float(np.mean(totals[used] / counts[used]))


def measure_ramp(sdk, curve, shot, directory):
    # The first white + 1 entries cover the representable range exactly once.
    raw = np.minimum(np.arange(65536, dtype=np.uint32), shot["white"]).astype(np.uint16).reshape(256, 256)
    model = "Synthetic linear ramp"
    ramp_shot = {
        "nominal": shot["nominal"], "white": shot["white"], "stops": shot["stops"],
        "model": model, "date": None, "orientation": 1, "shading": False,
        "source_sha256": sha256(raw.astype("<u2")).hexdigest(),
        "capture_tags": [(271, "s", 0, "M10M research", False), (272, "s", 0, model, False),
                         (274, "H", 1, 1, False)],
    }
    count = int(shot["nominal"]) + 1
    target = display_codes(raw.ravel()[:count], shot["nominal"], curve)
    errors, renders = {}, {}
    path = directory / "ramp.dng"
    for k in range(1, 17):
        scale = Fraction(k, 16)
        write_dng(path, raw, ramp_shot, curve, "standard", shadow_scale=None if scale == 1 else scale)
        renders[scale] = sdk_development(sdk, path, directory, raw).ravel()[:count]
        errors[scale] = balanced_grey_error(renders[scale], target)
    best = min(errors, key=errors.get)
    points = []
    for fraction in (0.005, 0.01, 0.02, 0.04, 0.08, 0.18, 0.36, 0.72, 1.0):
        code = round(fraction * shot["nominal"])
        points.append({"linear_code": code, "firmware": int(target[code]), "sdk_default": int(renders[1][code]),
                       "sdk_selected": int(renders[best][code])})
    return best, {"tested_scales_and_balanced_grey_errors": {str(k): round(v, 4) for k, v in errors.items()},
                  "selected": str(best), "sample_greys": points}


def photo_signature(path, expected_scale):
    """Compare photographic tags, compressed RAW tile bytes and tile lengths, independent of file offsets."""
    with tifffile.TiffFile(path) as tiff:
        raw = tiff.pages[0]
        preview, = raw.pages
        excluded = {273, 324, 330}  # StripOffsets, TileOffsets, SubIFDs
        tags = [{t.code: (t.dtype, t.count, t.value) for t in page.tags.values() if t.code not in excluded}
                for page in (raw, preview)]
        scale = tags[0].pop(50739, None)
        if expected_scale is None:
            if scale is not None:
                raise ValueError("The baseline must omit ShadowScale")
        elif scale != (tifffile.DATATYPE.RATIONAL, 1, (expected_scale.numerator, expected_scale.denominator)):
            raise ValueError(f"The candidate must record ShadowScale {expected_scale}")
        digest = sha256()
        for offset, size in zip(raw.dataoffsets, raw.databytecounts):
            tiff.filehandle.seek(offset)
            digest.update(tiff.filehandle.read(size))
        return tags, digest.hexdigest()


def run(source, baseline, candidate, curves, sdk, directory):
    curve = firmware_curve(curves, "standard")
    raw, shot = linear_image(source)
    best, ramp = measure_ramp(sdk, curve, shot, directory)
    tags, tile_digest = photo_signature(baseline, None)
    if photo_signature(candidate, best) != (tags, tile_digest):
        raise ValueError("Photographic tags or compressed RAW tiles differ")
    ideal = display_codes(raw, shot["nominal"], curve)
    jpeg = embedded_jpeg(baseline)
    if jpeg != embedded_jpeg(candidate) or jpeg != jpeg_preview(ideal, shot["orientation"]):
        raise ValueError("The embedded previews must both match the reconstructed Standard JPEG")
    reference = upright(BytesIO(jpeg))
    if shot["orientation"] in ORIENT:
        ideal = np.asarray(Image.fromarray(ideal).transpose(ORIENT[shot["orientation"]]))
    photo, black = {}, {}
    for name, path in (("original", baseline), ("selected", candidate)):
        adobe = sdk_development(sdk, path, directory, raw)
        with rawpy.imread(str(path)) as reader:
            if reader.num_colors != 1 or not np.array_equal(reader.raw_image_visible, raw):
                raise ValueError(f"LibRaw could not recover the source-corrected linear plane from {path}")
            libraw = compare_greys(reader.postprocess()[..., 0], reference)
        black[name] = (adobe == 0) & (ideal > 0)
        photo[name] = {"dng_sha256": sha256(path.read_bytes()).hexdigest(),
                       "adobe_sdk": compare_greys(adobe, reference), "libraw": libraw,
                       "adobe_black_where_firmware_is_positive": int(black[name].sum())}
    restored = np.count_nonzero(black["original"] & ~black["selected"])
    photo["positive_firmware_pixels_restored_above_adobe_black"] = int(restored)
    version = subprocess.run([str(sdk)], capture_output=True, text=True)
    sdk_version = next(s.strip() for s in (version.stdout + version.stderr).splitlines() if "dng_validate, version" in s)
    return {
        "adobe_sdk": sdk_version,
        "libraw": list(rawpy.libraw_version), "source_sha256": shot["source_sha256"],
        "firmware_standard_curve_sha256": sha256((curves / "standard.u16le").read_bytes()).hexdigest(),
        "nominal_white": shot["nominal"], "declared_white": shot["white"], "baseline_exposure_ev": shot["stops"],
        "linear_le16_sha256": sha256(raw.astype("<u2")).hexdigest(), "compressed_raw_tiles_sha256": tile_digest,
        "embedded_jpeg_sha256": sha256(jpeg).hexdigest(), "reference_mean_grey": round(float(reference.mean()), 4),
        "synthetic_ramp": ramp, "handset_photo": photo,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="original phone Bayer DNG")
    parser.add_argument("baseline", type=Path, help="editable Standard DNG without a shadow hint")
    parser.add_argument("candidate", type=Path, help="editable Standard DNG with the selected shadow hint")
    parser.add_argument("--sdk", type=Path, required=True, help="path to Adobe dng_validate")
    parser.add_argument("--curves", type=Path, default=DEFAULT_CURVES)
    args = parser.parse_args()
    with TemporaryDirectory() as directory:
        result = run(args.source, args.baseline, args.candidate, args.curves, args.sdk, Path(directory))
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()

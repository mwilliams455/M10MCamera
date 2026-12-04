#!/usr/bin/env python3
"""Compare the editable samples, embedded JPEG and independent default developments of one M10M shot."""

import argparse
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

import numpy as np
from PIL import Image, ImageOps
import rawpy
import tifffile

from check_handset_shot import verify
from compare_pairs import block_means
from render_dng import DEFAULT_CURVES
from replay_phone_shading import compare_handset_jpeg
from write_editable_dng import FIRMWARE_WHITE, display_codes, embedded_jpeg, firmware_curve, linear_image, write_dng


def upright(image):
    with Image.open(image) as picture:
        return np.asarray(ImageOps.exif_transpose(picture).convert("L"))


def compare_greys(candidate, reference):
    if candidate.shape != reference.shape:
        raise ValueError("Different frame sizes or orientations")
    h, w = reference.shape
    region = np.s_[:h - h % 32, :w - w % 32]
    error = np.abs(block_means(candidate[region]) - block_means(reference[region]))
    return {"grey_sha256": sha256(candidate).hexdigest(), "mean_grey": round(float(candidate.mean()), 4),
            "mean_absolute_32x32_block_error": round(float(error.mean()), 4)}


def sdk_development(binary, path, directory, expected):
    stage = directory / "stage1.tif"
    display = directory / "development.tif"
    command = [str(binary), "-1", str(stage), "-tif", str(display), str(path)]
    output = subprocess.run(command, capture_output=True, text=True, check=True)
    log = output.stdout + output.stderr
    if "***" in log or "Validation complete" not in log:
        raise ValueError(log)
    if not np.array_equal(tifffile.imread(stage), expected):
        raise ValueError("Adobe DNG SDK Stage 1 differs from the written linear plane")
    return upright(display)


def run(source, sample, curves, sdk, directory):
    standard = firmware_curve(curves, "standard")
    raw, shot = linear_image(source)
    with tifffile.TiffFile(sample) as tiff:
        page = tiff.pages[0]
        if (int(page.photometric) != 34892 or page.bitspersample != 16 or page.samplesperpixel != 1
                or any(k in page.tags for k in (33422, 50721, 50722, 50728, 50940, 51009))
                or not np.array_equal(raw, page.asarray())):
            raise ValueError("Expected the Standard, single-channel, source-corrected DNG")
    jpeg = embedded_jpeg(sample)
    reference = upright(BytesIO(jpeg))
    nominal = shot["nominal"]
    first_white = int(np.searchsorted(standard, 16383))
    plateau = raw >= int(np.ceil(nominal * first_white / FIRMWARE_WHITE))
    one_stop_down = display_codes(raw, nominal, standard, ev=-1)
    highlight_codes = np.unique(raw[plateau])
    result = {
        "source_sha256": shot["source_sha256"],
        "source_pair": verify(source, source.with_suffix(".jpg"), source.with_suffix(".json"), curves),
        "research_dng_sha256": sha256(sample.read_bytes()).hexdigest(), "research_dng_bytes": sample.stat().st_size,
        "linear_le16_sha256": sha256(np.ascontiguousarray(raw, dtype="<u2")).hexdigest(),
        "sensor_width_height": list(reversed(raw.shape)), "linear_max": int(raw.max()),
        "nominal_white": nominal, "declared_white": shot["white"], "baseline_exposure_ev": shot["stops"],
        "standard_camera_white_coordinate": first_white, "pixels_on_firmware_white_plateau": int(plateau.sum()),
        "distinct_raw_codes_on_plateau": int(highlight_codes.size),
        "plateau_pixels_below_display_white_at_minus_one_ev": int(np.count_nonzero(plateau & (one_stop_down < 255))),
        "pixels_above_nominal_after_reconstruction": int(np.count_nonzero(raw > nominal)),
        "embedded_jpeg_sha256": sha256(jpeg).hexdigest(), "mean_preview_grey": round(float(reference.mean()), 4),
        "rawpy": rawpy.__version__, "libraw": list(rawpy.libraw_version),
    }
    if sdk:
        version = subprocess.run([str(sdk)], capture_output=True, text=True)
        result["adobe_sdk"] = next(line.strip() for line in (version.stdout + version.stderr).splitlines()
                                   if "dng_validate, version" in line)
    native, native_shot = linear_image(source, apply_shading=False)
    control = display_codes(native, native_shot["nominal"], standard)
    result["unmapped_control_vs_saved_phone_jpeg"] = compare_handset_jpeg(source.with_suffix(".jpg"), {"unmapped": control})
    for contrast in ("low", "high"):
        path = directory / f"{contrast}.dng"
        write_dng(path, raw, shot, firmware_curve(curves, contrast), contrast)
        with rawpy.imread(str(path)) as reader:
            if not np.array_equal(reader.raw_image_visible, raw):
                raise ValueError(f"{contrast} changed the editable plane")
        result[contrast + "_preview"] = compare_greys(upright(BytesIO(embedded_jpeg(path))), reference)
    profile = directory / "profile.dng"
    write_dng(profile, raw, shot, standard, "standard", try_profile=True)
    if embedded_jpeg(profile) != jpeg:
        raise ValueError("Standard preview differs between profile trials")
    for label, path in (("plain", sample), ("profile", profile)):
        with rawpy.imread(str(path)) as reader:
            if reader.num_colors != 1 or not np.array_equal(reader.raw_image_visible, raw):
                raise ValueError("LibRaw could not recover the monochrome samples")
            result[f"libraw_{label}"] = compare_greys(reader.postprocess()[..., 0], reference)
            if label == "plain":
                opts = dict(no_auto_bright=True, gamma=(1, 1), bright=1, exp_preserve_highlights=0,
                            adjust_maximum_thr=0, output_bps=16, user_flip=0)
                full = reader.postprocess(exp_shift=1, **opts)[..., 0].astype(np.int32)
                half = reader.postprocess(exp_shift=0.5, **opts)[..., 0].astype(np.int32)
                result["libraw_minus_one_ev"] = {
                    "distinct_16bit_values_in_plateau": int(np.unique(half[plateau]).size),
                    "max_abs_twice_half_minus_full_16bit": int(np.abs(2 * half - full).max()),
                }
        if sdk:
            result[f"adobe_sdk_{label}"] = compare_greys(sdk_development(sdk, path, directory, raw), reference)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="phone DNG with same-stem .jpg and .json")
    parser.add_argument("sample", type=Path, help="Standard DNG made by write_editable_dng.py")
    parser.add_argument("--curves", type=Path, default=DEFAULT_CURVES)
    parser.add_argument("--sdk", type=Path, help="also verify Adobe dng_validate Stage 1 and default sRGB render")
    args = parser.parse_args()
    with TemporaryDirectory() as directory:
        result = run(args.source, args.sample, args.curves, args.sdk, Path(directory))
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()

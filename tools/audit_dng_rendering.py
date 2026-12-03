#!/usr/bin/env python3
"""Compare the editable RAW, embedded preview and paired JPEG of the four Leica references."""

import argparse
from io import BytesIO
import json
from pathlib import Path

import numpy as np
from PIL import Image
import rawpy
import tifffile

from compare_pairs import CASES, block_means, verified_file
from extract_curves import REFERENCE as FIRMWARE_MANIFEST


def luminance_blocks(source):
    with Image.open(source) as image:
        return block_means(np.asarray(image.convert("L")))


def average_error(blocks, reference):
    if blocks.shape != reference.shape:
        raise ValueError(f"Compared different grids: {blocks.shape} and {reference.shape}")
    return round(float(np.abs(blocks - reference).mean()), 4)


def inspect_reference(dng, jpeg, standard_white):
    reference = luminance_blocks(jpeg)
    height, width = reference.shape[0] * 32, reference.shape[1] * 32
    with tifffile.TiffFile(dng) as tiff:
        raw_ifd = tiff.pages[0]
        tags = raw_ifd.tags
        previews = list(raw_ifd.pages)
        preview = max(previews, key=lambda p: p.imagewidth * p.imagelength)
        if len(preview.dataoffsets) != 1 or preview.jpegtables:
            raise ValueError(f"Expected a self-contained JPEG strip in {dng.name}")
        tiff.filehandle.seek(preview.dataoffsets[0])
        jpeg_bytes = tiff.filehandle.read(preview.databytecounts[0])
        embedded = luminance_blocks(BytesIO(jpeg_bytes))
        look = tags.get(50982)
        identity = look is not None and look.count > 0 and all(
            tuple(look.value[i:i + 3]) == (0, 1, 1) for i in range(0, look.count, 3))
        result = {
            "dng": dng.name, "paired_jpeg": jpeg.name,
            "firmware": tags[305].value, "photometric": int(raw_ifd.photometric),
            "samples_per_pixel": raw_ifd.samplesperpixel, "bits_per_sample": raw_ifd.bitspersample,
            "stored_width_height": [raw_ifd.imagewidth, raw_ifd.imagelength],
            "default_crop_origin": list(tags[50719].value), "default_crop_size": list(tags[50720].value),
            "black_white": [tags[50714].value, tags[50717].value],
            "cfa_pattern": 33422 in tags, "profile_tone_curve": 50940 in tags,
            "dng_version": list(tags[50706].value), "dng_backward_version": list(tags[50707].value),
            "baseline_exposure_ev": tags[50730].value[0] / tags[50730].value[1],
            "as_shot_neutral": 50728 in tags, "color_matrix_1_or_2": 50721 in tags or 50722 in tags,
            "extra_camera_profiles": 50933 in tags,
            "profile_name": tags[50936].value.strip(), "look_table_dimensions": list(tags[50981].value),
            "identity_look_table": identity,
            "embedded_preview_sizes": [[p.imagewidth, p.imagelength] for p in previews],
            "preview_vs_jpeg_grey_levels": average_error(embedded, reference),
        }
    with rawpy.imread(str(dng)) as raw:
        # Use the same empirically registered JPEG window for both measurements.
        plane = raw.raw_image_visible[2:2 + height, 2:2 + width]
        if plane.shape != (height, width):
            raise ValueError(f"Incomplete registered RAW window in {dng.name}")
        histogram = np.zeros(1 << 16, dtype=np.int64)
        for row in range(0, height, 128):
            histogram += np.bincount(plane[row:row + 128].ravel(), minlength=histogram.size)
        highlight_bins = histogram[standard_white:raw.white_level]
        result["pixels_at_standard_white_but_below_raw_white"] = int(highlight_bins.sum())
        result["distinct_linear_codes_in_that_interval"] = int(np.count_nonzero(highlight_bins))
        developed = raw.postprocess()
        result["libraw_channels"] = raw.num_colors
    # The independent reference-pair registration uses (2, 2) for the camera JPEG.
    # The TIFF DefaultCropOrigin describes a different output size.
    if developed.ndim != 3 or developed.shape[2] != 1:
        raise ValueError(f"Expected a one-channel LibRaw development of {dng.name}")
    crop = developed[2:2 + height, 2:2 + width, 0]
    result["libraw_default_vs_jpeg_grey_levels"] = average_error(block_means(crop), reference)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path, help="reference DNGs and JPEGs listed in research/reference-pairs.json")
    args = parser.parse_args()
    standard_white = json.loads(FIRMWARE_MANIFEST.read_text())["curves"]["standard"]["first_input_at_white"]
    results = []
    for pair in json.loads(CASES.read_text()):
        dng = verified_file(args.directory, pair["dng"], pair["dng_sha256"], False)
        jpeg = verified_file(args.directory, pair["jpeg"], pair["jpeg_sha256"], False)
        results.append(inspect_reference(dng, jpeg, standard_white))
    print(json.dumps({"rawpy": rawpy.__version__, "libraw": list(rawpy.libraw_version),
                      "average_error_unit": "8-bit grey levels, 32 by 32 block means",
                      "standard_first_input_at_white": standard_white,
                      "pairs": results}, indent=2))


if __name__ == "__main__":
    main()

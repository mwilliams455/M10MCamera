#!/usr/bin/env python3
"""Compare an editor export with a reference from the same exposure on the export's pixel grid."""

import argparse
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageCms, ImageFilter, ImageOps

from compare_pairs import block_means


def grey_image(path):
    with Image.open(path) as image:
        profile = image.info.get("icc_profile")
        info = {"name": path.name, "format": image.format, "exif_present": bool(image.getexif()),
                "xmp_present": bool(image.info.get("xmp") or image.getexif().get(700))}
        upright = ImageOps.exif_transpose(image)
        if profile:
            src = ImageCms.ImageCmsProfile(BytesIO(profile))
            info["icc_description"] = ImageCms.getProfileDescription(src).strip()
            upright = ImageCms.profileToProfile(upright, src, ImageCms.createProfile("sRGB"), outputMode="RGB")
        return upright.convert("L"), info


def blocks(image):
    w, h = image.size
    if min(w, h) < 32:
        raise ValueError("A comparison requires at least one complete 32 × 32 region")
    return block_means(np.asarray(image)[:h - h % 32, :w - w % 32])


def edge_alignment(sample, reference):
    """Search nearby translations using high-pass detail, independent of the mean grey level."""
    def detail(image):
        return np.asarray(image, dtype=np.float32) - np.asarray(image.filter(ImageFilter.GaussianBlur(2)),
                                                               dtype=np.float32)

    a, b = detail(sample), detail(reference)
    h, w = a.shape
    source = a[8:h - 8:3, 8:w - 8:3].flatten()
    source -= source.mean()
    source_norm = np.linalg.norm(source)
    best = None
    for dy in range(-4, 5):
        for dx in range(-4, 5):
            other = b[8 + dy:h - 8 + dy:3, 8 + dx:w - 8 + dx:3].flatten()
            other -= other.mean()
            norm = np.linalg.norm(other) * source_norm
            if norm:
                score = float(np.dot(source, other) / norm)
                if best is None or score > best[0]:
                    best = (score, dx, dy)
    if best is None:
        return None
    return {"reference_offset_xy_pixels": list(best[1:]), "correlation": round(best[0], 4)}


def measure(export, references, patches):
    sample, info = grey_image(export)
    width, height = sample.size
    upload_blocks = blocks(sample)
    for name, box in patches.items():
        x0, y0, x1, y1 = box
        if not (0 <= x0 < x1 <= width and 0 <= y0 < y1 <= height):
            raise ValueError(f"Patch {name} is outside the export")
    info.update(sha256=sha256(export.read_bytes()).hexdigest(), upright_size=list(sample.size),
                mean_grey=round(float(np.asarray(sample).mean()), 4))
    results = []
    for index, path in enumerate(references):
        image, _ = grey_image(path)
        # Allow rounding to the nearest output pixel when an editor scales a full frame.
        if abs(image.width * height - image.height * width) > max(image.size) / 2:
            raise ValueError(f"{path.name} has different framing or orientation")
        matched = image.resize(sample.size, Image.Resampling.LANCZOS)
        ref_blocks = blocks(matched)
        diff = upload_blocks - ref_blocks
        row = {"name": path.name, "upright_size": list(image.size), "mean_grey": round(float(np.asarray(matched).mean()), 4),
               "aligned_grey_sha256": sha256(np.asarray(matched)).hexdigest(),
               "mean_export_minus_reference": round(float(diff.mean()), 4),
               "mean_absolute_block_error": round(float(np.abs(diff).mean()), 4)}
        if index == 0:
            row["edge_alignment"] = edge_alignment(sample, matched)
            row["patches"] = {name: {"box_ltrb": box, "reference": round(float(np.asarray(matched.crop(box)).mean()), 4),
                                     "export": round(float(np.asarray(sample.crop(box)).mean()), 4)}
                              for name, box in patches.items()}
            bands = []
            limits = (0, 16, 32, 64, 96, 160, 224, 256)
            for lo, hi in zip(limits, limits[1:]):
                delta = diff[(lo <= ref_blocks) & (ref_blocks < hi)]
                bands.append({"reference_grey_interval": [lo, hi], "blocks": int(delta.size),
                              "mean_export_minus_reference": round(float(delta.mean()), 4) if delta.size else None})
            row["tone_bands"] = bands
        results.append(row)
    return {"export": info, "block_size": 32, "compared_blocks": int(upload_blocks.size), "references": results}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("export", type=Path)
    parser.add_argument("reference", type=Path, nargs="+", help="firmware JPEG first, then any other aligned renders")
    parser.add_argument("--patch", nargs=5, action="append", default=[], metavar=("NAME", "LEFT", "TOP", "RIGHT", "BOTTOM"),
                        help="mean grey of a rectangle on the upright export, right and bottom exclusive")
    args = parser.parse_args()
    patches = {name: tuple(map(int, box)) for name, *box in args.patch}
    print(json.dumps(measure(args.export, args.reference, patches), indent=2))


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Render a Leica M10 Monochrom DNG or an explicitly selected Bayer test frame."""

import argparse
import hashlib
import json
from pathlib import Path
import subprocess

import numpy as np
from PIL import Image
import rawpy
import tifffile


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CURVES = ROOT / "build" / "curves"
PROFILES = ("low", "standard", "high")
ORIENT = {2: Image.Transpose.FLIP_LEFT_RIGHT, 3: Image.Transpose.ROTATE_180,
          4: Image.Transpose.FLIP_TOP_BOTTOM, 5: Image.Transpose.TRANSPOSE,
          6: Image.Transpose.ROTATE_270, 7: Image.Transpose.TRANSVERSE, 8: Image.Transpose.ROTATE_90}


def render_plane(plane, contrast, curves, bayer_levels=None):
    classes = ROOT / "build" / "classes"
    if not (classes / "RenderPlane.class").is_file():
        raise ValueError("run 'make host' to compile the PhotonCamera classes")
    command = ["java", "-cp", str(classes), "RenderPlane", contrast, str(curves / f"{contrast}.u16le")]
    height, width = plane.shape
    if bayer_levels is not None:
        if min(height, width) < 2:
            raise ValueError("Bayer input needs at least one complete 2x2 tile")
        plane = plane[:height - height % 2]
        command.extend([str(width), *[",".join(map(str, levels)) for levels in bayer_levels]])
        height, width = height // 2, width // 2
    source = np.ascontiguousarray(plane, dtype="<u2")
    result = subprocess.run(command, input=memoryview(source).cast("B"), stdout=subprocess.PIPE, check=True)
    return np.frombuffer(result.stdout, dtype=np.uint8).reshape(height, width)


def bayer_levels(raw):
    if raw.raw_pattern is None or raw.raw_pattern.shape != (2, 2):
        raise ValueError("this probe requires an ordinary 2x2 RGB Bayer mosaic")
    # LibRaw accounts for the visible crop origin when indexing these phases.
    phases = raw.raw_colors_visible[:2, :2].ravel().tolist()
    if sorted(chr(raw.color_desc[c]) for c in phases) != ["B", "G", "G", "R"]:
        raise ValueError("visible tile does not contain red, two greens and blue")
    black = [int(raw.black_level_per_channel[c]) for c in phases]
    individual = raw.camera_white_level_per_channel
    white = [int(individual[c] if individual and individual[c] > 0 else raw.white_level) for c in phases]
    return black, white


def render_full_bayer(plane, contrast, curves, levels, first_green, step=1):
    binary = ROOT / "build/render_bayer"
    if not binary.is_file():
        raise ValueError("run 'make host' to build the full-resolution Bayer renderer")
    curve = (curves / f"{contrast}.u16le").read_bytes()
    expected = json.loads((ROOT / "research/firmware.json").read_text())["curves"][contrast]["curve_sha256"]
    if hashlib.sha256(curve).hexdigest() != expected:
        raise ValueError("Incorrect firmware curve for " + contrast)
    table = np.frombuffer(curve, dtype="<u2", count=15001).astype(np.uint32)
    display = ((table * 255 + 8191) // 16383).astype(np.uint8)
    h, w = plane.shape
    black, white = levels
    args = [str(binary), *map(str, [w, h, int(first_green), step, *black, *white])]
    data = display.tobytes() + np.ascontiguousarray(plane, dtype=np.uint16).tobytes()
    output = subprocess.run(args, input=data, stdout=subprocess.PIPE, check=True).stdout
    return np.frombuffer(output, dtype=np.uint8).reshape(1 + (h - 1) // step, 1 + (w - 1) // step)


def render_dng(path, contrast, curves, bayer_probe=False, bayer_full=False):
    with tifffile.TiffFile(path) as tiff:
        tags = tiff.pages[0].tags
        if 50706 not in tags:
            raise ValueError("expected a DNG")
        model = str(tags[272].value).strip().upper() if 272 in tags else ""
        orientation = int(tags[274].value) if 274 in tags else 1
    with rawpy.imread(str(path)) as raw:
        plane = raw.raw_image_visible
        if plane is None or plane.ndim != 2:
            raise ValueError("expected a single RAW plane")
        if bayer_full:
            levels = bayer_levels(raw)
            first_green = raw.color_desc[int(raw.raw_colors_visible[0, 0])] == ord("G")
            gray = render_full_bayer(plane, contrast, curves, levels, first_green)
        elif bayer_probe:
            gray = render_plane(plane, contrast, curves, bayer_levels(raw))
        else:
            if model != "LEICA M10 MONOCHROM" or raw.num_colors != 1:
                raise ValueError("expected a Leica M10 Monochrom DNG (use --bayer-probe for a colour sensor)")
            # Fixed full-size JPEG alignment measured against physical-camera pairs.
            if plane.shape == (5208, 7872):
                plane = plane[2:2 + 5184, 2:2 + 7840]
            black = raw.black_level_per_channel[0]
            if black:
                plane = np.maximum(plane.astype(np.int32) - black, 0)
            gray = render_plane(plane, contrast, curves)
    image = Image.fromarray(gray)
    return image.transpose(ORIENT[orientation]) if orientation in ORIENT else image


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dng", type=Path)
    parser.add_argument("output", type=Path, help="PNG or JPEG")
    parser.add_argument("--curves", type=Path, default=DEFAULT_CURVES)
    parser.add_argument("--contrast", choices=PROFILES, default="standard")
    bayer = parser.add_mutually_exclusive_group()
    bayer.add_argument("--bayer-probe", action="store_true", help="historical half-size Bayer probe")
    bayer.add_argument("--bayer-full", action="store_true", help="full-resolution M10M phone JPEG reconstruction")
    args = parser.parse_args()
    suffix = args.output.suffix.lower()
    if suffix not in (".png", ".jpg", ".jpeg"):
        parser.error("output must be .png, .jpg or .jpeg")
    if args.dng.resolve() == args.output.resolve():
        parser.error("source and destination must be different files")
    image = render_dng(args.dng, args.contrast, args.curves, args.bayer_probe, args.bayer_full)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    image.save(args.output, **({"quality": 95} if suffix in (".jpg", ".jpeg") else {}))
    print(f"{args.contrast}, {image.width} x {image.height}: {args.output}")


if __name__ == "__main__":
    main()

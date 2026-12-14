#!/usr/bin/env python3
"""Build a scene-linear monochrome research DNG and its M10M JPEG preview from an Android Bayer DNG."""

import argparse
from fractions import Fraction
from hashlib import sha256
from io import BytesIO
import json
import math
from pathlib import Path
import struct
from tempfile import NamedTemporaryFile

import numpy as np
from PIL import Image
import tifffile

from audit_lens_shading import bayer_ifd, read_phone_maps
from render_dng import DEFAULT_CURVES, PROFILES, ROOT
from replay_phone_shading import gain_for_sites


FIRMWARE_WHITE = 15000
SOFTWARE = "M10M Camera editable DNG study"


def identity_warp(opcodes):
    """Android may append one WarpRectilinear with unit radial and zero tangential coefficients."""
    if opcodes == bytes(4):
        return True
    if len(opcodes) != 88:
        return False
    count, opcode, _, _, size, planes = struct.unpack_from(">6I", opcodes)
    coefficients = struct.unpack_from(">6d", opcodes, 24)
    return (count, opcode, size, planes) == (1, 1, 68, 1) and coefficients == (1, 0, 0, 0, 0, 0)


def reconstruct_mono(sites, first_green):
    """Combine black-subtracted sites in four fractional units per output code."""
    h, w = sites.shape
    padded = np.pad(sites, 1, mode="reflect")
    result = np.empty((h, w), dtype=np.uint16)
    for row in (0, 1):
        for col in (0, 1):
            def neighbours(dy, dx):
                return padded[1 + row + dy:1 + h + dy:2, 1 + col + dx:1 + w + dx:2]

            centre = neighbours(0, 0)
            cross = neighbours(-1, 0) + neighbours(1, 0) + neighbours(0, -1) + neighbours(0, 1)
            if first_green != bool(row ^ col):
                codes = (4 * centre + cross + 16) // 32
            else:
                diagonal = neighbours(-1, -1) + neighbours(-1, 1) + neighbours(1, -1) + neighbours(1, 1)
                codes = (4 * centre + 2 * cross + diagonal + 32) // 64
            result[row::2, col::2] = codes
    return result


def capture_metadata(tags):
    capture = [(code, tag.dtype, tag.count, tag.value, False)
               for code in (271, 272, 274, 33434, 33437, 34855, 36867, 36868, 37386, 42036)
               if (tag := tags.get(code)) is not None]
    return {"capture_tags": capture, "model": tags[272].value,
            "date": tags[306].value if 306 in tags else None,
            "orientation": tags[274].value if 274 in tags else 1}


def linear_image(source, apply_shading=True):
    info, maps, ids = read_phone_maps(source)
    if ids != [9] * 4 or sorted(m.bounds[:2] for m in maps) != [(0, 0), (0, 1), (1, 0), (1, 1)]:
        raise ValueError("Expected four Stage 2 GainMaps covering the Bayer sites")
    with tifffile.TiffFile(source) as tiff:
        raw = bayer_ifd(tiff)
        tags = raw.tags
        h, w = raw.shape
        if (min(h, w) < 2 or tuple(tags[50829].value) != (0, 0, h, w)
                or any(tag in tags for tag in (50712, 50715, 50716, 51008))
                or (51022 in tags and not identity_warp(tags[51022].value))
                or (50710 in tags and tuple(tags[50710].value) != (0, 1, 2))
                or (50711 in tags and tags[50711].value != 1)
                or tuple(tags[33421].value) != (2, 2)
                or tuple(tags[50713].value) != (2, 2)):
            raise ValueError("Expected a full active area with linear samples and four Bayer black levels")
        pattern = tuple(tags[33422].value)
        if pattern not in ((0, 1, 1, 2), (2, 1, 1, 0), (1, 0, 2, 1), (1, 2, 0, 1)):
            raise ValueError("Expected an RGB Bayer mosaic")
        black_tag = tags[50714]
        blacks = np.asarray(black_tag.value, dtype=np.float64)
        if black_tag.dtype == tifffile.DATATYPE.RATIONAL:
            fractions = blacks.reshape(-1, 2)
            blacks = fractions[:, 0] / fractions[:, 1]
        white = int(tags[50717].value)
        if blacks.shape != (4,) or not np.isfinite(blacks).all() or white <= blacks.max():
            raise ValueError("Invalid Bayer black or white levels")
        raw_plane = raw.asarray()
        capture = capture_metadata(tiff.pages[0].tags)
    # Reserve an integral number of stops from the largest recorded gain rather
    # than normalising each photograph to its brightest pixel.
    peak_gain = max(1.0, *(float(m.values.max()) for m in maps)) if apply_shading else 1.0
    stops = math.ceil(math.log2(peak_gain))
    white_code = FIRMWARE_WHITE * (1 << min(stops, 2))
    nominal = math.ldexp(float(white_code), -stops)
    sites = np.empty((h, w), dtype=np.int32)
    for m in maps:
        y, x = m.bounds[:2]
        black = blacks[2 * y + x]
        signal = np.clip((raw_plane[y::2, x::2].astype(float) - black) / (white - black), 0, 1)
        if apply_shading:
            signal *= gain_for_sites(m, (h, w))
        sites[y::2, x::2] = np.floor(signal * (4 * nominal) + 0.5).astype(np.int32)
    return reconstruct_mono(sites, pattern[0] == 1), {
        **capture,
        "source_sha256": info["source_sha256"], "shading": apply_shading, "stops": stops,
        "white": white_code, "nominal": nominal,
    }


def firmware_curve(curves, contrast):
    data = (curves / f"{contrast}.u16le").read_bytes()
    manifest = json.loads((ROOT / "research/firmware.json").read_text())
    if sha256(data).hexdigest() != manifest["curves"][contrast]["curve_sha256"]:
        raise ValueError("Incorrect firmware curve for " + contrast)
    return np.frombuffer(data, dtype="<u2", count=FIRMWARE_WHITE + 1)


def display_codes(raw, nominal, curve, ev=0):
    coordinate = np.minimum(FIRMWARE_WHITE, np.floor(raw * (FIRMWARE_WHITE * 2.0**ev / nominal) + 0.5))
    return ((curve[coordinate.astype(np.intp)].astype(np.uint32) * 255 + 8191) // 16383).astype(np.uint8)


def jpeg_preview(grey, orientation):
    buffer = BytesIO()
    exif = Image.Exif()
    exif[274] = orientation
    Image.fromarray(grey).convert("RGB").save(buffer, "JPEG", quality=95, subsampling=2, optimize=True, exif=exif)
    return buffer.getvalue()


def profile_points(curve):
    # The firmware gives display codes. DNG ProfileToneCurve expects linear output.
    indices = np.unique(np.r_[np.linspace(0, FIRMWARE_WHITE, 513).round().astype(int),
                              np.searchsorted(curve, 16383)])
    srgb = curve[indices] / 16383.0
    linear = np.where(srgb <= 0.04045, srgb / 12.92, ((srgb + 0.055) / 1.055) ** 2.4)
    return np.column_stack((indices / FIRMWARE_WHITE, linear)).astype(np.float32).ravel()


def embedded_jpeg(path):
    with tifffile.TiffFile(path) as tiff:
        page = tiff.pages[0]
        preview, = page.pages
        if (preview.shape != (*page.shape, 3) or int(preview.compression) != 7
                or len(preview.dataoffsets) != 1 or preview.jpegtables):
            raise ValueError("Expected one full-size self-contained JPEG preview")
        tiff.filehandle.seek(preview.dataoffsets[0])
        return tiff.filehandle.read(preview.databytecounts[0])


def shadow_rational(value):
    try:
        scale = Fraction(value)
    except (ZeroDivisionError, OverflowError) as exc:
        raise ValueError("ShadowScale must be finite") from exc
    if not 0 <= scale.numerator <= 0xffffffff or scale.denominator > 0xffffffff:
        raise ValueError("ShadowScale must fit an unsigned TIFF rational")
    return scale


def write_dng(destination, raw, shot, curve, contrast, *, try_profile=False, shadow_scale=None,
              description=None, xmp=None):
    h, w = raw.shape
    name = "M10M " + contrast.title()
    if description is None:
        shading = "Per-site DNG gain maps applied once" if shot["shading"] else "Source gain maps left unapplied"
        description = (f"Derived single-exposure monochrome. {shading} before Bayer reconstruction. "
                       f"Nominal white {shot['nominal']:g}. Source DNG SHA-256 {shot['source_sha256']}.")
    tags = shot["capture_tags"] + [
        (50706, "B", 4, (1, 4, 0, 0), False), (50707, "B", 4, (1, 1, 0, 0), False),
        (50708, "s", 0, shot["model"] + " M10M derived mono", False),
        (50714, "H", 1, 0, False), (50717, "I", 1, shot["white"], False),
        (50719, "I", 2, (0, 0), False), (50720, "I", 2, (w, h), False),
        (50730, "2i", 1, (shot["stops"], 1), False),
        (50829, "I", 4, (0, 0, h, w), False),
    ]
    if try_profile:
        points = profile_points(curve)
        tags.extend([(50936, "s", 0, name, False), (50940, "f", points.size, points, False),
                     (51110, "I", 1, 1, False)])
    if shadow_scale is not None:
        scale = shadow_rational(shadow_scale)
        tags.append((50739, "2I", 1, (scale.numerator, scale.denominator), False))
    if xmp is not None:
        tags.append((700, "B", len(xmp), xmp, False))
    jpeg = jpeg_preview(display_codes(raw, shot["nominal"], curve), shot["orientation"])
    destination.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=destination.parent, suffix=".dng", delete=False) as tmp:
        staging = Path(tmp.name)
    try:
        with tifffile.TiffWriter(staging, byteorder="<") as tiff:
            tiff.write(raw, photometric=34892, subfiletype=0, subifds=1, bitspersample=16,
                       tile=(256, 256), compression="jpeg", compressionargs={"lossless": True, "bitspersample": 16},
                       metadata=None, extratags=tags, description=description, software=SOFTWARE, datetime=shot["date"])
            tiff.write(iter([jpeg]), shape=(h, w, 3), dtype="u1", photometric="ycbcr", compression="jpeg",
                       subsampling=(2, 2), rowsperstrip=h, subfiletype=1, metadata=None, software=False,
                       extratags=[(50966, "s", 0, SOFTWARE, False), (50968, "s", 0, name, False),
                                  (50970, "I", 1, 2, False)])
        staging.replace(destination)
    finally:
        staging.unlink(missing_ok=True)
    return jpeg


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--curves", type=Path, default=DEFAULT_CURVES)
    parser.add_argument("--contrast", choices=PROFILES, default="standard")
    parser.add_argument("--without-shading", action="store_true", help="control for parity with the 0.2.4 JPEG")
    parser.add_argument("--try-profile", action="store_true", help="include a ProfileToneCurve for reader comparison")
    parser.add_argument("--shadow-scale", type=shadow_rational, help="optional legacy DNG shadow hint, e.g. 1/2")
    args = parser.parse_args()
    if args.source.resolve() == args.destination.resolve() or args.destination.suffix.lower() != ".dng":
        parser.error("choose a separate .dng destination")
    raw, shot = linear_image(args.source, apply_shading=not args.without_shading)
    write_dng(args.destination, raw, shot, firmware_curve(args.curves, args.contrast), args.contrast,
              try_profile=args.try_profile, shadow_scale=args.shadow_scale)


if __name__ == "__main__":
    main()

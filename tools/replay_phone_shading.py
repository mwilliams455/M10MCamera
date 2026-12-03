#!/usr/bin/env python3
"""Compare the native M10M preview and still on one Android Bayer DNG with and without its gain maps."""

import argparse
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path

import numpy as np
from PIL import Image, JpegImagePlugin
import rawpy
import tifffile

from audit_lens_shading import bayer_ifd, gain_map_summary, read_phone_maps
from check_handset_shot import verify
from render_dng import DEFAULT_CURVES, ORIENT, bayer_levels, render_full_bayer


# Giving the native renderer its own fixed-point white makes its site lookup
# exactly the identity for this intermediate. No rounding back to phone ADC codes.
LINEAR_WHITE = 60000
REPLAY_LEVELS = ([0] * 4, [LINEAR_WHITE] * 4)


def gain_for_sites(entry, shape):
    """Sample at DNG pixel centres in the full active area, including the CFA offsets."""
    height, width = shape
    top, left, bottom, right = entry.bounds
    grid = entry.values[..., 0]
    if (entry.plane != 0 or entry.plane_count != 1 or entry.values.shape[2] != 1
            or entry.pitch != (2, 2) or (bottom, right) != shape
            or top not in (0, 1) or left not in (0, 1)):
        raise ValueError("Expected one full-active-area Android gain map per Bayer position")
    if (grid.size == 0 or not np.isfinite(grid).all() or np.any(grid <= 0)
            or not np.isfinite(entry.spacing + entry.origin).all() or min(entry.spacing) <= 0):
        raise ValueError("Invalid gain or sampling coordinates")
    dy, dx = entry.spacing
    y0, x0 = entry.origin
    x = ((np.arange(left, width, 2) + 0.5) / width - x0) / dx
    y = ((np.arange(top, height, 2) + 0.5) / height - y0) / dy
    # np.interp replicates the first and last nodes outside the grid.
    rows = np.array([np.interp(x, np.arange(grid.shape[1]), row) for row in grid])
    y = np.clip(y, 0, grid.shape[0] - 1)
    lower = y.astype(int)
    upper = np.minimum(lower + 1, grid.shape[0] - 1)
    weight = (y - lower)[:, None]
    return rows[lower] * (1 - weight) + rows[upper] * weight


def linear_planes(plane, levels, maps):
    if sorted(m.bounds[:2] for m in maps) != [(0, 0), (0, 1), (1, 0), (1, 1)]:
        raise ValueError("Expected four distinct Bayer positions")
    source = np.empty(plane.shape, dtype=np.float64)
    corrected = np.empty_like(source)
    blacks, whites = levels
    for entry in maps:
        top, left = entry.bounds[:2]
        phase = 2 * top + left
        black, white = blacks[phase], whites[phase]
        if white <= black:
            raise ValueError("Invalid source black and white levels")
        sites = np.s_[top::2, left::2]
        source[sites] = np.clip((plane[sites].astype(np.float64) - black) / (white - black), 0, 1)
        corrected[sites] = source[sites] * gain_for_sites(entry, plane.shape)
    return source, corrected


def renderer_input(linear):
    return np.floor(np.minimum(linear, 1) * LINEAR_WHITE + 0.5).astype(np.uint16)


def regions(height, width):
    # Use complete step-4 preview cells, including the final partial cell.
    def axis(length):
        cells = (length + 3) // 4
        band = max(1, round(cells / 10))
        centre_start = 4 * max(0, cells // 2 - band)
        centre_stop = min(length, 4 * (cells // 2 + band))
        return min(length, 4 * band), 4 * (cells - band), centre_start, centre_stop
    top, bottom, y0, y1 = axis(height)
    left, right, x0, x1 = axis(width)
    return {"centre": (y0, x0, y1, x1),
            "top_left": (0, 0, top, left), "top_right": (0, right, top, width),
            "bottom_left": (bottom, 0, height, left), "bottom_right": (bottom, right, height, width),
            "whole_frame": (0, 0, height, width)}


def sample_region(plane, bounds, step=1):
    top, left, bottom, right = bounds
    return plane[top // step:(bottom + step - 1) // step, left // step:(right + step - 1) // step]


def jpeg_scan(data):
    """Return the first SOS marker through EOF, skipping length-delimited metadata."""
    if not data.startswith(b"\xff\xd8"):
        raise ValueError("Missing JPEG start marker")
    pos = 2
    while pos + 4 <= len(data) and data[pos] == 0xff:
        marker = data[pos + 1]
        if marker == 0xff:
            pos += 1
            continue
        if marker == 0xda:
            return data[pos:]
        size = int.from_bytes(data[pos + 2:pos + 4], "big")
        if size < 2:
            break
        pos += 2 + size
    raise ValueError("Missing JPEG scan")


def compare_handset_jpeg(jpeg, trials):
    original = jpeg.read_bytes()
    saved_scan = jpeg_scan(original)
    with Image.open(BytesIO(original)) as image:
        if image.format != "JPEG" or image.mode != "RGB" or image.info.get("progressive"):
            raise ValueError("Expected a baseline RGB-mode handset JPEG")
        saved = np.asarray(image.getchannel("R"))
        tables = image.quantization
        sampling = JpegImagePlugin.get_sampling(image)
    measurements = {}
    for label, pixels in trials.items():
        if pixels.shape != saved.shape:
            raise ValueError("The handset JPEG and shading replay cover different pixel grids")
        encoded = BytesIO()
        Image.fromarray(pixels).convert("RGB").save(encoded, "JPEG", qtables=tables, subsampling=sampling, optimize=True)
        scan = jpeg_scan(encoded.getvalue())
        encoded.seek(0)
        with Image.open(encoded) as candidate:
            decoded = np.asarray(candidate.getchannel("R"))
        error = np.abs(decoded.astype(np.int16) - saved)
        measurements[label] = {
            "decoded_grey_sha256": sha256(decoded).hexdigest(),
            "different_pixels": int(np.count_nonzero(error)),
            "mean_absolute_grey_error": round(float(error.mean()), 6),
            "max_absolute_grey_error": int(error.max()),
            "scan_sha256": sha256(scan).hexdigest(), "scan_matches_saved": scan == saved_scan,
        }
    return {"file_sha256": sha256(original).hexdigest(), "decoded_pixels": int(saved.size),
            "saved_decoded_grey_sha256": sha256(saved).hexdigest(), "saved_scan_bytes": len(saved_scan),
            "saved_scan_sha256": sha256(saved_scan).hexdigest(), "trials": measurements}


def compare(dng, curves, render_dir, *, handset_pair=False):
    info, maps, ids = read_phone_maps(dng)
    if len(maps) != 4:
        raise ValueError("This replay needs one Stage 2 GainMap per Bayer position")
    contrast = "standard"
    if handset_pair:
        jpeg, sidecar = dng.with_suffix(".jpg"), dng.with_suffix(".json")
        sidecar_data = sidecar.read_bytes()
        shot = json.loads(sidecar_data)
        # Validate the original sensor-site measurements without assuming which shading trial wins.
        check = verify(dng, jpeg, sidecar, curves, max_mean_error=None)
        contrast = check["contrast"].lower()
        if (shot.get("jpegReconstruction") != "bilinear-bayer-luma-v1"
                or shot["cropLTRB"] != [0, 0, *info["raw_width_height"]]):
            raise ValueError("The shading comparison expects a full-area bilinear handset render")
        info["handset_pair"] = {
            "build": shot["build"], "source_frames": shot["sourceFrames"], "focal_length_mm": shot["focalLengthMm"],
            "sidecar_sha256": sha256(sidecar_data).hexdigest(), "triplet_check": check,
            "gain_maps": [gain_map_summary(entry) for entry in maps],
        }
    with tifffile.TiffFile(dng) as tiff:
        raw_ifd = bayer_ifd(tiff)
        tags = raw_ifd.tags
        h, w = reversed(info["raw_width_height"])
        active = tags[50829].value if 50829 in tags else (0, 0, h, w)
        if tuple(active) != (0, 0, h, w) or any(k in tags for k in (50712, 50715, 50716, 51008)):
            raise ValueError("This replay expects a full-frame linear Bayer DNG with one black level per site")
        orientation_tag = tiff.pages[0].tags.get(274) or tags.get(274)
        orientation = int(orientation_tag.value) if orientation_tag is not None else 1
        tiff_hash = None
        if int(raw_ifd.compression) == 1:
            tiff_hash = sha256(np.ascontiguousarray(raw_ifd.asarray(), dtype="<u2")).hexdigest()
    with rawpy.imread(str(dng)) as raw:
        plane = raw.raw_image_visible
        if plane.shape != (h, w) or raw.sizes.top_margin or raw.sizes.left_margin:
            raise ValueError("DNG map domain differs from the visible sensor geometry")
        raw_hash = sha256(np.ascontiguousarray(plane, dtype="<u2")).hexdigest()
        if tiff_hash is not None and raw_hash != tiff_hash:
            raise ValueError("LibRaw's input differs from the uncompressed DNG samples")
        levels = bayer_levels(raw)
        first_green = raw.color_desc[int(raw.raw_colors_visible[0, 0])] == ord("G")
        native = {step: render_full_bayer(plane, contrast, curves, levels, first_green, step) for step in (1, 4)}
        source, mapped = linear_planes(plane, levels, maps)
    areas = regions(h, w)
    measurements = {}
    for name, bounds in areas.items():
        before = sample_region(source, bounds)
        after = sample_region(mapped, bounds)
        before_mean, after_mean = float(before.mean()), float(after.mean())
        measurements[name] = {
            "sensor_tlbr": list(bounds), "raw_sites": int(before.size),
            "mean_source_linear": round(before_mean, 7), "mean_mapped_linear_before_limit": round(after_mean, 7),
            "linear_change_ev": round(float(np.log2(after_mean / before_mean)), 4) if before_mean else None,
            "source_sites_at_white": int(np.count_nonzero(before == 1)),
            "sites_crossing_white_after_map": int(np.count_nonzero((before < 1) & (after > 1))),
        }
    baseline = renderer_input(source)
    once = renderer_input(mapped)
    del source, mapped
    hashes = {}
    for name, step in (("still", 1), ("preview", 4)):
        current = native[step]
        identity = render_full_bayer(baseline, contrast, curves, REPLAY_LEVELS, first_green, step)
        if not np.array_equal(current, identity):
            raise ValueError(f"Unity-map control differs from the native {name}")
        corrected = render_full_bayer(once, contrast, curves, REPLAY_LEVELS, first_green, step)
        hashes[name] = {"native": sha256(current).hexdigest(), "mapped": sha256(corrected).hexdigest()}
        if handset_pair and step == 1:
            info["handset_pair"]["jpeg"] = compare_handset_jpeg(jpeg, {"native": current, "mapped": corrected})
        for region, bounds in areas.items():
            a = float(sample_region(current, bounds, step).mean())
            b = float(sample_region(corrected, bounds, step).mean())
            measurements[region][name] = {"current": round(a, 4), "mapped": round(b, 4), "change": round(b - a, 4)}
        if render_dir and step == 1:
            render_dir.mkdir(parents=True, exist_ok=True)
            for label, pixels in (("current", current), ("mapped", corrected)):
                picture = Image.fromarray(pixels)
                if orientation in ORIENT:
                    picture = picture.transpose(ORIENT[orientation])
                picture.save(render_dir / f"{contrast}-{label}.png")
    return {**info, "contrast": contrast.title(), "orientation_exif": orientation,
            "stage2_opcode_ids": ids,
            "visible_raw_sha256_le16": raw_hash, "checked_against_uncompressed_tiff": tiff_hash is not None,
            "source_black_white_by_phase": levels, "linear_white_at_renderer_input": LINEAR_WHITE,
            "unity_controls_bit_identical": True, "pre_rotation_grey8_sha256": hashes, "regions": measurements}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dng", type=Path)
    parser.add_argument("--curves", type=Path, default=DEFAULT_CURVES)
    parser.add_argument("--render-dir", type=Path, help="also write the two orientation-correct full-size PNGs")
    parser.add_argument("--handset-pair", action="store_true", help="verify the sibling M10M .jpg and .json from this shutter press")
    args = parser.parse_args()
    print(json.dumps(compare(args.dng, args.curves, args.render_dir, handset_pair=args.handset_pair), indent=2))


if __name__ == "__main__":
    main()

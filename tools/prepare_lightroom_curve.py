#!/usr/bin/env python3
"""Embed an experimental, editable Standard point curve in the two measured DNG controls."""

import argparse
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from xml.etree import ElementTree as ET

import numpy as np
import tifffile

from audit_editor_shadows import photo_signature
from audit_editor_transfer import transfer_tables
from render_dng import DEFAULT_CURVES, ROOT
from write_editable_dng import FIRMWARE_WHITE, capture_metadata, embedded_jpeg, firmware_curve, write_dng


CHART_SHA256 = "4739192cbc5e96d8ef47b0435b43c72c5e3a7a890458c8ff1f47b48efee63a13"
RESEARCH = ROOT / "research"


def point_curve(patches):
    # Sample the measured darkening at integer knots. The extra end points
    # anchor the black and highlight segments when a reader uses a spline.
    inputs = [0, 7, 12, 30, 46, 58, 66, 87, 95, 123, 147, 173, 184, 204, 232, 255]
    _, correction = transfer_tables(patches)
    outputs = np.rint(correction[inputs]).astype(int)
    model = np.interp(np.arange(256), inputs, outputs)
    if np.any(np.diff(outputs) <= 0) or np.max(np.abs(model - correction)) > 0.4:
        raise ValueError("The control points no longer describe the measured Standard response")
    return list(zip(inputs, outputs.tolist()))


def settings_packet(baseline, points):
    # Copy development controls only. The exported JPEG describes already
    # rendered pixels, whereas the test DNG holds the original linear samples.
    fields = ("Version", "ProcessVersion", "Exposure2012", "Contrast2012", "Highlights2012",
              "Shadows2012", "Whites2012", "Blacks2012", "Texture", "Clarity2012", "Dehaze",
              "Sharpness", "SharpenRadius", "SharpenDetail", "SharpenEdgeMasking", "LuminanceSmoothing")
    settings = {"crs:" + name: baseline[name] for name in fields if name in baseline}
    if baseline["LuminanceSmoothing"] == "25":
        settings.update({"crs:LuminanceNoiseReductionDetail": "50", "crs:LuminanceNoiseReductionContrast": "0"})
    settings.update({"crs:HasSettings": "True", "crs:HasCrop": "False", "crs:AlreadyApplied": "False",
                     "crs:ToneCurveName2012": "Custom"})
    root = ET.Element("x:xmpmeta", {"xmlns:x": "adobe:ns:meta/"})
    rdf = ET.SubElement(root, "rdf:RDF", {"xmlns:rdf": "http://www.w3.org/1999/02/22-rdf-syntax-ns#"})
    desc = ET.SubElement(rdf, "rdf:Description",
                         {"rdf:about": "", "xmlns:crs": "http://ns.adobe.com/camera-raw-settings/1.0/", **settings})
    for channel in ("", "Red", "Green", "Blue"):
        curve = ET.SubElement(desc, "crs:ToneCurvePV2012" + channel)
        sequence = ET.SubElement(curve, "rdf:Seq")
        for x, y in ([(0, 0), (255, 255)] if channel else points):
            ET.SubElement(sequence, "rdf:li").text = f"{x}, {y}"
    return (b'<?xpacket begin="\xef\xbb\xbf" id="W5M0MpCehiHzreSzNTczkc9d"?>\n'
            + ET.tostring(root, encoding="utf-8") + b'\n<?xpacket end="w"?>')


def prepare(source, destination, curves):
    if source.resolve() == destination.resolve() or destination.suffix.lower() != ".dng":
        raise ValueError("Choose a separate .dng file for the Lightroom experiment")
    chart = json.loads((RESEARCH / "handset-lightroom-clarity-zero.json").read_text())
    digest = sha256(source.read_bytes()).hexdigest()
    if digest == CHART_SHA256:
        baseline = chart["export"]
    elif digest == chart["photo_check"]["dng_sha256"]:
        baseline = json.loads((RESEARCH / "handset-lightroom-zero-controls.json").read_text())["export"]
    else:
        raise ValueError("Expected the measured Standard tone target or tree shadow-test DNG")
    packet = settings_packet(baseline["camera_raw_settings"], point_curve(chart["patches"]))
    with tifffile.TiffFile(source) as tiff:
        page = tiff.pages[0]
        shot = capture_metadata(page.tags)
        shot.update(white=page.tags[50717].value, nominal=FIRMWARE_WHITE, stops=2)
        raw, description = page.asarray(), page.description

    scale = Fraction(1, 2)
    destination.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=destination.parent) as tmp:
        staged = Path(tmp) / destination.name
        write_dng(staged, raw, shot, firmware_curve(curves, "standard"), "standard",
                  shadow_scale=scale, description=description, xmp=packet)
        tags, tiles = photo_signature(staged, scale)
        if tags[0].pop(700, None) != (tifffile.DATATYPE.BYTE, len(packet), packet):
            raise ValueError("The embedded Camera Raw settings failed verification")
        if (tags, tiles) != photo_signature(source, scale) or embedded_jpeg(staged) != embedded_jpeg(source):
            raise ValueError("The test must preserve capture tags, compressed RAW tiles and Standard preview")
        staged.replace(destination)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--curves", type=Path, default=DEFAULT_CURVES)
    args = parser.parse_args()
    prepare(args.source, args.destination, args.curves)


if __name__ == "__main__":
    main()

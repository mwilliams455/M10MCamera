#!/usr/bin/env python3
"""Verify actual class definitions, assets, native libraries and application identity in the full APK."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import struct
import subprocess
import zipfile

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = "com.m10mproject.m10mcam.photon"
PHOTON = "Lcom/particlesdevs/photoncamera/"
SIGNER = "255cb09eaddd26a9cc680786e4985372cf24d0e54bb120fc44d48f3273ff3956"
VERSION_CODES = {"0.2.0": 2, "0.2.1": 3, "0.2.2": 4, "0.2.3": 5, "0.2.4": 6}


def class_definitions(dex):
    def u32(offset):
        return struct.unpack_from("<I", dex, offset)[0]
    if not dex.startswith(b"dex\n"):
        raise ValueError("Invalid DEX header")
    string_ids = u32(60)
    type_ids = u32(68)
    count, start = u32(96), u32(100)
    for i in range(count):
        type_index = u32(start + 32 * i)
        string_index = u32(type_ids + 4 * type_index)
        pos = u32(string_ids + 4 * string_index)
        while dex[pos] & 128:
            pos += 1
        pos += 1
        yield dex[pos:dex.index(b"\0", pos)].decode("utf8", errors="replace")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("apk", type=Path)
    parser.add_argument("--build-tools", required=True, type=Path)
    parser.add_argument("--version", choices=VERSION_CODES, default="0.2.4")
    args = parser.parse_args()
    def command(tool, *arguments):
        return subprocess.check_output([args.build_tools / tool, *arguments], text=True)
    badging = command("aapt", "dump", "badging", args.apk)
    identity = f"package: name='{PACKAGE}' versionCode='{VERSION_CODES[args.version]}' versionName='{args.version}'"
    if identity not in badging:
        raise ValueError("Incorrect Android application or version")
    if "launchable-activity: name='com.particlesdevs.photoncamera.ui.SplashActivity'" not in badging:
        raise ValueError("PhotonCamera launcher missing")
    signature = command("apksigner", "verify", "--print-certs", args.apk)
    if "certificate SHA-256 digest: " + SIGNER not in signature:
        raise ValueError("Incorrect signing certificate")
    command("zipalign", "-c", "-P", "16", "4", args.apk)
    with zipfile.ZipFile(args.apk) as apk:
        names = set(apk.namelist())
        dexes = sorted(n for n in names if re.fullmatch(r"classes(?:\d+)?\.dex", n))
        classes = {c for n in dexes for c in class_definitions(apk.read(n))}
        for name in ["app/PhotonCamera", "ui/SplashActivity", "ui/camera/CameraActivity", "ui/camera/CameraFragment",
                     "ui/camera/CameraUIController", "capture/CaptureController", "ui/camera/views/viewfinder/GLPreview",
                     "gallery/ui/GalleryActivity", "processing/ImageSaver", "m10m/PhotonM10M", "m10m/M10MToneCurve"]:
            if PHOTON + name + ";" not in classes:
                raise ValueError("Missing implementation: " + name)
        if PHOTON + "m10m/HandsetActivity;" in classes:
            raise ValueError("Unexpected standalone calibration activity in the full app")
        if VERSION_CODES[args.version] >= 3 and PHOTON + "m10m/RawLayout;" not in classes:
            raise ValueError("Missing RAW layout check for the paired viewfinder and sensor stream")
        if VERSION_CODES[args.version] >= 4 and PHOTON + "m10m/FullBayerRenderer;" not in classes:
            raise ValueError("Missing full-resolution M10M renderer")
        if VERSION_CODES[args.version] >= 6 and PHOTON + "m10m/M10MRequestTag;" not in classes:
            raise ValueError("Missing M10M RAW and touch-focus request identity")
        abis = {}
        for abi in ["arm64-v8a", "armeabi-v7a", "x86_64"]:
            libraries = sorted(n.split("/")[-1] for n in names if n.startswith("lib/" + abi + "/") and n.endswith(".so"))
            if not {"liballocator.so", "libdngCreator.so", "libcamera2native.so", "libmcraw.so"}.issubset(libraries):
                raise ValueError("Missing native PhotonCamera processing for " + abi)
            if VERSION_CODES[args.version] >= 4 and "libm10mbayer.so" not in libraries:
                raise ValueError("Missing native RAW renderer for " + abi)
            abis[abi] = libraries
        for mode, entry in json.loads((ROOT / "research/firmware.json").read_text())["curves"].items():
            if hashlib.sha256(apk.read("assets/m10m/" + mode + ".u16le")).hexdigest() != entry["curve_sha256"]:
                raise ValueError("Curve digest differs: " + mode)
        shaders = sum(n.startswith("assets/shaders/") and not n.endswith("/") for n in names)
        models = sum(n.startswith("assets/models/") and not n.endswith("/") for n in names)
        if not shaders or not models:
            raise ValueError("Missing upstream shaders or camera models")
    print(json.dumps({"package": PACKAGE, "version": args.version, "bytes": args.apk.stat().st_size,
                      "sha256": hashlib.sha256(args.apk.read_bytes()).hexdigest(), "dexFiles": len(dexes),
                      "classes": len(classes), "photonClasses": sum(c.startswith(PHOTON) for c in classes),
                      "shaderAssets": shaders, "modelAssets": models, "nativeLibraries": abis}, indent=2))


if __name__ == "__main__":
    main()

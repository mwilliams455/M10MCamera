#!/usr/bin/env python3
"""Build the Android calibration camera using the pinned PhotonCamera orientation source."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "photon/app/src"
GRAVITY = "app/src/main/java/com/particlesdevs/photoncamera/control/Gravity.java"
GRAVITY_SHA = "161631465b6df73e783b115c2cfb6d072ef4372175c80c6df90b65af81082a0b"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run(*args, **kwargs):
    subprocess.run([str(arg) for arg in args], check=True, **kwargs)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sdk", type=Path, default=os.environ.get("ANDROID_HOME") or os.environ.get("ANDROID_SDK_ROOT"))
    parser.add_argument("--photon", required=True, type=Path)
    parser.add_argument("--curves", type=Path, default=ROOT / "build/curves")
    parser.add_argument("--output", type=Path, default=ROOT / "build/handset/M10M_Camera_0.1.0.apk")
    args = parser.parse_args()
    if not args.sdk:
        parser.error("Set ANDROID_HOME or supply --sdk")
    sdk = Path(args.sdk)
    bt = sdk / "build-tools/35.0.0"
    if not bt.exists():
        # The Google build-tools 35 archive extracts to android-15 before sdkmanager renames it.
        bt = sdk / "build-tools/android-15"
    platform = sdk / "platforms/android-35/android.jar"
    gravity = args.photon / GRAVITY
    if digest(gravity) != GRAVITY_SHA:
        parser.error("PhotonCamera Gravity.java differs from the pinned revision")
    expected = json.loads((ROOT / "research/firmware.json").read_text())["curves"]
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=args.output.parent) as name:
        work = Path(name)
        assets = work / "assets/m10m"
        assets.mkdir(parents=True)
        shutil.copyfile(args.photon / "LICENSE", assets.parent / "PhotonCamera-LICENSE.txt")
        for mode, data in expected.items():
            curve = args.curves / (mode + ".u16le")
            if digest(curve) != data["curve_sha256"]:
                parser.error("Incorrect " + mode + " asset")
            shutil.copyfile(curve, assets / curve.name)
        resources = work / "resources.zip"
        base = work / "base.apk"
        run(bt / "aapt2", "compile", "--dir", SOURCE / "handset/res", "-o", resources)
        run(bt / "aapt2", "link", "-I", platform, "--manifest", SOURCE / "handset/AndroidManifest.xml",
            "-A", assets.parent, "-o", base, resources)
        classes, dex = work / "classes", work / "dex"
        classes.mkdir()
        dex.mkdir()
        sources = sorted((SOURCE / "main/java").rglob("*.java")) + sorted((SOURCE / "handset/java").rglob("*.java"))
        run("java", "-m", "jdk.compiler/com.sun.tools.javac.Main", "-source", "8", "-target", "8", "-Xlint:-options",
            "-bootclasspath", os.pathsep.join(map(str, [platform, bt / "core-lambda-stubs.jar"])),
            "-d", classes, *sources, gravity)
        jar = work / "classes.jar"
        with zipfile.ZipFile(jar, "w") as archive:
            for file in sorted(classes.rglob("*.class")):
                archive.write(file, file.relative_to(classes))
        run(bt / "d8", "--min-api", "29", "--lib", platform, "--output", dex, jar)
        with zipfile.ZipFile(base, "a") as archive:
            for file in sorted(dex.glob("*.dex")):
                archive.writestr(zipfile.ZipInfo(file.name), file.read_bytes(), compress_type=zipfile.ZIP_DEFLATED)
        aligned = work / "aligned.apk"
        signed = work / "signed.apk"
        run(bt / "zipalign", "-f", "4", base, aligned)
        # Upstream's public development signing configuration keeps successive test installs compatible.
        config = (args.photon / "app/build.gradle").read_text()
        def field(key):
            return re.search(r"^\s*" + key + r"\s+'([^']+)'", config, re.MULTILINE).group(1)
        env = dict(os.environ, M10M_STORE_PASS=field("storePassword"), M10M_KEY_PASS=field("keyPassword"))
        run(bt / "apksigner", "sign", "--ks", args.photon / "key/PcamLeak.jks", "--ks-key-alias", field("keyAlias"),
            "--ks-pass", "env:M10M_STORE_PASS", "--key-pass", "env:M10M_KEY_PASS", "--v4-signing-enabled", "false",
            "--out", signed, aligned, env=env)
        run(bt / "apksigner", "verify", "--verbose", signed)
        run(bt / "zipalign", "-c", "4", signed)
        with zipfile.ZipFile(signed) as apk:
            for mode, data in expected.items():
                assert hashlib.sha256(apk.read("assets/m10m/" + mode + ".u16le")).hexdigest() == data["curve_sha256"]
        os.replace(signed, args.output)
    print(digest(args.output), args.output)


if __name__ == "__main__":
    main()

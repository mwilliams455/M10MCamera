#!/usr/bin/env python3
"""Assemble the complete M10M PhotonCamera Gradle project at a pinned upstream revision."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
FULL = ROOT / "photon/full"
PHOTON = "https://github.com/eszdman/PhotonCamera.git"
REVISION = "4ee108e169496f429c0afa0cc33e57bb6b2ec724"
PACKAGE = Path("com/particlesdevs/photoncamera/m10m")


def sha(data):
    return hashlib.sha256(data).hexdigest()


def run(*args, **kwargs):
    subprocess.run(list(map(str, args)), check=True, **kwargs)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--photon", type=Path, help="Reuse a checkout containing the pinned upstream commit")
    parser.add_argument("--curves", type=Path, default=ROOT / "build/curves")
    args = parser.parse_args()
    output = args.output.resolve()
    if output.exists():
        parser.error("Choose an unused directory for the assembled project")
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as temp:
        work = Path(temp)
        source = args.photon.resolve() if args.photon else work / "upstream"
        if not args.photon:
            run("git", "init", "-q", source)
            run("git", "-C", source, "fetch", "--quiet", "--depth=1", PHOTON, REVISION)
        stage = work / "PhotonCamera"
        stage.mkdir()
        with subprocess.Popen(["git", "-C", str(source), "archive", REVISION], stdout=subprocess.PIPE) as proc:
            run("tar", "-x", "-C", stage, stdin=proc.stdout)
            if proc.wait():
                raise RuntimeError("Cannot read the pinned PhotonCamera revision")
        run("git", "apply", "--check", FULL / "photon.patch", cwd=stage)
        run("git", "apply", FULL / "photon.patch", cwd=stage)
        main = stage / "app/src/main"
        shutil.copytree(FULL / "cpp", main / "cpp/m10m")
        dest = main / "java" / PACKAGE
        dest.mkdir(parents=True)
        for path in [ROOT / "photon/app/src/main/java" / PACKAGE, FULL / "java" / PACKAGE]:
            for f in sorted(path.glob("*.java")):
                shutil.copyfile(f, dest / f.name)
        for name in ["RawCamera.java", "RawFrame.java", "RawLens.java", "ShotWriter.java"]:
            shutil.copyfile(ROOT / "photon/app/src/handset/java" / PACKAGE / name, dest / name)
        android_test = stage / "app/src/test/java" / PACKAGE / "M10MFocusRequestTest.java"
        android_test.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / "tests" / android_test.name, android_test)
        assets = main / "assets/m10m"
        assets.mkdir()
        for name, record in json.loads((ROOT / "research/firmware.json").read_text())["curves"].items():
            data = (args.curves / (name + ".u16le")).read_bytes()
            if sha(data) != record["curve_sha256"]:
                raise ValueError("Wrong firmware curve: " + name)
            (assets / (name + ".u16le")).write_bytes(data)
        headers = main / "cpp/deps"
        headers.mkdir(exist_ok=True)
        for entry in json.loads((FULL / "native-headers.json").read_text()):
            with urllib.request.urlopen(entry["url"], timeout=60) as response:
                data = response.read()
            if len(data) != entry["bytes"] or sha(data) != entry["sha256"]:
                raise ValueError("Wrong upstream native header: " + entry["name"])
            (headers / entry["name"]).write_bytes(data)
        stage.rename(output)
    print("Full PhotonCamera project:", output)


if __name__ == "__main__":
    main()

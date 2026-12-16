# M10M Camera 0.1.0

Version 0.1.0 is the 90,863-byte standalone Android calibration app. It uses its own Camera2 capture screen and shares one upstream PhotonCamera class for still orientation. Version 0.2.0 runs inside the full PhotonCamera app and installs over 0.1.0. [Full PhotonCamera build and capture guide](full/README.md)

The calibration app installs as `com.m10mproject.m10mcam.photon` on Android 10 or later. Its camera menu lists rear Bayer RAW streams and their focal lengths.

## Photograph a comparison

1. Grant camera permission, select the main lens and leave contrast on **Standard**. Include a grey or white subject and a few strong colours in one scene. A grey card and red, green and blue objects work well. Put the grey area under the centre cross and avoid a blown-out white patch.
2. Take one photo in daylight and one with the same objects under a tungsten lamp. Keep the camera position and framing similar. A matching physical M10 Monochrom exposure, when available, lets us measure the target colour response.
3. The phone saves `.jpg` and `.dng` to **DCIM/M10M** and `.json` to **Download/M10M**. Match the files by their shared filename stem. Low and High are available for a visual contrast comparison. The desktop tool can also render all three contrast settings from one saved DNG.

## What a shutter press records

The viewfinder and shutter use the same Camera2 request settings with phone autoexposure and supported continuous autofocus. A shutter press places a fresh tag on the repeating RAW request. The first exposure with that tag whose RAW16 pixels and capture metadata match by sensor timestamp supplies the entire shot. This also handles a dropped frame in a busy preview. Exposure can move between successive frames. Preview samples complete Bayer tiles at a lower spatial resolution. The shutter uses every complete tile inside the active crop.

Each 2 × 2 tile gives one grey pixel. With a 12 MP visible RAW frame, the JPEG is about 3 MP. Equal per-site weights give red and blue 25% each and the two greens 50% together. These are provisional phone weights. The input range uses the physical Leica reference white level of 15000. The firmware curve then maps the result to display grey. The DNG retains the phone's original Bayer data and colour metadata.

The JSON records the selected curve, camera ID, device and lens details, orientation, exposure, crop, black/white level sources and the mean and clipped fraction for each site in the central 64 × 64 RAW patch. The three outputs refer to one exposure. The app publishes them together after all writes succeed.

## Build

Use a Linux SDK with Android platform **35**, Build Tools **35.0.0**, a JDK 17 or newer and Python 3.10 or newer. Run the following from this repository after downloading the M10M firmware. The build checks the three curve hashes and pinned PhotonCamera orientation source, packages the upstream licence and signs with Photon's public development key.

```sh
git clone https://github.com/eszdman/PhotonCamera.git ../PhotonCamera
git -C ../PhotonCamera checkout 4ee108e169496f429c0afa0cc33e57bb6b2ec724
python3 tools/extract_curves.py /path/to/M10-M-5.26.35.51-Customer.FW build/curves
make test
python3 tools/build_handset.py --sdk "$ANDROID_HOME" --photon ../PhotonCamera
adb install -r build/handset/M10M_Camera_0.1.0.apk
```

The verifier reads the saved DNG pixels, recomputes the four centre measurements and renders the same exposure on the desktop. It checks the JPEG dimensions, monochrome output and EXIF orientation and reports the JPEG compression difference on a 0–255 scale. It uses the Python dependencies in `requirements.txt` and the Java classes built by `make host`.

```sh
python3 tools/check_handset_shot.py /path/to/shot.dng /path/to/shot.jpg /path/to/shot.json
```

## Android capture verification

The signed 0.1.0 APK was installed on an Android 11 emulator exposing a rear Camera2 RGGB sensor. The APK pulled back from Android was byte-identical to the delivered file. Each of the three radio selections produced a 1856 × 1392 DNG, a 928 × 696 neutral JPEG and a matching JSON file through the on-screen shutter. All four centre-site means and clipping fractions matched the saved RAW for every shot. JPEG and DNG orientation agreed.

| Contrast | Mean absolute difference from desktop RAW render (0–255) | 99th percentile |
| --- | ---: | ---: |
| Low | 0.3116 | 2 |
| Standard | 0.2742 | 2 |
| High | 0.3050 | 3 |

APK SHA-256 `5a251d1947f6fabc0bd548aa900dd5a0c16c8249104df33050272a7fd54c8efb`. Two clean Android builds produced this digest. Physical Xiaomi calibration remains open.

# M10M Camera 0.1.0

This standalone PhotonCamera port test installs as `com.m10mproject.m10mcam.photon` on Android 10 or later. It uses the shared M10M renderer, PhotonCamera's gravity-based still orientation and an isolated Camera2 capture screen. The rear camera must expose ordinary Bayer RAW. The camera menu lists the available RAW streams and their actual focal lengths. The M9 app's profile selector is a later integration point.

## Photograph a comparison

1. Grant camera permission, select the main lens and leave contrast on **Standard**. Include a grey or white subject and a few strong colours in one scene. A grey card and red, green and blue objects work well. Put the grey area under the centre cross and avoid a blown-out white patch.
2. Take one photo in daylight and one with the same objects under a tungsten lamp. Keep the camera position and framing similar. A matching physical M10 Monochrom exposure, when available, lets us measure the target colour response.
3. The phone saves `.jpg` and `.dng` to **DCIM/M10M** and `.json` to **Download/M10M**. Match the files by their shared filename stem. Low and High are available for a visual contrast comparison. The desktop tool can also render all three contrast settings from one saved DNG.

## What a shutter press records

The viewfinder and shutter each use the same Camera2 request settings with phone autoexposure and supported continuous autofocus. A shutter press tags a single sensor exposure and pairs its RAW16 image with its own capture metadata by sensor timestamp. Exposure can move between successive frames. Preview samples complete Bayer tiles at a lower spatial resolution. The shutter uses every complete tile inside the active crop.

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

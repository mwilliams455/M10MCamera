# M10M on PhotonCamera 0.2.1

M10M is a shooting mode in Photon's camera screen. It uses the same PhotonCamera revision as the full M10-R 1.60 build. Photon opens the selected camera and controls focus and exposure. M10M adds a RAW16 output to that session and uses sensor timestamps to match RAW pixels to the exposure metadata. Both the viewfinder and JPEG use the selected Leica firmware curve. [PhotonCamera source revision](https://github.com/eszdman/PhotonCamera/tree/4ee108e169496f429c0afa0cc33e57bb6b2ec724)

## Take a photo

1. Install the APK on Android 10 or later and open **M10M Camera**. It upgrades 0.2.0 or the 0.1.0 calibration app in place and installs alongside the M9 camera. On first launch, follow Photon's permission prompts and select **Use this folder** when Android opens **DCIM**.
2. Select **M10M** in Photon's shooting-mode strip. Select a rear lens that exposes Bayer RAW. Tap **Contrast** in the viewfinder to choose **Low**, **Standard** or **High**.
3. Use the ordinary Photon shutter. The JPEG and source DNG appear in **DCIM/M10M**. **Download/M10M** holds a JSON file with the same filename stem, lens, exposure, selected curve and measurements.

To view the shots in Photon's gallery, select **M10M** under **Gallery Folders** after the first capture. The camera-screen thumbnail currently searches Photon's standard camera directories and can show an older picture.

The current phone conversion averages one 2 × 2 Bayer tile per output pixel. A 12 MP visible RAW frame therefore yields about a 3 MP JPEG. The Bayer DNG retains full sensor resolution. Matching the Xiaomi 15 Ultra's response to coloured subjects with that of a physical M10 Monochrom requires paired captures. The profile selector in the separate M9 camera app is a later integration.

## Build from source

Use Python 3.10 or newer, JDK 17, the Android SDK with platform 36 and Build Tools 35.0.0, NDK 27.0.12077973 and CMake 3.22.1. Run from the M10MCamera repository root. Gradle and the Android plugins use the upstream project's pinned versions.

```sh
python3 -m pip install -r requirements.txt
python3 tools/extract_curves.py /path/to/M10-M-5.26.35.51-Customer.FW build/curves
make test
python3 tools/prepare_full_photon.py build/PhotonCamera
(cd build/PhotonCamera && bash gradlew :app:assembleDebug)
apk=build/PhotonCamera/app/build/outputs/apk/debug/M10M_PhotonCamera_0.2.1-debug.apk
python3 tools/verify_photon_apk.py "$apk" --build-tools "$ANDROID_HOME/build-tools/35.0.0"
adb install -r "$apk"
```

The preparation script can also take `--photon /path/to/PhotonCamera` to read the pinned commit from a local checkout. It applies the host patch to the entire upstream source tree, adds the M10M renderer and verifies the hashes of all three firmware curves and four native dependency headers. The build signs with the Photon development certificate used for 0.1.0.

The APK verifier checks the Android package, launcher, version, signature, ZIP alignment, DEX class definitions, native libraries, shaders, models and packed firmware curves. To compare one phone JPEG with a desktop render from the same exposure, run the following.

```sh
python3 tools/check_handset_shot.py /path/to/shot.dng /path/to/shot.jpg /path/to/shot.json
```

## 0.2.1 Xiaomi 15 Ultra viewfinder fix

In a previously recorded Xiaomi 15 Ultra 1× capture from the M10-R app, camera ID 2 delivered a 4096 × 3072 RGGB frame in default pixel mode. Its capture result set `rawBinningFactorUsed` to true and its characteristics supplied no binning factor. The 0.2.0 reader raised the error shown in the handset screenshot when replayed with those inputs. A check of the actual DNG pixels found a better fit to regular Bayer than to Quad Bayer in 99.76% of 5,888 unclipped, colour-varying 16 × 16 regions.

M10M now adds both RAW and processed preview targets to each tagged request and uses default pixel mode. For that combination Camera2 specifies a regular Bayer stream. The viewfinder and shutter use the timestamp-matched RAW. The saved JSON records the layout decision, requested and reported pixel modes, reported binning flag and static factor. RAW-only and maximum-resolution frames still need independent evidence of a regular layout. [Camera2 stream layout specification](https://developer.android.com/reference/android/hardware/camera2/CameraMetadata#REQUEST_AVAILABLE_CAPABILITIES_REMOSAIC_REPROCESSING)

Replaying those Xiaomi pixels and metadata through the updated Android frame reader on the host produced a 512 × 384 preview and a 2048 × 1536 still for Low, Standard and High. Every output pixel matched an independent evaluation of its RAW samples and the selected firmware curve. The same test passed with a synthetic 2 × 2 static binning factor. This replay covers a saved exposure. Live M10M operation on the physical Xiaomi still needs confirmation.

The signed version-code 3 APK is **86,656,613 bytes**, with SHA-256 `743ab7b44687372be26b2349fa22285350edc83772561b8c70376ce909eea225`. An Android 11 emulator accepted the in-place upgrade from 0.2.0, retained the Low contrast selection and displayed a live monochrome preview. The shutter saved a 1856 × 1392 DNG, a 928 × 696 JPEG and the matching JSON. All four RAW site measurements agreed with the DNG. Mean absolute JPEG difference from the desktop render was 0.0926 grey levels on a 0–255 scale. The Contrast control is now centred at the bottom of the viewfinder, clear of the right-hand lens selector.

## 0.2.0 emulator reference

The packaged 0.2.0 APK is **86,656,605 bytes**. SHA-256 is `875b60b78d293d9be0c916fed7640e0aa7015bf350ee0f41cd85dc66b0cf6157`. The verifier found 1,050 Photon classes, 209 shader assets and four model assets. It checked native camera and processing libraries for arm64-v8a, armeabi-v7a and x86_64. The launcher is Photon's `SplashActivity`. The package ID and signing certificate match 0.1.0.

On an Android 11 emulator advertising a rear RGGB camera, Android accepted an in-place upgrade from version code 1 to 2. The installed APK matched the digest above. The live RAW viewfinder displayed a neutral image. For each contrast setting, Photon's on-screen shutter saved a 1856 × 1392 source DNG, a 928 × 696 neutral JPEG and matching exposure measurements. The four central RAW measurements and the JPEG/DNG orientation agreed in all three captures.

| Contrast | Mean absolute JPEG difference from a desktop render of the same DNG (0–255) | 99th percentile |
| --- | ---: | ---: |
| Low | 0.0891 | 1 |
| Standard | 0.0779 | 1 |
| High | 0.0156 | 1 |

These checks establish agreement between the Android and desktop renderers. The Xiaomi 15 Ultra still needs a physical comparison with the Leica.

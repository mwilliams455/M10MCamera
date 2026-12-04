# M10M on PhotonCamera 0.2.4

M10M is a shooting mode in Photon's camera screen. It uses the same PhotonCamera revision as the full M10-R 1.60 build. Photon opens the selected camera and controls focus and exposure. M10M adds a RAW16 output to that session and uses sensor timestamps to match RAW pixels to the exposure metadata. Both the viewfinder and JPEG use the selected Leica firmware curve. [PhotonCamera source revision](https://github.com/eszdman/PhotonCamera/tree/4ee108e169496f429c0afa0cc33e57bb6b2ec724)

## Take a photo

1. Install the APK on Android 10 or later and open **M10M Camera**. It uses the same package and signing certificate as 0.2.3 and installs alongside the M9 camera. On first launch, follow Photon's permission prompts and select **Use this folder** when Android opens **DCIM**.
2. Select **M10M** in Photon's shooting-mode strip. Select a rear lens that exposes Bayer RAW. Tap **Contrast** in the viewfinder to choose **Low**, **Standard** or **High**.
3. Use the ordinary Photon shutter. The JPEG and source DNG appear in **DCIM/M10M**. **Download/M10M** holds a JSON file with the same filename stem, lens, exposure, selected curve and measurements.

To view the shots in Photon's gallery, select **M10M** under **Gallery Folders** after the first capture. The camera-screen thumbnail currently searches Photon's standard camera directories and can show an older picture.

The JPEG uses the visible RAW crop at one output pixel per sensor position. The conversion subtracts each site's black level, bilinearly reconstructs the missing colours and mixes linear RGB at 25%, 50% and 25% before applying the Leica curve. These weights are provisional. Calibrating how coloured subjects translate to grey on a physical M10 Monochrom requires paired captures. The source DNG retains the received sensor dimensions.

## Build from source

Use Python 3.10 or newer, JDK 17, the Android SDK with platform 36 and Build Tools 35.0.0, NDK 27.0.12077973 and CMake 3.22.1. Run from the M10MCamera repository root. Gradle and the Android plugins use the upstream project's pinned versions.

```sh
python3 -m pip install -r requirements.txt
python3 tools/extract_curves.py /path/to/M10-M-5.26.35.51-Customer.FW build/curves
make test
python3 tools/prepare_full_photon.py build/PhotonCamera
(cd build/PhotonCamera && bash gradlew :app:assembleDebug)
apk=build/PhotonCamera/app/build/outputs/apk/debug/M10M_PhotonCamera_0.2.4-debug.apk
python3 tools/verify_photon_apk.py "$apk" --build-tools "$ANDROID_HOME/build-tools/35.0.0"
adb install -r "$apk"
```

The preparation script can also take `--photon /path/to/PhotonCamera` to read the pinned commit from a local checkout. It applies the host patch to the entire upstream source tree, adds the M10M renderer and verifies the hashes of all three firmware curves and four native dependency headers. The build signs with the Photon development certificate used for 0.1.0.

The APK verifier checks the Android package, launcher, version, signature, ZIP alignment, DEX class definitions, native libraries, shaders, models and packed firmware curves. To compare one phone JPEG with a desktop render from the same exposure, run the following.

```sh
python3 tools/check_handset_shot.py /path/to/shot.dng /path/to/shot.jpg /path/to/shot.json
```

## 0.2.4 tap to focus

In the 0.2.3 phone recording, the focus circle appeared over the foreground subject and the RAW scene froze. In a patch of the doorway away from the circle, there were 29 visible updates between 3.5 and 4.5 seconds. From 5.5 to 9.5 seconds there were none at the same threshold. The camera controls continued to respond. Measuring physical lens travel requires camera metadata.

Photon used the Camera2 request tag for each tap's autofocus acknowledgements. Replacing M10M's tag also removed the stream identity needed to pair RAW pixels with exposure metadata. Version 0.2.4 gives each submitted request an immutable record of the active stream, shutter and tap. Later taps preserve a pending shot. Earlier frames keep their original tap identity. Tap and shutter changes run on the camera handler.

The focus circle uses the viewfinder's on-screen origin. The metering point uses the inverse of the transform that draws the RAW, including its fitted size and rotation. Where the camera supplies them, the shot JSON records the requested and reported AF regions as x, y, width, height and weight, along with AF mode, AF state and lens focus distance in dioptres.

The request regression exercises Photon's single-tag builder with cancellation, repeating preview, autofocus start, shutter, re-tap and a second shot. It checks both RAW delivery and autofocus identity for each previously built request, including a late result from a replaced stream. The 20 existing Photon tap geometry and autofocus tests also passed. The signed 0.2.4 APK has version code 6 and SHA-256 `f8363a588286413fb336479713090bc14f65e463da8dc526a952c34121236c00`.

### Xiaomi 15 Ultra field result and renderer reference

On 3 December 2026 the handset recorded a single Standard exposure at 1× in 0.2.4. The RAW and JPEG were both 4096 × 3072. Immediately before the shutter the app measured 30.07 matched RAW frames/s and 29.77 delivered preview frames/s. The recording shows the scene continued to move through three taps and the shutter press. On the saved exposure, Camera2 reported a focus lock and returned the same 376 × 376 focus region that Photon requested. Its centre aligned with the final tap in the recording. All three taps were on a subject at roughly the same distance.

For comparisons during M9 integration, a separate 1× Xiaomi reference DNG has SHA-256 `afbc73f7714fd0d69d6632d240054bd5efa6ba087602c99c425895167c971785`. The visible RGGB plane has a black level of 64 and a white level of 1023 at all four sites. The 0.2.4 host renderer reproduced all six earlier pixel hashes. To compare a port, hash the row-major 8-bit grey samples from `render_full_bayer` before rotation and JPEG encoding. Use step 4 for the preview and step 1 for the still.

| Contrast | 1024 × 768 preview SHA-256 | 4096 × 3072 still SHA-256 |
| --- | --- | --- |
| Low | `1a63a1e98a1e3614a00487142c25dcf2c14e367747389eca465662f1c8cc29f9` | `b21420be5997df3a1a2b4c38b18189aa99c8e65a4d206444420626b6164e36da` |
| Standard | `e57f6a0610497981c51d8b250f79d5819d8819e3ea4c5f642a4f13d3d9d1c70a` | `57fb1a4174ed0a857a54a22ef310e3f9e7bb784fb684fb620ed36473a4ff6fd3` |
| High | `1a0d951146ba49807425456031bde46640ae28d28ace5ff127fcf4a2967412df` | `9fe0de13d9b9229f319248d6ab780c680d3a2a8c8097cc5732c4684f63ce5a5f` |

## 0.2.3 viewfinder speckle

In the 0.2.2 phone recording, the viewfinder updated about 30 times between 3 and 4 seconds. Fine detail on the carpet looked coarse even as the camera held still. At 1× the preview picked one reconstructed position in each 7 × 7 RAW area, then enlarged the resulting 586 × 439 image to fill the viewfinder. This sampling can turn small variations in the RAW into prominent moving speckles. The M9, Monochrom and M10-R apps draw their live views with GPU shaders on the camera preview texture. M10M builds its live image directly from the sensor buffer. [M9 camera texture measurements](https://github.com/mwilliams455/M9Camera_refresh/blob/1a341efe165565da6f33ab59543655740cabf886/docs/notes/M9_LIVEGL2F_FINDINGS.md) · [Monochrom preview integration](https://github.com/mwilliams455/M9Camera_refresh/tree/1a341efe165565da6f33ab59543655740cabf886/patches/monomerge1a) · [M10-R preview shader](https://github.com/mwilliams455/M10rCamera/blob/c4230e7a33fa7317bbf77ccf95c1d55c92739863/checkpoints/colourcache3h/overlay/app/src/main/assets/shaders/preview/main_fs.glsl)

The new viewfinder uses every sensor site. It normalises each Bayer tile using the four site levels, applies the chosen Leica curve locally, and area-averages the resulting grey values. Partial tiles and partial output areas are weighted at the crop edges. On the 4096 × 3072 Xiaomi 15 Ultra 1× stream, each preview pixel covers a 4 × 4 area and the preview is 1024 × 768.

On a recorded 15 Ultra RAW with Standard contrast, 97.7% of the 1024 × 768 preview pixels were within one grey level of the full still averaged to the same size (0–255). At a fixed 7 × 7 reduction, the mean absolute error against that reference dropped from 2.30 to 0.19 grey levels. The full-resolution output matched 0.2.2 at every pixel for Low, Standard and High. Across 80 runs on the build host, the 1024 × 768 preview kernel took 9.9 ms at the median and 12.5 ms at the 95th percentile. Physical frame delivery includes the camera, display and app work outside that kernel.

The signed version-code 5 APK is **87,492,417 bytes**, with SHA-256 `411aa798684f9e3b4de5772678863d07c657114ce9985cbfca276cd79311e1c1`. An Android 11 emulator accepted the in-place upgrade and displayed the live RAW viewfinder. On a phone, the shot JSON reports `matchedRawFps` for incoming sensor data and `previewDeliveredFps` for the images that reached the UI before the shutter tap.

## 0.2.2 full-resolution JPEG and viewfinder cadence

The 0.2.1 portrait sample measured 1536 × 2048 (3.15 MP). Between 9 and 20 seconds of the accompanying recording, the central scene changed 82 times, about 7.45 updates per second. The 120 ms preview gate limited even a 30 fps input to roughly one accepted frame in four. The 0.2.2 preview accepts the next matched RAW as soon as the previous preview has reached the UI. A worker writes directly into a reusable bitmap. A separate display bitmap keeps worker writes away from the image being drawn.

On a recorded 4096 × 3072 Xiaomi 15 Ultra 1× RAW, the desktop and Android builds share the full-resolution Bayer kernel. In the desktop replay, all 257,254 samples in the 586 × 439 preview matched the corresponding pixels in the full render at all three contrast settings. Across 160 runs on the build host, the preview kernel took 2.49 ms at the median and 2.74 ms at the 95th percentile. These timings cover the kernel alone. For handset cadence, the capture JSON reports `matchedRawFps` and `previewDeliveredFps`, each measured over the most recent 32 frames or fewer before the shutter tap.

The signed version-code 4 APK is **87,492,417 bytes**, with SHA-256 `c0212972d7b9e227c440e00dbe67286843db0c04226178f48e7ef665e0052fa8`. An Android 11 emulator accepted the upgrade, displayed the live RAW viewfinder and saved a Standard shutter capture. Both its DNG and JPEG measured 1856 × 1392, the emulator's visible sensor size. All four RAW patch measurements matched.

In a separate Android replay, the installed app's native renderer processed the recorded Xiaomi sensor buffer. Android encoded and reopened a **4096 × 3072** Standard JPEG. The full image before JPEG encoding and the sampled preview each matched the desktop output byte for byte. Live frame delivery on a physical Xiaomi still needs a new recording or capture JSON.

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

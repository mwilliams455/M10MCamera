# Lens fall-off on the M10 Monochrom with the 28 mm Summicron

Across four physical Leica DNG/JPEG pairs, the Standard curve alone reproduces the camera JPEG's corner brightness within **0.23–0.42 grey levels** on average, on a 0–255 scale. Applying any of the five full-frame shading tables to the saved DNG before Standard makes all four matches worse. This establishes how to develop these Leica files. The amount of optical fall-off in a finished picture needs an evenly illuminated subject. [Replay results](lens-shading-28mm.json) · [Original camera samples](https://www.photographyblog.com/reviews/leica_m10_monochrom_review)

## What the body compensates

Leica documents lens-dependent compensation for wide-angle edge darkening. The supplied 5.26.35.51 firmware links the master entry `Summicron-M 1:2/28 ASPH.` to the display label `28 f/2 ASPH. 11604` and section 26, `M-2,0_28_ASPH_VIGF_28mm_SHDfile.shb`. Leica lists 11604 as the order number for the original lens. The four DNGs identify the lens by name. That EXIF model string alone cannot establish the sample lens's vintage. [Leica instructions, p. 38](https://leica-camera.com/sites/default/files/pm-74236-Leica-M10-Monochrom_Instructions_en.pdf#page=38) · [Leica lens list](https://leica-camera.com/sites/default/files/2021-08/6BIT_CODING_LIST_April2015_EN.pdf)

| Aperture code | Nominal f-number at threshold | Centre coefficient | Corner coefficient | Corner lift relative to centre |
| ---: | ---: | ---: | ---: | ---: |
| 640 | 2.38 | 8192 | 11485 | +0.487 stop |
| 768 | 2.83 | 8192 | 11152 | +0.445 stop |
| 896 | 3.36 | 8192 | 10843 | +0.404 stop |
| 1024 | 4.00 | 8192 | 10569 | +0.368 stop |
| 1152 | 4.76 | 8192 | 10328 | +0.334 stop |

Each aperture record contains three identical 63 × 43 grids, symmetric left-to-right and top-to-bottom. Each has one 28 mm focal-length entry, focus-position code 200 and soft factor 1.0. The nominal f-numbers interpret the codes as APEX aperture values in units of 1/256 EV, giving `2^(code/512)`. In the image processor, the search at `0x420EB262` advances past thresholds below its input and has a separate end-of-range branch. The loader is identified at `0x420F18FE`. The replay tests every stored map independently of the body's per-exposure selection. [Firmware trace](../tools/trace_gamma.py) · [Coefficients and section hash](lens-shading-28mm.json)

Leica's period optical data gives a separate measurement of the lens. At a 20 mm image height, measured radially from the centre, the published graph shows approximately **24% of centre illumination at f/2, 33% at f/2.8 and 44% at f/5.6**. At f/2.8 that is about **1.6 stops** of optical fall-off at that point. The firmware's +0.445 stop is a correction at the extreme corner of its grid. The optical chart and a digital correction record alone cannot determine what an M10M DNG retains. [Leica lens data, vignetting graph, p. 4](https://www.summilux.net/m_system/images/Summicron28Asph.pdf#page=4)

## What survives into the camera JPEG

These same-exposure pairs were photographed on body firmware **2.12.8.0** with Standard contrast. Each entry below is the mean absolute difference from the camera JPEG in the four corner regions. The weakest and strongest columns apply the stored table to linear Leica DNG samples before the Standard curve. The last column divides by the weakest map to test added darkening.

| DNG / JPEG | Reported aperture | Exposure | Standard alone | Weakest lift | Strongest lift | Invert weakest |
| --- | --- | --- | ---: | ---: | ---: | ---: |
| 01 / 04 | f/2.8 | 1/12 s, ISO 3200 | 0.32 | 7.67 | 11.86 | 6.41 |
| 02 / 16 | f/4 | 1/500 s, ISO 160 | 0.23 | 7.95 | 12.04 | 7.94 |
| 03 / 18 | f/5.6 | 1/2000 s, ISO 160 | 0.42 | 2.94 | 4.40 | 1.91 |
| 16 / 33 | f-number absent, aperture value 4 EV (≈ f/4) | 27 s, ISO 160 | 0.31 | 13.51 | 20.27 | 15.01 |

For the f/2.8 shot, applying specifically the f/2.83 table raises corner error from **0.32 to 10.53**. Each trial uses the same 7840 × 5184 JPEG window at RAW offset (2, 2). The corner average covers 1,536 blocks of 32 × 32 pixels whose centres fall in the outer 10% on both axes. The hypothetical correction uses bilinear interpolation across the visible RAW extent and the coefficient ratio to the centre. All four Standard-only whole-image results independently reproduce the existing Java renderer measurements. [Full per-map results](lens-shading-28mm.json) · [Earlier Java comparison](pair-results.json)

None of the four DNGs carries an OpcodeList1, 2 or 3 in its RAW or preview image directories. The pair results constrain additional processing between the saved DNG and JPEG. Processing before DNG storage and residual shading shared by both files remain compatible with the observations. The EXIF apertures are estimates, and the scenes have unknown illumination across the frame. [DNG rendering audit](m10m-device-and-dng.md) · [Leica instructions, p. 38](https://leica-camera.com/sites/default/files/pm-74236-Leica-M10-Monochrom_Instructions_en.pdf#page=38)

## What this means for the Xiaomi 15 Ultra port

The project's earlier **15 Ultra 1×** reference, captured through the M10-R app, contains four 17 × 13 DNG gain maps, one per RGGB position. The centre nodes range from **1.001× to 1.004×**. The sixteen corner nodes range from **4.35× to 4.75×**. These are the corrections requested by that particular file. Android can already apply part of its shading correction to RAW and report the remainder in the map. The 0.2.4 M10M renderer takes the RAW samples, black and white levels and Bayer layout as input. The original M10M handset pair below shows exactly how much of its recorded correction reached the saved JPEG. [Pinned phone reference](../photon/full/README.md#024-tap-to-focus) · [M10M renderer input](../photon/full/cpp/bayer_luma.h) · [Android RAW shading metadata](https://developer.android.com/reference/android/hardware/camera2/CameraCharacteristics#SENSOR_INFO_LENS_SHADING_APPLIED)

### Earlier 1× reference from the M10-R app

The 0.2.4 desktop renderer processed the same 4096 × 3072 Xiaomi RAW twice. The second render applied the four gain maps from that DNG, once each, after black subtraction and before combining the Bayer sites into monochrome. Both used Standard contrast, the same native reconstruction and the original exposure. The source was captured by the M10-R app at 1×, 8.72 mm, f/1.63, ISO 100 and 37.18 ms. [Replay code](../tools/replay_phone_shading.py) · [Measurements and image hashes](phone-shading-replay.json)

| Region as the portrait is displayed | Linear change | Current still mean | With phone map | Change in preview mean |
| --- | ---: | ---: | ---: | ---: |
| Centre | +0.08 stop | 30.6 | 32.0 | +1.4 |
| Upper left | +1.85 stops | 20.4 | 58.7 | +38.4 |
| Upper right | +1.87 stops | 27.0 | 78.6 | +51.7 |
| Lower left | +1.81 stops | 3.3 | 13.8 | +10.4 |
| Lower right | +1.84 stops | 1.6 | 6.6 | +5.1 |
| Whole frame | +0.84 stop | 30.1 | 47.1 | +17.0 |

Still and preview values use the 0–255 rendered scale. Each corner covers approximately the outer 10% on both axes. The central patch covers 20% on both axes. Linear change is the ratio of the two mean black-subtracted signals, expressed in stops before limiting to display white. Each region uses the same sensor sites in both trials. The table follows the upright photograph. The JSON keeps native sensor coordinates and records EXIF orientation 6.

For the control, the uncompressed TIFF samples and LibRaw's visible input matched byte-for-byte. Re-encoding the same signal with unit gain reproduced every pixel of the current preview and still, including the independently recorded 0.2.4 hashes. The measured gain uses bilinear interpolation at pixel centres with the DNG's own origins, spacing and Bayer offsets. A synthetic uniform field under four different known shading gradients also recovers its input level within source quantisation. [Adobe DNG SDK interpolation](https://android.googlesource.com/platform/external/dng_sdk/+/refs/heads/android14-prebuilt-test/source/dng_gain_map.cpp) · [Flat-field test](../tests/test_phone_shading_replay.py)

The gain lifted **1,921 of 12,582,912** sensor sites from below the phone's white level to above it. Their linear values are counted before the replay limits them for the native display renderer. An editable monochrome DNG can reserve headroom for those values. If the four phone maps have already been applied to its pixels, the writer should record that conversion and omit the consumed Bayer correction instructions. The original Bayer DNG remains the record of what the handset measured.

### Verified M10M 0.2.4 handset pair

The 15 Ultra saved an original DNG, JPEG and measurement JSON from one shutter press at 1×, 8.72 mm, f/1.63, ISO 3204 and 1/50 s. Both images contain 4096 × 3072 pixels (12.58 MP), rotated to portrait by EXIF orientation 6. The measured means and clipped fractions at all four Bayer sites in the centre 64 × 64 tile agree with the DNG. Its four 17 × 13 gain maps have centre nodes of 1.001–1.008× and corner nodes of 2.50–2.65×. [Handset measurements, map values and file hashes](phone-shading-handset-pair.json)

**The saved JPEG matches the Standard render with the recorded maps left unapplied.** Encoding that render with the phone JPEG's quantisation tables and chroma subsampling reproduced all 12,582,912 decoded pixels and all 4,246,232 bytes from the first JPEG scan marker through the end of the file. Applying each map once on the same RAW produced an average difference of 21.41 grey levels from the saved JPEG after matching compression. Both trials used the original exposure. The file headers were excluded from the scan comparison. [JPEG replay](../tools/replay_phone_shading.py) · [Numerical comparison](phone-shading-handset-pair.json)

| Region in the upright photo | Linear lift from the map | Current still mean, 0–255 | With map, 0–255 |
| --- | ---: | ---: | ---: |
| Centre | +0.04 stop | 96.9 | 98.5 |
| Upper left | +1.11 stops | 72.0 | 130.5 |
| Upper right | +1.12 stops | 68.9 | 125.8 |
| Lower left | +1.10 stops | 92.8 | 155.9 |
| Lower right | +1.14 stops | 8.5 | 17.6 |

The regions and units match the earlier replay. This exposure's four corner regions gain 1.10–1.14 stops. The earlier ISO 100 frame gained 1.81–1.87 stops. Use the map delivered with each capture when comparing source-corrected images. These two exposures cannot isolate the cause of the difference between their maps. The native preview renderer gives a similar change on this RAW. An actual display recording would be needed to measure the on-screen result.

Photon's non-video repeating request asks Camera2 for lens-shading statistics. M10M takes its shutter frame from that request. The DNG writer receives the matched capture result, while the JPEG renderer receives the RAW buffer and black and white levels. The four maps in this DNG verify that the writer recorded the per-site gains for this shot. [Photon request](https://github.com/eszdman/PhotonCamera/blob/4ee108e169496f429c0afa0cc33e57bb6b2ec724/app/src/main/java/com/particlesdevs/photoncamera/capture/CaptureController.java#L2948-L2958) · [M10M shutter path](../photon/full/photon.patch) · [M10M writer](../photon/app/src/handset/java/com/particlesdevs/photoncamera/m10m/ShotWriter.java) · [Android DNG writer](https://android.googlesource.com/platform/frameworks/base/+/HEAD/core/jni/android_hardware_camera2_DngCreator.cpp)

### Physical Leica reference

The public references checked still leave the finished M10M corner-to-centre ratio open. Photography Blog provides genuine Leica DNGs and paired JPEGs of ordinary scenes. LensTip published a controlled 28 mm Summicron vignetting test in 2010 using the M9 as its test body. Lensfun's Summicron-M 1:2/28 ASPH. entry lists distortion and lateral chromatic aberration calibration only. None supplies a uniform field recorded with this lens on an M10 Monochrom. [Camera samples](https://www.photographyblog.com/reviews/leica_m10_monochrom_review) · [LensTip test body](https://www.lenstip.com/233.4-Lens_review-Leica_Summicron-M_28_mm_f_2.0_Asph_Image_resolution.html) · [LensTip vignetting](https://www.lenstip.com/233.8-Lens_review-Leica_Summicron-M_28_mm_f_2.0_Asph_Vignetting.html) · [Lensfun lens list](https://lensfun.github.io/lenslist/)

**Next measurement.** Record the M10 Monochrom and the 15 Ultra 1× separately against a uniformly lit target. Each can use a different session and shutter speed because the measurement normalises each frame to its own centre. For the Leica, use the unfiltered 28 mm lens at marked f/2, f/2.8, f/4 and f/5.6. Record the ring setting, focus distance and lens identification. Use manual exposure, keep the centre unclipped and save DNG and Large Standard JPEG together. For the phone, lock exposure and record the RAW shading flag and map if available. Measure linear centre-to-edge loss as `log2((centre − black) / (edge − black))` at corresponding positions in an agreed output crop. On the phone, compare the measurements before and after its declared gain map. This yields the residual shading to match in a rendered preview, JPEG and editable monochrome DNG.

## Reproduce the replay

Use the Python dependencies in the repository and the four hash-pinned originals in one directory. Both scripts accept the original update or its verified decoded image. The optional phone argument adds the stored gain-map values to the JSON. The instruction trace also requires `capstone>=5,<6`. [Reference filenames and hashes](reference-pairs.json) · [Download and verification procedure](README.md#physical-camera-comparison)

```sh
python3 tools/audit_lens_shading.py /path/to/M10-M-5.26.35.51-Customer.FW /path/to/reference-pairs --phone-dng /path/to/phone.dng
python3 tools/trace_gamma.py /path/to/M10-M-5.26.35.51-Customer.FW --stage shading
```

To replay the 15 Ultra render, build the host renderer and extract the firmware curves as described in the project README. The optional render directory receives two full-size, orientation-correct PNGs. [Host setup](../README.md#render-a-dng)

```sh
python3 tools/replay_phone_shading.py /path/to/phone.dng --render-dir build/shading-comparison
```

For an original M10M handset triplet, place the same-stem lowercase `.dng`, `.jpg` and `.json` together. This command uses the contrast recorded at capture and compares each trial with the saved JPEG.

```sh
python3 tools/replay_phone_shading.py /path/to/M10M_capture.dng --handset-pair --render-dir build/handset-shading
```

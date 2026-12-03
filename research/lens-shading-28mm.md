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

The project's existing **15 Ultra 1×** reference, captured through the M10-R app, contains four 17 × 13 DNG gain maps, one per RGGB position. The centre nodes range from **1.001× to 1.004×**. The sixteen corner nodes range from **4.35× to 4.75×**. These are the corrections requested by that particular file. Android can already apply part of its shading correction to RAW and report the remainder in the map. The 0.2.4 M10M renderer takes the RAW samples, black and white levels and Bayer layout as input. It has no per-site gain-map input. A RAW editor following the DNG instructions can therefore develop different edge brightness from an app JPEG. A paired native M10M phone capture is still needed to establish the size of that difference. [Pinned phone reference](../photon/full/README.md#024-tap-to-focus) · [M10M renderer input](../photon/full/cpp/bayer_luma.h) · [Android RAW shading metadata](https://developer.android.com/reference/android/hardware/camera2/CameraCharacteristics#SENSOR_INFO_LENS_SHADING_APPLIED)

**Next measurement.** Photograph an evenly illuminated, filter-free flat field with the M10 Monochrom and this 28 mm lens at marked f/2, f/2.8, f/4 and f/5.6. Record the ring setting, focus distance and lens identification. Use manual exposure, keep the centre unclipped and save DNG and Large Standard JPEG together. Repeat on the 15 Ultra 1× M10M path, keeping its metering fixed. Record the phone's RAW shading flag and map if available. Measure the linear centre-to-edge loss as `log2((centre − black) / (edge − black))` at corresponding positions in an agreed output crop. On the phone, compare the Bayer measurements before and after its declared gain map. This yields the residual shading to match in a rendered phone preview, JPEG and editable monochrome DNG.

## Reproduce the replay

Use the Python dependencies in the repository and the four hash-pinned originals in one directory. Both scripts accept the original update or its verified decoded image. The optional phone argument adds the stored gain-map values to the JSON. The instruction trace also requires `capstone>=5,<6`. [Reference filenames and hashes](reference-pairs.json) · [Download and verification procedure](README.md#physical-camera-comparison)

```sh
python3 tools/audit_lens_shading.py /path/to/M10-M-5.26.35.51-Customer.FW /path/to/reference-pairs --phone-dng /path/to/phone.dng
python3 tools/trace_gamma.py /path/to/M10-M-5.26.35.51-Customer.FW --stage shading
```

# M10 Monochrom rendering evidence

The device and DNG study connects these firmware records to the physical camera's controls, its embedded preview and the RAW values available to an editor. It includes the toning-register trace and the camera-to-camera calibration work still needed. [Device features, curves and editable DNG research](m10m-device-and-dng.md)

## What the firmware selects

The supplied M10-M 5.26.35.51 update and Leica's downloadable copy have SHA-256 `ddff1ae142e74b45a539dc689d1ae0ddf930448747d7314223c05559d6553efd`. Both the existing M10-R unpacker and this project's decoder produced the same 130,998,114-byte image from the eight COMP chunks. Its directory contains 108 sections. Section 80, `IMG Calibration Data/data/calib/B2Y.bin`, contains 142 calibration records. The extractor resolves the contrast keys by name. [Firmware hashes and record offsets](firmware.json) · [M10-R decoder used for cross-checking](https://github.com/mwilliams455/M10rCamera/blob/c4230e7a33fa7317bbf77ccf95c1d55c92739863/tools/m10r_unpack.py)

| M10M menu | Firmware key | Increment / anchor record indices | First input reaching 14-bit white |
| --- | --- | --- | ---: |
| Low | `_CONTRAST:LOW` | 11 / 12 | 13,869 |
| Standard | `_CONTRAST:MEDIUM` | 13 / 14 | 12,399 |
| High | `_CONTRAST:HIGH` | 15 / 16 | 8,331 |

These input numbers are coordinates within the camera's gamma table. High reaches white earliest and deepens the shadows. The camera manual lists Standard as the default and documents independent sharpness and toning controls. [Leica instructions, pp. 60–61](https://leica-camera.com/sites/default/files/pm-74236-Leica-M10-Monochrom_Instructions_en.pdf#page=61)

The M10-R 30.22.23.34 reference uses a single differential-gamma pair and separate contrast gain banks. The M10M calibration has zero records for those gain-bank IDs, `0x19` and `0x1A`, and the first two tone-control words are zero. Its differential-gamma selector loads IDs `0x0B`, `0x1C` and `0x1D` using the contrast key. This explains why substituting the M10-R curves would change the result. [M10-R calibration evidence](https://github.com/mwilliams455/M10rCamera/blob/c4230e7a33fa7317bbf77ccf95c1d55c92739863/checkpoints/contrast4b/contrast_assets/manifest.json)

### Image processor trace

Addresses are virtual addresses in the M10M IMG-System. Section offset 4 maps to `0x42000000`.

| Function or instruction | Observation |
| --- | --- |
| `0x42150E1A`, `0x42150E26`, `0x42150E32` | These writers copy the Low, Medium and High key strings to the selector's field at +0x6C. |
| `0x42153980` | The gamma selector copies the key and looks up the control, increment and anchor records. |
| `0x420D16C0` | The control words set bits 24 and 25 of the gamma control register. The shared control record contains `[1, 1]`. |
| `0x420D1720` | The upload copies 0x8000 bytes of increments to `0x20A40000`. |
| `0x420D1768` | The upload copies 0x1000 bytes of anchors to `0x20A68000`. |

Each expanded table has 32,768 entries. For input `x`, take the 16-bit anchor for group `x >> 4`, then add the stored increments through position `x & 15` inclusive. Position zero always holds a zero increment. All three tables are nondecreasing and range from 0 to 16,383. The stored M10M increments matter within a group. Replacing them with linear interpolation between adjacent anchors discards information.

To reproduce the instruction trace locally, install `capstone>=5,<6` and run `python3 tools/trace_gamma.py /path/to/M10-M-5.26.35.51-Customer.FW`. The extract and trace commands also accept the checksum-verified decoded image. Generated LUTs and camera firmware stay local to the build.

### JPEG sharpness

The B2Y directory also has combined sharpness and ISO keys. In still mode (`_B2YMODE:STILL_SHARPNESS`), record type `0x10` selects three different payloads for Low, Medium and High at each of the 33 listed ISO values from 100 to 200,000. At ISO 160, for example, the indices are 93, 100 and 107. Record type `0x0F` also changes with sharpness. In normal live view (`SLIVE`), those two record types select identical payloads across the three sharpness settings at each ISO. The next firmware question is how the image processor applies these records to pixel detail. The phone currently exposes contrast.

## Physical-camera comparison

The four pairs below are original DNGs and matching out-of-camera JPEGs from Photography Blog. Each pair matches on camera model, firmware, capture time, shutter and ISO. Both files report Normal EXIF contrast. All JPEGs are 7840 × 5184 and all DNGs are single-channel 7872 × 5208 images with black level 0 and reported white level 15,000. The gallery numbers the RAW and JPEG sequences independently. [Sample gallery](https://www.photographyblog.com/reviews/leica_m10_monochrom_review) · [Original file hashes](reference-pairs.json)

The host passed the original linear sample codes to the PhotonCamera Java class, applied the Standard table and rounded its output to 8 bits. The comparison uses a 7840 × 5184 window starting at raw pixel (2, 2). That crop was measured by image registration and then fixed. Every scene used the same crop and transfer with unity gain. The last, 27-second capture was checked after fixing the geometry.

| DNG / JPEG | ISO | Exposure | Mean absolute pixel error | Mean absolute error of 32 × 32 means |
| --- | ---: | ---: | ---: | ---: |
| 01 / 04 | 3200 | 1/12 s | 1.4779 | 0.2438 |
| 02 / 16 | 160 | 1/500 s | 1.7124 | 0.3842 |
| 03 / 18 | 160 | 1/2000 s | 1.0692 | 0.3690 |
| 16 / 33 | 160 | 27 s | 0.6144 | 0.2558 |

Errors are in 8-bit grey levels. The regional metric averages the absolute difference between corresponding block means over all 39,690 non-overlapping blocks per image. The per-pixel metric includes differences in detail, noise and JPEG encoding. Applying either of the other two firmware curves produced much larger regional errors on all four Standard references. Validation of Low and High against physical-camera JPEGs at those settings remains open. All four reference captures use firmware **2.12.8.0**. A pair shot on **5.26.35.51** would directly test the supplied version end to end. [Results for every contrast setting](pair-results.json)

```sh
python3 tools/compare_pairs.py build/reference-pairs --download > build/measured-pairs.json
diff research/pair-results.json build/measured-pairs.json
```

## Phone RAW experiment

The Redmi Note 8T reference is a 4000 × 3000 Bayer DNG with black level 64 and white level 1023. Each complete 2 × 2 tile produces one unbalanced, linear intensity. The adapter subtracts each site's black level, divides by its usable range, clamps to 0–1, then averages the four sites. It maps full scale to 15,000 using the white level observed in the Leica reference files. The same Java tone curve used in the Leica tests then produces the 2000 × 1500 result. This is an initial sensor model for testing data flow. The Leica's response to coloured light still requires a sensor-specific comparison.

| Contrast | SHA-256 of the full phone output's 8-bit grey samples |
| --- | --- |
| Low | `fd2afe7c50005451163a21f168c38d7dc40910076e39fda86b757f1e2ce3478a` |
| Standard | `3352c376fd543297eed1283507e500b6fbd2d02cddfb916767e7189c8169239a` |
| High | `ce67cae592673d6d7ad09b4b9eb2e86b24b93c152f6bd69038f95f979800a3c8` |

The source DNG has SHA-256 `b9284b49a1f583d4a11319c4a55090df7d946c19caa97d735a3f207a9c67bea3`. The comparison image resizes each render for display. Subsequent Xiaomi 15 Ultra tests cover live Camera2 capture and full-resolution rendering. [Source DNG, CC0](https://raw.pixls.us/getfile.php/4003/nice/Xiaomi%20-%20Redmi%20Note%208T%20-%2016bit%20%284%3A3%29.dng) · [Low, Standard and High comparison](phone-contrast.jpg) · [Xiaomi 1× field result](../photon/full/README.md#xiaomi-15-ultra-field-result-and-renderer-reference)

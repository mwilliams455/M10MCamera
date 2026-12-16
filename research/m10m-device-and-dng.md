# Leica M10 Monochrom device features and DNG rendering

The first target is the M10 Monochrom at its factory image settings. A phone photograph should reproduce how the Leica places different subjects on the grey scale, how its JPEG renders those values and how much detail remains when the DNG is edited. Each can be measured independently.

This study uses the supplied M10-M **5.26.35.51** firmware, Leica's operating instructions, four paired DNGs and camera JPEGs made on **2.12.8.0**, and the **0.2.4** phone writer. The four pairs establish a reference for Standard contrast. Matching them starts with genuine Leica sensor data. The remaining camera-to-camera comparison starts with the same scene photographed by the Leica and the phone. [Firmware provenance](firmware.json) · [Reference file hashes](reference-pairs.json) · [Original sample gallery](https://www.photographyblog.com/reviews/leica_m10_monochrom_review)

## What the physical camera offers

| Feature | Physical M10 Monochrom options | Relevance to the port |
| --- | --- | --- |
| Sensor and files | Full-frame monochrome CMOS without a colour filter array or optical low-pass filter. Losslessly compressed 14-bit DNG, 8-bit sRGB JPEG, or both. DNG alone is the factory setting. | A colour subject already has a single brightness in the Leica RAW. Calibrate the phone at this stage, before applying contrast. |
| Image size | DNG default crop 7864 × 5200. JPEG Large 7840 × 5184, Medium 5472 × 3648, Small 2976 × 1984. JPEG size is independent of the DNG. | Use the phone's actual native capture dimensions. The tested 15 Ultra 1× stream delivers 4096 × 3072. |
| Contrast | Low, Standard, High. Factory setting Standard. | Three recovered firmware curves. Standard has same-shot physical JPEG evidence. |
| Sharpness | Low, Standard, High. Factory setting Standard. Independent of contrast. | Two ISO-dependent edge-processing stages are identifiable. Measure how each setting changes a real edge. |
| Toning | Neutral with strength Off (factory). Sepia, Blue and Selenium each offer Weak and Strong. | Seven distinct firmware records. The intensity and colour of each tone across shadows, midtones and highlights still need a measured reference. |
| Meter and exposure | Rangefinder uses predominantly centre-weighted metering from light reflected by the shutter. Live View offers sensor-based Spot, Centre-weighted and Multi-field. Aperture priority (A), manual exposure (M), exposure lock in A and ±3 EV compensation in third stops. | The phone viewfinder is closest to Leica Live View. Compare where each meter places a face, a grey card and a backlit window before attributing brightness differences to the curve. |
| ISO and shutter | Manual ISO 160–100,000. Auto ISO starts at 200, with a user-set ceiling (factory 3200). Slowest-speed rules include 1/f, 1/(2f), 1/(4f) and fixed limits from 1/500 to 1/2 s. Mechanical shutter up to 1/4000 s and long exposures up to 16 minutes, depending on ISO. B and timed T operation. | Record actual ISO, exposure time, lens and light level. The body can take a dark frame on long, high-ISO exposures. The phone research uses one scene exposure per image. |
| Focus and exposure preview | Manual rangefinder focus, Live View magnification and focus peaking. Exposure simulation can follow the shutter half-press or continuously show the selected exposure with Hold. | Hold is the useful reference for a phone with a continuously rendered viewfinder. Tap autofocus is a phone control. |
| Live View aids | Brightness histogram, adjustable highlight and shadow clipping warnings, horizon level, 3 × 3 and 6 × 4 grids. The histogram tracks the displayed brightness. | Check preview, histogram and clipping against the selected JPEG rendering. Independently report where the RAW saturates. |
| Drive | Single, continuous Low (~2.5 fps) or High (~4.5 fps), interval shooting, 2 s or 12 s self-timer, and 3- or 5-frame exposure bracketing. | Each bracket frame has its own exposure. Record these as capture behaviours distinct from the processing of any one frame. |
| Lens, perspective and flash | Coded M lens detection or manual lens choice, adapted R lenses, optional Perspective Control. With correction active the JPEG is cropped and corrected while the full DNG retains geometry instructions. The body supports TTL flash, curtain choice, flash compensation and 1/180 s sync. | Use the actual phone lens metadata. Establish native framing and shading before studying optional correction. The supplied release adds the Summicron-M 66 f/2 profile. |
| Operation and review | User profiles and Favourites, customisable thumbwheel, instant review, zoom and marking favourites, file numbering, Leica FOTOS transfer and accessory functions such as Visoflex GPS. | These belong in the body inventory. They have a separate decision from matching the sensor and rendering. |

The image menus are on pp. 60–61. The manual also covers focus and exposure in Picture Mode, review and user profiles in the following chapters, and lists the menu by function near the back. Leica's technical data gives the unambiguous pixel dimensions for all three JPEG sizes. [Leica instructions](https://leica-camera.com/sites/default/files/pm-74236-Leica-M10-Monochrom_Instructions_en.pdf#page=60) · [Technical data](https://leica-camera.com/sites/default/files/pm-55423-20050__M10Mono_technData_en.pdf) · [Perspective Control supplement, pp. 4–6](https://leica-camera.com/sites/default/files/EN_Installation%20Instructions%20M%20FW-UPD%20LPC_0.pdf#page=5) · [5.26.35.51 release notes](https://leica-camera.com/sites/default/files/EN_-xx.26.35.51--M-Family-Release-Note.pdf)

## Important gaps in the standalone port

The following observations apply to the 0.2.4 M10M capture path. Photon supplies some of the controls. The open question for each is what happens to the displayed grey values, the exposure or the saved file when the photographer uses it.

| Priority | Physical camera behaviour | What the port does and what to check |
| --- | --- | --- |
| Exposure placement | Live View has Spot, Centre-weighted and Multi-field. Exposure compensation covers ±3 EV in thirds. In aperture priority the photographer can lock a reading and recompose. | Photon offers Android metering regions for Spot, Centre-weighted and Frame Average, plus device Auto. Frame Average sets one full-frame rectangle. An M10M multi-field decision and the body’s exposure-lock behaviour have yet to be verified. Compare the shutter and ISO selected for an off-centre subject against a bright window, including after recomposing. |
| Auto ISO and slowest shutter | The body lets the photographer cap Auto ISO and choose a fixed slowest speed or a focal-length rule. The factory combination is ISO 3200 maximum and 1/f. | M10M hands exposure to Photon/Camera2. Check at what light level shutter time stops increasing and ISO starts rising. This choice directly affects motion blur and shadow noise. Keep calibration exposures fixed while measuring tone. |
| Exposure preview and clipping | In Hold the display follows the selected exposure continuously. The histogram follows the displayed brightness. Shadow warning thresholds span 0–20 and highlight thresholds 200–255. | Photon's live histogram samples its GL preview surface. M10M draws its curve-rendered bitmap in a separate view. A histogram of the displayed M10M image needs that greyscale input. At fixed exposure, change contrast and compare the histogram and warnings with the rendered frame. Track RAW sensor saturation independently. |
| Lens shading and fall-off | The body identifies a lens and can compensate its edge darkening. Aperture and lens choice matter. | All four reference DNGs identify a **Summicron-M 1:2/28 ASPH.** In the supplied firmware the master directory names that lens and its shading file. Section 26 contains the matching file. M10M's phone renderer has no Leica lens-specific shading stage. Compare centre-to-corner brightness on an evenly lit target, with the reference lens and aperture recorded. The result should include the fall-off left after the Leica's correction. |
| File format and size | The photographer can select DNG only, JPEG only or both. JPEG size is independent of DNG resolution. | The M10M writer creates both files on every shutter release and the mode hides the save-RAW selector. Define the output choices for the editable monochrome DNG, including how its embedded preview works when DNG alone is selected. |

The 28 mm entry starts at offset `0xEB2` in `LENS-Master` and identifies order number 11604. Its five full-frame correction maps lift the corners by 0.33–0.49 stop relative to the centre. Across all four Leica pairs, Standard alone reproduces the saved JPEG corners within 0.23–0.42 grey levels on average. Adding any full map to the saved DNG worsens every comparison. An evenly illuminated target is still needed to measure the fall-off shared by the Leica DNG and JPEG. The 15 Ultra 1× reference also contains its own four Bayer gain maps. [28 mm lens measurements and phone implications](lens-shading-28mm.md) · [Leica lens detection, p. 38](https://leica-camera.com/sites/default/files/pm-74236-Leica-M10-Monochrom_Instructions_en.pdf#page=38)

**Optical filters are a separate creative option.** Leica offers yellow, orange and green lens filters for monochrome photography. They change which scene colours become light or dark in the RAW. Sepia, Blue and Selenium give the rendered picture a tint. Record whether a physical filter was present in each reference. The unfiltered camera is the baseline for any later phone filter simulation. [Leica filter description](https://leica-camera.com/en-GB/photography/accessories/filters/e39-filter-orange-black/shop-now)

**Secondary controls.** The body offers 3- or 5-exposure bracketing. M10M currently hides Photon's bracket selector. Photon supplies a 3 s or 10 s self-timer in M10M mode. Leica offers 2 s or 12 s. Manual-focus magnification and coloured peaking are worth testing on the M10M preview. For architectural images, Perspective Control corrects the saved JPEG and records reversible geometry instructions with the DNG. For long, high-ISO exposures, also record whether the body took a shutter-closed dark frame when comparing shadow noise. These features can be evaluated independently of neutral tone calibration. [Leica Picture Mode](https://leica-camera.com/sites/default/files/pm-74236-Leica-M10-Monochrom_Instructions_en.pdf#page=67) · [Leica Perspective Control](https://leica-camera.com/sites/default/files/EN_Installation%20Instructions%20M%20FW-UPD%20LPC_0.pdf#page=5)

Implementation references are the exact Photon revision used by 0.2.4 and the M10M overlay. [Photon metering](https://github.com/eszdman/PhotonCamera/blob/4ee108e169496f429c0afa0cc33e57bb6b2ec724/app/src/main/java/com/particlesdevs/photoncamera/capture/CaptureController.java#L4426-L4500) · [Photon histogram input](https://github.com/eszdman/PhotonCamera/blob/4ee108e169496f429c0afa0cc33e57bb6b2ec724/app/src/main/java/com/particlesdevs/photoncamera/ui/camera/CameraFragment.java#L1327-L1378) · [Photon timer choices](https://github.com/eszdman/PhotonCamera/blob/4ee108e169496f429c0afa0cc33e57bb6b2ec724/app/src/main/res/values/arrays.xml#L148-L152) · [M10M view](../photon/full/java/com/particlesdevs/photoncamera/m10m/PhotonM10MView.java) · [Mode controls](../photon/full/photon.patch) · [File writer](../photon/app/src/handset/java/com/particlesdevs/photoncamera/m10m/ShotWriter.java)

## How contrast changes the picture

![Measured Low, Standard and High contrast curves, with linear Leica RAW input on the horizontal axis and rendered JPEG grey on the vertical axis](contrast-curves.png)

Each curve has 32,768 entries and a 14-bit output. The table gives the resulting 8-bit grey for a few exact inputs. Percentages refer to the reference DNG white code of 15,000. An input at 18% here is a numerical example, independent of how a meter would expose an 18% grey card. [Curve hashes, records and endpoints](firmware.json) · [Reconstruction and physical comparison](README.md)

| Leica linear input | Low | Standard | High |
| --- | ---: | ---: | ---: |
| 0 | 0 | 0 | 0 |
| 150 (1%) | 36 | 17 | 9 |
| 750 (5%) | 86 | 63 | 47 |
| 2700 (18%) | 157 | 165 | 175 |
| 7500 (50%) | 221 | 234 | 252 |
| 11,250 (75%) | 244 | 251 | 255 |
| 15,000 (100%) | 255 | 255 | 255 |
| First input at exact 14-bit output white | 13,869 | 12,399 | 8,331 |

Low lifts the deepest shadows and retains the longest measurable highlight range of the three JPEG curves. High darkens the shadows, raises the midtones and reaches white first. These describe global tone. Edge contrast, noise and a coloured subject's original RAW brightness also influence how the picture looks.

## What the firmware says about toning and sharpness

IMG-System builds the hue and strength key, looks up B2Y record type `0x18` at `0x421535E6` and passes the result to the hardware setup routine at `0x4215360A`. Two signed words are packed into the upper and lower halves of register `0x2002115C`. The six active records are byte-identical outside these two words. Off also changes eight other words. [Reproducible firmware trace](../tools/trace_gamma.py)

| Toning | Record | Word at +0x70 | Word at +0x74 |
| --- | ---: | ---: | ---: |
| Off | 36 | 0 | 0 |
| Sepia Weak | 37 | +180 | −240 |
| Sepia Strong | 38 | +384 | −640 |
| Blue Weak | 39 | −128 | +312 |
| Blue Strong | 40 | −256 | +450 |
| Selenium Weak | 41 | 0 | +128 |
| Selenium Strong | 42 | 0 | +384 |

The trace establishes which settings drive the colour-difference block. Converting those signed numbers to final sRGB requires its scaling, channel convention and clamping. A single neutral ramp photographed with all seven settings would show how each colour varies with brightness.

The high-frequency edge selector requests type `0x0F` at `0x42153BFA`. The low-frequency selector requests `0x10` at `0x42153ED2`. The latter has a different still payload for each of the three sharpness settings at every one of its 33 ISO keys. At a given ISO, the three normal Live View settings share the same payload for each stage. The menu and sensor operate over the ISO range above. The wider range of calibration table keys is an internal implementation detail. Slanted edges and flat patches at several ISOs will let us measure halo width, overshoot and noise independently of contrast. [Existing table inventory](README.md#jpeg-sharpness)

## What a real Leica DNG gives an editor

All four physical-camera files have the following structure. The editable plane and the largest embedded preview can each fill a screen.

| Part of the DNG | Observed in all four files |
| --- | --- |
| Editable image | One linear channel (`PhotometricInterpretation=LinearRaw`, `SamplesPerPixel=1`), with no CFA pattern. Stored as 7872 × 5208 samples in a 16-bit container. Black 0, white 15,000. Default crop starts at (4, 4) and is 7864 × 5200. |
| Default development metadata | DNG 1.4, backward version 1.3, baseline exposure 0 EV, profile name `LEICA M10`. The 3 × 2 × 1 look table is identity at every entry. IFD0 has no `ProfileToneCurve`, extra camera profiles, colour matrices 1/2 or `AsShotNeutral`. |
| Rendered previews | Three embedded JPEGs at 7840 × 5184, 1440 × 960 and 160 × 120. The largest already carries the finished camera appearance. |

The comparison uses the largest embedded preview, the Standard firmware rendering of the linear samples, and a fresh default development of the same DNG with rawpy 0.28.0 / LibRaw 0.22.2. The reference in every error column is the separate, same-shot camera JPEG. Errors below are mean absolute differences **between 32 × 32 block averages** on a 0–255 grey scale. Different decoders or editor settings can give other results. This comparison measures regional tone. [DNG measurements and file tags](dng-rendering-results.json) · [Measurement code](../tools/audit_dng_rendering.py) · [Firmware renderer results](pair-results.json)

| DNG / JPEG | ISO | Embedded preview error | Firmware Standard error | LibRaw default error | Distinct highlight codes¹ | Pixels in that range¹ |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 01 / 04 | 3200 | 0.1001 | 0.2438 | 8.1073 | 2601 | 34,343 |
| 02 / 16 | 160 | 0.0504 | 0.3842 | 9.9996 | 2601 | 348,838 |
| 03 / 18 | 160 | 0.0481 | 0.3690 | 25.6857 | 85 | 88 |
| 16 / 33 | 160 | 0.0419 | 0.2558 | 7.6839 | 2601 | 127,290 |

¹ Counts include input 12,399 and exclude 15,000, within the registered 7840 × 5184 JPEG window starting at RAW pixel (2, 2). This is the independently measured JPEG alignment. The DNG's declared default crop has separate dimensions and origin. In pair 02 / 16, all 2,601 distinct input values from 12,399 through 14,999 fall on the Standard curve's white plateau. Burning that display curve into an editable image would throw away those distinctions.

## What the Xiaomi saves today

Version 0.2.4 writes the phone's Bayer samples and Camera2 capture metadata to DNG through Android's `DngCreator`. Its M10M renderer normalises the sites, reconstructs the phone image with effective low-frequency weights of 25% red, 50% green and 25% blue, then applies the selected firmware curve to the preview and JPEG. The DNG writer does not receive that monochrome plane, the curve or the finished preview. [DNG and JPEG writer](../photon/app/src/handset/java/com/particlesdevs/photoncamera/m10m/ShotWriter.java) · [Reconstruction](../photon/full/cpp/bayer_luma.cpp)

If that mix gives two materials the same grey value, every global contrast curve will still map them to the same output. This matters for skin against a warm background, red fabric or foliage. Sepia, Blue and Selenium add colour to the rendered image after the camera has measured brightness. A physical filter on the lens changes the light that reaches the sensor and belongs in the capture record.

An original 0.2.4 handset triplet from the Xiaomi 15 Ultra 1× confirms what an editor receives. The DNG contains one 4096 × 3072 RGGB image, black 64, white 1023, two colour matrices, an as-shot white balance and `BaselineExposure` +0.32 EV. Its default crop is 4080 × 3056 at (8, 8). The file has a single image directory, with no embedded JPEG preview or `ProfileToneCurve` tag. Four per-site gain maps describe lens shading. With the maps left unapplied, the Standard render reproduces every pixel of the saved JPEG after matching compression. The opening appearance in an editor still requires a test in that editor. [Original handset pair and shading replay](lens-shading-28mm.md#verified-m10m-024-handset-pair) · [Earlier Xiaomi field evidence](../photon/full/README.md#xiaomi-15-ultra-field-result-and-renderer-reference)

## Editable DNG from the 15 Ultra

The desktop prototype converts the same ISO 3204, 1/50 s exposure into a 4096 × 3072, single-channel linear DNG. It applies the four source lens-shading maps once after black subtraction and combines the Bayer samples using the current port's weights. It retains the Xiaomi make, model, exposure, focal length and portrait orientation. Its default crop uses the full active frame to match the phone JPEG. The original Bayer file supplies the colour information for any future recalibration of the monochrome mix. [Writer](../tools/write_editable_dng.py) · [Capture and output hashes](editable-handset-dng.json)

The file uses 16-bit lossless JPEG tiles for the editable plane. The embedded full-resolution JPEG uses Standard contrast. The paired reference JPEG consists of the exact bytes stored in that preview. Both Adobe DNG SDK 1.7.1 build 2502 and LibRaw 0.22.2 recovered every linear sample. Switching the preview to Low or High produced a different JPEG with identical RAW samples. With shading disabled as a control, the reconstruction reproduced the original handset JPEG's entire compressed scan. [Replay and reader checks](../tools/audit_editable_dng.py)

For this capture, nominal white is code 15,000 and the largest reconstructed sample is 24,889. The writer reserves a factor of four for the source map's maximum 2.65× gain, records white 60,000 and sets `BaselineExposure` to +2 EV to describe the scale. This is encoding headroom. The original shutter speed and ISO determine the captured exposure. At 0 EV, the firmware's Standard curve maps **7,364 pixels with 3,531 distinct linear values** to its white plateau. At −1 EV, **7,363** of those pixels fall below display white. An independent 16-bit linear LibRaw development also halved the signal to within one output code. [Measured highlight response](editable-handset-dng.json) · [Adobe DNG specification, BaselineExposure](https://helpx.adobe.com/camera-raw/digital-negative.html)

| Development of the same file | Mean grey, 0–255 | Mean absolute difference from the preview across 32 × 32 regions |
| --- | ---: | ---: |
| Embedded Standard JPEG | 107.73 | 0.00 |
| Adobe DNG SDK default sRGB | 99.93 | 7.80 |
| LibRaw default, including automatic brightness | 154.18 | 46.45 |

An additional copy carried the firmware Standard curve as an optional DNG `ProfileToneCurve`. The experiment converted the firmware's display values to linear sRGB before building the profile. Each reader produced byte-identical developed pixels with and without that profile. Adobe's reference code skips camera-profile lookup for single-channel negatives. The M9 colour-DNG writer uses a named camera profile on Bayer data, so that implementation alone provides no basis for claiming an M10M default-editor match. [Adobe SDK monochrome lookup](https://android.googlesource.com/platform/external/dng_sdk/+/de700ad461e35af50b28b861943a0b0753b10929/source/dng_negative.cpp#1685) · [M9 colour-DNG implementation notes](https://github.com/mwilliams455/M9Camera_refresh/blob/95dbeedad9f93e90c21bcd0ca4d5540a6c75c83b/patches/dngprofile1a/README.md)

### Shadow rendering in RAW editors

The shared M9 app's Monochrom writer provides a precedent for keeping the sensor-derived luminance editable. It takes reconstructed camera RGB, applies the per-capture luminance weights from the camera-to-XYZ transform, and writes a 16-bit monochrome plane before the JPEG contrast, sharpness and toning stages. The exporter takes a thumbnail from the finished render at up to 256 pixels on the long edge. The M10M prototype carries a full-size Standard preview and uses the port's provisional 25:50:25 channel mix. Matching a Leica sensor's response to different colours still requires paired captures. [Monochrom implementation in shared app 3.77](https://github.com/mwilliams455/M9Camera_refresh/blob/95dbeedad9f93e90c21bcd0ca4d5540a6c75c83b/patches/monomerge1a/monomerge1a.patch.gz)

Adobe’s reference renderer uses the DNG `ShadowScale` tag when setting its black point. The DNG specification describes it as a hint for the Blacks slider in older Camera Raw versions and gives a default of 1. To test it independently of any photographed scene, the audit generated a linear greyscale ramp using the phone DNG’s encoding (nominal white 15,000, declared white 60,000, baseline +2 EV). It tried 16 values in steps of 1/16 against the 5.26.35.51 Standard firmware curve. For each occupied 8-bit target grey from 1 through 254, it averaged the absolute error across the contributing input codes and then weighted those grey levels equally. The lowest error occurred at **1/2**, falling from **7.42 to 3.23 grey levels**. This value was fitted for this encoding and reader. [Adobe DNG specification, p. 40](https://helpx.adobe.com/content/dam/help/en/camera-raw/digital-negative/jcr_content/root/content/flex/items/position/position-par/download_section_733958301/download-1/DNG_Spec_1_7_1_0.pdf#page=40) · [Adobe reference renderer](https://android.googlesource.com/platform/external/dng_sdk/+/de700ad461e35af50b28b861943a0b0753b10929/source/dng_render.cpp#979) · [All ramp measurements](handset-shadow-scale.json)

| Linear input as a fraction of nominal white | Firmware Standard grey | Adobe default | Adobe with ShadowScale 1/2 |
| --- | ---: | ---: | ---: |
| 1% | 17 | 0 | 3 |
| 2% | 30 | 7 | 23 |
| 4% | 53 | 40 | 55 |
| 18% | 165 | 160 | 164 |
| 72% | 250 | 247 | 247 |

The tree photograph supplied no pixels to the choice of setting. Both files contain byte-identical compressed RAW tiles and embedded JPEGs. Their photographic tags match apart from `ShadowScale`. Adobe DNG SDK 1.7.1 and LibRaw 0.22.2 independently recovered the same 12,582,912 linear samples from each file. The regional measurements below compare the developed photo with its Standard JPEG. Of the pixels that the firmware lifts above black before JPEG compression, **562,716** became visible above black in Adobe’s test render. **949,637** still rendered black. Some deep shadow detail still develops darker than the Standard preview. [Photo metrics and hashes](handset-shadow-scale.json) · [Reproducible audit](../tools/audit_editor_shadows.py)

| No-edit development of the tree | Original vs Standard, mean absolute regional error | With ShadowScale 1/2 vs Standard |
| --- | ---: | ---: |
| Adobe DNG SDK | 7.80 | 2.13 |
| LibRaw default | 46.45 | 46.45 (identical developed pixels) |

### Tree export compared with M10M Standard

The tester confirmed that Lightroom Mobile opened the original `M10M_Editable_Standard.dng`, which omits the shadow hint. The shared copy arrived as `M10M_Editable_Standard.webp`, a 1536 × 2048 sRGB image. It contains no EXIF or XMP recording the app version, import default or adjustments. The source identification comes from the tester. Both DNGs contain the same tree exposure and the same Standard preview.

We oriented the full-size firmware JPEG and both Adobe reference developments, then reduced each to the supplied dimensions with Lanczos resampling. The strongest edge correlation with the firmware JPEG was at zero pixel offset in a search of ±4 pixels. Across 3,072 corresponding 32 × 32 regions, the export averaged **6.51 grey levels brighter** than Standard, with a mean absolute error of **6.77** on the 0–255 scale. The export's mean was 114.24, compared with 107.73 for Standard, 99.94 for Adobe's original DNG development and 106.53 for Adobe's shadow-test development. Using box or bilinear resizing also placed the export above Standard by more than six grey levels. [Measured export, tone bands and file hashes](handset-tree-export.json) · [Comparison tool](../tools/compare_editor_export.py)

| Mean grey in the same part of the tree photograph | M10M Standard JPEG | Submitted export |
| --- | ---: | ---: |
| Plain wall to the left of the tree | 164.0 | 171.1 |
| Woven chair back | 64.1 | 72.8 |
| Dark monitor screen | 12.1 | 11.2 |

The 270 regions averaging below 16 in the firmware reference were 1.45 levels darker in the export. The 310 regions in the 64–96 range were 9.00 levels brighter. This points to a midtone difference on this exposure. The 32 × 32 measurements do not establish the shape of the highlight shoulder. No region in the reference averaged 224 or above.

### Shadow-test export on the phone

The second file arrived as `M10M_Standard_Shadow_Test.webp`. Both supplied WebPs are **1536 × 2048 (3.15 MP)**, half the 3072 × 4096 portrait DNG dimensions on each axis. Each file is 194,214 bytes, with SHA-256 `3cd51f59b517cc99ea0406444e2eda7dcba4f3a1c982365a22729faf138d7a6d`. A direct byte comparison matched. Across all **3,145,728 decoded RGB pixels**, the number of changed pixels and the largest channel difference were both zero. The original and shadow-test DNGs themselves have different hashes and carry the expected difference in the shadow tag. [DNG inputs and desktop reader measurements](handset-shadow-scale.json)

At this size both exports still average 114.24, compared with 107.73 for the M10M Standard JPEG. As a control, reducing Adobe's original and shadow-test TIFFs to these same dimensions retained a **6.59-level** mean difference between them. Encoding the reduced controls as WebP at quality 75 and 90 retained mean differences of 6.59 and 6.61 respectively. An effect the size seen in the desktop test remains measurable through those example conversions.

The shadow hint produced no observable improvement in the two shared copies. The zipped shadow-test JPEG below establishes the second export's source and native dimensions. For the original untagged Lightroom export, only the 1536 × 2048 WebP is available. Pixel equality between both Lightroom exports has been checked at that size.

### Full-resolution Lightroom export

The ZIP contains one JPEG of **3072 × 4096 pixels (12.58 MP)** and 6,699,850 bytes. Its EXIF identifies Adobe Lightroom 12.0.11 on Android, and its Camera Raw metadata names `M10M_Standard_Shadow_Test.dng` as the source. The exported frame aligns with the full-size M10M Standard JPEG at zero pixel offset. The exposure is 1/50 s, f/1.6, ISO 3204. [File hash, Lightroom settings and native measurements](handset-native-lightroom.json)

| Full-resolution measurement, grey levels 0–255 | M10M Standard | Lightroom shadow-test JPEG |
| --- | ---: | ---: |
| Whole image | 107.73 | 114.11 |
| Wall left of the tree | 164.03 | 170.87 |
| Woven chair | 64.13 | 72.65 |
| Monitor | 12.12 | 11.24 |

The native JPEG averaged **6.38 levels brighter** than the reference, with **6.65 levels mean absolute error** across 12,288 regions of 32 × 32 pixels. After reducing the native JPEG to the shared WebP dimensions, the absolute error between those two versions of the mobile image was just **0.21** across 3,072 regions. The upload preserved the direction and approximate size of the midtone difference.

The native export also carries fine structure from the same capture. The high-frequency correlation with the full-size firmware reference was 0.842 for the chair and 0.886 for the tree decorations. Enlarging the shared WebP to 3072 × 4096 with Lanczos gave 0.017 and 0.068 in those same areas. The rectangles in the upright frame were (800, 3340)–(1120, 3640) and (1160, 1560)–(1900, 2180), with exclusive right and bottom edges. Each greyscale crop was mean-centred and Hann-windowed in both axes. The measurement used the normalised real inner product of the two Fourier spectra for bins with max(|fx|, |fy|) between 0.30 and 0.45 cycles per native pixel. The shared structure includes scene texture and sensor noise.

Lightroom recorded exposure 0.00 EV, contrast 0, highlights 0 and shadows 0, with **Whites +15, Blacks −5 and Clarity +8**. The master point curve has endpoints (0, 0) and (255, 255) and no intermediate points. Detail settings include sharpening 50, radius 1.4, masking 50 and luminance noise reduction 25. The source DNG carries its shadow hint and no Camera Raw XMP in either image directory. Lightroom's export records the processing values. Its history records conversion and saving, without identifying the origin of the slider values. Mobile RAW defaults can apply a preset during import. [Adobe RAW import defaults for Android](https://helpx.adobe.com/lightroom/mobile/adjust-light-and-color/set-raw-import-defaults.html)

### Lightroom tone controls at zero

The second native JPEG is another 3072 × 4096 development of `M10M_Standard_Shadow_Test.dng` from Lightroom 12.0.11 on Android. Of 74 recorded Camera Raw properties, three changed. Whites went from +15 to 0, Blacks from −5 to 0 and Clarity from +8 to 0. The other 71 matched, including the point curves, sharpening and noise reduction. Both JPEGs have the same sRGB profile, quantisation tables and component sampling. The strongest edge alignment with Standard was at zero offset. [New export and measurements](handset-lightroom-zero-controls.json) · [Previous export and measurements](handset-native-lightroom.json)

| Mean grey on the 0–255 scale | Firmware Standard | Previous Lightroom export | Three controls at zero |
| --- | ---: | ---: | ---: |
| Whole tree photograph | 107.73 | 114.11 | 112.12 |
| Wall left of the tree | 164.03 | 170.87 | 165.14 |
| Woven chair | 64.13 | 72.65 | 73.88 |
| Monitor | 12.12 | 11.24 | 12.66 |

Across 12,288 regions of 32 × 32 pixels, the mean absolute difference from Standard fell from **6.65 to 4.43** grey levels, a 33% reduction. The signed whole-image difference fell from **+6.38 to +4.39**. The wall came within 1.11 levels of Standard and the monitor within 0.53. The chair moved further from Standard, from 8.52 to 9.75 levels brighter. The paired exports measure the combined effect of the three controls.

The remaining difference varies with tone. Regions with reference means below 16 averaged +0.25 levels, those from 32 to below 64 averaged +8.96, those from 64 to below 96 averaged +9.17, and those from 160 to below 224 averaged +0.97. Only three regions averaged 224 or above. A global darkening to match the chair would also move the wall and monitor below their references.

### Paired RAW target

The synthetic 1024 × 768 DNG repeats 96 known linear inputs on dark and light backgrounds, giving two observations of each level in one export. It uses the tree DNG's camera identity, ISO 3204, single monochrome channel, nominal white of 15000, declared white of 60000, BaselineExposure +2 EV and ShadowScale ½. The levels sample the lower midtones closely and extend into highlight headroom. A difference between the two copies of a patch measures the effect of its surroundings.

Adobe's DNG SDK and LibRaw recovered the intended linear samples. All 192 patch centres in the embedded JPEG match the firmware Standard output exactly. The SDK's own default development averaged 3.40 levels of absolute error over the 85 interior levels, with identical readings on both backgrounds. The generated DNG has SHA-256 `4739192cbc5e96d8ef47b0435b43c72c5e3a7a890458c8ff1f47b48efee63a13`. [Target generator and reader](../tools/editor_tone_target.py)

### Lightroom Mobile patch measurements

The 1024 × 768 sRGB JPEG identifies Lightroom 12.0.11 on Android and the paired target DNG. It records a linear point curve, exposure 0.00 EV and zero contrast, highlights, shadows, whites and blacks. **Clarity, sharpening and luminance noise reduction** were **+8, 0 and 0** on this chart and **0, 50 and 25** on the earlier tree export. [All patch centres, settings, hashes and photo results](handset-lightroom-tone-target.json)

The measurements average the central 16 × 16 pixels of each patch. Across 85 levels between black and white, absolute error from Standard averaged **5.76** grey levels. The two copies of each level differed by **3.49** on average in absolute terms, peaking at **6.70** for Standard grey 132. Background and position vary together in this chart. A single export cannot isolate the effect of Clarity.

| Linear DNG code | Firmware Standard | On dark grey | On light grey |
| ---: | ---: | ---: | ---: |
| 98 | 12 | 10.98 | 11.29 |
| 864 | 72 | 85.64 | 81.12 |
| 1832 | 132 | 138.49 | 131.79 |
| 2594 | 162 | 164.56 | 159.97 |
| 12348 | 255 | 240.38 | 242.00 |
| 60000 | 255 | 255.00 | 255.00 |

For Standard greys from 32 through 95 the chart averaged **+9.23** over 21 paired levels. The tree averaged **+9.06** over 2,380 regions in that range. These averages weight different samples. A direct check interpolated the chart's two-background mean at each of the tree DNG's 12,582,912 linear samples and compared the result with the full Lightroom JPEG. Mean absolute error across all 12,288 regions was **0.74** grey levels. In the lower midtones the prediction averaged **1.65 levels below** the tree export.

### Offline test of a midtone correction

The simulation inverted the mean chart response up to the first Standard white and used the lower of the input grey and the interpolated Standard grey. This choice targets the midtone lift while preserving bright detail where Lightroom still distinguishes values that Standard maps to white. It uses the chart to set the curve and the existing tree export to measure its effect. The calculation operates on decoded sRGB greys with fractional precision before regional averaging. [Reproducible photo check](../tools/audit_editor_transfer.py)

| Tree measurement in grey levels | Lightroom export | Offline simulation |
| --- | ---: | ---: |
| Mean absolute error from Standard | 4.43 | 0.92 |
| 95th percentile of absolute error | 9.97 | 2.27 |
| Mean signed error for Standard greys 32–95 | +9.06 | +1.48 |
| Woven chair, Standard 64.13 | 73.88 | 65.47 |
| Wall, Standard 164.03 | 165.14 | 164.85 |
| Monitor, Standard 12.12 | 12.66 | 12.61 |

Of the 12,288 regions, 11,705 moved closer to Standard, 435 moved further away and 148 tied. The simulated adjustment affected 155 input greys between 16 and 172. Both versions had 96 white pixels. This result covers one previously exported photo. An editable correction in Lightroom still needs a direct test.

### Clarity at zero on the paired chart

The second 1024 × 768 JPEG names the same target DNG and Lightroom 12.0.11 on Android. Of 71 Camera Raw properties, **only Clarity changed, from +8 to 0**. Both chart exports record zero sharpening and zero luminance noise reduction. The sRGB profile, JPEG quantisation tables and component sampling match. [Zero-Clarity measurements and photo check](handset-lightroom-clarity-zero.json) · [Clarity +8 measurements](handset-lightroom-tone-target.json)

| Chart measurement, grey levels from 0 to 255 | Clarity +8 | Clarity 0 |
| --- | ---: | ---: |
| Mean absolute difference between backgrounds, 85 interior levels | 3.49 | 0.00 |
| Largest difference between paired 16 × 16 centre means | 6.70 | 0.00 |
| Mean signed difference from Standard, 21 levels from 32 through 95 | +9.23 | +9.97 |
| Mean absolute difference from Standard, 85 interior levels | 5.76 | 5.66 |

With Clarity at zero, the two copies of every patch matched pixel for pixel across their full 48 × 48 interiors, covering 221,184 corresponding positions. The background effect disappeared. The largest remaining lift occurred at Standard grey 63, where both patches measured 74.40. The first input that Standard renders as 8-bit white still measured only 241.35 in Lightroom. These results support separate treatment of lower midtones and highlights.

The zero-Clarity chart predicted the tree development from its linear RAW samples with a mean absolute regional error of **0.49** grey levels, down from 0.74 with the first chart. The same darkening-only calculation as before gave the following offline results against Standard. The tree export used sharpening 50 and luminance noise reduction 25 throughout.

| Tree measurement | Original Lightroom export | Simulation from +8 chart | Simulation from zero chart |
| --- | ---: | ---: | ---: |
| Mean absolute regional error | 4.43 | 0.92 | 0.71 |
| 95th percentile of absolute error | 9.97 | 2.27 | 1.81 |
| Mean signed error for Standard greys 32–95 | +9.06 | +1.48 | +0.90 |
| Woven chair, Standard 64.13 | 73.88 | 65.47 | 64.87 |
| Wall, Standard 164.03 | 165.14 | 164.85 | 164.55 |
| Monitor, Standard 12.12 | 12.66 | 12.61 | 12.38 |

Across 12,288 regions, the new simulation brought 11,680 closer to Standard, moved 555 further away and tied on 53. It lowered input greys 13–172. The 96 white pixels in the export remained white.

### Editable point curve test

The trial files carry a 16-point master curve in Camera Raw XMP in TIFF tag 700. The chart and tree use the detail settings of their respective control exports, with Clarity at zero in both. The writer marks the settings as editable with `AlreadyApplied=False`. It verifies the capture tags, compressed RAW tiles and Standard JPEG against each control before publishing the copy. Independent reads with Exiv2 recovered the 16 points from both files. LibRaw recovered all 786,432 chart samples and 12,582,912 photo samples exactly. [Trial generator](../tools/prepare_lightroom_curve.py) · [Adobe Camera Raw settings storage](https://helpx.adobe.com/camera-raw/desktop/get-started/overview-and-setup/camera-raw-settings.html) · [Adobe Camera Raw XMP namespace](https://developer.adobe.com/xmp/docs/xmp-namespaces/crs/)

Piecewise linear interpolation of the 16 points approximates the measured correction to within 0.40 grey levels on the 256 integer inputs. Applying it to the earlier photo export predicted a regional error of 0.71. The full-size Lightroom export measured **0.79**.

### Lightroom Mobile export measurements

Lightroom 12.0.11 on Android recorded both expected source filenames and all 16 master curve points. The earlier screen showing a linear tree curve had no visible filename. To distinguish a fresh import, the second tree DNG stores the 12,582,912 unchanged monochrome values in column order, with the mug on the left. It retains the original capture date. Both new JPEGs have the expected sRGB profile, detail settings, zero Clarity and linear RGB channel curves. The chart uses zero sharpening and luminance noise reduction. The tree uses 50 and 25 respectively.

| Mean absolute error in 8-bit grey levels | Earlier export | 16-point export |
| --- | ---: | ---: |
| Chart, 85 interior levels, both surrounds | 5.66 | 1.95 |
| Chart, 21 levels from 32 through 95 | 9.97 | 0.04 |
| Tree, 12,288 regions of 32 × 32 pixels | 4.43 | 0.79 |
| Tree, 2,380 regions with Standard means from 32 through 95 | 9.06 | 0.93 |

The 3072 × 4096 tree JPEG registers at zero offset against the left-mug preview. The original comparison against the right-mug reference, reversing the columns for registration, also gives 0.79. Of the remaining absolute chart error at interior levels, 94.6% comes from Standard values 173–254. At RAW code 12,348 the firmware reaches 8-bit white while both Lightroom exports average 241.35. The first curve deliberately retains the original highlight response. [Measurements, inputs and projections](handset-lightroom-highlights.json)

### Highlight trial H1

H1 changes two of 16 master points. It moves 204 → 204 to 204 → 207 and replaces 232 → 232 with 240 → 245. The first 13 points through 184 → 184 and the endpoint at 255 → 255 stay fixed. This strictly increasing curve preserves room for the brightest levels. A separate early-white comparison collapses all inputs from 241 upwards into white.

The chart measures flat areas. To cover smaller reflections in the photograph, select all 8 × 8 regions where the **firmware** render before JPEG compression averages at least 200. Those 442 regions are fixed across candidates. The whole-frame metric still uses the 32 × 32 means of the embedded reference JPEG. Simulations apply straight segments above grey 173 to the measured exports. They use chart patch means and individual tree pixels before regional averaging. The full-scale pixel count uses a rounding threshold of 254.5.

| Measurement | First curve, measured | Early white, simulated | H1, simulated |
| --- | ---: | ---: | ---: |
| Chart error, Standard 173–254 | 5.59 | 0.23 | 2.82 |
| Chart error, all interior levels | 1.95 | 0.18 | 1.03 |
| Bright tree region error | 2.67 | 3.52 | 1.27 |
| Bright tree signed difference from Standard | −2.55 | +3.47 | +0.10 |
| Whole-tree regional error | 0.786 | 0.836 | 0.804 |
| Tree pixels rounding to white | 108 | 16,768 | 108 |

H1 prioritises bright scene detail. The model predicts a small increase in whole-frame error. These were projections made before the Lightroom export. Point interpolation, processing order and JPEG quantisation can change the result. The same photo helped choose H1. Use a second scene with fine white texture and reflections before selecting a default. The reference here is the firmware rendering of phone data. Physical sensor matching remains a separate measurement.

The H1 files append 256 calibration rows below the unchanged original samples. The square chart measures 1024 × 1024 and the left-mug tree measures 3072 × 4352. Both contain 32 additional linear levels on two backgrounds, repeated three times across the tree. The steps bracket both Standard white thresholds, 12,348 for 8-bit output and 12,399 for 14-bit saturation. These probes allow a comparison between the two sets of detail controls. Other scene differences can also affect this comparison. The scorer excludes all extra rows from the existing image metrics.

### H1 Lightroom results

Both full-size JPEGs from Lightroom 12.0.11 on Android identify their respective H1 DNGs and record all 16 requested points. The camera settings in each export differ from its previous control only by the raw filename and master curve points. JPEG quantisation, sampling and sRGB profiles match. The strip was present during development. We excluded its 256 rows from the existing scene and chart scores. The photographic area registers at zero offset against the left-mug reference. [Measured exports and additional steps](handset-lightroom-h1.json) · [Paired brightness ranges](handset-lightroom-h1-comparison.json)

| Error in 8-bit grey levels | Earlier export | H1 simulation | H1 export |
| --- | ---: | ---: | ---: |
| Chart, Standard 173–254 | 5.59 | 2.82 | 2.22 |
| Chart, all interior levels | 1.95 | 1.03 | 0.84 |
| Chart, Standard 32–95 | 0.04 | 0.04 | 0.04 |
| Tree, bright 8 × 8 regions | 2.67 | 1.27 | 2.44 |
| Tree, signed difference in bright regions | −2.55 | +0.10 | −2.19 |
| Tree, all 32 × 32 regions | 0.786 | 0.804 | 0.802 |

The chart improved more than projected. The bright regions in the photograph improved by only 8.5%. Fixed intervals of the uncompressed Standard reference show a reversal near white. These subgroups are exploratory. The 442-region selection predates the export.

| Standard region mean | Count | Earlier mean absolute error | H1 mean absolute error | Closer / farther / tied |
| --- | ---: | ---: | ---: | ---: |
| 200 to below 240 | 364 | 2.35 | 1.70 | 276 / 87 / 1 |
| 240 to below 250 | 33 | 4.05 | 4.94 | 5 / 28 / 0 |
| 250 through 255 | 45 | 4.22 | 6.60 | 0 / 45 / 0 |

At the 11 extra inputs where Standard reaches 240 or higher, the average absolute difference between the chart and tree strip means was 0.30 grey levels. In contrast, all 45 near-white regions in the final row above became darker, by 2.38 on average. The photographic area peaked at 253 with zero white pixels, versus 255 with 108 white pixels earlier. The step strip itself still reached 255. These are rendered JPEG values. They do not establish RAW clipping or loss of detail.

We kept the earlier curve as the control while isolating two changes. The new points were accompanied by extra calibration rows raising the tree frame's maximum linear sample from 24,889 to 40,000. Excluding the rows from scoring cannot exclude an effect on development. The chart already contained a 60,000 sample. This evidence alone cannot assign the difference to the strip, the curve, or their interaction.

### H1 without the calibration strip

The [strip-free comparison](../tools/highlight_crossover.py) changes only five ASCII digits in the original left-mug DNG’s XMP packet. The 3072 × 4096 RAW samples and embedded JPEG are byte-identical. Lightroom 12.0.11 on Android recorded `M10M_H1_Plain.dng` as the new source and applied all 16 H1 points. In the three JPEGs, only the master curve and source filename vary among the 75 Camera Raw properties. The two H1 exports differ only in source filename among those properties. All three share the same sRGB profile, JPEG quantisation and sampling. The plain export registers at zero offset. [Three-way comparison and verification data](handset-lightroom-h1-comparison.json)

| Measurement | Earlier curve | H1 with strip | H1 plain |
| --- | ---: | ---: | ---: |
| Bright, 442 regions at 200–255 | 2.6665 | 2.4388 | 1.4390 |
| 364 regions at 200 to below 240 | 2.3481 | 1.6975 | 1.4056 |
| Near white, 78 regions at 240–255 | 4.1522 | 5.8982 | 1.5952 |
| Brightest, 45 regions at 250–255 | 4.2240 | 6.6028 | 2.1417 |
| Whole frame, 12,288 regions | 0.7859 | 0.8016 | 0.8048 |
| Photo pixels at 255 | 108 | 0 | 260 |

Except for pixel counts, entries are mean absolute errors on a 0–255 scale. The 8 × 8 groups use the uncompressed Standard rendering of the phone data for both selection and scoring. Each lower bound is inclusive. The brightest group is a subset of the near-white group. The whole frame uses 32 × 32 regions of the embedded Standard JPEG. Scores always exclude the calibration strip.

**Changing only the curve.** H1 brought 351 of 442 bright regions closer to Standard, including all 78 near-white regions. Of the remaining regions, 90 moved farther away and one tied. Bright-region error fell 46.0% and near-white error fell 61.6%. The signed difference for the bright group moved from −2.55 to +0.35. The near-white group brightened by 2.68 levels on average and remained 1.47 below Standard. Near-white error also decreased for 4 × 4 and 16 × 16 regions (587 and nine samples respectively).

**Adding the strip at fixed H1.** All 78 near-white regions moved farther away. They darkened by an average of 4.42 grey levels. The combination of H1 and the strip had therefore left them 1.75 levels darker than the earlier export. For the 45 brightest regions, H1 alone lifted brightness by 2.08 and adding the strip lowered it by 4.46. The change in frame content and size explains the reversal for this photo. The comparison cannot tell which image statistics or Lightroom processing step caused it.

**Decision.** Retain H1 as the leading highlight candidate for editable Standard DNGs. Whole-frame error increased by 0.0189. All 260 white pixels in the plain H1 JPEG fall within the 7,487 white pixels of the uncompressed Standard rendering. This checks rendered white locations only. The RAW samples are unchanged. The second test uses a different phone capture with textured whites, reflections and shadows. Keep calibration charts separate from scene photographs. This comparison measures Lightroom against firmware applied to the same phone samples. Matching a physical M10 Monochrom sensor remains a separate question.

### Second scene in evening light

An independent 15 Ultra capture at ISO 2071, 1/100 s and f/1.63 provides a new scene for the two previously selected curves. The original Camera 0.2.4 JPEG and Bayer DNG supplied enough information to reproduce the Standard JPEG scan exactly, including all 12,582,912 decoded grey values. This comparison uses the original orientation and leaves the phone's lens-shading maps unused. It does not require the diagnostic sidecar. [Inputs and fixed measurements](handset-lightroom-evening-inputs.json) · [Pair generator and scorer](../tools/scene_curve_trial.py)

For the editable tests, apply all four source gain maps once, as in the tree experiment. The mean before JPEG compression rises from 65.27 to 80.23 on the 0–255 scale. That change precedes the Lightroom point curve. Both trial files have identical compressed monochrome tiles, capture tags and full-resolution Standard previews. A uses the earlier 16 points and B uses H1. B has extra whitespace in its XMP packet so the two files differ in size without changing the capture timestamp or adding a strip. LibRaw recovered every 16-bit sample from each test DNG.

| Fixed measurement | Evening scene |
| --- | ---: |
| 8 × 8 regions averaging at least 200, uncompressed Standard | 4,200 |
| 8 × 8 regions averaging at least 240, uncompressed Standard | 0 |
| Peak 8 × 8 mean | 230.16 |
| 32 × 32 regions below 32, embedded Standard JPEG | 3,436 |
| 32 × 32 regions across the whole embedded JPEG | 12,288 |

In the phone RAW, 57 photosites reached the recorded maximum and no complete 2 × 2 Bayer tile saturated. In the corrected monochrome reference, 100 pixels reach display white before JPEG compression. Those 100 locations hold 100 distinct linear values, all of which render below white at −1 EV. This observation concerns rendered headroom only.

### Evening Lightroom results

Lightroom 12.0.11 on Android exported two aligned 3072 × 4096 sRGB JPEGs. Both contain the expected 16 master curve points. Of 75 Camera Raw fields, only the source filename and master curve differ. The JPEG quantisation, sampling and colour profile match. The reference is firmware Standard applied to the same lens-corrected phone samples. [Measured results and export settings](handset-lightroom-evening-results.json)

| Mean absolute error in grey levels (0–255) | Regions | A · First | B · H1 |
| --- | ---: | ---: | ---: |
| Bright, 8 × 8 at 200 and above | 4,200 | 2.7272 | 1.2678 |
| 200 to below 210 | 2,335 | 2.5463 | 0.7800 |
| 210 to below 220 | 1,243 | 2.9855 | 1.3681 |
| 220 to below 230 | 621 | 2.8896 | 2.8985 |
| Shadow, 32 × 32 below 32 | 3,436 | 0.3347 | 0.3347 |
| Whole frame, 32 × 32 | 12,288 | 0.5270 | 0.5153 |

The bright groups use uncompressed Standard and the two 32 × 32 groups use the embedded Standard JPEG. One further 8 × 8 region averaged 230.16. None averaged 240 or more, so this exposure cannot repeat the tree's near-white test.

**Highlights.** H1 lowered error by 53.5%. Of 4,200 regions, 3,497 moved closer, 698 moved farther away and five tied. The signed mean shifted from −2.72 to +0.91. The improvement also held at 4 × 4 and 16 × 16. In the 220–229 band, every region went from too dark to too bright. The mean bias moved from −2.89 to +2.90. In that band 258 moved closer, 360 moved farther away and three tied. The white fabric patch averaged 224.02 in Standard, 221.55 in A and 227.30 in B.

**Shadows and clipping.** Of the 3,436 shadow means, 3,416 were identical and the largest shift was 0.0088 of a grey level. The foreground patch was pixel-identical. Each export reached white at 11 pixels. Nine were common to both exports and all fell within the 100 white locations of the uncompressed reference.

### H2 highlight trial

Before the H2 export, H1 gave the lowest measured highlight error on the two photographs. The app default stays unchanged. C tests H2 by moving the 95 → 85 point to 224 → 227 while retaining the other 15 H1 points. This leaves the 204 → 207 and 240 → 245 anchors in place. The generator verifies that the compressed tiles, decoded samples and Standard preview match B.

The [projection tool](../tools/project_highlight_curve.py) fits a natural cubic spline through each set of points, checks that it increases throughout, inverts the source curve and applies the candidate to each JPEG grey value before averaging. Predicting B from A yields a mean absolute difference from the actual B highlight means of 0.082 on the evening photo and 0.318 on the tree. The model omits spatial processing and cannot establish how Lightroom interpolates a curve. [Model results and patch coordinates](handset-lightroom-h2-model.json)

| Mean absolute error | B measured | C estimated from A | C estimated from B |
| --- | ---: | ---: | ---: |
| Evening highlights | 1.2678 | 0.5675 | 0.5560 |
| Evening 220–229 | 2.8985 | 0.3970 | 0.3949 |
| Tree highlights | 1.4390 | 1.1467 | 1.1232 |
| Tree near white | 1.5952 | 1.3781 | 1.4441 |
| Tree whole frame | 0.8048 | 0.8175 | 0.8063 |
| Chart at 173–254 | 2.2179 | 3.0753 | 3.0591 |

Both predictions place the white fold near 224.50. The chart and whole-tree predictions show a possible cost. Only the H1 chart included calibration rows. Both photographs informed the trial, so the two predictions cannot establish performance on a fresh scene. The first test compared an unchanged full-size C export with the existing B export.

### H2 in Lightroom

The 3072 × 4096 sRGB JPEG from Lightroom 12.0.11 on Android identified the C DNG and all 16 H2 points. Registration against the shared preview gave zero offset. Across A, B and C, only the source name and master curve varied among 75 Camera Raw fields. JPEG quantisation, sampling and ICC profiles matched. [H1 and H2 measurements](handset-lightroom-evening-h2.json) · [Measurement and control tools](../tools/h2_checks.py)

| Mean absolute error in grey levels | Regions | First | H1 | H2 |
| --- | ---: | ---: | ---: | ---: |
| Highlights from 200, 8 × 8 | 4,200 | 2.7272 | 1.2678 | 0.5637 |
| 200 to below 210 | 2,335 | 2.5463 | 0.7800 | 0.6515 |
| 210 to below 220 | 1,243 | 2.9855 | 1.3681 | 0.4804 |
| 220 to below 230 | 621 | 2.8896 | 2.8985 | 0.4004 |
| Shadows below 32, 32 × 32 | 3,436 | 0.3347 | 0.3347 | 0.3347 |
| Midtones 96 to below 173, 32 × 32 | 3,511 | 0.6586 | 0.6988 | 0.7078 |
| Whole frame, 32 × 32 | 12,288 | 0.5270 | 0.5153 | 0.5010 |

**Highlight accuracy.** H2 reduced evening highlight error by 55.5% versus H1 and 79.3% versus the first curve. Compared with H1, 3,118 regions improved, 1,021 worsened and 61 tied. Of these, 1,178 improved by more than one grey level and 11 worsened by more than one. The number within one level of Standard rose from 2,133 to 3,572. The gain held at 4 × 4 (1.3188 to 0.6950) and 16 × 16 (1.2576 to 0.4423). The H1-based prediction differed from the actual H2 means by 0.0769 on average across the 4,200 regions.

**White fabric.** Of the 621 regions averaging 220 to below 230 in Standard, 611 moved closer and ten moved farther away. The selected fold averaged 224.02 in Standard, 227.30 in H1 and 224.49 in H2. The prediction was 224.50. The fold has slightly less local contrast in H2. The population standard deviation of 8 × 8 means in this patch was 4.40 in Standard, 4.62 in H1 and 4.13 in H2. This measures local tonal variation only.

**Shadows and near white.** The largest H1 to H2 change among 3,436 shadow means was 0.0186, with 3,287 unchanged. White pixel counts rose from 11 to 16, all within the 100 uncompressed Standard white locations. No 8 × 8 region averaged 240 or more. Eight 4 × 4 regions reached that threshold and their mean error fell from 1.6484 to 1.5078. These small reflections provide limited evidence about near-white texture.

**Decision.** H2 is the leading curve for this exposure. The application default stays unchanged. The [next two DNGs](handset-lightroom-h2-controls.json) use the original H1 tree without calibration rows and the square H1 chart with its own rows. The generator checks both source hashes, keeps each file's original detail settings, compares compressed tiles and preview bytes, and verifies every decoded RAW sample with LibRaw. Only the master curve changes among the development settings. XMP padding distinguishes the file sizes for import.

Use the 78 near-white tree regions and the 28 original chart levels at 173–254 as separate checks. For the chart, average each level over the two backgrounds before computing the error and score the extra 32 levels separately. This keeps the primary chart score comparable to the H2 projection. Also check the full tree frame and white locations. A new daylight photo with textured whites remains the first independent test of H2. These results describe how Lightroom renders the corrected phone data against firmware Standard. Matching the physical Leica sensor requires separate paired captures.

### H2 on the tree and chart

Lightroom 12.0.11 on Android returned the plain 3072 × 4096 tree and the 1024 × 1024 chart. Both have the expected DNG filename, custom 16-point curve and detail settings. The tree registered at zero offset. Within each H1/H2 pair only the source filename and master curve changed among the Camera Raw fields (75 for the tree, 72 for the chart). JPEG sampling, quantisation and ICC profiles matched within each pair. We verified the RAW samples and preview against the [input hashes](handset-lightroom-h2-controls.json). [Measurements and export metadata](handset-lightroom-h2-tree-chart.json)

| Mean absolute error in grey levels | Count | H1 | H2 |
| --- | ---: | ---: | ---: |
| Tree highlights, 200–255 | 442 | 1.4390 | 1.0989 |
| Tree near white, 240–255 | 78 | 1.5952 | 1.4826 |
| Tree, 240 to below 250 | 33 | 0.8499 | 0.9134 |
| Tree, 250–255 | 45 | 2.1417 | 1.9000 |
| Tree shadows, below 32 | 1,576 | 0.6515 | 0.6515 |
| Whole tree | 12,288 | 0.8048 | 0.8085 |
| Chart, original 173–254 levels | 28 | 2.2179 | 3.0636 |
| Chart, extra 173–254 levels | 21 | 2.3326 | 3.4381 |

The highlight groups overlap. They use 8 × 8 means from uncompressed Standard. Whole-frame and shadow comparisons use the embedded Standard JPEG at 32 × 32. Each chart level averages the central 16 × 16 pixels from both surrounds before scoring.

**Tree.** Of 442 highlights, 312 moved closer, 125 farther away and five tied. Error fell 23.6%. For the 78 near-white regions, 57 improved, 20 worsened and one tied. The 7.1% reduction came from the brightest 45, where 43 improved. Error in the other 33 rose slightly. At 4 × 4 the near-white error fell from 1.7827 to 1.6792 across 587 regions. At 16 × 16 it rose from 1.5508 to 1.5734 across just nine regions. White pixels increased from 260 to 330, all within the 7,487 locations that reached display white in Standard.

**Exploratory checks.** Of the 78 near-white regions in Standard, 11 were entirely white, 63 contained at least one white pixel plus darker samples, and just four had no white pixels. Among the 27 regions averaging 220 to below 230 with no white pixels, all moved closer, reducing error from 2.1921 to 0.6082. On the evening photograph none of the 621 regions in that band contained white, and 611 improved. This split describes display values in the reference. It does not measure sensor clipping.

**Chart.** Error across the original 28 highlights rose 38.1%. All ten original levels from 210 to below 240 moved further below Standard. The nine extra levels in this range did too. For example, a target of 225 measured 223.69 in H1 and 221.00 in H2. In the evening photograph the 621 regions from 220 to below 230 started too bright by 2.90 on average, then ended within 0.01 in mean signed difference. Reducing the lift helped the photograph and deepened the chart deficit. The scene content, RAW range and detail settings differ across the tests. These observations cannot isolate the responsible Lightroom stage.

**Decision.** Retain both candidates. H2 leads on photographic highlights and H1 on the chart. Both photographs informed H2. Keep the application default unchanged and compare both curves without refitting on one new 1× Standard capture in daylight. Include bright white folds with visible texture and a darker subject. Count the 8 × 8 groups before import, including the 240–255 regions with zero, some or all pixels at 255. Keep each group separate and report empty groups as unmeasured. Check the whole frame, shadows and white locations alongside the brightness bands. These comparisons measure firmware Standard on phone data. Physical sensor matching is still open.

## Research sequence

1. **Establish how subjects turn grey.** Begin with the 15 Ultra 1× lens and a neutral Leica setup. Obtain matched linear captures on both cameras of a grey scale, coloured patches, skin, foliage and saturated textiles under daylight and tungsten. Record the bodies, lenses, filters, ISO and exposure. Register patch regions and normalise exposure on an unclipped neutral patch. Fit the phone channel contributions to the Leica linear readings. Report the error for each colour and repeat on held-out subjects and light sources. A grey ramp alone cannot identify how strongly red, green and blue should contribute.
2. **Measure the body controls.** Capture a highlight ramp and an edge target at Low, Standard and High contrast with sharpness fixed. Then vary sharpness with contrast fixed at Standard. Sweep all seven tones on a neutral ramp at fixed exposure and compare the RGB values across the ramp. Repeat the edge test at higher ISO. A DNG/JPEG pair on 5.26.35.51 would also check the firmware version used for the extracted curves.
3. **Extend the desktop DNG tests.** The 15 Ultra sample verifies editability, three contrast settings and preservation of highlights. Add measured toning and sharpening to the preview when the body controls have supporting captures, then repeat the check for identical linear pixels.
4. **Compare the opening look and editing behaviour.** The paired chart isolated the effect of Clarity. Compare H1 and H2 on new daylight whites, then compare equivalent edits on matched phone and Leica captures. [Adobe DNG specification and SDK](https://helpx.adobe.com/camera-raw/digital-negative.html)

The first unresolved image-quality question is how the phone maps colour into the Leica's single RAW channel. The release decision for a shared M9 app profile comes after the sensor, JPEG and editor comparisons.

### Reproduce the measurements

The existing comparison command verifies the eight original file hashes. The DNG audit reads the embedded preview and separately decodes the editable plane. The firmware trace accepts the original update or its verified decoded image.

```sh
python3 -m pip install -r requirements.txt
python3 -m pip install 'capstone>=5,<6'
python3 tools/extract_curves.py /path/to/M10-M-5.26.35.51-Customer.FW build/curves
make host
python3 tools/compare_pairs.py build/reference-pairs --download > build/measured-pairs.json
python3 tools/audit_dng_rendering.py build/reference-pairs > build/dng-rendering.json
python3 tools/trace_gamma.py /path/to/M10-M-5.26.35.51-Customer.FW --stage toning
python3 tools/trace_gamma.py /path/to/M10-M-5.26.35.51-Customer.FW --stage sharpness
```

To reproduce the phone prototype and both reader comparisons, use the original phone DNG with its same-stem JPEG and JSON alongside it. The audit reads the generated DNG back from disk and creates temporary Low, High and profile controls. The optional Adobe executable adds Stage 1 and sRGB development checks.

```sh
python3 tools/write_editable_dng.py /path/to/M10M_capture.dng build/M10M_Editable_Standard.dng
python3 tools/audit_editable_dng.py /path/to/M10M_capture.dng build/M10M_Editable_Standard.dng --sdk /path/to/dng_validate
```

To reproduce the shadow experiment, keep that baseline file, create the candidate, then run the ramp and photo comparison with the same Adobe executable.

```sh
python3 tools/write_editable_dng.py /path/to/M10M_capture.dng build/M10M_Standard_Shadow_Test.dng --shadow-scale 1/2
python3 tools/audit_editor_shadows.py /path/to/M10M_capture.dng build/M10M_Editable_Standard.dng build/M10M_Standard_Shadow_Test.dng --sdk /path/to/dng_validate
```

The editor-export comparison accepts the Standard JPEG first, followed by any other render of the same exposure. Patch coordinates are measured from the top left of the upright export. The tests above used the Adobe SDK’s default sRGB TIFF output.

```sh
/path/to/dng_validate -tif build/base.tif build/M10M_Editable_Standard.dng
/path/to/dng_validate -tif build/half.tif build/M10M_Standard_Shadow_Test.dng
python3 tools/compare_editor_export.py /path/to/M10M_Editable_Standard.webp /path/to/M10M_Standard_Reference.jpg build/base.tif build/half.tif --patch wall 100 740 400 1120 --patch chair 400 1670 560 1820 --patch monitor 1300 1320 1480 1510
```

The first command below checks every byte of the two received files. The second independently measures the decoded shadow-test export against the original export and the firmware JPEG on the same grid.

```sh
cmp /path/to/M10M_Editable_Standard.webp /path/to/M10M_Standard_Shadow_Test.webp
python3 tools/compare_editor_export.py /path/to/M10M_Standard_Shadow_Test.webp /path/to/M10M_Editable_Standard.webp /path/to/M10M_Standard_Reference.jpg
```

For the native comparison, extract the JPEG from the supplied ZIP. Use native coordinates for the first command. The second command compares on the half-size upload grid.

```sh
python3 tools/compare_editor_export.py /path/to/M10M_Standard_Shadow_Test.jpg /path/to/M10M_Standard_Reference.jpg build/base.tif build/half.tif --patch wall 200 1480 800 2240 --patch chair 800 3340 1120 3640 --patch monitor 2600 2640 2960 3020
python3 tools/compare_editor_export.py /path/to/M10M_Standard_Shadow_Test.webp /path/to/M10M_Standard_Shadow_Test.jpg
```

To reproduce the zero-control comparison, use the previous full-size JPEG as the second reference. The last two commands create the paired grey target and measure a Lightroom development of that target.

```sh
python3 tools/compare_editor_export.py '/path/to/M10M_Standard_Shadow_Test (1).jpg' /path/to/M10M_Standard_Reference.jpg /path/to/M10M_Standard_Shadow_Test.jpg --patch wall 200 1480 800 2240 --patch chair 800 3340 1120 3640 --patch monitor 2600 2640 2960 3020
python3 tools/editor_tone_target.py make build/M10M_Standard_Shadow_Test.dng build/M10M_Standard_Tone_Target.dng
python3 tools/editor_tone_target.py measure '/path/to/M10M_Standard_Tone_Target (1).jpg'
```

The photo check accepts another export of the same chart. It verifies the tree DNG and its zero-control JPEG against the previously recorded hashes and uses the embedded Standard preview as the reference.

```sh
python3 tools/audit_editor_transfer.py '/path/to/M10M_Standard_Tone_Target (1).jpg' /path/to/M10M_Standard_Shadow_Test.dng '/path/to/M10M_Standard_Shadow_Test (1).jpg'
```

Repeat the calculation with the zero-Clarity chart and generate the editable tests from the two original DNGs. The generator checks both source hashes and selects the corresponding photo or chart detail settings.

```sh
python3 tools/audit_editor_transfer.py '/path/to/M10M_Standard_Tone_Target (1) (1).jpg' /path/to/M10M_Standard_Shadow_Test.dng '/path/to/M10M_Standard_Shadow_Test (1).jpg'
python3 tools/prepare_lightroom_curve.py /path/to/M10M_Standard_Tone_Target.dng build/M10M_Standard_Curve_Chart.dng
python3 tools/prepare_lightroom_curve.py /path/to/M10M_Standard_Shadow_Test.dng build/M10M_Standard_Curve_Tree.dng
```

To reproduce the first editable export measurements and the two highlight simulations, use the original trial DNGs and full JPEG exports with metadata. The generator writes two new H1 files to a separate directory. The last command scores the resulting H1 exports. Keep all adjustments unchanged and include the calibration rows when exporting.

```sh
chart=/path/to/M10M_Standard_Curve_Chart.dng
tree=/path/to/M10M_Tree_Curve_Left.dng
python3 tools/audit_standard_highlights.py "$chart" "$tree" '/path/to/M10M_Standard_Curve_Chart (1).jpg' '/path/to/M10M_Tree_Curve_Left (1).jpg'
python3 tools/standard_highlights.py "$chart" "$tree" build/highlight-trial
python3 tools/audit_standard_highlights.py "$chart" "$tree" /path/to/M10M_H1_Chart.jpg /path/to/M10M_H1_Tree.jpg --h1
```

Prepare the plain H1 tree from the original trial DNG. Export the entire frame at full size with metadata and the imported settings unchanged. The comparison below measures the three exports. Omitting `--plain` reproduces the earlier two-export comparison.

```sh
python3 tools/highlight_crossover.py make "$tree" build/M10M_H1_Plain.dng
python3 tools/highlight_crossover.py compare "$tree" '/path/to/M10M_Tree_Curve_Left (1).jpg' /path/to/M10M_H1_Tree.jpg --plain /path/to/M10M_H1_Plain.jpg
```

For another full-size 0.2.4 Standard pair with the same two-stop DNG encoding, generate two strip-free test files. Export both unchanged from Lightroom at full size with metadata. The second command verifies registration, input filenames and curve settings before scoring the exports.

```sh
python3 tools/scene_curve_trial.py make /path/to/phone.dng /path/to/phone.jpg build/evening Evening
python3 tools/scene_curve_trial.py score build/evening/M10M_Evening_A_First.dng build/evening/M10M_Evening_B_H1.dng /path/to/A.jpg /path/to/B.jpg
```

Use the original A and B evening exports and the earlier tree files to reproduce the model. Generate C from B. The final command requires a new C export from Lightroom.

```sh
python3 tools/project_highlight_curve.py --tree "$tree" '/path/to/M10M_Tree_Curve_Left (1).jpg' /path/to/M10M_H1_Plain.jpg --evening build/evening/M10M_Evening_A_First.dng /path/to/A.jpg /path/to/B.jpg
python3 tools/scene_curve_trial.py refine build/evening/M10M_Evening_B_H1.dng build/evening/M10M_Evening_C_H2.dng
python3 tools/scene_curve_trial.py score --refine build/evening/M10M_Evening_B_H1.dng build/evening/M10M_Evening_C_H2.dng /path/to/B.jpg /path/to/C.jpg
```

Reproduce the H2 evening measurements with the verified B and C files. Generate the next two candidates from the plain H1 tree and the 1024 × 1024 H1 chart. The compare command reads both JPEG exports at original size with metadata and unchanged development settings.

```sh
python3 tools/h2_checks.py evening build/evening/M10M_Evening_B_H1.dng build/evening/M10M_Evening_C_H2.dng /path/to/B.jpg /path/to/C.jpg
python3 tools/h2_checks.py make build/M10M_H1_Plain.dng build/highlight-trial/M10M_H1_Chart.dng build/h2
python3 tools/h2_checks.py compare \
    --sources build/M10M_H1_Plain.dng build/highlight-trial/M10M_H1_Chart.dng \
    --candidates build/h2/M10M_H2_Tree.dng build/h2/M10M_H2_Chart.dng \
    --earlier /path/to/M10M_H1_Plain.jpg /path/to/M10M_H1_Chart.jpg \
    --later /path/to/M10M_H2_Tree.jpg /path/to/M10M_H2_Chart.jpg
```

For a new daylight exposure the generator accepts the original matching 0.2.4 Standard pair. It writes just the H1 and H2 DNGs for import. The original make command still produces A and B. A replay with the original evening pair reproduced the SHA-256 hashes of both previous B and C files. Export both daylight DNGs unchanged from Lightroom with original dimensions and metadata.

```sh
python3 tools/scene_curve_trial.py make --refine /path/to/phone.dng /path/to/phone.jpg build/daylight Daylight
python3 tools/scene_curve_trial.py score --refine build/daylight/M10M_Daylight_B_H1.dng build/daylight/M10M_Daylight_C_H2.dng /path/to/M10M_Daylight_B_H1.jpg /path/to/M10M_Daylight_C_H2.jpg
```

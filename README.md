# Leica M10 Monochrom for PhotonCamera

**M10M Camera 0.2.4** renders a monochrome JPEG at the visible dimensions of a single phone RAW frame. The Xiaomi 15 Ultra 1× stream yields **4096 × 3072 pixels (12.58 MP)** and a **1024 × 768** live view. Each viewfinder pixel averages the tone-mapped sensor tiles in its area. The JPEG resolves individual sensor positions. Each shot also saves the phone's original Bayer DNG and sensor measurements. Low, Standard and High come from Leica M10 Monochrom firmware **5.26.35.51** and apply to the preview and JPEG. Reproducing the physical camera's editable monochrome DNG is a separate research target. [Full PhotonCamera build and capture guide](photon/full/README.md)

Version 0.1.0 was a 90,863-byte standalone Camera2 calibration app. It reused Photon's orientation helper. [Original calibration build](photon/HANDSET.md)

On four physical M10 Monochrom DNG/JPEG pairs, the Standard output differed from the camera JPEG by **0.24–0.38 grey levels** on average across 32 × 32 regions, on a 0–255 scale. The camera samples span ISO 160 to 3200 and use firmware 2.12.8.0. [Measurements, limitations and firmware trace](research/README.md)

## Render a DNG

Use Python 3.10 or newer, a JDK 11 or newer, a C++14 compiler and Make. Download the Leica M10-M update or use your own copy. The extractor checks the original firmware and the decoded image against pinned SHA-256 values. [Leica firmware download](https://leica-camera.com/sites/default/files/M10-M-5.26.35.51-Customer.FW)

```sh
python3 -m pip install -r requirements.txt
python3 tools/extract_curves.py /path/to/M10-M-5.26.35.51-Customer.FW build/curves
make host
python3 tools/render_dng.py /path/to/leica.dng build/standard.png
python3 tools/render_dng.py /path/to/leica.dng build/high.jpg --contrast high
python3 tools/render_dng.py /path/to/phone.dng build/phone.jpg --bayer-full
make test
```

To run the initial phone experiment, add `--bayer-probe` to the same command. This path reads a single ordinary 2 × 2 Bayer RAW frame and uses its tile-specific black and white levels. It averages the four normalised photosites for one grey output sample, giving half the width and height. The equal photosite weights and input range are provisional. They have yet to be calibrated to the M10M sensor. The program writes a separate PNG or JPEG.

![Low, Standard and High applied to the same Redmi Note 8T RAW photograph of a sunflower](research/phone-contrast.jpg)

The example uses an Open Camera DNG from a Redmi Note 8T. It was rendered on the host. [CC0 source RAW, raw.pixls.us](https://raw.pixls.us/getfile.php/4003/nice/Xiaomi%20-%20Redmi%20Note%208T%20-%2016bit%20%284%3A3%29.dng)

## M10 Monochrom research and the path into the M9 app

The next milestone is a measured M10M rendering reference. The body inventory covers the JPEG controls, metering, exposure, focusing, capture modes, lens options and DNG behaviour. It includes the three firmware contrast curves, the seven toning records and measurements of the editable RAW and embedded previews from four Leica DNGs. [Device features, curves and editable DNG research](research/m10m-device-and-dng.md)

The desktop DNG prototype stores a full-resolution linear monochrome image and a separate Standard preview from a real 15 Ultra exposure. Adobe's DNG SDK and LibRaw both recovered all 12.58 million linear samples. A shadow setting selected against a firmware greyscale ramp reduced Adobe's regional error on that photo from 7.80 to 2.13 grey levels. LibRaw produced identical pixels with either setting. [Editable handset DNG](research/m10m-device-and-dng.md#editable-dng-from-the-15-ultra) · [RAW editor measurements](research/m10m-device-and-dng.md#shadow-rendering-in-raw-editors)

Lightroom Mobile on Android applied the 16-point Standard curve to both test DNGs. On the 3072 × 4096 tree export, mean absolute regional error fell from **4.43 to 0.79** grey levels. Changing two highlight points (H1) on the same frame brought **all 78 near-white regions** closer to Standard. Their mean absolute error fell from **4.15 to 1.60**, while whole-frame error rose slightly from **0.786 to 0.805**. Adding a calibration strip to the photo had obscured that improvement. [Measured results](research/m10m-device-and-dng.md#lightroom-mobile-export-measurements) · [H1 without the strip](research/m10m-device-and-dng.md#h1-without-the-calibration-strip)

In the evening photograph, mean absolute error across **4,200 bright regions** fell from 2.727 with the first curve to 1.268 with H1 and **0.564 with H2**. The white fold measured 224.49 against Standard at 224.02. Midtone error rose slightly. This scene informed H2 and has no 8 × 8 region averaging 240 or higher. On the tree, H2 lowered the error across 442 highlights by **23.6%** versus H1. Chart highlight error rose from **2.22 to 3.06**. The next comparison uses new daylight texture before any change to the app. [Tree and chart results](research/m10m-device-and-dng.md#h2-on-the-tree-and-chart) · [Evening measurements](research/m10m-device-and-dng.md#evening-lightroom-results) · [H2 results and limits](research/m10m-device-and-dng.md#h2-in-lightroom)

1. Measure how the phone and the physical Leica render the same coloured and neutral subjects under different light. Establish the linear monochrome input separately from JPEG contrast, sharpness and toning.
2. Use those captures to validate an editable M10M-style DNG and a camera-rendered embedded preview. Compare the default development and the same exposure edits on phone and Leica files in the same RAW editor. Check the gallery and separate JPEG against the camera rendering.
3. Review the image evidence before adding an M10M rendering option to the shared M9 app. At integration, replay the standalone reference images through the shared renderer, switch profiles during a queued save, and check the other camera profiles alongside M10M. [0.2.4 handset measurements and reference pixels](photon/full/README.md#xiaomi-15-ultra-field-result-and-renderer-reference)

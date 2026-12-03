# Leica M10 Monochrom for PhotonCamera

**M10M Camera 0.2.4** renders a monochrome JPEG at the visible dimensions of a single phone RAW frame. The Xiaomi 15 Ultra 1× stream yields **4096 × 3072 pixels (12.58 MP)** and a **1024 × 768** live view. Each viewfinder pixel averages the tone-mapped sensor tiles in its area. The JPEG resolves individual sensor positions. Each shot also saves its original Bayer DNG and sensor measurements. Low, Standard and High come from Leica M10 Monochrom firmware **5.26.35.51**. [Full PhotonCamera build and capture guide](photon/full/README.md)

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

## Path into the M9 app

The firmware curve loader is under `photon/app/src/main/java/com/particlesdevs/photoncamera/m10m/`. The full-resolution reconstruction shared by the phone and desktop lives in `photon/full/cpp/`. Generate the three local curve assets into `app/src/main/assets/m10m/` when assembling a PhotonCamera checkout. Load the curve once per contrast selection. The immutable curve can serve simultaneous preview and still jobs.

1. Start the fourth camera profile on the shared app's M10-R integration branch. On 3 December 2026 that branch is at 3.76 and main is at 3.72. Register **M10 Monochrom** with its own `M10M` identity and Low, Standard and High contrast in Image settings. Route live RAW frames through the M10M preview and render the JPEG from the single RAW selected at the shutter. Carry its profile and contrast into queued JPEG and source DNG saves. [Shared camera picker](https://github.com/mwilliams455/M9Camera_refresh/pull/131) · [Frame and file handling in 3.76](https://github.com/mwilliams455/M9Camera_refresh/tree/40dd281c9a4fab411d1a8d13ef14b215b2c83cad/patches/rawsave376)
2. Replay the same Xiaomi frame through the combined app and compare all three contrasts with the standalone results. On the handset, switch cameras during a save and check the rendered look, filename, DNG dimensions and gallery entry for the camera used at the shutter. Run the existing M9, Monochrom and M10-R checks alongside this comparison. [0.2.4 handset measurements and reference pixels](photon/full/README.md#xiaomi-15-ultra-field-result-and-renderer-reference)
3. Calibrate the phone's conversion of colour to grey with matched Xiaomi and Leica captures of neutral and coloured patches under daylight and tungsten. The current linear mix is 25% red, 50% green and 25% blue. Trace the M10M's sharpness and toning before exposing those settings. [Firmware findings and physical-camera comparisons](research/README.md)

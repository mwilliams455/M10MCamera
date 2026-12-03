# Leica M10 Monochrom for PhotonCamera

**M10M Camera 0.2.1** runs the M10M mode in the full PhotonCamera Android app. It fixes the 1× black viewfinder reported on the Xiaomi 15 Ultra. The viewfinder and shutter apply the Low, Standard and High JPEG contrast curves recovered from Leica M10 Monochrom firmware **5.26.35.51**. Each shot saves a monochrome JPEG, its original phone Bayer DNG and sensor measurements. The desktop DNG renderer uses the same tone and Bayer classes. [Full PhotonCamera build and capture guide](photon/full/README.md)

Version 0.1.0 was a 90,863-byte standalone Camera2 calibration app. It reused Photon's orientation helper. [Original calibration build](photon/HANDSET.md)

On four physical M10 Monochrom DNG/JPEG pairs, the Standard output differed from the camera JPEG by **0.24–0.38 grey levels** on average across 32 × 32 regions, on a 0–255 scale. The camera samples span ISO 160 to 3200 and use firmware 2.12.8.0. [Measurements, limitations and firmware trace](research/README.md)

## Render a DNG

Use Python 3.10 or newer, a JDK 11 or newer and Make. Download the Leica M10-M update or use your own copy. The extractor checks the original firmware and the decoded image against pinned SHA-256 values. [Leica firmware download](https://leica-camera.com/sites/default/files/M10-M-5.26.35.51-Customer.FW)

```sh
python3 -m pip install -r requirements.txt
python3 tools/extract_curves.py /path/to/M10-M-5.26.35.51-Customer.FW build/curves
make host
python3 tools/render_dng.py /path/to/leica.dng build/standard.png
python3 tools/render_dng.py /path/to/leica.dng build/high.jpg --contrast high
make test
```

To run the initial phone experiment, add `--bayer-probe` to the same command. This path reads a single ordinary 2 × 2 Bayer RAW frame and uses its tile-specific black and white levels. It averages the four normalised photosites for one grey output sample, giving half the width and height. The equal photosite weights and input range are provisional. They have yet to be calibrated to the M10M sensor. The program writes a separate PNG or JPEG.

![Low, Standard and High applied to the same Redmi Note 8T RAW photograph of a sunflower](research/phone-contrast.jpg)

The example uses an Open Camera DNG from a Redmi Note 8T. It was rendered on the host. [CC0 source RAW, raw.pixls.us](https://raw.pixls.us/getfile.php/4003/nice/Xiaomi%20-%20Redmi%20Note%208T%20-%2016bit%20%284%3A3%29.dng)

## Path into the M9 app

The reusable sources are under `photon/app/src/main/java/com/particlesdevs/photoncamera/m10m/`. Generate the three local curve assets into `app/src/main/assets/m10m/` when assembling a PhotonCamera checkout. Load the curve once per contrast selection. The immutable curve can serve simultaneous preview and still jobs. The Bayer adapter accepts visible row offsets, pixel stride, byte order and phase-specific sensor levels.

1. Use a Xiaomi 15 Ultra single-frame RAW to establish how its physical camera streams should map to the Leica's monochrome response. Compare neutral patches and coloured subjects under daylight and tungsten. Preserve each lens's RAW metadata. A matched camera/phone chart capture would measure how red, green and blue subjects should translate to grey.
2. Apply the measured phone input to the shared renderer. Use the Android build to check shadow placement, highlight roll-off and preview agreement. Trace the M10M edge processing and toning controls before adding them to the JPEG path.
3. Register a distinct `M10M` profile alongside `M9` and `MONOCHROM`. In the existing M9 app, the monochrome flag also selects the legacy capture, preview and save paths. Route those by the selected camera's identity and preserve that identity for queued shots. Run the existing M9 and Monochrom golden renders alongside new M10M checks. [M9 camera registry](https://github.com/mwilliams455/M9Camera_refresh/blob/1a341efe165565da6f33ab59543655740cabf886/patches/camregistry370/README.md)

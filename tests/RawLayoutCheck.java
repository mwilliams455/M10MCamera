package com.particlesdevs.photoncamera.m10m;

/** Same-request RAW plus processed preview, and the RAW-only calibration reader. */
public final class RawLayoutCheck {
    public static void main(String[] args) {
        // Xiaomi 15 Ultra 1x: 4096x3072 RGGB, default mode, result true, no static factor.
        expect(RawLayout.DEFAULT_RAW_WITH_PREVIEW, true, true, true, 0, 0);
        expect(RawLayout.DEFAULT_RAW_WITH_PREVIEW, true, true, true, 2, 2);
        expect(RawLayout.DEFAULT_RAW_WITH_PREVIEW, true, true, null, 0, 0);
        expect(RawLayout.DEFAULT_RAW_WITH_PREVIEW, true, true, false, 3, 3);
        expect(RawLayout.DEFAULT_BAYER, false, true, null, 0, 0);
        expect(RawLayout.EXPLICIT_REGULAR_RESULT, false, false, false, 2, 2);
        expect(RawLayout.UNIT_BINNING_FACTOR, false, false, true, 1, 1);
        reject(false, true, true, 2, 2);
        reject(false, true, true, 0, 0);
        reject(true, false, true, 2, 2);
        reject(true, false, null, 0, 0);
    }

    private static void expect(RawLayout expected, boolean mixed, boolean normalMode, Boolean used, int w, int h) {
        if (RawLayout.regularBayer(mixed, normalMode, used, w, h) != expected) throw new AssertionError(expected);
    }

    private static void reject(boolean mixed, boolean normalMode, Boolean used, int w, int h) {
        try {
            RawLayout.regularBayer(mixed, normalMode, used, w, h);
        } catch (IllegalArgumentException expected) {
            return;
        }
        throw new AssertionError("Accepted a grouped or unidentified RAW-only/maximum-resolution mosaic");
    }
}

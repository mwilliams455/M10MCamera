package com.particlesdevs.photoncamera.m10m;

/** How the delivered RAW16 stream was identified as a regular two-by-two Bayer mosaic. */
enum RawLayout {
    DEFAULT_RAW_WITH_PREVIEW, EXPLICIT_REGULAR_RESULT, UNIT_BINNING_FACTOR, DEFAULT_BAYER;

    static RawLayout regularBayer(boolean hasRawAndPreview, boolean defaultPixelMode,
                                  Boolean usesBinningFactor, int groupWidth, int groupHeight) {
        // Camera2 specifies regular Bayer when RAW and a non-RAW output are targets of
        // the same request. Only use that guarantee for the default streams we configure.
        if (hasRawAndPreview && defaultPixelMode) return DEFAULT_RAW_WITH_PREVIEW;
        if (Boolean.FALSE.equals(usesBinningFactor)) return EXPLICIT_REGULAR_RESULT;
        if (groupWidth == 1 && groupHeight == 1) return UNIT_BINNING_FACTOR;
        if (defaultPixelMode && usesBinningFactor == null) return DEFAULT_BAYER;
        throw new IllegalArgumentException("This RAW stream requires a grouped or unknown Bayer layout");
    }
}

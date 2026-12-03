package com.particlesdevs.photoncamera.m10m;

import java.nio.ByteBuffer;

/**
 * Single-frame engineering input for ordinary 2x2 Bayer RAW. Each complete tile
 * contributes one grey sample. Equal site weights are a test assumption.
 */
public final class M10MBayerProbe {
    private final int[] black;
    private final double[] scale = new double[4];
    private final M10MToneCurve curve;

    /** Levels follow the visible tile in row-major order, including both green sites. */
    public M10MBayerProbe(M10MToneCurve curve, int[] black, int[] white) {
        if (curve == null || black.length != 4 || white.length != 4) {
            throw new IllegalArgumentException("A curve and four phase-specific level pairs are required");
        }
        this.curve = curve;
        this.black = black.clone();
        for (int i = 0; i < 4; i++) {
            if (black[i] < 0 || white[i] > 65535 || white[i] <= black[i]) {
                throw new IllegalArgumentException("Invalid Bayer levels at tile position " + i);
            }
            scale[i] = 1.0 / (white[i] - black[i]);
        }
    }

    private double normalized(int value, int phase) {
        return Math.max(0.0, Math.min(1.0, (value - black[phase]) * scale[phase]));
    }

    /**
     * Inputs are offsets in a RAW16 buffer in its declared byte order. The caller
     * supplies row starts and pixel stride in bytes, so padded rows and crops work.
     * Phase levels must already match the first visible site. Reuse the row buffers.
     */
    public void renderRowPair(ByteBuffer raw, int top, int bottom, int width, int pixelStride,
                              short[] coordinates, byte[] gray) {
        renderSampledRowPair(raw, top, bottom, width, pixelStride, 1, coordinates, gray);
    }

    /** Preview samples complete tiles from the same sensor positions and transfer as the still. */
    public void renderSampledRowPair(ByteBuffer raw, int top, int bottom, int width, int pixelStride,
                                     int tileStep, short[] coordinates, byte[] gray) {
        if (tileStep < 1) throw new IllegalArgumentException("Invalid RAW sample step");
        int tiles = width / 2;
        int count = tiles == 0 ? 0 : 1 + (tiles - 1) / tileStep;
        long extent = count == 0 ? 0 : (2L * (count - 1) * tileStep + 1) * pixelStride + 2;
        if (width < 0 || pixelStride < 2 || top < 0 || bottom < 0
                || top + extent > raw.limit() || bottom + extent > raw.limit()
                || count > coordinates.length || count > gray.length) {
            throw new IllegalArgumentException("Invalid Bayer row extent");
        }
        for (int x = 0; x < count; x++) {
            int offset = (int) (2L * x * tileStep * pixelStride);
            double sum = normalized(raw.getShort(top + offset) & 0xffff, 0)
                    + normalized(raw.getShort(top + offset + pixelStride) & 0xffff, 1)
                    + normalized(raw.getShort(bottom + offset) & 0xffff, 2)
                    + normalized(raw.getShort(bottom + offset + pixelStride) & 0xffff, 3);
            // The physical reference DNGs report a white level of 15000.
            coordinates[x] = (short) Math.round(sum * (15000.0 / 4));
        }
        curve.renderGray8(coordinates, 0, gray, 0, count);
    }
}

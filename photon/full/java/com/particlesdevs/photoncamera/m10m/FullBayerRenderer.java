package com.particlesdevs.photoncamera.m10m;

import android.graphics.Bitmap;
import java.nio.ByteBuffer;
import java.util.Collection;
import java.util.IdentityHashMap;
import java.util.Map;

/** Uses the selected RAW tone curve for sensor-resolution stills and an area-filtered viewfinder. */
final class FullBayerRenderer implements RawFrame.Renderer {
    static { System.loadLibrary("m10mbayer"); }
    private static final int PREVIEW_LONG_EDGE = 1280;
    private final Map<M10MToneCurve, ByteBuffer> tables = new IdentityHashMap<>();
    // Only the preview worker writes this bitmap. The UI copies it before admitting another frame.
    private Bitmap staging;

    FullBayerRenderer(Collection<M10MToneCurve> curves) {
        for (M10MToneCurve curve : curves) tables.put(curve, curve.directDisplayTable());
    }

    @Override public Bitmap render(RawFrame frame, M10MToneCurve curve, boolean preview) {
        int width = frame.crop.width(), height = frame.crop.height();
        int step = preview ? 1 + (Math.max(width, height) - 1) / PREVIEW_LONG_EDGE : 1;
        int w = 1 + (width - 1) / step, h = 1 + (height - 1) / step;
        Bitmap out;
        if (preview) {
            if (staging == null || staging.getWidth() != w || staging.getHeight() != h)
                staging = Bitmap.createBitmap(w, h, Bitmap.Config.ARGB_8888);
            out = staging;
        } else {
            out = Bitmap.createBitmap(w, h, Bitmap.Config.ARGB_8888);
        }
        boolean greenAtSensorOrigin = frame.cfa == 1 || frame.cfa == 2;
        boolean oddCropPhase = ((frame.crop.left ^ frame.crop.top) & 1) != 0;
        int offset = Math.addExact(Math.multiplyExact(frame.crop.top, frame.rowStride),
                Math.multiplyExact(frame.crop.left, frame.pixelStride));
        renderBitmap(frame.pixels, offset, width, height, frame.rowStride, frame.pixelStride,
                greenAtSensorOrigin != oddCropPhase, frame.black, frame.white, tables.get(curve), step, out);
        return out;
    }

    private static native void renderBitmap(ByteBuffer source, int offset, int width, int height,
            int rowStride, int pixelStride, boolean firstGreen, int[] black, int white,
            ByteBuffer curve, int step, Bitmap out);
}

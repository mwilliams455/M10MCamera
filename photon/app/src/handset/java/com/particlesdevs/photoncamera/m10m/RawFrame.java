package com.particlesdevs.photoncamera.m10m;

import android.graphics.Bitmap;
import android.graphics.Rect;
import android.hardware.camera2.CameraCharacteristics;
import android.hardware.camera2.CaptureRequest;
import android.hardware.camera2.CaptureResult;
import android.hardware.camera2.params.BlackLevelPattern;
import android.media.Image;
import android.os.Build;
import android.util.Size;
import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.util.Arrays;

/** One sensor frame and its own metadata. The Image owns the live buffer until detached(). */
final class RawFrame {
    interface Renderer {
        Bitmap render(RawFrame frame, M10MToneCurve curve, boolean preview);
    }
    final ByteBuffer pixels;
    final int width, height, rowStride, pixelStride;
    final Rect crop;
    final int[] black;
    final int white, cfa;
    final RawLayout layoutSource;
    final Integer requestedPixelMode, resultPixelMode;
    final Boolean usesBinningFactor;
    final Size binningFactor;
    final String blackSource, whiteSource;
    final CameraCharacteristics characteristics;
    final CaptureResult result;
    final long timestamp;

    RawFrame(Image image, CameraCharacteristics cc, CaptureResult result, CaptureRequest request, boolean hasRawAndPreview) {
        this.characteristics = cc;
        this.result = result;
        timestamp = image.getTimestamp();
        width = image.getWidth();
        height = image.getHeight();
        Image.Plane plane = image.getPlanes()[0];
        pixels = plane.getBuffer().slice().order(ByteOrder.nativeOrder());
        rowStride = plane.getRowStride();
        pixelStride = plane.getPixelStride();
        if (pixelStride < 2 || rowStride < (long)(width - 1) * pixelStride + 2
                || (long)(height - 1) * rowStride + (long)(width - 1) * pixelStride + 2 > pixels.limit()) {
            throw new IllegalArgumentException("Invalid RAW16 strides");
        }
        Integer layout = cc.get(CameraCharacteristics.SENSOR_INFO_COLOR_FILTER_ARRANGEMENT);
        if (layout == null || layout < 0 || layout > 3) throw new IllegalArgumentException("Requires 2×2 RGB Bayer RAW");
        boolean hasPixelModes = Build.VERSION.SDK_INT >= 31;
        requestedPixelMode = hasPixelModes ? request.get(CaptureRequest.SENSOR_PIXEL_MODE) : null;
        resultPixelMode = hasPixelModes ? result.get(CaptureResult.SENSOR_PIXEL_MODE) : null;
        usesBinningFactor = hasPixelModes ? result.get(CaptureResult.SENSOR_RAW_BINNING_FACTOR_USED) : null;
        binningFactor = hasPixelModes ? cc.get(CameraCharacteristics.SENSOR_INFO_BINNING_FACTOR) : null;
        boolean defaultPixelMode = (requestedPixelMode == null || requestedPixelMode == CaptureRequest.SENSOR_PIXEL_MODE_DEFAULT)
                && (resultPixelMode == null || resultPixelMode == CaptureResult.SENSOR_PIXEL_MODE_DEFAULT);
        layoutSource = RawLayout.regularBayer(hasRawAndPreview, defaultPixelMode, usesBinningFactor,
                binningFactor == null ? 0 : binningFactor.getWidth(), binningFactor == null ? 0 : binningFactor.getHeight());
        cfa = layout;
        crop = new Rect(image.getCropRect());
        Size full = cc.get(CameraCharacteristics.SENSOR_INFO_PIXEL_ARRAY_SIZE);
        Rect active = cc.get(CameraCharacteristics.SENSOR_INFO_PRE_CORRECTION_ACTIVE_ARRAY_SIZE);
        if (active == null) active = cc.get(CameraCharacteristics.SENSOR_INFO_ACTIVE_ARRAY_SIZE);
        // A smaller registered RAW stream already has its own coordinate system.
        if (full != null && full.getWidth() == width && full.getHeight() == height && active != null
                && !crop.intersect(active)) throw new IllegalArgumentException("Empty RAW active area");
        if (crop.width() < 2 || crop.height() < 2) throw new IllegalArgumentException("RAW crop is too small");
        Integer dynamicWhite = result.get(CaptureResult.SENSOR_DYNAMIC_WHITE_LEVEL);
        Integer fixedWhite = cc.get(CameraCharacteristics.SENSOR_INFO_WHITE_LEVEL);
        boolean useWhite = dynamicWhite != null && dynamicWhite > 0 && dynamicWhite <= 65535;
        white = useWhite ? dynamicWhite : fixedWhite == null ? 0 : fixedWhite;
        whiteSource = useWhite ? "capture" : "characteristics";
        BlackLevelPattern fixed = cc.get(CameraCharacteristics.SENSOR_BLACK_LEVEL_PATTERN);
        float[] dynamic = result.get(CaptureResult.SENSOR_DYNAMIC_BLACK_LEVEL);
        boolean useBlack = dynamic != null && dynamic.length == 4;
        if (useBlack) for (float level : dynamic)
            useBlack &= Float.isFinite(level) && level >= 0 && Math.round(level) < white;
        if (!useBlack && fixed == null) throw new IllegalArgumentException("Missing RAW black level");
        blackSource = useBlack ? "capture" : "characteristics";
        black = new int[4];
        for (int i = 0; i < 4; i++) {
            int x = (crop.left + (i & 1)) & 1;
            int y = (crop.top + (i >> 1)) & 1;
            black[i] = useBlack ? Math.round(dynamic[y * 2 + x]) : fixed.getOffsetForIndex(x, y);
            if (black[i] < 0 || white > 65535 || white <= black[i])
                throw new IllegalArgumentException("Invalid RAW black/white levels");
        }
    }

    private RawFrame(RawFrame frame, ByteBuffer copy) {
        characteristics = frame.characteristics; result = frame.result; timestamp = frame.timestamp;
        pixels = copy; width = frame.width; height = frame.height; rowStride = width * 2; pixelStride = 2;
        crop = frame.crop; black = frame.black; white = frame.white; cfa = frame.cfa;
        layoutSource = frame.layoutSource; requestedPixelMode = frame.requestedPixelMode; resultPixelMode = frame.resultPixelMode;
        usesBinningFactor = frame.usesBinningFactor; binningFactor = frame.binningFactor;
        blackSource = frame.blackSource; whiteSource = frame.whiteSource;
    }

    RawFrame detached() {
        ByteBuffer copy = ByteBuffer.allocateDirect(Math.multiplyExact(Math.multiplyExact(width, height), 2))
                .order(ByteOrder.nativeOrder());
        ByteBuffer source = pixels.duplicate().order(pixels.order());
        if (pixelStride == 2 && rowStride == width * 2) {
            source.limit(copy.capacity());
            copy.put(source);
        } else for (int y = 0; y < height; y++) {
            int start = y * rowStride;
            if (pixelStride == 2) {
                source.limit(start + width * 2).position(start);
                copy.put(source);
            } else {
                for (int x = 0; x < width; x++) copy.putShort(source.getShort(start + x * pixelStride));
            }
        }
        copy.flip();
        return new RawFrame(this, copy);
    }

    Bitmap renderProbe(M10MToneCurve curve, boolean preview) {
        int tiles = Math.max(crop.width(), crop.height()) / 2;
        int step = preview ? Math.max(1, (tiles + 639) / 640) : 1;
        int[] whites = new int[4];
        Arrays.fill(whites, white);
        M10MBayerProbe probe = new M10MBayerProbe(curve, black, whites);
        int w = 1 + (crop.width() / 2 - 1) / step;
        int h = 1 + (crop.height() / 2 - 1) / step;
        short[] linear = new short[w];
        byte[] gray = new byte[w];
        int[] rgb = new int[w];
        Bitmap bitmap = Bitmap.createBitmap(w, h, Bitmap.Config.ARGB_8888);
        for (int y = 0; y < h; y++) {
            int top = (crop.top + 2 * y * step) * rowStride + crop.left * pixelStride;
            probe.renderSampledRowPair(pixels, top, top + rowStride, crop.width(), pixelStride, step, linear, gray);
            for (int x = 0; x < w; x++) rgb[x] = 0xff000000 | (gray[x] & 255) * 0x010101;
            bitmap.setPixels(rgb, 0, w, 0, y, w, 1);
        }
        return bitmap;
    }

    JSONObject measurement() throws JSONException {
        int side = Math.min(64, Math.min(crop.width(), crop.height())) & ~1;
        int left = crop.left + (((crop.width() - side) / 2) & ~1);
        int top = crop.top + (((crop.height() - side) / 2) & ~1);
        long[] sums = new long[4];
        int[] clips = new int[4];
        for (int y = 0; y < side; y++) for (int x = 0; x < side; x++) {
            int phase = 2 * (y & 1) + (x & 1);
            int value = pixels.getShort((top + y) * rowStride + (left + x) * pixelStride) & 65535;
            sums[phase] += value;
            if (value >= white) clips[phase]++;
        }
        String[] layouts = {"RGGB", "GRBG", "GBRG", "BGGR"};
        JSONArray sites = new JSONArray();
        int samples = side * side / 4;
        for (int i = 0; i < 4; i++) {
            int row = (top + (i >> 1)) & 1, col = (left + (i & 1)) & 1;
            char color = layouts[cfa].charAt(row * 2 + col);
            double mean = sums[i] / (double)samples;
            sites.put(new JSONObject().put("channel", color == 'G' ? (row == 0 ? "G_even" : "G_odd") : String.valueOf(color))
                    .put("rawMean", mean).put("black", black[i]).put("white", white)
                    .put("meanAfterBlackOverRange", (mean - black[i]) / (white - black[i]))
                    .put("clippedFraction", clips[i] / (double)samples));
        }
        return new JSONObject().put("x", left).put("y", top).put("side", side).put("sites", sites);
    }
}

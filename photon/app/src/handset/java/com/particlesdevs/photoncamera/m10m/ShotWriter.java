package com.particlesdevs.photoncamera.m10m;

import android.content.ContentProviderOperation;
import android.content.ContentResolver;
import android.content.ContentValues;
import android.graphics.Bitmap;
import android.hardware.camera2.CaptureRequest;
import android.hardware.camera2.CaptureResult;
import android.hardware.camera2.DngCreator;
import android.hardware.camera2.params.MeteringRectangle;
import android.media.ExifInterface;
import android.net.Uri;
import android.os.Build;
import android.os.ParcelFileDescriptor;
import android.provider.MediaStore;
import android.util.Size;
import org.json.JSONArray;
import org.json.JSONObject;
import java.io.IOException;
import java.io.OutputStream;
import java.nio.charset.StandardCharsets;
import java.text.SimpleDateFormat;
import java.util.ArrayList;
import java.util.Date;
import java.util.Locale;

final class ShotWriter {
    private final ContentResolver resolver;
    private final String version, host;

    ShotWriter(ContentResolver resolver) { this(resolver, "0.1.0", "Camera2 calibration"); }
    ShotWriter(ContentResolver resolver, String version, String host) {
        this.resolver = resolver;
        this.version = version;
        this.host = host;
    }

    private Uri create(Uri collection, String path, String name, String mime, ArrayList<Uri> created) throws IOException {
        ContentValues values = new ContentValues();
        values.put(MediaStore.MediaColumns.DISPLAY_NAME, name);
        values.put(MediaStore.MediaColumns.MIME_TYPE, mime);
        values.put(MediaStore.MediaColumns.RELATIVE_PATH, path);
        values.put(MediaStore.MediaColumns.IS_PENDING, 1);
        Uri result = resolver.insert(collection, values);
        if (result == null) throw new IOException("Cannot create " + name);
        created.add(result);
        return result;
    }

    private OutputStream output(Uri uri) throws IOException {
        OutputStream stream = resolver.openOutputStream(uri, "w");
        if (stream == null) throw new IOException("Cannot open capture output");
        return stream;
    }

    private static JSONArray afRegions(MeteringRectangle[] regions) throws org.json.JSONException {
        if (regions == null) return null;
        JSONArray list = new JSONArray();
        for (MeteringRectangle region : regions) {
            list.put(new JSONArray(new int[]{region.getX(), region.getY(), region.getWidth(),
                    region.getHeight(), region.getMeteringWeight()}));
        }
        return list;
    }

    String save(RawFrame frame, RawLens lens, String activeId, M10MToneCurve.Contrast contrast,
                M10MToneCurve curve, RawFrame.Renderer renderer, int rotation, int originalRowStride, int originalPixelStride,
                Double rawFps, Double previewFps) throws Exception {
        String stamp = new SimpleDateFormat("yyyyMMdd_HHmmss_SSS", Locale.ROOT).format(new Date());
        String stem = "M10M_" + stamp + "_" + Long.toHexString(frame.timestamp);
        ArrayList<Uri> created = new ArrayList<>();
        try {
            Uri images = MediaStore.Images.Media.getContentUri(MediaStore.VOLUME_EXTERNAL_PRIMARY);
            Uri jpeg = create(images, "DCIM/M10M", stem + ".jpg", "image/jpeg", created);
            Uri dng = create(images, "DCIM/M10M", stem + ".dng", "image/x-adobe-dng", created);
            Uri json = create(MediaStore.Downloads.getContentUri(MediaStore.VOLUME_EXTERNAL_PRIMARY),
                    "Download/M10M", stem + ".json", "application/json", created);
            int exif = new int[]{1, 6, 3, 8}[(rotation % 360) / 90];
            try (DngCreator creator = new DngCreator(frame.characteristics, frame.result); OutputStream stream = output(dng)) {
                creator.setOrientation(exif).writeByteBuffer(stream, new Size(frame.width, frame.height), frame.pixels.duplicate(), 0);
            }
            Bitmap bitmap = renderer.render(frame, curve, false);
            int jpegWidth = bitmap.getWidth(), jpegHeight = bitmap.getHeight();
            try (OutputStream stream = output(jpeg)) {
                if (!bitmap.compress(Bitmap.CompressFormat.JPEG, 95, stream)) throw new IOException("JPEG compression failed");
            } finally { bitmap.recycle(); }
            try (ParcelFileDescriptor fd = resolver.openFileDescriptor(jpeg, "rw")) {
                if (fd == null) throw new IOException("Cannot write JPEG orientation");
                ExifInterface tags = new ExifInterface(fd.getFileDescriptor());
                tags.setAttribute(ExifInterface.TAG_ORIENTATION, Integer.toString(exif));
                tags.setAttribute(ExifInterface.TAG_SOFTWARE, "M10M Camera " + version);
                tags.saveAttributes();
            }
            JSONObject info = new JSONObject().put("build", version).put("host", host).put("stem", stem)
                    .put("deviceManufacturer", Build.MANUFACTURER).put("deviceModel", Build.MODEL)
                    .put("contrast", contrast.name()).put("sourceFrames", 1)
                    .put("openCameraId", lens.openId).put("physicalOutputId", lens.physicalId == null ? JSONObject.NULL : lens.physicalId)
                    .put("activePhysicalId", activeId == null ? JSONObject.NULL : activeId)
                    .put("sensorTimestampNs", Long.toString(frame.timestamp)).put("sensorOrientationDegrees", lens.orientation)
                    .put("rotationDegrees", rotation).put("cfa", new String[]{"RGGB","GRBG","GBRG","BGGR"}[frame.cfa])
                    .put("rawWidth", frame.width).put("rawHeight", frame.height)
                    .put("bayerLayoutSource", frame.layoutSource.name())
                    .put("requestedSensorPixelMode", frame.requestedPixelMode == null ? JSONObject.NULL : frame.requestedPixelMode)
                    .put("resultSensorPixelMode", frame.resultPixelMode == null ? JSONObject.NULL : frame.resultPixelMode)
                    .put("rawBinningFactorUsed", frame.usesBinningFactor == null ? JSONObject.NULL : frame.usesBinningFactor)
                    .put("sensorBinningFactor", frame.binningFactor == null ? JSONObject.NULL :
                            new JSONArray(new int[]{frame.binningFactor.getWidth(), frame.binningFactor.getHeight()}))
                    .put("inputRowStrideBytes", originalRowStride).put("inputPixelStrideBytes", originalPixelStride)
                    .put("cropLTRB", new JSONArray(new int[]{frame.crop.left, frame.crop.top, frame.crop.right, frame.crop.bottom}))
                    .put("jpegWidth", jpegWidth).put("jpegHeight", jpegHeight)
                    .put("matchedRawFps", rawFps == null ? JSONObject.NULL : rawFps)
                    .put("previewDeliveredFps", previewFps == null ? JSONObject.NULL : previewFps)
                    .put("blackLevelSource", frame.blackSource).put("whiteLevelSource", frame.whiteSource)
                    .put("centrePatch", frame.measurement());
            if (jpegWidth == frame.crop.width() && jpegHeight == frame.crop.height()) {
                info.put("jpegReconstruction", "bilinear-bayer-luma-v1")
                        .put("linearRgbWeights", new JSONArray(new double[]{0.25, 0.5, 0.25}));
            } else {
                info.put("jpegReconstruction", "bayer-tile-average")
                        .put("bayerTileWeights", new JSONArray(new double[]{0.25, 0.25, 0.25, 0.25}));
            }
            info.put("iso", frame.result.get(CaptureResult.SENSOR_SENSITIVITY));
            info.put("exposureNs", frame.result.get(CaptureResult.SENSOR_EXPOSURE_TIME));
            info.put("focalLengthMm", frame.result.get(CaptureResult.LENS_FOCAL_LENGTH));
            info.put("afMode", frame.result.get(CaptureResult.CONTROL_AF_MODE));
            info.put("afState", frame.result.get(CaptureResult.CONTROL_AF_STATE));
            Float focus = frame.result.get(CaptureResult.LENS_FOCUS_DISTANCE);
            if (focus != null && Float.isFinite(focus)) info.put("lensFocusDistanceDiopters", (double) focus);
            CaptureRequest request = frame.result.getRequest();
            if (request != null) info.put("requestedAfRegionsXYWHWeight", afRegions(request.get(CaptureRequest.CONTROL_AF_REGIONS)));
            info.put("reportedAfRegionsXYWHWeight", afRegions(frame.result.get(CaptureResult.CONTROL_AF_REGIONS)));
            try (OutputStream stream = output(json)) { stream.write(info.toString(2).getBytes(StandardCharsets.UTF_8)); }
            ArrayList<ContentProviderOperation> publish = new ArrayList<>();
            for (Uri item : created) publish.add(ContentProviderOperation.newUpdate(item)
                    .withValue(MediaStore.MediaColumns.IS_PENDING, 0).withExpectedCount(1).build());
            resolver.applyBatch(MediaStore.AUTHORITY, publish);
            return stem;
        } catch (Exception e) {
            for (Uri item : created) {
                try { resolver.delete(item, null, null); } catch (RuntimeException cleanup) { e.addSuppressed(cleanup); }
            }
            throw e;
        }
    }
}

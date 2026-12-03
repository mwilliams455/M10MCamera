package com.particlesdevs.photoncamera.m10m;

import android.graphics.Bitmap;
import android.graphics.ImageFormat;
import android.hardware.camera2.*;
import android.hardware.camera2.params.OutputConfiguration;
import android.hardware.camera2.params.SessionConfiguration;
import android.media.Image;
import android.media.ImageReader;
import android.os.Handler;
import android.os.SystemClock;
import android.util.Log;
import java.util.Collections;
import java.util.EnumMap;
import java.util.LinkedHashMap;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.atomic.AtomicBoolean;

/** All Camera2 state and Image ownership live on the camera handler. */
final class RawCamera {
    interface Listener {
        void preview(RawCamera source, Bitmap bitmap);
        void status(RawCamera source, String message, boolean canShoot);
    }
    private static final class Shot {
        final M10MToneCurve.Contrast contrast;
        final int rotation;
        Shot(M10MToneCurve.Contrast contrast, int rotation) { this.contrast = contrast; this.rotation = rotation; }
    }
    private static final class Metadata {
        final CaptureResult result;
        final String activeId;
        final Shot shot;
        Metadata(CaptureResult result, String activeId, Shot shot) { this.result = result; this.activeId = activeId; this.shot = shot; }
    }

    private final CameraManager manager;
    final RawLens lens;
    private final Handler handler, ui;
    private final ExecutorService writer;
    private final ShotWriter files;
    private final Listener listener;
    private final EnumMap<M10MToneCurve.Contrast, M10MToneCurve> curves;
    private final LinkedHashMap<Long, Image> images = new LinkedHashMap<>();
    private final LinkedHashMap<Long, Metadata> results = new LinkedHashMap<>();
    private final AtomicBoolean previewPosted = new AtomicBoolean();
    private CameraDevice device;
    private CameraCaptureSession session;
    private ImageReader reader;
    private Shot pending;
    private boolean ready, saving, closed;
    private long lastPreview;
    volatile M10MToneCurve.Contrast contrast;

    RawCamera(CameraManager manager, RawLens lens, Handler handler, Handler ui, ExecutorService writer,
              ShotWriter files, Listener listener, EnumMap<M10MToneCurve.Contrast, M10MToneCurve> curves,
              M10MToneCurve.Contrast contrast) {
        this.manager = manager; this.lens = lens; this.handler = handler; this.ui = ui; this.writer = writer;
        this.files = files; this.listener = listener; this.curves = curves; this.contrast = contrast;
    }

    void start() {
        try {
            reader = ImageReader.newInstance(lens.size.getWidth(), lens.size.getHeight(), ImageFormat.RAW_SENSOR, 5);
            reader.setOnImageAvailableListener(this::readImages, handler);
            manager.openCamera(lens.openId, new CameraDevice.StateCallback() {
                public void onOpened(CameraDevice opened) {
                    if (closed) { opened.close(); return; }
                    device = opened;
                    configure();
                }
                public void onDisconnected(CameraDevice opened) {
                    opened.close();
                    if (!closed) fail("Camera disconnected");
                }
                public void onError(CameraDevice opened, int error) {
                    opened.close();
                    if (!closed) fail("Camera error " + error);
                }
            }, handler);
        } catch (CameraAccessException | RuntimeException e) { fail(message(e)); }
    }

    private void configure() {
        try {
            OutputConfiguration output = new OutputConfiguration(reader.getSurface());
            if (lens.physicalId != null) output.setPhysicalCameraId(lens.physicalId);
            SessionConfiguration config = new SessionConfiguration(SessionConfiguration.SESSION_REGULAR,
                    Collections.singletonList(output), handler::post, new CameraCaptureSession.StateCallback() {
                public void onConfigured(CameraCaptureSession configured) {
                    if (closed) { configured.close(); return; }
                    session = configured;
                    try {
                        configured.setRepeatingRequest(request(null), captures, handler);
                        handler.postDelayed(() -> {
                            if (!closed && !ready) fail("No matched RAW frame from this camera");
                        }, 20000);
                    } catch (CameraAccessException | RuntimeException e) { fail(message(e)); }
                }
                public void onConfigureFailed(CameraCaptureSession failed) {
                    if (!closed) fail("Camera declined the RAW stream");
                }
            });
            device.createCaptureSession(config);
        } catch (CameraAccessException | RuntimeException e) { fail(message(e)); }
    }

    private CaptureRequest request(Shot shot) throws CameraAccessException {
        CaptureRequest.Builder builder = device.createCaptureRequest(CameraDevice.TEMPLATE_PREVIEW);
        builder.addTarget(reader.getSurface());
        builder.set(CaptureRequest.CONTROL_MODE, CaptureRequest.CONTROL_MODE_AUTO);
        int[] modes = lens.cc.get(CameraCharacteristics.CONTROL_AF_AVAILABLE_MODES);
        if (modes != null) for (int mode : modes) if (mode == CaptureRequest.CONTROL_AF_MODE_CONTINUOUS_PICTURE) {
            builder.set(CaptureRequest.CONTROL_AF_MODE, mode);
            break;
        }
        builder.setTag(shot);
        return builder.build();
    }

    void shoot(M10MToneCurve.Contrast selection, int rotation) {
        if (closed || !ready || saving || pending != null) return;
        Shot shot = new Shot(selection, rotation);
        pending = shot;
        status("Capturing…", false);
        try {
            session.capture(request(shot), captures, handler);
            handler.postDelayed(() -> { if (pending == shot) captureError("Timed out waiting for the shutter frame"); }, 12000);
        } catch (CameraAccessException | RuntimeException e) { captureError(message(e)); }
    }

    private final CameraCaptureSession.CaptureCallback captures = new CameraCaptureSession.CaptureCallback() {
        @Override public void onCaptureCompleted(CameraCaptureSession s, CaptureRequest r, TotalCaptureResult total) {
            if (closed) return;
            Shot shot = (Shot) r.getTag();
            CaptureResult result = lens.physicalId == null ? total : total.getPhysicalCameraResults().get(lens.physicalId);
            Long time = result == null ? null : result.get(CaptureResult.SENSOR_TIMESTAMP);
            if (time == null) {
                if (shot != null && pending == shot) captureError("Camera omitted RAW capture metadata");
                return;
            }
            Metadata meta = new Metadata(result, total.get(CaptureResult.LOGICAL_MULTI_CAMERA_ACTIVE_PHYSICAL_ID), shot);
            Image image = images.remove(time);
            if (image != null) process(image, meta);
            else {
                results.put(time, meta);
                while (results.size() > 16) results.remove(results.keySet().iterator().next());
            }
        }
        @Override public void onCaptureFailed(CameraCaptureSession s, CaptureRequest r, CaptureFailure failure) {
            if (!closed && pending != null && r.getTag() == pending) captureError("Sensor capture failed");
        }
    };

    private void readImages(ImageReader source) {
        if (closed) return;
        try {
            Image image;
            while (!closed && (image = source.acquireNextImage()) != null) {
                long time = image.getTimestamp();
                Metadata meta = results.remove(time);
                if (meta != null) process(image, meta);
                else {
                    Image previous = images.put(time, image);
                    if (previous != null) previous.close();
                    while (images.size() > 3) images.remove(images.keySet().iterator().next()).close();
                }
            }
        } catch (RuntimeException e) { fail(message(e)); }
    }

    private void process(Image image, Metadata meta) {
        boolean still = meta.shot != null && meta.shot == pending;
        try (Image owned = image) {
            long now = SystemClock.elapsedRealtime();
            boolean preview = !previewPosted.get() && (now - lastPreview >= 120 || !ready);
            if (!still && !preview) return;
            RawFrame frame = new RawFrame(owned, lens.cc, meta.result);
            if (preview) {
                int tiles = Math.max(frame.crop.width(), frame.crop.height()) / 2;
                Bitmap bitmap = frame.render(curves.get(still ? meta.shot.contrast : contrast), Math.max(1, (tiles + 639) / 640));
                lastPreview = now;
                previewPosted.set(true);
                ui.post(() -> { try { listener.preview(this, bitmap); } finally { previewPosted.set(false); } });
                if (!ready) { ready = true; status("Ready", true); }
            }
            if (still) {
                RawFrame copy = frame.detached();
                int rowStride = frame.rowStride, pixelStride = frame.pixelStride;
                saving = true;
                pending = null;
                status("Saving JPEG, DNG and measurements…", false);
                writer.execute(() -> {
                    String text;
                    try {
                        String stem = files.save(copy, lens, meta.activeId, meta.shot.contrast,
                                curves.get(meta.shot.contrast), meta.shot.rotation, rowStride, pixelStride);
                        text = "Saved " + stem.substring(0, 20);
                    } catch (Exception e) {
                        Log.e("M10M", "Save failed", e);
                        text = "Save failed · " + message(e);
                    }
                    final String outcome = text;
                    handler.post(() -> { saving = false; if (!closed) status(outcome, ready); });
                });
            }
        } catch (RuntimeException e) {
            if (still) { saving = false; captureError(message(e)); }
            else fail(message(e));
        }
    }

    private void captureError(String text) { pending = null; if (!closed) status(text, ready && !saving); }
    private void status(String text, boolean canShoot) { ui.post(() -> listener.status(this, text, canShoot)); }
    private static String message(Exception e) { return e.getMessage() == null ? e.getClass().getSimpleName() : e.getMessage(); }
    private void fail(String reason) {
        if (closed) return;
        Log.w("M10M", reason);
        status(reason, false);
        close();
    }

    void close() {
        if (closed) return;
        closed = true;
        pending = null;
        if (session != null) session.close();
        if (device != null) device.close();
        for (Image image : images.values()) image.close();
        images.clear();
        results.clear();
        if (reader != null) reader.close();
    }
}

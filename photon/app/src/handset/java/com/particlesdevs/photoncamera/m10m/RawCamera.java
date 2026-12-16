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
import android.view.Surface;
import java.util.Collections;
import java.util.EnumMap;
import java.util.LinkedHashMap;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.atomic.AtomicBoolean;

/** The handler pairs metadata and pixels, then lends at most one live Image to the preview worker. */
final class RawCamera {
    interface Listener {
        void preview(RawCamera source, Bitmap bitmap);
        void status(RawCamera source, String message, boolean canShoot);
        default void saved(RawCamera source, String stem) {}
    }
    interface RepeatingRequest { void submit(Object shutterTag) throws CameraAccessException; }
    private static final class Shot {
        final M10MToneCurve.Contrast contrast;
        final int rotation;
        final Double rawFps, previewFps;
        Shot(M10MToneCurve.Contrast contrast, int rotation, Double rawFps, Double previewFps) {
            this.contrast = contrast; this.rotation = rotation; this.rawFps = rawFps; this.previewFps = previewFps;
        }
    }
    private static final class Cadence {
        final long[] times = new long[32];
        int next, count;
        synchronized void record(long ns) {
            if (count > 0 && ns <= times[(next + times.length - 1) % times.length]) return;
            times[next] = ns;
            next = (next + 1) % times.length;
            count = Math.min(count + 1, times.length);
        }
        synchronized Double fps() {
            if (count < 2) return null;
            long first = times[(next + times.length - count) % times.length];
            long last = times[(next + times.length - 1) % times.length];
            return (count - 1) * 1e9 / (last - first);
        }
    }
    private static final class Metadata {
        final CaptureResult result;
        final CaptureRequest request;
        final boolean hasRawAndPreview;
        final String activeId;
        final Shot shot;
        Metadata(CaptureResult result, CaptureRequest request, boolean hasRawAndPreview, String activeId, Shot shot) {
            this.result = result; this.request = request; this.hasRawAndPreview = hasRawAndPreview;
            this.activeId = activeId; this.shot = shot;
        }
    }

    private final CameraManager manager;
    final RawLens lens;
    private final Handler handler, ui;
    private final ExecutorService previewWorker, writer;
    private final ShotWriter files;
    private final RawFrame.Renderer renderer;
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
    private final Cadence matchedCadence = new Cadence(), deliveredCadence = new Cadence();
    private long taggedResults, matchedFrames, lastImageTime, lastResultTime;
    volatile M10MToneCurve.Contrast contrast;

    RawCamera(CameraManager manager, RawLens lens, Handler handler, Handler ui, ExecutorService previewWorker, ExecutorService writer,
              ShotWriter files, Listener listener, EnumMap<M10MToneCurve.Contrast, M10MToneCurve> curves,
              M10MToneCurve.Contrast contrast) {
        this(manager, lens, handler, ui, previewWorker, writer, files, listener, curves, contrast, RawFrame::renderProbe);
    }

    RawCamera(CameraManager manager, RawLens lens, Handler handler, Handler ui, ExecutorService previewWorker, ExecutorService writer,
              ShotWriter files, Listener listener, EnumMap<M10MToneCurve.Contrast, M10MToneCurve> curves,
              M10MToneCurve.Contrast contrast, RawFrame.Renderer renderer) {
        this.manager = manager; this.lens = lens; this.handler = handler; this.ui = ui;
        this.previewWorker = previewWorker; this.writer = writer;
        this.files = files; this.listener = listener; this.curves = curves; this.contrast = contrast;
        this.renderer = renderer;
    }

    Surface createRawOutput() {
        reader = ImageReader.newInstance(lens.size.getWidth(), lens.size.getHeight(), ImageFormat.RAW_SENSOR, 5);
        reader.setOnImageAvailableListener(this::readImages, handler);
        return reader.getSurface();
    }

    void start() {
        try {
            createRawOutput();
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
        shoot(selection, rotation, tag -> session.setRepeatingRequest(request((Shot) tag), captures, handler));
    }

    void shoot(M10MToneCurve.Contrast selection, int rotation, RepeatingRequest repeat) {
        if (closed || !ready || saving || pending != null) {
            if (!closed) status(saving || pending != null ? "Shot in progress" : "Waiting for RAW", false);
            return;
        }
        Shot shot = new Shot(selection, rotation, matchedCadence.fps(), deliveredCadence.fps());
        pending = shot;
        status("Capturing…", false);
        taggedResults = 0;
        long atShutter = matchedFrames;
        try {
            // A new repeating request fences out pre-tap/in-flight frames on every sensor clock.
            // Any one of its matched exposures can satisfy the shutter if the reader dropped an earlier one.
            repeat.submit(shot);
            handler.postDelayed(() -> {
                if (pending == shot) {
                    Log.w("M10M", "Shutter timeout on " + lens.label + ", tagged results " + taggedResults
                            + ", matched frames " + (matchedFrames - atShutter) + ", last RAW/result ns "
                            + lastImageTime + "/" + lastResultTime);
                    captureError("Timed out waiting for a new RAW exposure");
                }
            }, 30000);
        } catch (CameraAccessException | RuntimeException e) { captureError(message(e)); }
    }

    private final CameraCaptureSession.CaptureCallback captures = new CameraCaptureSession.CaptureCallback() {
        @Override public void onCaptureCompleted(CameraCaptureSession s, CaptureRequest r, TotalCaptureResult total) {
            acceptResult(r, r.getTag(), total, false);
        }
        @Override public void onCaptureFailed(CameraCaptureSession s, CaptureRequest r, CaptureFailure failure) {
            if (!closed && pending != null && r.getTag() == pending)
                Log.w("M10M", "Dropped shutter exposure " + failure.getFrameNumber() + " on " + lens.label);
        }
    };

    void acceptResult(CaptureRequest request, Object tag, TotalCaptureResult total, boolean hasRawAndPreview) {
        if (closed) return;
        Shot shot = tag instanceof Shot ? (Shot) tag : null;
        if (shot != null && shot == pending) taggedResults++;
        CaptureResult result = lens.physicalId == null ? total : total.getPhysicalCameraResults().get(lens.physicalId);
        Long time = result == null ? null : result.get(CaptureResult.SENSOR_TIMESTAMP);
        if (time == null) return;
        lastResultTime = time;
        Metadata meta = new Metadata(result, request, hasRawAndPreview,
                total.get(CaptureResult.LOGICAL_MULTI_CAMERA_ACTIVE_PHYSICAL_ID), shot);
        Image image = images.remove(time);
        if (image != null) process(image, meta);
        else {
            results.put(time, meta);
            while (results.size() > 16) results.remove(results.keySet().iterator().next());
        }
    }

    private void readImages(ImageReader source) {
        if (closed) return;
        try {
            // Leave the camera handler available for result and shutter callbacks during heavy RAW delivery.
            Image image = source.acquireLatestImage();
            if (image == null) return;
            long time = image.getTimestamp();
            lastImageTime = time;
            Metadata meta = results.remove(time);
            if (meta != null) process(image, meta);
            else {
                Image previous = images.put(time, image);
                if (previous != null) previous.close();
                // With one image rendering, keeping at most two unmatched leaves two slots for acquireLatestImage.
                while (images.size() > 2) images.remove(images.keySet().iterator().next()).close();
            }
        } catch (RuntimeException e) { fail(message(e)); }
    }

    private void process(Image image, Metadata meta) {
        boolean still = meta.shot != null && meta.shot == pending;
        matchedFrames++;
        matchedCadence.record(image.getTimestamp());
        boolean passedToPreview = false;
        try {
            boolean preview = !previewPosted.get();
            if (!still && !preview) return;
            RawFrame frame = new RawFrame(image, lens.cc, meta.result, meta.request, meta.hasRawAndPreview);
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
                                curves.get(meta.shot.contrast), renderer, meta.shot.rotation, rowStride, pixelStride,
                                meta.shot.rawFps, meta.shot.previewFps);
                        ui.post(() -> listener.saved(this, stem));
                        text = "Saved " + stem.substring(0, 20);
                    } catch (Exception e) {
                        Log.e("M10M", "Save failed", e);
                        text = "Save failed · " + message(e);
                    }
                    final String outcome = text;
                    handler.post(() -> { saving = false; if (!closed) status(outcome, ready); });
                });
            }
            if (preview) {
                previewPosted.set(true);
                M10MToneCurve.Contrast selected = still ? meta.shot.contrast : contrast;
                previewWorker.execute(() -> renderPreview(image, frame, selected));
                passedToPreview = true;
            }
        } catch (RuntimeException e) {
            if (still) { saving = false; captureError(message(e)); }
            else fail(message(e));
        } finally {
            if (!passedToPreview) image.close();
        }
    }

    private void renderPreview(Image image, RawFrame frame, M10MToneCurve.Contrast selected) {
        try (Image owned = image) {
            Bitmap bitmap = renderer.render(frame, curves.get(selected), true);
            ui.post(() -> {
                try {
                    if (selected == contrast) {
                        listener.preview(this, bitmap);
                        deliveredCadence.record(SystemClock.elapsedRealtimeNanos());
                    }
                } finally { previewPosted.set(false); }
            });
            handler.post(() -> {
                if (!closed && !ready) { ready = true; status("Ready", true); }
            });
        } catch (RuntimeException e) {
            previewPosted.set(false);
            handler.post(() -> fail(message(e)));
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
        if (reader != null) {
            reader.setOnImageAvailableListener(null, null);
            previewWorker.execute(reader::close);
        }
    }
}

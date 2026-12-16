package com.particlesdevs.photoncamera.m10m;

import android.app.Activity;
import android.content.Context;
import android.content.SharedPreferences;
import android.graphics.Bitmap;
import android.hardware.camera2.*;
import android.os.Handler;
import android.os.Looper;
import android.os.Build;
import android.view.Surface;
import android.view.View;
import android.widget.Button;
import com.google.android.material.dialog.MaterialAlertDialogBuilder;
import com.particlesdevs.photoncamera.R;
import com.particlesdevs.photoncamera.BuildConfig;
import com.particlesdevs.photoncamera.api.CameraEventsListener;
import java.io.IOException;
import java.io.InputStream;
import java.util.EnumMap;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

/** A RAW output of Photon's open Camera2 session. Photon owns the device, controls and repeating request. */
public final class PhotonM10M implements RawCamera.Listener {
    public interface Repeat { void submit(Object tag) throws CameraAccessException; }

    private static final String[] LABELS = {"Low", "Standard", "High"};
    private final Activity activity;
    private final Handler handler;
    private final ExecutorService preview, writer;
    private final CameraEventsListener events;
    private final RawCamera raw;
    private final Surface processedPreview;
    private final boolean canSelectPixelMode;
    public final Surface output;
    private volatile boolean closed;

    public PhotonM10M(Activity activity, Handler handler, String deviceId, String physicalId,
                      Surface processedPreview, CameraEventsListener events) throws CameraAccessException, IOException {
        this.activity = activity; this.handler = handler; this.events = events;
        this.processedPreview = processedPreview;
        CameraManager manager = activity.getSystemService(CameraManager.class);
        CameraCharacteristics opened = manager.getCameraCharacteristics(deviceId);
        CameraCharacteristics cc = physicalId == null ? opened : manager.getCameraCharacteristics(physicalId);
        canSelectPixelMode = Build.VERSION.SDK_INT >= 31
                && opened.getAvailableCaptureRequestKeys().contains(CaptureRequest.SENSOR_PIXEL_MODE);
        RawLens lens = RawLens.selected(deviceId, physicalId, cc);
        EnumMap<M10MToneCurve.Contrast, M10MToneCurve> curves = new EnumMap<>(M10MToneCurve.Contrast.class);
        for (M10MToneCurve.Contrast c : M10MToneCurve.Contrast.values())
            try (InputStream in = activity.getAssets().open(c.assetPath)) { curves.put(c, M10MToneCurve.load(c, in)); }
        preview = Executors.newSingleThreadExecutor();
        writer = Executors.newSingleThreadExecutor();
        raw = new RawCamera(manager, lens, handler, new Handler(Looper.getMainLooper()), preview, writer,
                new ShotWriter(activity.getContentResolver(), BuildConfig.VERSION_NAME, "PhotonCamera"), this, curves, selected(activity),
                new FullBayerRenderer(curves.values()));
        try { output = raw.createRawOutput(); }
        catch (RuntimeException e) { raw.close(); preview.shutdown(); writer.shutdown(); throw e; }
        activity.runOnUiThread(() -> {
            if (closed) return;
            PhotonM10MView view = activity.findViewById(R.id.m10m_raw_view);
            if (view != null) { view.reset(); view.owner = this; view.message("Opening M10M RAW…"); }
        });
    }

    private static SharedPreferences prefs(Context c) { return c.getSharedPreferences("m10m_profile", Context.MODE_PRIVATE); }
    private static M10MToneCurve.Contrast selected(Context context) {
        String old = context.getSharedPreferences("HandsetActivity", Context.MODE_PRIVATE).getString("contrast", "STANDARD");
        String name = prefs(context).getString("contrast", old);
        for (M10MToneCurve.Contrast c : M10MToneCurve.Contrast.values()) if (c.name().equals(name)) return c;
        return M10MToneCurve.Contrast.STANDARD;
    }

    public static void setMode(Activity activity, boolean active) {
        PhotonM10MView view = activity.findViewById(R.id.m10m_raw_view);
        Button control = activity.findViewById(R.id.m10m_contrast);
        if (view == null || control == null) return;
        if (!active) view.reset();
        view.setVisibility(active ? View.VISIBLE : View.GONE);
        control.setVisibility(active ? View.VISIBLE : View.GONE);
        if (!active) return;
        control.setText("Contrast · " + LABELS[selected(activity).ordinal()]);
        control.setOnClickListener(v -> new MaterialAlertDialogBuilder(activity).setTitle("M10M contrast")
                .setSingleChoiceItems(LABELS, selected(activity).ordinal(), (dialog, index) -> {
                    M10MToneCurve.Contrast c = M10MToneCurve.Contrast.values()[index];
                    prefs(activity).edit().putString("contrast", c.name()).apply();
                    if (view.owner != null) view.owner.raw.contrast = c;
                    control.setText("Contrast · " + LABELS[index]);
                    dialog.dismiss();
                }).show());
    }

    public static void unavailable(Activity activity, String reason) {
        activity.runOnUiThread(() -> {
            PhotonM10MView view = activity.findViewById(R.id.m10m_raw_view);
            if (view != null && view.getVisibility() == View.VISIBLE) { view.reset(); view.message(reason); }
        });
    }

    public void targetRawAndPreview(CaptureRequest.Builder builder, Object shutter) {
        builder.addTarget(processedPreview);
        builder.addTarget(output);
        builder.setTag(M10MRequestTag.paired(this, shutter, builder.build().getTag()));
    }

    public static Object tagFocusRequest(CaptureRequest.Builder builder, int generation) {
        Object current = builder.build().getTag();
        if (current instanceof M10MRequestTag) {
            M10MRequestTag tap = ((M10MRequestTag) current).nextTap();
            builder.setTag(tap);
            return tap.focus;
        }
        builder.setTag(generation);
        return generation;
    }
    public void useDefaultPixelMode(CaptureRequest.Builder builder) {
        if (canSelectPixelMode) builder.set(CaptureRequest.SENSOR_PIXEL_MODE, CaptureRequest.SENSOR_PIXEL_MODE_DEFAULT);
    }
    public void result(CaptureRequest request, TotalCaptureResult metadata) {
        Object value = request.getTag();
        if (!closed && value instanceof M10MRequestTag && ((M10MRequestTag) value).stream == this) {
            raw.acceptResult(request, ((M10MRequestTag) value).shutter, metadata, true);
        }
    }

    public void shutter(int rotation, Repeat repeat) {
        M10MToneCurve.Contrast contrast = selected(activity);
        handler.post(() -> { if (!closed) raw.shoot(contrast, rotation, repeat::submit); });
    }

    @Override public void preview(RawCamera source, Bitmap image) {
        PhotonM10MView view = activity.findViewById(R.id.m10m_raw_view);
        if (closed || view == null || view.owner != this) return;
        view.frame(image, source.lens.orientation);
    }
    @Override public void status(RawCamera source, String message, boolean canShoot) {
        PhotonM10MView view = activity.findViewById(R.id.m10m_raw_view);
        if (closed || view == null || view.owner != this) return;
        view.message("Ready".equals(message) || message.startsWith("Saved ") ? "" : message);
        View button = activity.findViewById(R.id.shutter_button);
        if (button != null) { button.setActivated(canShoot); button.setClickable(canShoot); }
    }
    @Override public void saved(RawCamera source, String stem) {
        if (!closed) events.notifyImageSavedStatus(true, null);
    }

    public void close() {
        if (closed) return;
        closed = true;
        Runnable release = () -> { raw.close(); preview.shutdown(); writer.shutdown(); };
        if (Looper.myLooper() == handler.getLooper() || !handler.post(release)) release.run();
        activity.runOnUiThread(() -> {
            PhotonM10MView view = activity.findViewById(R.id.m10m_raw_view);
            if (view != null && view.owner == this) view.reset();
        });
    }
}

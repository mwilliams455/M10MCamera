package com.particlesdevs.photoncamera.m10m;

import android.Manifest;
import android.app.Activity;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.graphics.*;
import android.hardware.Sensor;
import android.hardware.SensorManager;
import android.hardware.camera2.CameraAccessException;
import android.hardware.camera2.CameraManager;
import android.net.Uri;
import android.os.*;
import android.provider.Settings;
import android.view.*;
import android.widget.*;
import com.particlesdevs.photoncamera.control.Gravity;
import java.io.IOException;
import java.io.InputStream;
import java.util.ArrayList;
import java.util.EnumMap;
import java.util.List;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public final class HandsetActivity extends Activity implements RawCamera.Listener {
    private final EnumMap<M10MToneCurve.Contrast, M10MToneCurve> curves = new EnumMap<>(M10MToneCurve.Contrast.class);
    private final Handler ui = new Handler(Looper.getMainLooper());
    private final ExecutorService writer = Executors.newSingleThreadExecutor();
    private final ExecutorService previewWorker = Executors.newSingleThreadExecutor();
    private final HandlerThread cameraThread = new HandlerThread("M10M camera");
    private Handler worker;
    private CameraManager manager;
    private Gravity gravity;
    private List<RawLens> lenses = new ArrayList<>();
    private int selected;
    private RawCamera camera;
    private M10MToneCurve.Contrast contrast = M10MToneCurve.Contrast.STANDARD;
    private boolean resumed, asked, curvesReady;
    private Finder finder;
    private Button lensButton, shutter;
    private TextView message;

    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        cameraThread.start();
        worker = new Handler(cameraThread.getLooper());
        manager = getSystemService(CameraManager.class);
        SensorManager sensors = getSystemService(SensorManager.class);
        if (sensors.getDefaultSensor(Sensor.TYPE_GRAVITY) != null) gravity = new Gravity(sensors);
        String saved = getPreferences(MODE_PRIVATE).getString("contrast", contrast.name());
        for (M10MToneCurve.Contrast c : M10MToneCurve.Contrast.values()) if (c.name().equals(saved)) contrast = c;
        drawControls();
        try {
            for (M10MToneCurve.Contrast c : M10MToneCurve.Contrast.values())
                try (InputStream stream = getAssets().open(c.assetPath)) { curves.put(c, M10MToneCurve.load(c, stream)); }
            curvesReady = true;
        } catch (IOException e) { message.setText("Cannot load M10M curves · " + e.getMessage()); }
    }

    private int dp(int n) { return Math.round(n * getResources().getDisplayMetrics().density); }
    private TextView label(String text, int sp) {
        TextView view = new TextView(this);
        view.setText(text); view.setTextColor(0xffeeeeee); view.setTextSize(sp);
        return view;
    }
    private void drawControls() {
        LinearLayout root = new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL);
        root.setBackgroundColor(0xff101010);
        root.setOnApplyWindowInsetsListener((v, insets) -> {
            v.setPadding(insets.getSystemWindowInsetLeft(), insets.getSystemWindowInsetTop(),
                    insets.getSystemWindowInsetRight(), insets.getSystemWindowInsetBottom());
            return insets.consumeSystemWindowInsets();
        });
        LinearLayout top = new LinearLayout(this);
        top.setPadding(dp(12), 0, dp(8), 0);
        top.setGravity(android.view.Gravity.CENTER_VERTICAL);
        TextView title = label("M10M", 22);
        top.addView(title, new LinearLayout.LayoutParams(0, -2, 1));
        lensButton = new Button(this);
        lensButton.setAllCaps(false);
        lensButton.setText("Camera");
        lensButton.setOnClickListener(v -> chooseLens());
        top.addView(lensButton);
        root.addView(top);
        finder = new Finder();
        root.addView(finder, new LinearLayout.LayoutParams(-1, 0, 1));
        LinearLayout bottom = new LinearLayout(this);
        bottom.setOrientation(LinearLayout.VERTICAL);
        bottom.setPadding(dp(10), 0, dp(10), dp(4));
        LinearLayout row = new LinearLayout(this);
        row.setGravity(android.view.Gravity.CENTER);
        row.addView(label("Contrast", 14));
        RadioGroup options = new RadioGroup(this);
        options.setOrientation(LinearLayout.HORIZONTAL);
        for (M10MToneCurve.Contrast value : M10MToneCurve.Contrast.values()) {
            RadioButton item = new RadioButton(this);
            item.setId(View.generateViewId());
            item.setText(value == M10MToneCurve.Contrast.LOW ? "Low" : value == M10MToneCurve.Contrast.HIGH ? "High" : "Standard");
            options.addView(item);
            if (contrast == value) options.check(item.getId());
            item.setOnCheckedChangeListener((button, checked) -> {
                if (!checked) return;
                contrast = value;
                getPreferences(MODE_PRIVATE).edit().putString("contrast", value.name()).apply();
                if (camera != null) camera.contrast = value;
            });
        }
        row.addView(options);
        bottom.addView(row);
        LinearLayout actions = new LinearLayout(this);
        actions.setGravity(android.view.Gravity.CENTER_VERTICAL);
        message = label("Opening camera…", 13);
        message.setAccessibilityLiveRegion(View.ACCESSIBILITY_LIVE_REGION_POLITE);
        actions.addView(message, new LinearLayout.LayoutParams(0, -2, 1));
        shutter = new Button(this);
        shutter.setText("Shutter"); shutter.setEnabled(false);
        shutter.setOnClickListener(v -> {
            RawCamera active = camera;
            if (active == null) return;
            shutter.setEnabled(false);
            int rotation = gravity == null || gravity.mGravity == null ? displayAngle(active.lens) : gravity.getCameraRotation(active.lens.orientation);
            M10MToneCurve.Contrast selection = contrast;
            worker.post(() -> active.shoot(selection, rotation));
        });
        actions.addView(shutter);
        bottom.addView(actions);
        root.addView(bottom);
        setContentView(root);
    }

    @Override public void onResume() {
        super.onResume();
        resumed = true;
        if (gravity != null) gravity.register();
        if (!curvesReady) return;
        if (checkSelfPermission(Manifest.permission.CAMERA) == PackageManager.PERMISSION_GRANTED) discover();
        else if (!asked) permission();
    }
    private void permission() { asked = true; requestPermissions(new String[]{Manifest.permission.CAMERA}, 1); }
    @Override public void onRequestPermissionsResult(int code, String[] permissions, int[] answers) {
        super.onRequestPermissionsResult(code, permissions, answers);
        if (code != 1) return;
        if (answers.length > 0 && answers[0] == PackageManager.PERMISSION_GRANTED) {
            if (resumed && camera == null) discover();
        } else { message.setText("Camera permission required"); lensButton.setText("Camera access"); }
    }
    private void discover() {
        if (camera != null) return;
        try {
            lenses = RawLens.discover(manager);
            if (lenses.isEmpty()) { message.setText("No rear camera exposes 2×2 Bayer RAW"); return; }
            open(Math.min(selected, lenses.size() - 1));
        } catch (CameraAccessException | RuntimeException e) { message.setText("Camera unavailable · " + e.getMessage()); }
    }
    private void chooseLens() {
        if (!curvesReady) return;
        if (checkSelfPermission(Manifest.permission.CAMERA) != PackageManager.PERMISSION_GRANTED) {
            if (asked && !shouldShowRequestPermissionRationale(Manifest.permission.CAMERA))
                startActivity(new Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS, Uri.parse("package:" + getPackageName())));
            else permission();
            return;
        }
        if (lenses.isEmpty()) { discover(); return; }
        PopupMenu menu = new PopupMenu(this, lensButton);
        for (int i = 0; i < lenses.size(); i++) menu.getMenu().add(0, i, i, lenses.get(i).label);
        menu.setOnMenuItemClickListener(item -> { open(item.getItemId()); return true; });
        menu.show();
    }
    private void open(int index) {
        stopCamera();
        selected = index;
        RawLens lens = lenses.get(index);
        lensButton.setText(lens.label);
        message.setText("Opening RAW " + lens.size.getWidth() + " × " + lens.size.getHeight() + "…");
        camera = new RawCamera(manager, lens, worker, ui, previewWorker, writer, new ShotWriter(getContentResolver()),
                this, curves, contrast);
        worker.post(camera::start);
    }
    private int displayAngle(RawLens lens) {
        int display = getWindowManager().getDefaultDisplay().getRotation() * 90;
        return (lens.orientation - display + 360) % 360;
    }
    @Override public void preview(RawCamera source, Bitmap bitmap) {
        if (source == camera) finder.frame(bitmap);
        else bitmap.recycle();
    }
    @Override public void status(RawCamera source, String text, boolean canShoot) {
        if (source == camera) { message.setText(text); shutter.setEnabled(canShoot); }
    }
    private void stopCamera() {
        RawCamera old = camera;
        camera = null;
        if (old != null) worker.post(old::close);
        shutter.setEnabled(false);
        finder.frame(null);
    }
    @Override public void onPause() {
        resumed = false;
        stopCamera();
        if (gravity != null) gravity.unregister();
        super.onPause();
    }
    @Override public void onDestroy() {
        worker.post(() -> { previewWorker.shutdown(); writer.shutdown(); cameraThread.quitSafely(); });
        super.onDestroy();
    }
    private final class Finder extends View {
        final Paint paint = new Paint(Paint.FILTER_BITMAP_FLAG | Paint.ANTI_ALIAS_FLAG);
        Bitmap bitmap;
        Finder() { super(HandsetActivity.this); setBackgroundColor(0xff000000); setContentDescription("M10M RAW viewfinder"); }
        void frame(Bitmap next) { bitmap = next; invalidate(); }
        @Override protected void onDraw(Canvas canvas) {
            if (bitmap == null || camera == null) return;
            int angle = displayAngle(camera.lens);
            int w = bitmap.getWidth(), h = bitmap.getHeight();
            boolean swap = angle % 180 != 0;
            float scale = Math.min((float)getWidth() / (swap ? h : w), (float)getHeight() / (swap ? w : h));
            canvas.save();
            canvas.translate(getWidth() / 2f, getHeight() / 2f);
            canvas.rotate(angle);
            canvas.scale(scale, scale);
            paint.setColor(0xffffffff);
            canvas.drawBitmap(bitmap, null, new RectF(-w / 2f, -h / 2f, w / 2f, h / 2f), paint);
            canvas.restore();
            float x = getWidth() / 2f, y = getHeight() / 2f, arm = dp(6);
            paint.setColor(0xaaeeeeee);
            paint.setStrokeWidth(dp(1));
            canvas.drawLine(x - arm, y, x + arm, y, paint);
            canvas.drawLine(x, y - arm, x, y + arm, paint);
        }
    }
}

package com.particlesdevs.photoncamera.m10m;

import android.content.Context;
import android.graphics.Bitmap;
import android.graphics.Canvas;
import android.graphics.Paint;
import android.graphics.RectF;
import android.util.AttributeSet;
import android.view.View;
import com.particlesdevs.photoncamera.R;

/** The RAW image sits underneath Photon's focus, metering, lens and shutter controls. */
public final class PhotonM10MView extends View {
    private final Paint paint = new Paint(Paint.ANTI_ALIAS_FLAG | Paint.FILTER_BITMAP_FLAG);
    private final RectF bitmapBounds = new RectF();
    private final int[] anchorPos = new int[2], selfPos = new int[2];
    private Bitmap bitmap;
    private Canvas copyCanvas;
    private int orientation;
    private String status = "";
    PhotonM10M owner;

    public PhotonM10MView(Context context, AttributeSet attrs) {
        super(context, attrs);
        setBackgroundColor(0xff000000);
        paint.setTextAlign(Paint.Align.CENTER);
    }

    void reset() { owner = null; bitmap = null; copyCanvas = null; status = ""; invalidate(); }
    void message(String text) { status = text; invalidate(); }
    void frame(Bitmap image, int sensorOrientation) {
        if (bitmap == null || bitmap.getWidth() != image.getWidth() || bitmap.getHeight() != image.getHeight()) {
            bitmap = Bitmap.createBitmap(image.getWidth(), image.getHeight(), Bitmap.Config.ARGB_8888);
            copyCanvas = new Canvas(bitmap);
        }
        // A software Canvas finishes the copy here. The worker can immediately reuse its bitmap.
        copyCanvas.drawBitmap(image, 0f, 0f, null);
        orientation = sensorOrientation;
        postInvalidateOnAnimation();
    }

    @Override protected void onDraw(Canvas canvas) {
        View anchor = getRootView().findViewById(R.id.viewfinder_frame);
        float x = 0, y = 0, width = getWidth(), height = getHeight();
        if (anchor != null && anchor.getWidth() > 0 && anchor.getHeight() > 0) {
            anchor.getLocationInWindow(anchorPos);
            getLocationInWindow(selfPos);
            x = anchorPos[0] - selfPos[0]; y = anchorPos[1] - selfPos[1];
            width = anchor.getWidth(); height = anchor.getHeight();
        }
        if (bitmap != null && getDisplay() != null) {
            int angle = (orientation - getDisplay().getRotation() * 90 + 360) % 360;
            float w = bitmap.getWidth(), h = bitmap.getHeight();
            boolean swap = angle % 180 != 0;
            float scale = Math.min(width / (swap ? h : w), height / (swap ? w : h));
            canvas.save();
            canvas.translate(x + width / 2, y + height / 2);
            canvas.rotate(angle); canvas.scale(scale, scale);
            paint.setColor(0xffffffff);
            bitmapBounds.set(-w / 2, -h / 2, w / 2, h / 2);
            canvas.drawBitmap(bitmap, null, bitmapBounds, paint);
            canvas.restore();
        }
        if (!status.isEmpty()) {
            float density = getResources().getDisplayMetrics().scaledDensity;
            paint.setColor(0xffffffff); paint.setTextSize(14 * density);
            paint.setShadowLayer(3 * density, 0, density, 0xff000000);
            canvas.drawText(status, x + width / 2, y + height * 0.76f, paint);
            paint.clearShadowLayer();
        }
    }
}

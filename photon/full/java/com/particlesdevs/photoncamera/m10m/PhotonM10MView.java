package com.particlesdevs.photoncamera.m10m;

import android.content.Context;
import android.graphics.Bitmap;
import android.graphics.Canvas;
import android.graphics.Matrix;
import android.graphics.Paint;
import android.util.AttributeSet;
import android.view.View;
import com.particlesdevs.photoncamera.R;

/** The RAW image sits underneath Photon's focus, metering, lens and shutter controls. */
public final class PhotonM10MView extends View {
    private final Paint paint = new Paint(Paint.ANTI_ALIAS_FLAG | Paint.FILTER_BITMAP_FLAG);
    private final Matrix imageToFrame = new Matrix(), frameToImage = new Matrix();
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

    private boolean setImageTransform(float width, float height) {
        if (bitmap == null || getDisplay() == null || width <= 0 || height <= 0) return false;
        int angle = (orientation - getDisplay().getRotation() * 90 + 360) % 360;
        float w = bitmap.getWidth(), h = bitmap.getHeight();
        boolean swap = angle % 180 != 0;
        float scale = Math.min(width / (swap ? h : w), height / (swap ? w : h));
        imageToFrame.setTranslate(-w / 2, -h / 2);
        imageToFrame.postRotate(angle);
        imageToFrame.postScale(scale, scale);
        imageToFrame.postTranslate(width / 2, height / 2);
        return true;
    }

    /** Invert the same transform used to draw this RAW frame. Called on the UI thread. */
    public float[] sensorPoint(View frame, float x, float y) {
        if (!setImageTransform(frame.getWidth(), frame.getHeight()) || !imageToFrame.invert(frameToImage)) return null;
        float[] point = {x, y};
        frameToImage.mapPoints(point);
        point[0] /= bitmap.getWidth();
        point[1] /= bitmap.getHeight();
        return point[0] >= 0 && point[0] <= 1 && point[1] >= 0 && point[1] <= 1 ? point : null;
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
        if (setImageTransform(width, height)) {
            canvas.save();
            canvas.translate(x, y);
            paint.setColor(0xffffffff);
            canvas.drawBitmap(bitmap, imageToFrame, paint);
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

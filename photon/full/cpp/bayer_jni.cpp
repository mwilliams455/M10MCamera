#include "bayer_luma.h"

#include <android/bitmap.h>
#include <jni.h>
#include <exception>

extern "C" JNIEXPORT void JNICALL
Java_com_particlesdevs_photoncamera_m10m_FullBayerRenderer_renderBitmap(
        JNIEnv* env, jclass, jobject buffer, jint offset, jint width, jint height, jint rowStride, jint pixelStride,
        jboolean firstGreen, jintArray black, jint white, jobject lut, jint step, jobject bitmap) {
    auto fail = [&](const char* message) { env->ThrowNew(env->FindClass("java/lang/IllegalArgumentException"), message); };
    jlong bytes = env->GetDirectBufferCapacity(buffer), curveSize = env->GetDirectBufferCapacity(lut);
    AndroidBitmapInfo info{};
    if (bytes < 0 || curveSize < 0 || env->GetArrayLength(black) != 4
            || AndroidBitmap_getInfo(env, bitmap, &info) < 0 || info.format != ANDROID_BITMAP_FORMAT_RGBA_8888) {
        fail("Expected direct RAW and curve buffers and an RGBA bitmap");
        return;
    }
    m10m::BayerFrame frame{static_cast<const uint8_t*>(env->GetDirectBufferAddress(buffer)),
            static_cast<size_t>(bytes), offset, width, height, rowStride, pixelStride, firstGreen == JNI_TRUE,
            {}, {white, white, white, white}};
    env->GetIntArrayRegion(black, 0, 4, frame.black);
    if (env->ExceptionCheck()) return;
    auto* curve = static_cast<const uint8_t*>(env->GetDirectBufferAddress(lut));
    void* pixels = nullptr;
    if (AndroidBitmap_lockPixels(env, bitmap, &pixels) < 0) {
        fail("Cannot map M10M bitmap");
        return;
    }
    try {
        m10m::render(frame, curve, curveSize, step, static_cast<uint32_t*>(pixels),
                     info.width, info.height, info.stride);
    } catch (const std::exception& e) {
        AndroidBitmap_unlockPixels(env, bitmap);
        fail(e.what());
        return;
    }
    AndroidBitmap_unlockPixels(env, bitmap);
}

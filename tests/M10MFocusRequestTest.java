package com.particlesdevs.photoncamera.m10m;

import android.hardware.camera2.CaptureRequest;
import android.hardware.camera2.TotalCaptureResult;
import android.view.Surface;
import org.junit.Test;
import java.lang.reflect.Field;
import java.util.concurrent.atomic.AtomicReference;

import static org.junit.Assert.*;
import static org.mockito.Mockito.*;

public class M10MFocusRequestTest {
    private static void setField(PhotonM10M stream, String name, Object value) throws Exception {
        Field field = PhotonM10M.class.getDeclaredField(name);
        field.setAccessible(true);
        field.set(stream, value);
    }

    // Camera2 copies the current tag into each built request. Earlier results can arrive after a re-tap.
    private static CaptureRequest.Builder builderWithSnapshots() {
        AtomicReference<Object> current = new AtomicReference<>();
        CaptureRequest.Builder builder = mock(CaptureRequest.Builder.class);
        doAnswer(call -> { current.set(call.getArgument(0)); return null; }).when(builder).setTag(any());
        when(builder.build()).thenAnswer(call -> {
            Object snapshot = current.get();
            CaptureRequest request = mock(CaptureRequest.class);
            when(request.getTag()).thenReturn(snapshot);
            return request;
        });
        return builder;
    }

    @Test public void rawAndFocusReceiveTheirOwnIdentityAcrossRetapAndShutter() throws Exception {
        PhotonM10M stream = mock(PhotonM10M.class, CALLS_REAL_METHODS);
        RawCamera raw = mock(RawCamera.class);
        Surface preview = mock(Surface.class), sensor = mock(Surface.class);
        setField(stream, "raw", raw);
        setField(stream, "processedPreview", preview);
        setField(stream, "output", sensor);
        CaptureRequest.Builder builder = builderWithSnapshots();
        TotalCaptureResult result = mock(TotalCaptureResult.class);

        stream.targetRawAndPreview(builder, null);
        CaptureRequest initial = builder.build();
        Object firstFocus = PhotonM10M.tagFocusRequest(builder, 7);
        CaptureRequest cancel = builder.build(), repeating = builder.build(), start = builder.build();
        Object firstShot = new Object();
        stream.targetRawAndPreview(builder, firstShot);
        CaptureRequest saving = builder.build();
        Object secondFocus = PhotonM10M.tagFocusRequest(builder, 8);
        CaptureRequest retap = builder.build();
        Object nextShot = new Object();
        stream.targetRawAndPreview(builder, nextShot);
        CaptureRequest last = builder.build();

        for (CaptureRequest r : new CaptureRequest[]{initial, cancel, repeating, start, saving, retap, last})
            stream.result(r, result);
        for (CaptureRequest r : new CaptureRequest[]{initial, cancel, repeating, start})
            verify(raw).acceptResult(r, null, result, true);
        verify(raw).acceptResult(saving, firstShot, result, true);
        verify(raw).acceptResult(retap, firstShot, result, true);
        verify(raw).acceptResult(last, nextShot, result, true);
        assertFalse(M10MRequestTag.matchesFocus(initial.getTag(), firstFocus));
        for (CaptureRequest r : new CaptureRequest[]{cancel, repeating, start, saving})
            assertTrue(M10MRequestTag.matchesFocus(r.getTag(), firstFocus));
        assertFalse(M10MRequestTag.matchesFocus(saving.getTag(), secondFocus));
        assertFalse(M10MRequestTag.matchesFocus(retap.getTag(), firstFocus));
        assertTrue(M10MRequestTag.matchesFocus(retap.getTag(), secondFocus));
        assertTrue(M10MRequestTag.matchesFocus(last.getTag(), secondFocus));
        verify(builder, times(3)).addTarget(preview);
        verify(builder, times(3)).addTarget(sensor);

        PhotonM10M nextStream = mock(PhotonM10M.class, CALLS_REAL_METHODS);
        RawCamera nextRaw = mock(RawCamera.class);
        setField(nextStream, "raw", nextRaw);
        nextStream.result(saving, result);
        verifyNoInteractions(nextRaw);
        CaptureRequest.Builder ordinary = builderWithSnapshots();
        Object plainFocus = PhotonM10M.tagFocusRequest(ordinary, 706);
        assertEquals(Integer.valueOf(706), ordinary.build().getTag());
        assertTrue(M10MRequestTag.matchesFocus(ordinary.build().getTag(), plainFocus));
        stream.result(ordinary.build(), result);
        verifyNoMoreInteractions(raw);
    }
}

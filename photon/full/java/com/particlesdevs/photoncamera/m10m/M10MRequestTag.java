package com.particlesdevs.photoncamera.m10m;

/** An immutable snapshot of the RAW stream, shutter and focus tap for one Camera2 request. */
public final class M10MRequestTag {
    final Object stream;
    final Object shutter;
    final Object focus;

    private M10MRequestTag(Object stream, Object shutter, Object focus) {
        this.stream = stream;
        this.shutter = shutter;
        this.focus = focus;
    }

    static M10MRequestTag paired(Object stream, Object shutter, Object previous) {
        M10MRequestTag old = previous instanceof M10MRequestTag ? (M10MRequestTag) previous : null;
        return new M10MRequestTag(stream, shutter, old != null && old.stream == stream ? old.focus : null);
    }

    M10MRequestTag nextTap() {
        return new M10MRequestTag(stream, shutter, new Object());
    }

    public static boolean matchesFocus(Object tag, Object focus) {
        if (focus == null) return false;
        if (tag instanceof M10MRequestTag) return ((M10MRequestTag) tag).focus == focus;
        return focus.equals(tag);
    }
}

package com.particlesdevs.photoncamera.m10m;

import java.io.DataInputStream;
import java.io.IOException;
import java.io.InputStream;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;

/** M10 Monochrom differential gamma. Input is a linear B2Y coordinate. */
public final class M10MToneCurve {
    public enum Contrast {
        LOW("low", "c24d0adbacc3c15567cedde9b3cf1097fdc716d623cf92d1a4794a920f5654be"),
        STANDARD("standard", "48062fc4e8001c84bdf3a5ff8c8daf8b36970fcd1f965c140e34c0a6a6a2c555"),
        HIGH("high", "4d45df9252c03245fbbc8b441eddfd96f92e079c7557312ce86bf76c94acfe5f");

        public final String assetPath;
        private final String hash;

        Contrast(String name, String hash) {
            this.assetPath = "m10m/" + name + ".u16le";
            this.hash = hash;
        }
    }

    private static final int ENTRIES = 32768;
    private final short[] values = new short[ENTRIES];
    private final byte[] gray8 = new byte[ENTRIES];

    private M10MToneCurve(byte[] bytes) {
        ByteBuffer.wrap(bytes).order(ByteOrder.LITTLE_ENDIAN).asShortBuffer().get(values);
        for (int i = 0; i < ENTRIES; i++) {
            gray8[i] = (byte) ((values[i] * 255 + 8191) / 16383);
        }
    }

    /** The caller owns the stream. A successfully loaded curve is immutable and shareable. */
    public static M10MToneCurve load(Contrast contrast, InputStream stream) throws IOException {
        byte[] bytes = new byte[ENTRIES * 2];
        new DataInputStream(stream).readFully(bytes);
        if (stream.read() != -1) {
            throw new IOException("Unexpected trailing bytes in " + contrast.assetPath);
        }
        MessageDigest sha;
        try {
            sha = MessageDigest.getInstance("SHA-256");
        } catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException(e);
        }
        byte[] hash = sha.digest(bytes);
        for (int i = 0; i < hash.length; i++) {
            int expected = Integer.parseInt(contrast.hash.substring(i * 2, i * 2 + 2), 16);
            if ((hash[i] & 255) != expected) {
                throw new IOException("Incorrect firmware curve for " + contrast.assetPath);
            }
        }
        return new M10MToneCurve(bytes);
    }

    /** Clamps the coordinate to the firmware table domain and returns a 14-bit output. */
    public int output14(int coordinate) {
        return values[Math.max(0, Math.min(coordinate, ENTRIES - 1))];
    }

    /** Make one immutable native display table when opening the camera. */
    ByteBuffer directDisplayTable() {
        ByteBuffer table = ByteBuffer.allocateDirect(gray8.length);
        table.put(gray8).flip();
        return table.asReadOnlyBuffer();
    }

    /** Maps a slice of unsigned 16-bit coordinates to neutral, display-encoded grey bytes. */
    public void renderGray8(short[] input, int inputOffset, byte[] output, int outputOffset, int count) {
        if (count < 0 || inputOffset < 0 || inputOffset > input.length - count
                || outputOffset < 0 || outputOffset > output.length - count) {
            throw new IndexOutOfBoundsException("Invalid M10M buffer range");
        }
        for (int i = 0; i < count; i++) {
            int coordinate = input[inputOffset + i] & 0xffff;
            output[outputOffset + i] = gray8[Math.min(coordinate, ENTRIES - 1)];
        }
    }
}

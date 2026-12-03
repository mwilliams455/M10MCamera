import com.particlesdevs.photoncamera.m10m.M10MBayerProbe;
import com.particlesdevs.photoncamera.m10m.M10MToneCurve;
import java.io.InputStream;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.file.Files;
import java.nio.file.Paths;

/** Exercise Android-style padded RAW rows and subrange writes. */
public final class RowStrideCheck {
    public static void main(String[] args) throws Exception {
        M10MToneCurve curve;
        try (InputStream stream = Files.newInputStream(Paths.get(args[0]))) {
            curve = M10MToneCurve.load(M10MToneCurve.Contrast.STANDARD, stream);
        }
        M10MBayerProbe probe = new M10MBayerProbe(curve, new int[4], new int[]{100, 100, 100, 100});
        for (ByteOrder order : new ByteOrder[]{ByteOrder.LITTLE_ENDIAN, ByteOrder.BIG_ENDIAN}) {
            ByteBuffer source = ByteBuffer.allocate(64).order(order);
            int[] values = {50, 0, 100, 100};
            for (int i = 0; i < values.length; i++) {
                source.putShort(3 + i * 4, (short) values[i]);
                source.putShort(29 + i * 4, (short) values[i]);
            }
            byte[] actual = new byte[2];
            short[] coords = new short[2];
            probe.renderRowPair(source, 3, 29, 4, 4, coords, actual);
            if (coords[0] != 3750 || coords[1] != 15000) throw new AssertionError("Bayer phases");
            byte[] expected = new byte[]{12, 0, 0, 34};
            curve.renderGray8(new short[]{-1, 3750, 15000, -1}, 1, expected, 1, 2);
            if (actual[0] != expected[1] || actual[1] != expected[2]
                    || expected[0] != 12 || expected[3] != 34) throw new AssertionError("output slice");
            // An odd active width, crop offset, padded rows and sparse preview reads.
            ByteBuffer padded = ByteBuffer.allocate(128).order(order);
            for (int i = 0; i < 9; i++) {
                padded.putShort(3 + i * 4, (short)(i * 7));
                padded.putShort(57 + i * 4, (short)(i * 9));
            }
            short[] dense = new short[4], sampled = new short[2];
            byte[] fullGray = new byte[4], preview = new byte[2];
            probe.renderRowPair(padded, 3, 57, 9, 4, dense, fullGray);
            probe.renderSampledRowPair(padded, 3, 57, 9, 4, 3, sampled, preview);
            for (int i = 0; i < 2; i++)
                if (sampled[i] != dense[i * 3] || preview[i] != fullGray[i * 3])
                    throw new AssertionError("Preview and still differ at the same RAW tile");
        }
        if (curve.output14(-1) != 0 || curve.output14(65535) != 16383) throw new AssertionError("clamp");
    }
}

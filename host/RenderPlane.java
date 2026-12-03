import com.particlesdevs.photoncamera.m10m.M10MToneCurve;
import com.particlesdevs.photoncamera.m10m.M10MBayerProbe;
import java.io.BufferedInputStream;
import java.io.BufferedOutputStream;
import java.io.DataInputStream;
import java.io.IOException;
import java.io.InputStream;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.file.Files;
import java.nio.file.Paths;
import java.util.Locale;

/** Host adapter for the PhotonCamera class. Little-endian u16 in, u8 grey out. */
public final class RenderPlane {
    public static void main(String[] args) throws IOException {
        if (args.length != 2 && args.length != 5) {
            throw new IllegalArgumentException("Usage: RenderPlane contrast curve-file [width black4 white4]");
        }
        M10MToneCurve.Contrast contrast = M10MToneCurve.Contrast.valueOf(args[0].toUpperCase(Locale.ROOT));
        M10MToneCurve curve;
        try (InputStream stream = Files.newInputStream(Paths.get(args[1]))) {
            curve = M10MToneCurve.load(contrast, stream);
        }
        BufferedInputStream input = new BufferedInputStream(System.in);
        BufferedOutputStream output = new BufferedOutputStream(System.out);
        if (args.length == 5) {
            M10MBayerProbe probe = new M10MBayerProbe(curve, levels(args[3]), levels(args[4]));
            renderBayer(probe, input, output, Integer.parseInt(args[2]));
        } else {
            renderCoordinates(curve, input, output);
        }
        output.flush();
    }

    private static int[] levels(String csv) {
        String[] parts = csv.split(",");
        if (parts.length != 4) throw new IllegalArgumentException("Expected four tile levels");
        int[] result = new int[4];
        for (int i = 0; i < parts.length; i++) result[i] = Integer.parseInt(parts[i]);
        return result;
    }

    private static void renderBayer(M10MBayerProbe probe, InputStream input, BufferedOutputStream output,
                                    int width) throws IOException {
        if (width < 2) throw new IllegalArgumentException("Bayer input needs at least two columns");
        DataInputStream rows = new DataInputStream(input);
        byte[] bytes = new byte[Math.multiplyExact(width, 4)];
        ByteBuffer pair = ByteBuffer.wrap(bytes).order(ByteOrder.LITTLE_ENDIAN);
        short[] coordinates = new short[width / 2];
        byte[] gray = new byte[width / 2];
        int first;
        while ((first = rows.read()) != -1) {
            bytes[0] = (byte) first;
            rows.readFully(bytes, 1, bytes.length - 1);
            probe.renderRowPair(pair, 0, width * 2, width, 2, coordinates, gray);
            output.write(gray);
        }
    }

    private static void renderCoordinates(M10MToneCurve curve, InputStream input, BufferedOutputStream output)
            throws IOException {
        short[] coordinates = new short[32768];
        byte[] bytes = new byte[coordinates.length * 2];
        byte[] gray = new byte[coordinates.length];
        ByteBuffer buffer = ByteBuffer.wrap(bytes).order(ByteOrder.LITTLE_ENDIAN);
        int carry = 0;
        int count;
        while ((count = input.read(bytes, carry, bytes.length - carry)) != -1) {
            int total = count + carry;
            int samples = total / 2;
            buffer.asShortBuffer().get(coordinates, 0, samples);
            curve.renderGray8(coordinates, 0, gray, 0, samples);
            output.write(gray, 0, samples);
            carry = total % 2;
            if (carry != 0) bytes[0] = bytes[total - 1];
        }
        if (carry != 0) throw new IOException("Incomplete 16-bit sample");
    }
}

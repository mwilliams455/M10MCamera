package com.particlesdevs.photoncamera.m10m;

import android.graphics.ImageFormat;
import android.hardware.camera2.CameraAccessException;
import android.hardware.camera2.CameraCharacteristics;
import android.hardware.camera2.CameraManager;
import android.hardware.camera2.params.StreamConfigurationMap;
import android.util.Size;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Set;

final class RawLens {
    final String openId, physicalId, label;
    final CameraCharacteristics cc;
    final Size size;
    final int orientation;

    private RawLens(String openId, String physicalId, CameraCharacteristics cc, Size size) {
        this.openId = openId;
        this.physicalId = physicalId;
        this.cc = cc;
        this.size = size;
        Integer angle = cc.get(CameraCharacteristics.SENSOR_ORIENTATION);
        orientation = angle == null ? 0 : angle;
        float[] focal = cc.get(CameraCharacteristics.LENS_INFO_AVAILABLE_FOCAL_LENGTHS);
        String id = physicalId == null ? openId : openId + "/" + physicalId;
        label = focal == null || focal.length == 0 ? "Camera " + id
                : String.format(Locale.ROOT, "%.1f mm · %s", focal[0], id);
    }

    static List<RawLens> discover(CameraManager manager) throws CameraAccessException {
        String[] ids = manager.getCameraIdList();
        Arrays.sort(ids);
        Set<String> direct = new HashSet<>();
        List<RawLens> lenses = new ArrayList<>();
        for (String id : ids) {
            CameraCharacteristics cc = manager.getCameraCharacteristics(id);
            if (add(lenses, id, null, cc)) direct.add(id);
        }
        for (String id : ids) {
            CameraCharacteristics cc = manager.getCameraCharacteristics(id);
            if (!Integer.valueOf(CameraCharacteristics.LENS_FACING_BACK).equals(cc.get(CameraCharacteristics.LENS_FACING))) continue;
            String[] physical = cc.getPhysicalCameraIds().toArray(new String[0]);
            Arrays.sort(physical);
            for (String part : physical) {
                if (direct.contains(part)) continue;
                try {
                    if (add(lenses, id, part, manager.getCameraCharacteristics(part))) direct.add(part);
                } catch (CameraAccessException | IllegalArgumentException ignored) {
                    // Some vendors advertise a physical ID without exposing its characteristics.
                }
            }
        }
        return lenses;
    }

    static RawLens selected(String openId, String physical, CameraCharacteristics cc) {
        List<RawLens> one = new ArrayList<>();
        if (!add(one, openId, physical, cc)) throw new IllegalArgumentException("This lens has no compatible rear Bayer RAW stream");
        return one.get(0);
    }

    private static boolean add(List<RawLens> lenses, String id, String physical, CameraCharacteristics cc) {
        if (!Integer.valueOf(CameraCharacteristics.LENS_FACING_BACK).equals(cc.get(CameraCharacteristics.LENS_FACING))) return false;
        Integer cfa = cc.get(CameraCharacteristics.SENSOR_INFO_COLOR_FILTER_ARRANGEMENT);
        int[] caps = cc.get(CameraCharacteristics.REQUEST_AVAILABLE_CAPABILITIES);
        boolean raw = false;
        if (caps != null) for (int cap : caps) raw |= cap == CameraCharacteristics.REQUEST_AVAILABLE_CAPABILITIES_RAW;
        if (!raw || cfa == null || cfa < 0 || cfa > 3) return false;
        StreamConfigurationMap map = cc.get(CameraCharacteristics.SCALER_STREAM_CONFIGURATION_MAP);
        Size[] sizes = map == null ? null : map.getOutputSizes(ImageFormat.RAW_SENSOR);
        if (sizes == null || sizes.length == 0) return false;
        Size selected = sizes[0];
        for (Size candidate : sizes) {
            long a = (long) candidate.getWidth() * candidate.getHeight();
            long b = (long) selected.getWidth() * selected.getHeight();
            if (a <= 16000000 ? b > 16000000 || a > b : b > 16000000 && a < b) selected = candidate;
        }
        lenses.add(new RawLens(id, physical, cc, selected));
        return true;
    }
}

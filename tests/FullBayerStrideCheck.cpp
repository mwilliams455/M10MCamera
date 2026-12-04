#include "bayer_luma.h"

#include <array>
#include <cassert>
#include <cstring>
#include <stdexcept>
#include <vector>

int main() {
    // An odd crop origin, unaligned loads and padding both inside and between rows.
    constexpr int width = 9, height = 7, rowBytes = 61, pixelBytes = 5, offset = rowBytes + pixelBytes;
    std::vector<uint8_t> padded(offset + (height - 1) * rowBytes + (width - 1) * pixelBytes + 2, 204);
    std::vector<uint16_t> tight(width * height);
    for (int y = 0; y < height; ++y) for (int x = 0; x < width; ++x) {
        uint16_t value = (x * 19073 + y * 7127) % 65536;
        tight[y * width + x] = value;
        std::memcpy(padded.data() + offset + y * rowBytes + x * pixelBytes, &value, 2);
    }
    m10m::BayerFrame a{padded.data(), padded.size(), offset, width, height, rowBytes, pixelBytes, true,
            {64, 180, 309, 247}, {65535, 32313, 40005, 55901}};
    m10m::BayerFrame b = a;
    b.bytes = reinterpret_cast<uint8_t*>(tight.data()); b.capacity = tight.size() * 2;
    b.offset = 0; b.rowStride = width * 2; b.pixelStride = 2;
    std::array<uint8_t, 15001> curve;
    for (size_t i = 0; i < curve.size(); ++i) curve[i] = i % 251;
    for (int step : {1, 2, 3, 7}) {
        int w = 1 + (width - 1) / step, h = 1 + (height - 1) / step;
        std::vector<uint32_t> actual((w + 2) * h, 42), expected(w * h);
        m10m::render(a, curve.data(), curve.size(), step, actual.data(), w, h, (w + 2) * 4);
        m10m::render(b, curve.data(), curve.size(), step, expected.data(), w, h, w * 4);
        for (int y = 0; y < h; ++y) {
            for (int x = 0; x < w; ++x) assert(actual[y * (w + 2) + x] == expected[y * w + x]);
            assert(actual[y * (w + 2) + w] == 42 && actual[y * (w + 2) + w + 1] == 42);
        }
    }
    --a.capacity;
    uint32_t pixel;
    try {
        m10m::render(a, curve.data(), curve.size(), width, &pixel, 1, 1, 4);
        return 1;
    } catch (const std::invalid_argument&) {
        return 0;
    }
}

#include "bayer_luma.h"

#include <algorithm>
#include <cstring>
#include <stdexcept>
#include <vector>

namespace m10m {
namespace {

// Four fractional units per firmware coordinate keep interpolation below one LUT index.
constexpr int whiteCoordinate = 15000;
constexpr uint32_t linearWhite = 4 * whiteCoordinate;

struct Levels {
    std::vector<uint16_t> storage[4];
    const uint16_t* lookup[4];
    int maximum[4];

    explicit Levels(const BayerFrame& frame) {
        for (int p = 0; p < 4; ++p) {
            int black = frame.black[p], white = frame.white[p];
            if (black < 0 || white > 65535 || black >= white) throw std::invalid_argument("Invalid Bayer levels");
            maximum[p] = white;
            int other = 0;
            while (other < p && (frame.black[other] != black || frame.white[other] != white)) ++other;
            if (other < p) {
                lookup[p] = lookup[other];
                continue;
            }
            auto& table = storage[p];
            table.resize(white + 1);
            const uint32_t range = white - black;
            for (int value = black + 1; value <= white; ++value)
                table[value] = ((value - black) * linearWhite + range / 2) / range;
            lookup[p] = table.data();
        }
    }

    int sample(const uint8_t* row, size_t offset, int phase) const {
        uint16_t raw;
        std::memcpy(&raw, row + offset, sizeof(raw));
        return lookup[phase][std::min<int>(raw, maximum[phase])];
    }
};

}  // namespace

void render(const BayerFrame& f, const uint8_t* curve, size_t curveSize, int step, uint32_t* output,
            int outWidth, int outHeight, size_t outputRowBytes) {
    if (!f.bytes || !curve || curveSize <= whiteCoordinate || !output || f.width < 2 || f.height < 2
            || f.offset < 0 || f.rowStride <= 0 || f.pixelStride < 2 || step < 1
            || int64_t(f.width - 1) * f.pixelStride + 2 > f.rowStride
            || uint64_t(f.offset) + uint64_t(f.height - 1) * f.rowStride
                    + uint64_t(f.width - 1) * f.pixelStride + 2 > f.capacity
            || outWidth != 1 + (f.width - 1) / step || outHeight != 1 + (f.height - 1) / step
            || outputRowBytes % sizeof(uint32_t) || outputRowBytes < uint64_t(outWidth) * sizeof(uint32_t))
        throw std::invalid_argument("Invalid Bayer buffer or output extent");

    const Levels levels(f);
    const uint8_t* base = f.bytes + f.offset;
    for (int row = 0; row < outHeight; ++row) {
        const int y = std::min<int64_t>(int64_t(row) * step + step / 2, f.height - 1);
        // Reflect the missing neighbour at an edge. Its colour is always preserved.
        const uint8_t* middle = base + size_t(y) * f.rowStride;
        const uint8_t* above = base + size_t(y == 0 ? 1 : y - 1) * f.rowStride;
        const uint8_t* below = base + size_t(y == f.height - 1 ? y - 1 : y + 1) * f.rowStride;
        uint32_t* dest = output + size_t(row) * (outputRowBytes / sizeof(uint32_t));
        for (int col = 0; col < outWidth; ++col) {
            const int x = std::min<int64_t>(int64_t(col) * step + step / 2, f.width - 1);
            size_t center = size_t(x) * f.pixelStride;
            size_t left = size_t(x == 0 ? 1 : x - 1) * f.pixelStride;
            size_t right = size_t(x == f.width - 1 ? x - 1 : x + 1) * f.pixelStride;
            const int p = 2 * (y & 1) + (x & 1);
            int measured = levels.sample(middle, center, p);
            int cross = levels.sample(middle, left, p ^ 1) + levels.sample(middle, right, p ^ 1)
                    + levels.sample(above, center, p ^ 2) + levels.sample(below, center, p ^ 2);
            // Bilinear R/G/B reconstruction, followed by R/4 + G/2 + B/4.
            // Green sites already measure green. Red and blue sites also need the diagonals.
            int coordinate;
            if (f.firstGreen != (((x ^ y) & 1) != 0)) {
                coordinate = (4 * measured + cross + 16) / 32;
            } else {
                int diagonal = levels.sample(above, left, p ^ 3) + levels.sample(above, right, p ^ 3)
                        + levels.sample(below, left, p ^ 3) + levels.sample(below, right, p ^ 3);
                coordinate = (4 * measured + 2 * cross + diagonal + 32) / 64;
            }
            dest[col] = 0xff000000u | (uint32_t(curve[coordinate]) * 0x010101u);
        }
    }
}

}  // namespace m10m

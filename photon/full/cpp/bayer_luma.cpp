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

// Each Bayer tile has one red, two green and one blue site. Normalising the four sites
// separately gives the same low-frequency RGB weights as the full reconstruction.
void addTileRow(const BayerFrame& f, const Levels& levels, const uint8_t* upper,
                const uint8_t* lower, int pixelStride, int coveredRows, const uint8_t* curve,
                uint64_t* columns) {
    auto tile = [&](size_t left, size_t right) {
        int sum = levels.sample(upper, left, 0) + levels.sample(upper, right, 1)
                + levels.sample(lower, left, 2) + levels.sample(lower, right, 3);
        return curve[(sum + 8) / 16];
    };
    for (int i = 0; i < f.width / 2; ++i) {
        size_t x = size_t(2 * i) * pixelStride;
        columns[i] += coveredRows * tile(x, x + pixelStride);
    }
    if (f.width % 2) {
        size_t x = size_t(f.width - 1) * pixelStride;
        columns[f.width / 2] += coveredRows * tile(x, x - pixelStride);
    }
}

void renderPreview(const BayerFrame& f, const Levels& levels, const uint8_t* curve, int step,
                   uint32_t* output, int outWidth, int outHeight, size_t outputRowBytes) {
    // Average in display space after applying the selected curve to each local tile.
    // A single row of sums is enough, even for an odd crop or a box cutting across a tile.
    std::vector<uint64_t> columns(f.width / 2 + f.width % 2);
    const uint8_t* base = f.bytes + f.offset;
    for (int row = 0; row < outHeight; ++row) {
        int top = row * step, bottom = top + std::min(step, f.height - top);
        std::fill(columns.begin(), columns.end(), 0);
        for (int j = top / 2; j <= (bottom - 1) / 2; ++j) {
            int y = 2 * j;
            const uint8_t* upper = base + size_t(y) * f.rowStride;
            const uint8_t* lower = base + size_t(y + 1 < f.height ? y + 1 : y - 1) * f.rowStride;
            int rows = 2 - (y < top) - (y + 1 >= bottom);
            if (f.pixelStride == 2)
                addTileRow(f, levels, upper, lower, 2, rows, curve, columns.data());
            else
                addTileRow(f, levels, upper, lower, f.pixelStride, rows, curve, columns.data());
        }
        uint32_t* dest = output + size_t(row) * (outputRowBytes / sizeof(uint32_t));
        for (int col = 0; col < outWidth; ++col) {
            int left = col * step, right = left + std::min(step, f.width - left);
            int first = left / 2, last = (right - 1) / 2;
            uint64_t sum = 0;
            for (int i = first; i <= last; ++i) sum += columns[i];
            sum *= 2;
            if (left % 2) sum -= columns[first];
            if (right % 2) sum -= columns[last];
            uint64_t area = uint64_t(right - left) * (bottom - top);
            uint32_t gray = (sum + area / 2) / area;
            dest[col] = 0xff000000u | (gray * 0x010101u);
        }
    }
}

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
    if (step > 1) {
        renderPreview(f, levels, curve, step, output, outWidth, outHeight, outputRowBytes);
        return;
    }
    const uint8_t* base = f.bytes + f.offset;
    for (int y = 0; y < outHeight; ++y) {
        // Reflect the missing neighbour at an edge. Its colour is always preserved.
        const uint8_t* middle = base + size_t(y) * f.rowStride;
        const uint8_t* above = base + size_t(y == 0 ? 1 : y - 1) * f.rowStride;
        const uint8_t* below = base + size_t(y == f.height - 1 ? y - 1 : y + 1) * f.rowStride;
        uint32_t* dest = output + size_t(y) * (outputRowBytes / sizeof(uint32_t));
        for (int x = 0; x < outWidth; ++x) {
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
            dest[x] = 0xff000000u | (uint32_t(curve[coordinate]) * 0x010101u);
        }
    }
}

}  // namespace m10m

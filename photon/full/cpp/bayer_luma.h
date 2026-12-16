#pragma once

#include <cstddef>
#include <cstdint>

namespace m10m {

// The four level pairs follow the crop's top-left 2x2 tile in row-major order.
struct BayerFrame {
    const uint8_t* bytes;
    size_t capacity;
    int offset, width, height, rowStride, pixelStride;
    bool firstGreen;
    int black[4], white[4];
};

// Step 1 reconstructs each sensor site. Larger steps area-filter the tone-mapped Bayer tiles.
void render(const BayerFrame& frame, const uint8_t* displayCurve, size_t curveSize, int step,
            uint32_t* output, int outputWidth, int outputHeight, size_t outputRowBytes);

}  // namespace m10m

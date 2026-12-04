#include "bayer_luma.h"

#include <array>
#include <iostream>
#include <limits>
#include <stdexcept>
#include <string>
#include <vector>

// stdin carries the verified 15001-byte display table, then a tight native-endian RAW16 plane.
int main(int argc, char** argv) {
    try {
        if (argc != 13) throw std::invalid_argument("Expected width height firstGreen step black[4] white[4]");
        int width = std::stoi(argv[1]), height = std::stoi(argv[2]), step = std::stoi(argv[4]);
        if (width < 2 || height < 2 || step < 1 || width > std::numeric_limits<int>::max() / 2
                || uint64_t(width) * height > std::numeric_limits<size_t>::max() / sizeof(uint32_t))
            throw std::invalid_argument("Invalid RAW dimensions");
        std::array<uint8_t, 15001> curve;
        std::vector<uint16_t> raw(size_t(width) * height);
        if (!std::cin.read(reinterpret_cast<char*>(curve.data()), curve.size())
                || !std::cin.read(reinterpret_cast<char*>(raw.data()), raw.size() * sizeof(uint16_t))
                || std::cin.peek() != std::char_traits<char>::eof()) throw std::invalid_argument("Wrong RAW payload size");
        m10m::BayerFrame frame{reinterpret_cast<const uint8_t*>(raw.data()), raw.size() * sizeof(uint16_t),
                0, width, height, width * 2, 2, std::stoi(argv[3]) != 0, {}, {}};
        for (int p = 0; p < 4; ++p) {
            frame.black[p] = std::stoi(argv[5 + p]);
            frame.white[p] = std::stoi(argv[9 + p]);
        }
        int outWidth = 1 + (width - 1) / step, outHeight = 1 + (height - 1) / step;
        std::vector<uint32_t> rgb(size_t(outWidth) * outHeight);
        m10m::render(frame, curve.data(), curve.size(), step, rgb.data(), outWidth, outHeight, size_t(outWidth) * 4);
        std::vector<char> row(outWidth);
        for (int y = 0; y < outHeight; ++y) {
            for (int x = 0; x < outWidth; ++x) row[x] = static_cast<char>(rgb[size_t(y) * outWidth + x] & 255);
            if (!std::cout.write(row.data(), row.size())) throw std::runtime_error("Cannot write rendered row");
        }
    } catch (const std::exception& e) {
        std::cerr << e.what() << '\n';
        return 1;
    }
}

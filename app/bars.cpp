#include "camera.hpp"

struct Bars final : ICamera {
    Frame capture() override {
        // Padding makes an encoder that ignores stride fail the round trip.
        Frame frame{width * 3 + 64, {}};
        frame.rgb.resize(frame.stride * height);
        for (int y = 0; y < height; ++y)
            for (int x = 0; x < width; ++x)
                for (int c = 0; c < 3; ++c)
                    frame.rgb[y * frame.stride + x * 3 + c] =
                        ((x * 8 / width) & (4 >> c)) ? 255 : 0;
        return frame;
    }
};

std::unique_ptr<ICamera> makeCamera() { return std::make_unique<Bars>(); }

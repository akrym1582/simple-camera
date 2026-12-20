#include "camera.hpp"

struct Bars final : ICamera {
    Frame capture() override {
        // Padding makes an encoder that ignores stride fail the round trip.
        // わざと各行に 64 バイトの余白を入れ、行の読み始めがずれる不具合を見つける。
        Frame frame{width * 3 + 64, {}};
        frame.rgb.resize(frame.stride * height);
        for (int y = 0; y < height; ++y)
            for (int x = 0; x < width; ++x)
                for (int c = 0; c < 3; ++c)
                    // 横を 8 等分し、区画番号の 3 ビットを赤・緑・青のオン／オフに使う。
                    frame.rgb[y * frame.stride + x * 3 + c] =
                        ((x * 8 / width) & (4 >> c)) ? 255 : 0;
        return frame;
    }
};

std::unique_ptr<ICamera> makeCamera() { return std::make_unique<Bars>(); }

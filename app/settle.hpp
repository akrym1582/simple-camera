#pragma once
#include <chrono>
#include <cmath>

struct Sample {
    bool focused;
    float exposure, red, blue;
};

class Settle {
    Sample anchor{};
    int count = 0;
    int focused = 0;

    static bool close(float a, float b) {
        return std::abs(a - b) <= b * 0.05f;
    }

public:
    enum class Decision { Wait, Ready, FocusWarning, Timeout };
    static constexpr auto focusLimit = std::chrono::seconds(3);
    static constexpr auto frameLimit = std::chrono::seconds(15);

    Decision observe(Sample s, std::chrono::steady_clock::duration elapsed) {
        if (elapsed >= frameLimit) return Decision::Timeout;
        if (!(s.exposure > 0 && s.red > 0 && s.blue > 0)) {
            count = focused = 0;
            return Decision::Wait;
        }
        if (!count || !close(s.exposure, anchor.exposure) ||
            !close(s.red, anchor.red) || !close(s.blue, anchor.blue)) {
            anchor = s;
            count = focused = 0;
        }
        ++count;
        focused = s.focused ? focused + 1 : 0;
        if (focused >= 4) return Decision::Ready;
        if (elapsed >= focusLimit && count >= 4) return Decision::FocusWarning;
        return Decision::Wait;
    }
};

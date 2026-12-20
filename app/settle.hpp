#pragma once
#include <cmath>

struct Sample {
    bool focused;
    float exposure, red, blue;
};

class Settle {
    Sample anchor{};
    int count = 0;

    static bool close(float a, float b) {
        return std::abs(a - b) <= b * 0.05f;
    }

public:
    bool ready(Sample s) {
        if (!s.focused || !(s.exposure > 0 && s.red > 0 && s.blue > 0)) {
            count = 0;
            return false;
        }
        if (!count || !close(s.exposure, anchor.exposure) ||
            !close(s.red, anchor.red) || !close(s.blue, anchor.blue)) {
            anchor = s;
            count = 0;
        }
        return ++count >= 4;
    }
};

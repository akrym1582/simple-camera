#pragma once
#include <memory>
#include <vector>

constexpr int width = 4608, height = 2592;

struct Frame {
    int stride;
    std::vector<unsigned char> rgb;
};

struct ICamera {
    virtual ~ICamera() = default;
    virtual Frame capture() = 0;
};

std::unique_ptr<ICamera> makeCamera();

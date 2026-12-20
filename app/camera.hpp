#pragma once
#include <memory>
#include <vector>

constexpr int width = 4608, height = 2592;

struct Frame {
    // 次の行までのバイト数。行末に余白があると、横の画素数 × 3 より大きくなる。
    int stride;
    // 画素を自分で所有するので、撮影元のカメラが先に解放されても読み出せる。
    std::vector<unsigned char> rgb;
};

// この共通の入口があるので、PC の合成画像でも実機と同じ JPEG 処理を試せる。
struct ICamera {
    virtual ~ICamera() = default;
    virtual Frame capture() = 0;
};

std::unique_ptr<ICamera> makeCamera();

#pragma once

#include <chrono>

namespace kidscam {

// Feed logical levels (true = pressed) at monotonic sample times.
// Report a single rising edge, then require a stable release before rearming.
class Shutter {
public:
    using Time = std::chrono::steady_clock::time_point;
    explicit Shutter(std::chrono::milliseconds debounce) : debounce_(debounce) {}

    bool update(Time now, bool pressed, bool enabled) {
        // Latch inhibition even if the worker finishes during debounce.
        // 処理中に始まった押下は、途中で撮影可能に戻っても、安定して離すまで無効にする。
        if (pressed && !enabled) inhibited_ = true;
        if (pressed != candidate_) {
            candidate_ = pressed;
            changed_ = now;
        }
        // 接点の細かな揺れを押し直しと誤認しないよう、最後の変化からの経過時間で判定する。
        if (now - changed_ < debounce_) return false;
        if (!pressed) inhibited_ = false;
        if (candidate_ == stable_) return false;
        stable_ = candidate_;
        return stable_ && !inhibited_;
    }

private:
    std::chrono::milliseconds debounce_;
    Time changed_{};
    bool candidate_ = false;
    bool stable_ = false;
    bool inhibited_ = false;
};

} // namespace kidscam

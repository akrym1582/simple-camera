#include "../core/capture.hpp"
#include "../input/shutter.hpp"

#include <stdexcept>
#include <vector>

using namespace std::chrono_literals;
using kidscam::Capture;
using kidscam::Shutter;

static void check(bool ok, const char *message) {
    if (!ok) throw std::runtime_error(message);
}

int main() {
    Capture capture(20ms);
    std::vector<Capture::Id> started;
    auto sample = [&](std::chrono::milliseconds t, bool pressed) {
        if (auto id = capture.sample(Shutter::Time{} + t, pressed)) started.push_back(*id);
    };

    sample(0ms, false);
    sample(1ms, true);
    sample(5ms, false);
    sample(8ms, true);
    // 最後に押し直した 8 ms からまだ 19 ms。次の 28 ms が受付境界になる。
    sample(27ms, true);
    check(started.empty(), "contact bounce started a capture");
    sample(28ms, true);
    check(started.size() == 1 && capture.busy(), "missing stable press");
    const auto first = started.front();

    // Simulate a slow worker while the operator repeatedly presses the shutter.
    for (int i = 0; i < 30; ++i) {
        auto t = 40ms + i * 100ms;
        sample(t, false);
        sample(t + 20ms, false);
        sample(t + 30ms, true);
        sample(t + 50ms, true);
    }
    check(started.size() == 1 && capture.complete(first), "busy press queued");
    sample(5000ms, true);
    sample(5001ms, false);
    sample(5005ms, true);
    sample(5040ms, true);
    check(started.size() == 1 && !capture.busy(), "held shutter repeated");
    sample(5100ms, false);
    sample(5120ms, false);
    sample(5130ms, true);
    sample(5150ms, true);
    check(started.size() == 2 && started.back() != first, "failed to rearm");
    check(!capture.complete(first) && capture.busy(), "stale completion accepted");
    sample(5200ms, false);
    sample(5220ms, false);
    sample(5230ms, true);
    check(capture.complete(started.back()) && !capture.busy(), "worker still busy");
    check(!capture.complete(started.back()), "duplicate completion accepted");
    sample(5250ms, true);
    check(!capture.busy() && started.size() == 2, "busy press survived debounce");
    sample(5260ms, false);
    sample(5280ms, false);
    sample(5290ms, true);
    sample(5310ms, true);
    check(capture.busy() && started.size() == 3, "stable release did not rearm");
}

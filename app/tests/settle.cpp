#include "../settle.hpp"
#include <initializer_list>

using namespace std::chrono_literals;
using Decision = Settle::Decision;

int main() {
    constexpr Sample scanning{false, 10, 1, 1};
    Settle gate;
    // 露出や色が途中で変わったとき、以前の安定回数を持ち越さないことを確かめる。
    for (int i = 0; i < 100; ++i)
        if (gate.observe(scanning, i * 20ms) != Decision::Wait) return 1;
    for (Sample s : {Sample{true, 10, 1, 1}, {true, 12, 1, 1},
                     {true, 12, 1, 2}, {true, 12, 2, 2}, {true, 0, 2, 2}})
        if (gate.observe(s, 2s) != Decision::Wait) return 2;
    for (int i = 1; i <= 4; ++i)
        if (gate.observe({true, 10 + i * 0.1f, 1, 1}, 2s + i * 20ms) !=
            (i == 4 ? Decision::Ready : Decision::Wait)) return 3;

    Settle slow;
    for (int i = 0; i < 4; ++i)
        if (slow.observe(scanning, 2996ms + i * 1ms) != Decision::Wait) return 4;
    if (slow.observe(scanning, 3s) != Decision::FocusWarning) return 5;
    Settle unstable;
    if (unstable.observe(scanning, 3s) != Decision::Wait) return 6;
    if (unstable.observe({true, 0, 1, 1}, 14999ms) != Decision::Wait) return 7;
    if (unstable.observe(scanning, 15s) != Decision::Timeout) return 8;
}

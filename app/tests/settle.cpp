#include <initializer_list>
#include "../settle.hpp"

int main() {
    Settle gate;
    // 露出や色が途中で変わったとき、以前の安定回数を持ち越さないことを確かめる。
    for (int i = 0; i < 100; ++i)
        if (gate.ready({false, 10, 1, 1})) return 1;
    for (Sample s : {Sample{true, 10, 1, 1}, {true, 12, 1, 1},
                     {true, 12, 1, 2}, {true, 12, 2, 2}, {true, 0, 2, 2}})
        if (gate.ready(s)) return 2;
    for (int i = 1; i <= 4; ++i)
        if (gate.ready({true, 10 + i * 0.1f, 1, 1}) != (i == 4)) return 3;
}

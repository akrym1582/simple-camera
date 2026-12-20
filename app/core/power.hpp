#pragma once

#include <optional>
#include <stdexcept>
#include <string_view>

namespace kidscam {

enum class Cells { Eneloop, Alkaline };
enum class Level { Normal, Warning, Blocked, Shutdown };

// Dimensionless test counts only. No voltage conversion or hardware defaults.
struct SimulatedLimits {
    Cells cells;
    // 模擬入力の目盛り。電池ごとの実測値がないので、電圧や残量には換算しない。
    int shutdown, block, warn, hysteresis, maximum;
};

class PowerMonitor {
public:
    PowerMonitor(Cells cells = Cells::Eneloop, std::optional<SimulatedLimits> limits = {})
        : cells_(cells), limits_(limits) {
        if (!limits_) return;
        const auto &p = *limits_;
        if (p.cells != cells || p.shutdown < 0 || p.shutdown >= p.block ||
            p.block >= p.warn || p.warn >= p.maximum || p.hysteresis <= 0 ||
            p.hysteresis > p.maximum - p.warn || p.hysteresis >= p.warn - p.block)
            throw std::invalid_argument("Invalid simulated battery profile");
    }

    void sample(std::optional<int> count) {
        if (!limits_) return;
        const auto &p = *limits_;
        invalid_ = !count || *count < 0 || *count > p.maximum;
        // Never clear a restriction on a missing or out-of-range sample.
        // 欠測を回復と誤認しないよう、直前の制限を維持する。終了要求も取り消さない。
        if (invalid_ || level_ == Level::Shutdown) return;
        // 境界付近の揺れで受付と停止を繰り返さないよう、解除時だけ復帰幅を足す。
        if (*count <= p.shutdown) level_ = Level::Shutdown;
        else if (*count <= p.block ||
                 (level_ == Level::Blocked && *count < p.block + p.hysteresis))
            level_ = Level::Blocked;
        else if (*count <= p.warn ||
                 (level_ != Level::Normal && *count < p.warn + p.hysteresis))
            level_ = Level::Warning;
        else level_ = Level::Normal;
    }

    Cells cells() const { return cells_; }
    Level level() const { return level_; }
    bool blocked() const { return level_ >= Level::Blocked; }
    bool invalid() const { return limits_ && invalid_; }

    std::string_view label() const {
        if (!limits_) return "未校正";
        if (invalid_) return "測定不可";
        switch (level_) {
        case Level::Normal: return "正常";
        case Level::Warning: return "電池低下";
        case Level::Blocked: return "撮影受付停止";
        case Level::Shutdown: return "終了要求";
        }
        return "測定不可";
    }

private:
    Cells cells_;
    std::optional<SimulatedLimits> limits_;
    Level level_ = Level::Normal;
    bool invalid_ = true;
};

} // namespace kidscam

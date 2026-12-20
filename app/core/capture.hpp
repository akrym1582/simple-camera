#pragma once

#include <cstdint>
#include <optional>

namespace kidscam {

// The event loop owns this object. Workers post completions back to the loop.
// Only one capture may be in flight. Busy presses are discarded, never queued.
class Capture {
public:
    using Id = std::uint64_t;

    std::optional<Id> press() {
        if (active_) return std::nullopt;
        active_ = ++last_;
        return active_;
    }

    bool complete(Id id) {
        if (active_ != id) return false;
        active_.reset();
        return true;
    }

    bool busy() const { return active_.has_value(); }

private:
    Id last_ = 0;
    std::optional<Id> active_;
};

} // namespace kidscam

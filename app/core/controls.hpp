#pragma once

#include "capture.hpp"
#include "power.hpp"

namespace kidscam {

// Intent only. The controller never calls a device, network or OS API.
enum class Action {
    SleepSensor, WakeSensor, TakeFrame, SaveFrame, SavedTone,
    BatteryWarning, BlockCapture, ResumeCapture,
    StopAccepting, DrainTransfers, CancelTransfers, StopAccessPoint,
    SyncPhotos, UnmountPhotos, RequestHalt
};

struct Clock {
    virtual ~Clock() = default;
    virtual Shutter::Time now() const = 0;
};

struct Output {
    virtual ~Output() = default;
    // Queue for the event loop. Completions must not re-enter this callback.
    // ここでは要求を記録するだけ。後で完了が通知されるので、PC を実際に停止せず順序を試せる。
    virtual void emit(Action action, Capture::Id id = 0) = 0;
};

enum class SaveResult { Synced, Failed, DurabilityUnknown };
// Values are the number of red pulses in each group.
enum class Warning { None = 0, Focus = 1, Camera = 2, Write = 3, Durability = 4, Shutdown = 5 };
enum class Color { Off, Green, Blue, Orange, Red };
struct Lamp {
    Color color;
    unsigned pulses; // zero = steady, otherwise pulses per repeating group
    bool operator==(const Lamp &) const = default;
};

class Controls {
public:
    using Time = Shutter::Time;
    using Id = Capture::Id;
    // Construct when the camera is ready. Access point readiness is independent.
    Controls(Output &output, const Clock &clock, std::chrono::milliseconds debounce,
             Cells cells = Cells::Eneloop, std::optional<SimulatedLimits> limits = {})
        : out_(output), clock_(clock), capture_(debounce), lastUse_(clock.now()), monitor_(cells, limits) {}

    void battery(std::optional<int> count);
    const PowerMonitor &power() const { return monitor_; }

    // Periodic monotonic samples. Power is a logical, debounced button level.
    void sample(bool shutter, bool power);
    void woke(Id id, bool ready);
    void frame(Id id, bool available, bool focusWarning = false);
    void saved(Id id, SaveResult result);

    // Only real user operations reset idle time. Status polling never calls this.
    void userActivity();
    void transferring(bool active);
    void shutdownStepDone(Action step, bool success);

    Lamp lamp() const;
    Warning warning() const { return warning_; }
    bool stopping() const { return shutdown_.has_value(); }

private:
    enum class Phase { Ready, Standby, Waking, Shooting, Saving };
    void stop();
    void finishCapture();
    void drain();
    void request(Action step);

    Output &out_;
    const Clock &clock_;
    Capture capture_;
    Id current_ = 0;
    Phase phase_ = Phase::Ready;
    Time lastUse_;
    PowerMonitor monitor_;
    bool powerArmed_ = false;
    std::optional<Time> heldSince_;
    bool transferring_ = false;
    std::optional<Action> shutdown_;
    Time drainStarted_{};
    Warning warning_ = Warning::None;
};

} // namespace kidscam

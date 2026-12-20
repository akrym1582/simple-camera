#include "../core/controls.hpp"
#include <stdexcept>
#include <vector>

using namespace kidscam;
using namespace std::chrono_literals;
using enum Action;

namespace {
void check(bool condition, const char *message) {
    if (!condition) throw std::runtime_error(message);
}

struct FakeClock : Clock {
    Shutter::Time time{};
    Shutter::Time now() const override { return time; }
};

struct Event {
    Action action;
    Capture::Id id = 0;
    bool operator==(const Event &) const = default;
};

// The only output is a trace in memory, including the final halt request.
struct Rig : Output {
    FakeClock clock;
    Controls control;
    explicit Rig(Cells cells = Cells::Eneloop, std::optional<SimulatedLimits> limits = {})
        : control(*this, clock, 20ms, cells, limits) {}
    std::vector<Event> events;

    void emit(Action action, Capture::Id id) override { events.push_back({action, id}); }
    void at(std::chrono::milliseconds elapsed, bool shutter = false, bool power = false) {
        auto next = Shutter::Time{} + elapsed;
        check(next >= clock.time, "clock regressed");
        clock.time = next;
        control.sample(shutter, power);
    }
    void expect(std::vector<Event> expected) {
        check(events == expected, "unexpected actions or capture IDs");
        events.clear();
    }
    void shoot() {
        at(0ms, true);
        at(20ms, true);
        expect({{TakeFrame, 1}});
        control.frame(1, true);
        expect({{SaveFrame, 1}});
    }
};

void idleAndBoot() {
    Rig r;
    check(r.control.lamp() == Lamp{Color::Green, 0}, "ready LED");
    r.at(0s, false, true);
    r.at(3s, false, true);
    r.at(4s);
    r.at(29s);
    r.at(29999ms);
    r.expect({});
    r.at(30s);
    r.expect({{SleepSensor}});
    check(r.control.lamp() == Lamp{Color::Green, 1}, "standby LED");
    r.at(179s);
    r.at(179999ms);
    r.expect({});
    r.at(180s);
    r.expect({{StopAccepting}, {StopAccessPoint}});
    r.at(181s, true);
    r.at(182s, true);
    r.expect({});
}

void wakeOnce() {
    Rig r;
    r.at(30s);
    r.control.userActivity(); // browsing does not wake the sensor
    r.at(31s, true);
    r.at(31020ms, true);
    r.expect({{SleepSensor}, {WakeSensor, 1}});
    check(r.control.lamp() == Lamp{Color::Green, 2}, "waking LED");
    for (int i = 0; i < 30; ++i) {
        auto t = 32s + i * 100ms;
        r.at(t);
        r.at(t + 20ms);
        r.at(t + 40ms, true);
        r.at(t + 60ms, true);
    }
    r.control.woke(2, true);
    r.control.woke(1, true);
    r.control.woke(1, true);
    r.control.frame(1, true);
    r.control.saved(1, SaveResult::Synced);
    r.at(36s, true);
    r.expect({{TakeFrame, 1}, {SaveFrame, 1}, {SavedTone, 1}});
    r.at(37s);
    r.at(38s);
    r.at(39s, true);
    r.at(39020ms, true);
    r.expect({{TakeFrame, 2}});
}

void powerHoldAndSave() {
    Rig r;
    r.shoot(); // no AP readiness event is required
    r.control.transferring(true);
    check(r.control.lamp() == Lamp{Color::Orange, 0}, "saving LED");
    r.at(1s, false, true);
    r.at(2999ms); // short release cancels this hold
    r.at(3s, false, true);
    r.at(4999ms, false, true);
    r.expect({});
    r.at(5s, true, true);
    r.expect({{StopAccepting}});
    r.at(6s, true);
    r.control.saved(2, SaveResult::Synced);
    r.control.shutdownStepDone(SyncPhotos, true);
    r.expect({});
    r.control.saved(1, SaveResult::Synced);
    r.expect({{SavedTone, 1}, {DrainTransfers}});
    r.at(10999ms);
    r.expect({});
    r.at(11s);
    r.expect({{CancelTransfers}});
    r.control.shutdownStepDone(CancelTransfers, true);
    r.control.shutdownStepDone(StopAccessPoint, true);
    r.control.shutdownStepDone(SyncPhotos, true);
    r.expect({{StopAccessPoint}, {SyncPhotos}, {UnmountPhotos}});
    r.control.shutdownStepDone(UnmountPhotos, true);
    r.control.shutdownStepDone(UnmountPhotos, true);
    r.expect({{RequestHalt}});
}

void recoveryAndTransfer() {
    Rig r;
    r.at(30s);
    r.at(31s, true);
    r.at(31020ms, true);
    r.control.woke(1, false);
    r.expect({{SleepSensor}, {WakeSensor, 1}});
    check(r.control.lamp() == Lamp{Color::Red, 2}, "wake warning");
    r.at(32s);
    r.at(32020ms);
    r.at(33s, true);
    r.at(33020ms, true);
    r.control.woke(2, true);
    r.control.frame(2, false);
    r.expect({{WakeSensor, 2}, {TakeFrame, 2}});
    check(r.control.warning() == Warning::Camera, "missing frame warning");

    Rig online;
    online.at(0s);
    online.control.transferring(true);
    online.at(1s, false, true);
    online.at(3s); // release at exactly two seconds
    online.expect({{StopAccepting}, {DrainTransfers}});
    online.control.transferring(false);
    online.at(10s);
    online.expect({{StopAccessPoint}});
    online.control.shutdownStepDone(StopAccessPoint, true);
    online.control.shutdownStepDone(SyncPhotos, true);
    online.control.shutdownStepDone(UnmountPhotos, false);
    online.expect({{SyncPhotos}, {UnmountPhotos}});
    check(online.control.warning() == Warning::Shutdown, "unmount failure ignored");
}

void warnings() {
    for (auto result : {SaveResult::Failed, SaveResult::DurabilityUnknown}) {
        Rig r;
        r.shoot();
        r.at(180020ms);
        r.control.saved(1, result);
        r.expect({{StopAccepting}, {StopAccessPoint}}); // no success tone
        unsigned pulses = result == SaveResult::Failed ? 3 : 4;
        check(r.control.lamp() == Lamp{Color::Red, pulses}, "save warning");
        r.control.shutdownStepDone(StopAccessPoint, true);
        r.control.shutdownStepDone(SyncPhotos, false);
        r.control.shutdownStepDone(UnmountPhotos, true);
        r.expect({{SyncPhotos}});
        check(r.control.lamp() == Lamp{Color::Red, 5}, "unsafe shutdown");
    }
    Rig r;
    r.control.transferring(true);
    check(r.control.lamp() == Lamp{Color::Blue, 2}, "transfer LED");
    r.control.transferring(false); // lost network cannot disable local capture
    r.at(0ms, true);
    r.at(20ms, true);
    r.control.frame(1, true, true);
    r.control.saved(1, SaveResult::Synced);
    check(r.control.lamp() == Lamp{Color::Red, 1}, "AF warning lost");
    r.expect({{TakeFrame, 1}, {SaveFrame, 1}, {SavedTone, 1}});
}
// Artificial counts. The same test scale exercises both profile identities.
SimulatedLimits fake(Cells cells = Cells::Eneloop) {
    return {cells, 10, 20, 30, 3, 100};
}

void profiles() {
    for (auto cells : {Cells::Eneloop, Cells::Alkaline}) {
        Rig r(cells);
        r.control.battery(0);
        check(r.control.power().cells() == cells && r.control.power().label() == "未校正",
              "unexpected calibration");
        r.shoot();

        Rig sim(cells, fake(cells));
        check(sim.control.power().label() == "測定不可", "missing initial sample");
        sim.control.battery(31);
        check(sim.control.power().label() == "正常", "normal sample");
        sim.control.battery(30);
        check(sim.control.lamp() == Lamp{Color::Red, 6}, "battery warning");
        sim.control.battery(32);
        check(sim.control.power().level() == Level::Warning, "warning chatter");
        sim.control.battery(33);
        check(sim.control.power().level() == Level::Normal, "warning recovery");
        sim.expect({{BatteryWarning}});
    }
    auto bad = fake();
    bad.hysteresis = 0;
    for (auto profile : {bad, fake(Cells::Alkaline)}) {
        try {
            Rig invalid(Cells::Eneloop, profile);
            check(false, "invalid profile accepted");
        } catch (const std::invalid_argument &) {}
    }
}

void blockedShutter() {
    Rig r(Cells::Eneloop, fake());
    r.at(0ms);
    r.control.battery(20);
    r.expect({{BatteryWarning}, {BlockCapture}});
    check(r.control.lamp() == Lamp{Color::Red, 7}, "capture restriction missing");
    for (auto count : {std::optional<int>{}, std::optional<int>{-1}, std::optional<int>{101}}) {
        r.control.battery(count);
        check(r.control.power().blocked() && r.control.power().label() == "測定不可",
              "invalid ADC cleared restriction");
    }
    r.at(10ms, true);
    r.control.battery(22);
    r.at(15ms, true);
    r.expect({});
    r.control.battery(23);
    r.at(30ms, true); // still held after recovery
    check(r.control.power().level() == Level::Warning, "wrong recovery band");
    r.expect({{ResumeCapture}});
    r.at(40ms);
    r.at(60ms);
    r.at(80ms, true);
    r.at(100ms, true);
    r.expect({{TakeFrame, 1}});
}

void criticalSave() {
    Rig r(Cells::Eneloop, fake());
    r.control.battery(100);
    r.shoot();
    r.control.transferring(true);
    r.at(21ms);
    r.control.battery(30);
    r.at(22ms);
    r.control.battery(20);
    r.at(23ms);
    r.control.battery(10);
    r.expect({{BatteryWarning}, {BlockCapture}, {StopAccepting}});
    r.control.battery(100); // voltage rebound cannot restart the camera
    r.at(6s, true);
    r.control.shutdownStepDone(SyncPhotos, true);
    r.expect({});
    r.control.saved(1, SaveResult::Synced);
    r.expect({{SavedTone, 1}, {CancelTransfers}});
    r.control.shutdownStepDone(CancelTransfers, true);
    r.control.shutdownStepDone(StopAccessPoint, true);
    r.control.shutdownStepDone(SyncPhotos, true);
    r.control.shutdownStepDone(UnmountPhotos, true);
    r.expect({{StopAccessPoint}, {SyncPhotos}, {UnmountPhotos}, {RequestHalt}});
    r.at(7s, true);
    r.expect({});

    Rig drop(Cells::Eneloop, fake());
    drop.control.battery(0);
    drop.control.battery(0);
    drop.expect({{BatteryWarning}, {BlockCapture}, {StopAccepting}, {StopAccessPoint}});
    drop.control.shutdownStepDone(StopAccessPoint, true);
    drop.control.shutdownStepDone(SyncPhotos, false);
    drop.control.shutdownStepDone(UnmountPhotos, true);
    drop.expect({{SyncPhotos}});
    check(drop.control.warning() == Warning::Shutdown, "sync failure ignored");

    Rig draining(Cells::Eneloop, fake());
    draining.control.transferring(true);
    draining.at(180s);
    draining.control.battery(10);
    draining.expect({{StopAccepting}, {DrainTransfers}, {CancelTransfers}});
}
} // namespace

int main() {
    idleAndBoot();
    wakeOnce();
    powerHoldAndSave();
    recoveryAndTransfer();
    warnings();
    profiles();
    blockedShutter();
    criticalSave();
}

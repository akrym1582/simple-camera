#include "controls.hpp"

namespace kidscam {
using namespace std::chrono_literals;

void Controls::battery(std::optional<int> count) {
    const auto before = monitor_.level();
    monitor_.sample(count);
    const auto after = monitor_.level();
    if (after == before) return;
    if (stopping()) {
        if (after == Level::Shutdown && shutdown_ == Action::DrainTransfers)
            request(Action::CancelTransfers);
        return;
    }
    // A step drop must still announce warning and inhibition in order.
    if (before == Level::Normal) out_.emit(Action::BatteryWarning);
    if (before < Level::Blocked && monitor_.blocked()) out_.emit(Action::BlockCapture);
    if (before == Level::Blocked && !monitor_.blocked()) out_.emit(Action::ResumeCapture);
    if (after == Level::Shutdown) stop();
}

void Controls::sample(bool shutter, bool power) {
    const auto now = clock_.now();
    if (stopping()) {
        if (shutdown_ == Action::DrainTransfers) {
            if (now - drainStarted_ >= 5s) request(Action::CancelTransfers);
        }
        return;
    }

    // A held boot button must be released before it can request shutdown.
    // A release sample at the threshold counts even without a tick at 2 s.
    // 起動に使った押下で直ちに終了しないよう、一度離してから長押しを測る。
    if (heldSince_ && now - *heldSince_ >= 2s) return stop();
    if (!power) {
        powerArmed_ = true;
        heldSince_.reset();
    } else if (powerArmed_ && !heldSince_) {
        heldSince_ = now;
        lastUse_ = now;
    }

    if (now - lastUse_ >= 180s) return stop();
    if (auto id = capture_.sample(now, shutter, !monitor_.blocked())) {
        current_ = *id;
        lastUse_ = now;
        warning_ = Warning::None;
        if (phase_ == Phase::Standby) {
            // 復帰中も最初の押下の ID を保持し、復帰通知が来たらその 1 枚だけ撮る。
            phase_ = Phase::Waking;
            out_.emit(Action::WakeSensor, current_);
        } else {
            phase_ = Phase::Shooting;
            out_.emit(Action::TakeFrame, current_);
        }
    }
    if (phase_ == Phase::Ready && now - lastUse_ >= 30s) {
        phase_ = Phase::Standby;
        out_.emit(Action::SleepSensor);
    }
}

void Controls::woke(Id id, bool ready) {
    if (phase_ != Phase::Waking || id != current_) return;
    if (!ready) {
        warning_ = Warning::Camera;
        phase_ = Phase::Standby;
        return finishCapture();
    }
    phase_ = Phase::Shooting;
    out_.emit(Action::TakeFrame, id);
}

void Controls::frame(Id id, bool available, bool focusWarning) {
    if (phase_ != Phase::Shooting || id != current_) return;
    if (!available) {
        warning_ = Warning::Camera;
        return finishCapture();
    }
    if (focusWarning) warning_ = Warning::Focus;
    phase_ = Phase::Saving;
    out_.emit(Action::SaveFrame, id);
}

void Controls::saved(Id id, SaveResult result) {
    if (phase_ != Phase::Saving || id != current_) return;
    switch (result) {
    case SaveResult::Synced: out_.emit(Action::SavedTone, id); break;
    case SaveResult::Failed: warning_ = Warning::Write; break;
    case SaveResult::DurabilityUnknown: warning_ = Warning::Durability; break;
    }
    finishCapture();
}

void Controls::finishCapture() {
    capture_.complete(current_);
    if (phase_ != Phase::Standby) phase_ = Phase::Ready;
    if (stopping()) drain();
}

void Controls::userActivity() {
    if (!stopping()) lastUse_ = clock_.now();
}

void Controls::transferring(bool active) {
    if (stopping() && active) return;
    transferring_ = active;
    if (!active && shutdown_ == Action::DrainTransfers) request(Action::StopAccessPoint);
}

void Controls::request(Action step) {
    shutdown_ = step;
    out_.emit(step);
}

void Controls::stop() {
    request(Action::StopAccepting);
    // 保存途中の写真を守るため、処理中なら完了通知が来るまで終了手順を進めない。
    if (!capture_.busy()) drain();
}

void Controls::drain() {
    drainStarted_ = clock_.now();
    if (!transferring_) request(Action::StopAccessPoint);
    else request(monitor_.level() == Level::Shutdown ? Action::CancelTransfers : Action::DrainTransfers);
}

void Controls::shutdownStepDone(Action step, bool success) {
    // 以前の処理の通知で、同期やアンマウントを飛ばしてしまうのを防ぐ。
    if (shutdown_ != step || warning_ == Warning::Shutdown) return;
    if (step != Action::CancelTransfers && step != Action::StopAccessPoint &&
        step != Action::SyncPhotos && step != Action::UnmountPhotos) return;
    if (!success) {
        warning_ = Warning::Shutdown;
        return;
    }
    switch (step) {
    case Action::CancelTransfers: request(Action::StopAccessPoint); break;
    case Action::StopAccessPoint: request(Action::SyncPhotos); break;
    case Action::SyncPhotos: request(Action::UnmountPhotos); break;
    case Action::UnmountPhotos: request(Action::RequestHalt); break;
    default: break;
    }
}

Lamp Controls::lamp() const {
    if (phase_ == Phase::Saving) return {Color::Orange, 0};
    if (warning_ != Warning::None)
        return {Color::Red, static_cast<unsigned>(warning_)};
    if (stopping()) return {Color::Off, 0};
    if (monitor_.blocked()) return {Color::Red, 7};
    if (monitor_.level() == Level::Warning) return {Color::Red, 6};
    if (monitor_.invalid()) return {Color::Red, 8};
    if (transferring_) return {Color::Blue, 2};
    if (phase_ == Phase::Standby) return {Color::Green, 1};
    if (phase_ == Phase::Waking) return {Color::Green, 2};
    return {Color::Green, 0};
}

} // namespace kidscam

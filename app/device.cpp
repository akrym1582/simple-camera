#include "camera.hpp"
#include "settle.hpp"
#include <algorithm>
#include <libcamera/libcamera.h>
#include <chrono>
#include <condition_variable>
#include <deque>
#include <filesystem>
#include <iostream>
#include <mutex>
#include <stdexcept>
#include <linux/dma-buf.h>
#include <sys/ioctl.h>
#include <sys/mman.h>

namespace {
using namespace libcamera;
using namespace std::chrono;
using Error = std::runtime_error;

Frame copyRGB(const FrameBuffer &buffer, unsigned stride) {
    if (buffer.planes().size() != 1 || stride < width * 3)
        throw Error("invalid RGB layout");
    const auto &plane = buffer.planes()[0];
    size_t bytes = size_t(stride) * height;
    if (plane.length < bytes || plane.offset == FrameBuffer::Plane::kInvalidOffset ||
        buffer.metadata().planes()[0].bytesused < bytes)
        throw Error("short RGB plane");
    Frame result{int(stride), std::vector<unsigned char>(bytes)};
    int fd = plane.fd.get();
    size_t length = plane.offset + bytes;
    void *addr = mmap(nullptr, length, PROT_READ, MAP_SHARED, fd, 0);
    if (addr == MAP_FAILED) throw Error("mmap failed");
    // カメラと CPU が同じ領域を使うため、読み出しの前後で同期を取る。
    dma_buf_sync sync{DMA_BUF_SYNC_START | DMA_BUF_SYNC_READ};
    int rc = ioctl(fd, DMA_BUF_IOCTL_SYNC, &sync);
    if (!rc) {
        // バッファをカメラへ返した後も画素が必要なので、画素の開始位置から別の領域へコピーする。
        std::copy_n(static_cast<unsigned char *>(addr) + plane.offset, bytes, result.rgb.begin());
        sync.flags = DMA_BUF_SYNC_END | DMA_BUF_SYNC_READ;
        rc = ioctl(fd, DMA_BUF_IOCTL_SYNC, &sync);
    }
    munmap(addr, length);
    if (rc) throw Error("DMA sync failed");
    return result;
}

// All requests remain owned by the caller until stop() has drained callbacks.
class Session {
    Camera &camera;
    std::mutex mutex;
    std::condition_variable changed;
    std::deque<Request *> completed;

    void done(Request *request) {
        std::lock_guard lock(mutex);
        // 通知側では完了した要求だけを渡す。重い処理をここで行うと次の通知を遅らせる。
        completed.push_back(request);
        changed.notify_one();
    }

public:
    explicit Session(Camera &cam) : camera(cam) {
        ControlList controlsIn(camera.controls());
        if (camera.controls().count(&controls::AfMode))
            controlsIn.set(controls::AfMode, controls::AfModeContinuous);
        if (camera.start(&controlsIn)) throw Error("camera start failed");
        camera.requestCompleted.connect(this, &Session::done);
    }

    ~Session() {
        camera.stop();
        camera.requestCompleted.disconnect(this);
    }

    void queue(Request *request) {
        if (camera.queueRequest(request)) throw Error("queue failed");
    }

    Request *next(steady_clock::time_point deadline) {
        std::unique_lock lock(mutex);
        if (steady_clock::now() >= deadline ||
            !changed.wait_until(lock, deadline, [&] { return !completed.empty(); }))
            throw Error("frame/AF/exposure/colour timeout");
        auto request = completed.front();
        completed.pop_front();
        if (request->status() != Request::RequestComplete) throw Error("capture cancelled");
        return request;
    }
};

Frame run(Camera &camera, bool still) {
    auto start = steady_clock::now();
    auto config = camera.generateConfiguration({still ? StreamRole::StillCapture : StreamRole::Viewfinder});
    if (!config || config->empty()) throw Error("no stream");
    auto &stream = config->at(0);
    Size wanted = still ? Size(width, height) : Size(640, 360);
    // libcamera uses DRM names. BGR888 is R,G,B in memory on little-endian ARM.
    // この ARM 環境では BGR888 のバイト順が赤・緑・青になるため、JPEG 側は RGB で読める。
    stream.pixelFormat = formats::BGR888;
    stream.size = wanted;
    stream.bufferCount = still ? 2 : 4;
    std::cerr << "supported BGR888:";
    for (auto size : stream.formats().sizes(formats::BGR888)) std::cerr << ' ' << size;
    std::cerr << "\nrequested=" << wanted << '\n';
    if (config->validate() == CameraConfiguration::Invalid || camera.configure(config.get()))
        throw Error("configure failed");
    std::cerr << "actual=" << stream.toString() << " stride=" << stream.stride
              << " buffers=" << stream.bufferCount << '\n';
    // ドライバーが要求値を調整する場合がある。固定寸法で圧縮する前に実際の設定を確認する。
    if (stream.pixelFormat != formats::BGR888 || (still && stream.size != wanted))
        throw Error("unsupported capture format or size");

    FrameBufferAllocator allocator(camera.shared_from_this());
    if (allocator.allocate(stream.stream()) <= 0) throw Error("buffer allocation failed");
    std::vector<std::unique_ptr<Request>> requests;
    for (const auto &buffer : allocator.buffers(stream.stream())) {
        auto request = camera.createRequest();
        if (!request || request->addBuffer(stream.stream(), buffer.get()))
            throw Error("request setup failed");
        requests.push_back(std::move(request));
    }
    // 局所変数は宣言の逆順で破棄される。要求とバッファが生きているうちに撮影を止める。
    Session session(camera);
    for (auto &r : requests) session.queue(r.get());
    Settle gate;
    for (;;) {
        Request *r = session.next(start + Settle::frameLimit);
        auto buffer = r->findBuffer(stream.stream());
        if (!buffer) throw Error("missing frame");
        if (buffer->metadata().status == FrameMetadata::FrameSuccess) {
            const auto &md = r->metadata();
            auto gains = md.get(controls::ColourGains);
            int af = md.get(controls::AfState).value_or(-1);
            // 露光時間はマイクロ秒。増幅率も明るさに影響するため、両者の積で変化を追う。
            float exposure = md.get(controls::ExposureTime).value_or(0) *
                             md.get(controls::AnalogueGain).value_or(0);
            Sample sample{af == controls::AfStateFocused, exposure,
                          gains ? (*gains)[0] : 0, gains ? (*gains)[1] : 0};
            auto elapsed = steady_clock::now() - start;
            auto ms = duration_cast<milliseconds>(elapsed).count();
            std::cerr << "ms=" << ms << " af=" << af << " exposure_us_x_gain=" << exposure
                      << " red=" << sample.red << " blue=" << sample.blue << '\n';
            const auto decision = gate.observe(sample, elapsed);
            if (decision == Settle::Decision::Timeout) throw Error("frame timeout");
            if (decision == Settle::Decision::FocusWarning)
                std::cerr << "warning: AF deadline reached without stable focus\n";
            if (decision != Settle::Decision::Wait) {
                std::cerr << "stable_ms=" << ms << '\n';
                return still ? copyRGB(*buffer, stream.stride) : Frame{};
            }
        }
        // 再投入後は同じ領域に次の画像が入る。必要な情報はここまでに読み終える。
        r->reuse(Request::ReuseBuffers);
        session.queue(r);
    }
}

struct Device final : ICamera {
    Frame capture() override {
        for (auto path : {"/usr/lib/libcamera/ipa/ipa_rpi_vc4.so",
                          "/usr/share/libcamera/ipa/rpi/vc4/imx708.json"})
            if (!std::filesystem::exists(path)) throw Error(std::string("missing IPA/tuning: ") + path);
        CameraManager manager;
        if (manager.start()) throw Error("CameraManager start failed");
        std::shared_ptr<Camera> selected;
        for (auto cam : manager.cameras()) {
            auto model = cam->properties().get(properties::Model).value_or("unknown");
            std::cerr << "id=" << cam->id() << " model=" << model
                      << " AfMode=" << cam->controls().count(&controls::AfMode)
                      << " AfTrigger=" << cam->controls().count(&controls::AfTrigger) << '\n';
            if (model == "imx708" || model == "IMX708") selected = cam;
        }
        if (!selected) throw Error("IMX708 not detected; check CSI, drivers and libcamera log");
        if (!selected->controls().count(&controls::AfMode)) std::cerr << "warning: AF missing; check VCM\n";
        if (selected->acquire()) throw Error("camera busy");
        // 途中で撮影に失敗しても、カメラを使用中のまま残さない。
        struct Release {
            Camera &camera;
            ~Release() { camera.release(); }
        } release{*selected};
        run(*selected, false);
        return run(*selected, true);
    }
};
}

std::unique_ptr<ICamera> makeCamera() { return std::make_unique<Device>(); }

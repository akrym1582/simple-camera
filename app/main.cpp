#include "camera.hpp"
#include <cstdlib>
#include <filesystem>
#include <unistd.h>
#include <iostream>
#include <stdexcept>
#include <system_error>
#include <turbojpeg.h>

// Publish with link(2) only after a successful close. A concurrent creator
// wins without being overwritten. This does not promise power-loss durability.
static void save(const std::filesystem::path &path, const unsigned char *data, size_t size) {
    auto temporary = (path.parent_path() / ".kidscam-XXXXXX").string();
    int fd = mkstemp(temporary.data());
    if (fd < 0) throw std::system_error(errno, std::generic_category(), "mkstemp");
    int error = 0;
    while (size) {
        auto n = write(fd, data, size);
        if (n < 0 && errno == EINTR) continue;
        if (n <= 0) {
            error = n < 0 ? errno : EIO;
            break;
        }
        data += n;
        size -= n;
    }
    if (close(fd) && !error) error = errno;
    if (!error && link(temporary.c_str(), path.c_str())) error = errno;
    if (unlink(temporary.c_str()))
        std::cerr << "could not remove " << temporary << '\n';
    if (error) throw std::system_error(error, std::generic_category(), path.string());
}

int main(int argc, char **argv) try {
    if (argc != 2) {
        std::cerr << "usage: kidscam NEW.jpg\n";
        return 2;
    }
    auto frame = makeCamera()->capture();
    std::unique_ptr<void, decltype(&tjDestroy)> encoder(tjInitCompress(), tjDestroy);
    if (!encoder) throw std::runtime_error("JPEG initialization failed");
    unsigned char *data = nullptr;
    unsigned long size = 0;
    int result = tjCompress2(encoder.get(), frame.rgb.data(), width, frame.stride,
                             height, TJPF_RGB, &data, &size, TJSAMP_420, 92, 0);
    std::unique_ptr<unsigned char, decltype(&tjFree)> jpeg(data, tjFree);
    if (result) throw std::runtime_error(tjGetErrorStr2(encoder.get()));

    save(argv[1], data, size);
    std::cout << "JPEG " << width << 'x' << height << " bytes=" << size << '\n';
    return 0;
} catch (const std::exception &e) {
    std::cerr << "kidscam: " << e.what() << '\n';
    return 1;
}

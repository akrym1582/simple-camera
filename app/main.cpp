#include "camera.hpp"
#include <cstdio>
#include <iostream>
#include <stdexcept>
#include <system_error>
#include <turbojpeg.h>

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

    FILE *file = std::fopen(argv[1], "wbx");
    if (!file) throw std::system_error(errno, std::generic_category(), argv[1]);
    bool written = std::fwrite(data, 1, size, file) == size;
    if (std::fclose(file) || !written) throw std::runtime_error("JPEG write failed");
    std::cout << "JPEG " << width << 'x' << height << " bytes=" << size << '\n';
    return 0;
} catch (const std::exception &e) {
    std::cerr << "kidscam: " << e.what() << '\n';
    return 1;
}

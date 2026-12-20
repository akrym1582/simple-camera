#include "camera.hpp"
#include "storage/photo.hpp"
#include <filesystem>
#include <iostream>
#include <string_view>
#include <stdexcept>
#include <turbojpeg.h>

int main(int argc, char **argv) try {
    const bool automatic = argc == 3 && std::string_view(argv[1]) == "--auto" && *argv[2];
    const bool named = argc == 2 && std::string_view(argv[1]) != "--auto" &&
                       !std::filesystem::path(argv[1]).filename().empty();
    if (!automatic && !named) {
        std::cerr << "usage: kidscam NEW.jpg | kidscam --auto DIRECTORY\n";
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

    std::filesystem::path path(argv[automatic ? 2 : 1]);
    auto directory = automatic ? path : path.parent_path();
    auto photo = kidscam::savePhoto(directory.empty() ? "." : directory,
                                    automatic ? std::filesystem::path{} : path.filename(),
                                    {data, size});
    if (photo.syncError) {
        std::cerr << "kidscam: published " << photo.path
                  << " but directory sync failed (durability unknown, do not retry): "
                  << photo.syncError.message() << '\n';
        return 3;
    }
    std::cout << photo.path << " JPEG " << width << 'x' << height << " bytes=" << size << '\n';
    return 0;
} catch (const std::exception &e) {
    std::cerr << "kidscam: " << e.what() << '\n';
    return 1;
}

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
    // この式の後で一時的なカメラは破棄される。戻り値の画素は frame が保持する。
    auto frame = makeCamera()->capture();
    std::unique_ptr<void, decltype(&tjDestroy)> encoder(tjInitCompress(), tjDestroy);
    if (!encoder) throw std::runtime_error("JPEG initialization failed");
    unsigned char *data = nullptr;
    unsigned long size = 0;
    int result = tjCompress2(encoder.get(), frame.rgb.data(), width, frame.stride,
                             height, TJPF_RGB, &data, &size, TJSAMP_420, 92, 0);
    // 圧縮ライブラリが確保した領域は専用の tjFree で返す。保存中に例外が出ても解放される。
    std::unique_ptr<unsigned char, decltype(&tjFree)> jpeg(data, tjFree);
    // 圧縮が成功しても、保存先の容量不足や同名ファイルがあれば失敗する。成功表示は保存後に行う。
    if (result) throw std::runtime_error(tjGetErrorStr2(encoder.get()));

    std::filesystem::path path(argv[automatic ? 2 : 1]);
    auto directory = automatic ? path : path.parent_path();
    auto photo = kidscam::savePhoto(directory.empty() ? "." : directory,
                                    automatic ? std::filesystem::path{} : path.filename(),
                                    {data, size});
    // 名前はすでに確定済み。親ディレクトリの同期失敗は再撮影で重複しないよう区別する。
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

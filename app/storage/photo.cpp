#include "photo.hpp"
#include <algorithm>
#include <charconv>
#include <cstdio>
#include <dirent.h>
#include <fcntl.h>
#include <memory>
#include <string_view>
#include <sys/random.h>
#include <sys/xattr.h>
#include <unistd.h>

namespace kidscam {
namespace {
constexpr unsigned maxNumber = 99999999;

[[noreturn]] void fail(const char *operation, int error = errno) {
    throw std::system_error(error, std::generic_category(), operation);
}

struct Directory {
    int fd;
    explicit Directory(const std::filesystem::path &path)
        : fd(open(path.c_str(), O_RDONLY | O_DIRECTORY | O_CLOEXEC)) {
        if (fd < 0) fail("open photo directory");
    }
    ~Directory() { close(fd); }
    Directory(const Directory &) = delete;
};

// Read names only. Even a corrupt JPEG, symlink or directory reserves its number.
unsigned highestNumber(int fd) {
    int scan = dup(fd);
    if (scan < 0) fail("dup");
    auto release = [](DIR *stream) { closedir(stream); };
    std::unique_ptr<DIR, decltype(release)> entries(fdopendir(scan), release);
    if (!entries) {
        int error = errno;
        close(scan);
        fail("fdopendir", error);
    }
    unsigned highest = 0;
    for (;;) {
        errno = 0;
        auto entry = readdir(entries.get());
        if (!entry) {
            if (errno) fail("readdir");
            return highest;
        }
        std::string_view name(entry->d_name);
        if (name.size() != 16 || !name.starts_with("IMG_") || !name.ends_with(".jpg"))
            continue;
        unsigned value;
        auto end = name.data() + 12;
        auto result = std::from_chars(name.data() + 4, end, value);
        if (result.ec == std::errc{} && result.ptr == end) highest = std::max(highest, value);
    }
}

int syncFile(int fd) {
    while (fsync(fd) < 0)
        if (errno != EINTR) return errno;
    return 0;
}

// Keep the opaque identifier on the same inode so the photo and ID become
// visible together. Names remain deterministic for no-replace numbering.
void assignId(int fd) {
    unsigned char id[16];
    size_t filled = 0;
    while (filled < sizeof(id)) {
        auto n = getrandom(id + filled, sizeof(id) - filled, 0);
        if (n < 0 && errno == EINTR) continue;
        if (n <= 0) fail("photo ID randomness", n < 0 ? errno : EIO);
        filled += n;
    }
    if (fsetxattr(fd, "user.kidscam.id", id, sizeof(id), XATTR_CREATE))
        fail("store photo ID");
}

struct Temporary {
    int dir;
    std::string name;
    int fd;

    explicit Temporary(int directory) : dir(directory) {
        // O_EXCL also protects files left by an interrupted process with a reused PID.
        for (unsigned i = 0;; ++i) {
            name = ".kidscam-" + std::to_string(getpid()) + "-" + std::to_string(i) + ".tmp";
            fd = openat(dir, name.c_str(), O_WRONLY | O_CREAT | O_EXCL | O_CLOEXEC, 0600);
            if (fd >= 0) return;
            if (errno != EEXIST) fail("create temporary");
        }
    }
    Temporary(const Temporary &) = delete;
    ~Temporary() {
        if (fd >= 0) close(fd);
        if (!name.empty() && unlinkat(dir, name.c_str(), 0))
            std::perror("remove temporary");
    }

    void writeAll(std::span<const unsigned char> bytes) {
        while (!bytes.empty()) {
            auto count = write(fd, bytes.data(), bytes.size());
            if (count < 0 && errno == EINTR) continue;
            if (count <= 0) fail("write JPEG", count < 0 ? errno : EIO);
            bytes = bytes.subspan(count);
        }
        assignId(fd);
        // 写真の中身を先に同期する。途中で失敗した場合は一時名のまま後片付けできる。
        if (int error = syncFile(fd)) fail("fsync JPEG", error);
        int result = close(fd);
        fd = -1;
        if (result) fail("close JPEG");
    }
};
} // namespace

PublishedPhoto savePhoto(const std::filesystem::path &directory,
                         const std::filesystem::path &filename,
                         std::span<const unsigned char> jpeg) {
    if (filename.has_parent_path() || filename == "." || filename == ".." || jpeg.empty())
        fail("invalid photo", EINVAL);
    Directory folder(directory);
    const bool automatic = filename.empty();
    unsigned number = automatic ? highestNumber(folder.fd) : 0;
    Temporary temporary(folder.fd);
    temporary.writeAll(jpeg);
    for (;;) {
        auto target = filename;
        if (automatic) {
            if (number >= maxNumber) fail("photo numbers exhausted", EOVERFLOW);
            char name[17];
            std::snprintf(name, sizeof(name), "IMG_%08u.jpg", ++number);
            target = name;
        }
        // Prepare the result before rename. No throwing operations after publication.
        PublishedPhoto photo{directory / target, {}};
        // 採番後に別の撮影が同じ名前を使っても、確定済みの写真を上書きしない。
        if (renameat2(folder.fd, temporary.name.c_str(), folder.fd, target.c_str(),
                      RENAME_NOREPLACE) == 0) {
            temporary.name.clear();
            // 名前の変更を記録するのは親ディレクトリ。ここで失敗しても確定した写真は削除しない。
            if (int error = syncFile(folder.fd))
                photo.syncError = std::error_code(error, std::generic_category());
            return photo;
        }
        if (!automatic || errno != EEXIST) fail("publish JPEG");
    }
}
} // namespace kidscam

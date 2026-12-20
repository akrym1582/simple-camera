// Linked only into the host fault-test executable with GNU ld --wrap.
#include <cerrno>
#include <csignal>
#include <cstdlib>
#include <string_view>
#include <sys/stat.h>
#include <unistd.h>

namespace {
bool fault(std::string_view stage) {
    const char *value = std::getenv("KIDSCAM_TEST_FAULT");
    return value && value == stage;
}
bool fileSynced = false;
bool published = false;
}

extern "C" {
ssize_t __real_getrandom(void *, size_t, unsigned);
ssize_t __wrap_getrandom(void *data, size_t size, unsigned flags) {
    if (fault("random-error")) {
        errno = EIO;
        return -1;
    }
    return __real_getrandom(data, size, flags);
}

ssize_t __real_write(int, const void *, size_t);
int __real_fsync(int);
int __real_renameat2(int, const char *, int, const char *, unsigned);

ssize_t __wrap_write(int fd, const void *data, size_t size) {
    if (fault("space") || fault("write-error") || fault("interrupt")) {
        static bool first = true;
        if (first && size > 1024) {
            first = false;
            return __real_write(fd, data, 1024);
        }
        if (fault("interrupt")) _exit(70);
        errno = fault("space") ? ENOSPC : EIO;
        return -1;
    }
    return __real_write(fd, data, size);
}

int __wrap_fsync(int fd) {
    struct stat st{};
    if (fstat(fd, &st)) _exit(71);
    bool directory = S_ISDIR(st.st_mode);
    if (directory != published) _exit(72);
    if (fault(directory ? "dir-sync" : "file-sync")) {
        errno = EIO;
        return -1;
    }
    int result = __real_fsync(fd);
    if (!result && !directory) fileSynced = true;
    return result;
}

int __wrap_renameat2(int from, const char *src, int to, const char *dst, unsigned flags) {
    if (!fileSynced || from != to) _exit(73);
    static bool first = true;
    if (first && fault("race")) {
        first = false;
        raise(SIGSTOP);
    }
    int result = __real_renameat2(from, src, to, dst, flags);
    if (!result) {
        published = true;
        if (fault("after-rename")) _exit(74);
    }
    return result;
}
}

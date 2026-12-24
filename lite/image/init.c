// Offline evaluation image. No login, listener, device control or camera autostart.
#define _GNU_SOURCE
#include <fcntl.h>
#include <stdio.h>
#include <sys/mount.h>
#include <unistd.h>

int mounted_store(int fd, const char *path);

int main(void) {
    if (getpid()!=1) return 1;
    const char *path="/userdata/photos";
    unsigned flags=MS_NOSUID|MS_NODEV|MS_NOEXEC;
    int fd=-1;
    if (!mount("proc","/proc","proc",flags,NULL) &&
        !mount("/dev/mmcblk1p5","/userdata","ext4",flags,"errors=remount-ro"))
        fd=open(path,O_DIRECTORY|O_RDONLY|O_NOFOLLOW);
    int ok=fd>=0 && mounted_store(fd,path);
    if (fd>=0) close(fd);
    dprintf(2,"lite audit: storage %s; capture disabled\n",ok?"mounted":"blocked");
    for (;;) pause();
}

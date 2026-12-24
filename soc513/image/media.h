// PANEL ビルドの PID 1 専用。既定経路では呼ばれない。
#include "storage.h"
#include <linux/fs.h>
#include <sys/ioctl.h>
#include <sys/syscall.h>
#include <stdio.h>
#include "panel.h"
#ifdef SOC517
#define LAB_FLAG "soc517.lab="
#elif defined(M516)
#define LAB_FLAG "soc516.lab="
#else
#define LAB_FLAG "soc513.lab="
#endif
#define DATA_DEV "/dev/mmcblk1p5"
#define DATA_DIR "/userdata"

static int inspect(int ro) {
    struct stat root,boot,dev,point;
    if (stat("/",&root) || stat("/dev/mmcblk1p6",&boot) || !S_ISBLK(boot.st_mode) ||
        root.st_dev!=boot.st_rdev || lstat(DATA_DIR,&point) || !S_ISDIR(point.st_mode) ||
        root.st_dev!=point.st_dev) return 1;
    if (!ro && !panel_permitted()) return 1;
    int fd=open(DATA_DEV,O_RDONLY|O_EXCL|O_NOFOLLOW|O_CLOEXEC);
    if (fd<0) return 1;
    uint64_t size=0;
    unsigned char sb[1024], uuid[16]=PHOTO_UUID;
    int bad=fstat(fd,&dev) || !S_ISBLK(dev.st_mode) || dev.st_rdev==root.st_dev ||
        ioctl(fd,BLKGETSIZE64,&size) || size!=256ULL*1024*1024 ||
        pread(fd,sb,sizeof sb,1024)!=sizeof sb || !valid_super(sb,uuid);
    close(fd);
    return bad;
}
static int attach(int ro) {
    unsigned flags=MS_NODEV|MS_NOEXEC|MS_NOSUID|MS_NOATIME;
    if (ro) flags|=MS_RDONLY;
    return mount(DATA_DEV,DATA_DIR,"ext4",flags,ro?"noload":"errors=remount-ro");
}
static int flush(int ro) {
    (void)ro;
    int fd=open(DATA_DIR,O_DIRECTORY|O_RDONLY|O_CLOEXEC);
    if (fd<0) return 1;
    int bad=syscall(SYS_syncfs,fd);
    close(fd);
    return bad;
}
static int detach(int ro) {
    (void)ro;
    return umount2(DATA_DIR,0);
}

static int channel_in=-1,channel_out=-1;
static int serve(int ro) {
    pid_t pid=fork();
    if (!pid) {
        if (ro) {
            if (dup2(channel_in,0)<0 || dup2(channel_out,1)<0) _exit(126);
            execl("/usr/bin/camera","camera","transfer",DATA_DIR "/DCIM","ro",(char*)0);
        } else {
            execl("/usr/bin/camera","camera","panel",DATA_DIR "/DCIM","auto",LENS_K,(char*)0);
        }
        _exit(127);
    }
    int status;
    return pid<0 || waitpid(pid,&status,0)!=pid || !WIFEXITED(status) || WEXITSTATUS(status);
}

static void lab(void) {
    // 起動引数は専用像ごとの照合。暗号認証ではない。標準の生成物は指定なし。
    unsigned flags=MS_RDONLY|MS_NODEV|MS_NOEXEC|MS_NOSUID;
    if (mount("proc","/proc","proc",flags,NULL) || mount("sysfs","/sys","sysfs",flags,NULL)) return;
    char line[4096];
    FILE *cmd=fopen("/proc/cmdline","r");
    if (!cmd) return;
    int approved=0;
    if (fgets(line,sizeof line,cmd) && strchr(line,'\n')) {
        for (char *item=strtok(line," \n");item;item=strtok(NULL," \n")) {
            if (!strncmp(item,LAB_FLAG,11)) {
                if (approved || strcmp(item,LAB_FLAG PHOTO_ID)) { fclose(cmd); return; }
                approved=1;
            }
        }
    }
    fclose(cmd);
    if (!approved) {
        // ローカルの監督側が R を選んだ場合だけ読取専用で起動。USB は構成しない。
        if (mkfifo("/run/control",0600) || mkfifo("/run/output",0600)) return;
        channel_in=open("/run/control",O_RDONLY|O_CLOEXEC);
        char mode;
        if (channel_in<0 || read(channel_in,&mode,1)!=1 || mode!='R') return;
        channel_out=open("/run/output",O_WRONLY|O_CLOEXEC);
        if (channel_out<0) return;
    }
    // 単発の電源分離済み試験機用。USB 検出時は自動で転送に切り替えない。
    const struct stages ops={inspect,attach,serve,flush,detach};
    int rc=supervise(&ops,!approved);
    if (!approved) { close(channel_in); close(channel_out); }
    int fd=open(rc?"/run/session-failed":"/run/session-ended",O_CREAT|O_EXCL|O_WRONLY,0600);
    if (fd>=0) close(fd);
}

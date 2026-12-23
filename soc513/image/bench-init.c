// PID 1 はテスト用 RAM だけを用意する。実カードにはマウントも書き込みもしない。
#define _GNU_SOURCE
#include <fcntl.h>
#include <signal.h>
#include <stdlib.h>
#include <sys/mount.h>
#include <sys/stat.h>
#include <sys/wait.h>
#include <unistd.h>

static int start(void) {
    struct stat root;
    if (stat("/",&root) || mount("tmpfs","/run","tmpfs",MS_NOSUID|MS_NODEV|MS_NOEXEC,
                                 "size=4m,mode=0700")) return 1;
    struct stat ram;
    if (stat("/run",&ram) || root.st_dev==ram.st_dev || mkdir("/run/test",0700)) return 1;
    pid_t pid=fork();
    if (pid<0) return 1;
    if (!pid) {
        int out=open("/run/lcd",O_CREAT|O_EXCL|O_WRONLY,0600);
        if (out<0 || dup2(out,1)<0) _exit(126);
        execl("/usr/bin/camera","camera","ram-check","/run/test","internal",(char*)0);
        _exit(127);
    }
    int status;
    struct stat result, lcd;
    if (waitpid(pid,&status,0)!=pid || !WIFEXITED(status) || WEXITSTATUS(status) ||
        stat("/run/test/IMG00000001.JPG",&result) || !result.st_size ||
        stat("/run/lcd",&lcd) || lcd.st_size!=320*240*2*3) return 1;
    return 0;
}
#ifdef PANEL
#include "media.h"
#else
// 試験監督プロセスとの境界。対象機の端子・電源・カードを確認していないため
// 本イメージに送信側は含めない。USB・シリアル・外部の入力を直接読まない。
static void supervisor(void) {
    if (mkfifo("/run/control",0600) || mkfifo("/run/output",0600)) return;
    int input=open("/run/control",O_RDONLY);
    if (input<0) return;
    // 監督側が起動時に撮影か読出しを一度だけ選ぶ。途中切替はしない。
    char mode;
    if (read(input,&mode,1)!=1 || (mode!='C' && mode!='R')) { close(input); return; }
    // AIQ のデバイス照合に必要な仮想ファイルシステム。失敗時は撮影しない。
    unsigned flags=MS_RDONLY|MS_NODEV|MS_NOEXEC|MS_NOSUID;
    if (mode=='C' && (mount("proc","/proc","proc",flags,0) ||
                      mount("sysfs","/sys","sysfs",flags,0))) { close(input); return; }
    int output=open("/run/output",O_WRONLY|O_NONBLOCK);
    if (output<0 || fcntl(output,F_SETFL,0)<0) return;
    pid_t pid=fork();
    if (!pid) {
        if (dup2(input,0)<0 || dup2(output,1)<0) _exit(126);
        // 写真用 ext4 を別途検証してマウント済みでなければアプリが拒否する。
        if (mode=='R')
            execl("/usr/bin/camera","camera","transfer","/userdata/DCIM","ro",(char*)0);
        else execl("/usr/bin/camera","camera","run","/userdata/DCIM","auto",LENS_K,(char*)0);
        _exit(127);
    }
    close(input); close(output);
    if (pid>0) {
        int status;
        if (waitpid(pid,&status,0)==pid && WIFEXITED(status) && !WEXITSTATUS(status)) {
            int mark=open("/run/session-ended",O_CREAT|O_EXCL|O_WRONLY,0600);
            if (mark>=0) close(mark);
        }
    }
}
#endif
int main(void) {
    if (getpid()!=1) return 1;
    umask(077);
    int rc=start();
    int fd=open(rc?"/run/failed":"/run/passed",O_CREAT|O_EXCL|O_WRONLY,0600);
    if (fd>=0) close(fd);
#ifdef PANEL
    if (!rc) lab();
#else
    if (!rc) supervisor();
#endif
    // 電源回路を触らず停止。失敗時の連続再起動を避ける。
    for (;;) pause();
}

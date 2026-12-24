// PCの一時ディレクトリでのみ使用。実行ファイルの保存処理をそのまま呼ぶ。
#define _GNU_SOURCE
#define HOST_TEST
#include <assert.h>
#include <stdio.h>
#include <jpeglib.h>
#include <time.h>
#include <unistd.h>
#include <sys/syscall.h>

static double now_ms(void) {
    struct timespec ts;
    assert(!clock_gettime(CLOCK_MONOTONIC,&ts));
    return ts.tv_sec*1000.+ts.tv_nsec/1e6;
}
static double jpeg_ms, file_ms, rename_ms, dir_ms;
static int directory;
static JDIMENSION lines(j_compress_ptr c,JSAMPARRAY rows,JDIMENSION n) {
    double t=now_ms();
    JDIMENSION count=jpeg_write_scanlines(c,rows,n);
    jpeg_ms+=now_ms()-t;
    return count;
}
static int sync_ms(int fd) {
    double t=now_ms();
    int rc=fsync(fd);
    if (fd==directory) dir_ms+=now_ms()-t;
    else file_ms+=now_ms()-t;
    return rc;
}
static long publish(long op,int a,const char *tmp,int b,const char *name,unsigned flags) {
    assert(op==SYS_renameat2);
    double t=now_ms();
    long rc=syscall(op,a,tmp,b,name,flags);
    rename_ms+=now_ms()-t;
    return rc;
}
#define main camera_entry
#define jpeg_write_scanlines lines
#define fsync sync_ms
#define syscall publish
#include <camera.c>
#undef main

int main(int argc,char **argv) {
    char path[]="/tmp/shot-XXXXXX";
    assert(argc==2 && mkdtemp(path) && !chdir(path));
    directory=open(".",O_RDONLY|O_DIRECTORY);
    unsigned char *frame=malloc(BYTES);
    assert(directory>=0 && frame && freopen("/dev/null","w",stdout));
    full_range=1;
    for (int k=0;k>=-1;k--) for (int i=0;i<6;i++) {
        jpeg_ms=file_ms=rename_ms=dir_ms=0;
        double start=now_ms();
        assert(!read_frame(argv[1],frame));
        double acquired=now_ms();
        assert(!save(directory,frame,k*.1,0));
        double saved=now_ms();
        assert(!display(frame,k*.1,1));
        double shown=now_ms();
        if (i) fprintf(stderr,"%d %.4f %.4f %.4f %.4f %.4f %.4f %.4f\n",
            k,acquired-start,saved-acquired-jpeg_ms-file_ms-rename_ms-dir_ms,
            jpeg_ms,file_ms,rename_ms,dir_ms,shown-saved);
        assert(!unlink("IMG00000001.JPG"));
    }
    close(directory);
    free(frame);
    assert(!chdir("/") && !rmdir(path));
}

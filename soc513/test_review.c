// 実パネル経路に遅い模擬カメラと単調時計をつなぐ。実時間の待機は不要。
#define _GNU_SOURCE
#include <assert.h>
#include <errno.h>
#include <fcntl.h>
#include <stdio.h>
#include <jpeglib.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <unistd.h>
#include "controls.h"
enum { W=2304,H=1296,BYTES=W*H*3/2 };
static int index_in,draws,saves,fail;
static unsigned long long clock_ms;
static void pixel(const unsigned char *f,int x,int y,double k,unsigned char *rgb) {
    (void)f; (void)x; (void)y; (void)k; memset(rgb,0,3);
}
static int save(int dir,const unsigned char *frame,double k,int announce) {
    (void)dir; (void)frame; (void)k; (void)announce;
    clock_ms+=1300; saves++; return fail==1;
}
int grab(const char *device,unsigned char *buf,unsigned w,unsigned h) {
    (void)device; (void)buf; (void)w; (void)h;
    if (index_in==3) clock_ms+=1200;
    if (index_in>3) assert(index_in==5);
    return 0;
}
#include "session.h"
int panel_sample(unsigned long long *ms,int *key,int *usb) {
    // 100+1200+1300+1100=3700 で表示完了。4699 ではまだ消さない。
    static const unsigned events[][3]={{0,0,0},{50,1,0},{100,0,0},
                                       {4699,0,0},{4700,0,0},{4710,0,1}};
    assert(index_in<6);
    const unsigned *e=events[index_in++];
    clock_ms=*ms=e[0]; *key=e[1]; *usb=e[2];
    return 0;
}
int panel_send(const unsigned char *frame,size_t n) {
    assert(n==sizeof lcd);
    draws++;
    assert((frame[220*640+280]!=0)==(draws==2));
    if (draws==2) { clock_ms+=1100; return fail==2; }
    return 0;
}
int panel_now(unsigned long long *ms) {
    assert(draws==2 && clock_ms==3700);
    *ms=clock_ms;
    return fail==3;
}
int main(void) {
    int dir=open(".",O_DIRECTORY|O_RDONLY);
    assert(dir>=0);
    panel_enabled=1;
    for (fail=0;fail<=3;fail++) {
        saves=draws=index_in=0;
        assert(session(dir,"auto",NULL,0)==!!fail);
        assert(saves==1 && draws==(fail==0?3:fail==1?1:2));
    }
    close(dir);
}

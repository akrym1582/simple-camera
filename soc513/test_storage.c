// 実デバイスを開かず、検査・マウント・撮影終了・同期・解除の順番を記録。
#include <assert.h>
#include "image/storage.h"
static int fail,logpos;
static char logbuf[8];
static int record(char marker) {
    logbuf[logpos++]=marker;
    logbuf[logpos]=0;
    return marker==fail;
}
static int check(int ro) { (void)ro; return record('I'); }
static int mount_mock(int ro) { (void)ro; return record('M'); }
static int app(int ro) { return record(ro?'R':'C'); }
static int flush_mock(int ro) { assert(!ro); return record('F'); }
static int unmount_mock(int ro) { (void)ro; return record('U'); }

int main(void) {
    const struct stages ops={check,mount_mock,app,flush_mock,unmount_mock};
    for (const char *f="IMCFU-";*f;f++) {
        fail=*f; logpos=0;
        assert(supervise(&ops,0)==(fail!='-'));
        assert(!strcmp(logbuf,fail=='I'?"I":fail=='M'?"IM":"IMCFU"));
    }
    logpos=0;
    assert(!supervise(&ops,1) && !strcmp(logbuf,"IMRU"));
    unsigned char uuid[16]={42},sb[1024]={[6]=1,[24]=2,[56]=0x53,[57]=0xef,
                                       [58]=1,[92]=4,[104]=42};
    memcpy(sb+120,"userdata",9);
    assert(valid_super(sb,uuid));
    int offsets[]={6,24,56,58,92,96,104,120,336};
    for (unsigned i=0;i<sizeof offsets/sizeof *offsets;i++) {
        sb[offsets[i]]^=4;
        assert(!valid_super(sb,uuid));
        sb[offsets[i]]^=4;
    }
}

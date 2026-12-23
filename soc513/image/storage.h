// 監督する側はアプリ終了を待ってから同期・解除する。失敗時も強制解除しない。
#include <stdint.h>
#include <string.h>
typedef int (*stage)(int);
struct stages { stage inspect, attach, serve, flush, detach; };
static int supervise(const struct stages *s,int ro) {
    if (s->inspect(ro) || s->attach(ro)) return 1;
    int bad=s->serve(ro);
    if (!ro && s->flush(ro)) bad=1;
    if (s->detach(ro)) bad=1;
    return bad;
}

static uint32_t little(const unsigned char *p) {
    return p[0]|(uint32_t)p[1]<<8|(uint32_t)p[2]<<16|(uint32_t)p[3]<<24;
}
static int valid_super(const unsigned char *sb,const unsigned char *uuid) {
    // ext4 の状態が clean で、ジャーナル再生不要のときだけ受け入れる。
    uint32_t shift=little(sb+24);
    return shift<=2 && little(sb+4)==(262144U>>shift) && !little(sb+336) &&
        sb[56]==0x53 && sb[57]==0xef && sb[58]==1 && !sb[59] &&
        (little(sb+92)&4) && !(little(sb+96)&4) && !memcmp(sb+104,uuid,16) &&
        !memcmp(sb+120,"userdata",9);
}

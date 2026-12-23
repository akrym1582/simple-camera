// 時刻は起動からの単調増加ミリ秒。押し始めでは撮らず、短押しが確定するのを待つ。
#include <stdint.h>
enum phase { START, PREVIEW, SAVING, REVIEW, GALLERY, STOPPED };
enum action { NONE, VIEW, TAKE, LATEST, OLDER, NEWER, HALT, REJECT };
struct controls {
    enum phase phase;
    uint64_t last, pressed, reviewed, shown;
    int down,rear;
};
static enum action sample(struct controls *c,uint64_t now,int key,int usb) {
    if (c->phase==STOPPED) return REJECT;
    if (now<c->last || usb || key<0 || key>15) {
        c->phase=STOPPED;
        return HALT;
    }
    c->last=now;
    if (c->phase==START) {
        if (key) return NONE; // 電源を入れた押下は一度離すまで無視。
        c->phase=PREVIEW; c->shown=now;
        return VIEW;
    }
    // ビット順は上面、モード、前、次。同時押しは離すまで撮影しない。
    if (key>1) {
        c->down=0;
        if (c->rear) return NONE;
        c->rear=1;
        if (key==2 && c->phase!=REVIEW) {
            if (c->phase==GALLERY) { c->phase=PREVIEW; c->shown=now; return VIEW; }
            c->phase=GALLERY; return LATEST;
        }
        if (c->phase==GALLERY && key==4) return OLDER;
        if (c->phase==GALLERY && key==8) return NEWER;
        return NONE;
    }
    if (c->rear) { if (!key) c->rear=0; return NONE; }
    if (c->phase==SAVING) return REJECT;
    if (c->down && now-c->pressed>=2000) {
        c->phase=STOPPED;
        return HALT;
    }
    if (key && !c->down) { c->down=1; c->pressed=now; }
    if (!key && c->down) {
        c->down=0;
        if (c->phase==GALLERY && now-c->pressed>=30) {
            c->phase=PREVIEW; c->shown=now; return VIEW;
        }
        if (c->phase==PREVIEW && now-c->pressed>=30) {
            c->phase=SAVING;
            return TAKE;
        }
    }
    // 確認中に押し始めた連打は次の撮影に持ち越さない。
    if (c->phase==REVIEW && !key && now-c->reviewed>=1000) {
        c->phase=PREVIEW; c->shown=now;
        return VIEW;
    }
    if (c->phase==PREVIEW && !key && now-c->shown>=250) {
        c->shown=now;
        return VIEW;
    }
    return NONE;
}

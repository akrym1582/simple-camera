// 時刻は起動からの単調増加ミリ秒。押し始めでは撮らず、短押しが確定するのを待つ。
#include <stdint.h>
enum phase { START, PREVIEW, SAVING, REVIEW, STOPPED };
enum action { NONE, VIEW, TAKE, HALT, REJECT };
struct controls {
    enum phase phase;
    uint64_t last, pressed, reviewed, shown;
    int down;
};
static enum action sample(struct controls *c,uint64_t now,int key,int usb) {
    if (c->phase==STOPPED) return REJECT;
    if (now<c->last || usb || key<0 || key>1) {
        c->phase=STOPPED;
        return HALT;
    }
    c->last=now;
    if (c->phase==START) {
        if (key) return NONE; // 電源を入れた押下は一度離すまで無視。
        c->phase=PREVIEW; c->shown=now;
        return VIEW;
    }
    if (c->phase==SAVING) return REJECT;
    if (c->down && now-c->pressed>=2000) {
        c->phase=STOPPED;
        return HALT;
    }
    if (key && !c->down) { c->down=1; c->pressed=now; }
    if (!key && c->down) {
        c->down=0;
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

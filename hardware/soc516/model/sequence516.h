/* Single camera task; integrate in camera512. No control of boot ROM or ISP until callbacks are installed.
   Commands must finish synchronously. CAPTURE must retain a complete frame in RAM.
   QUIESCE stops preview & ISP but must not discard that frame. COMMIT must fsync
   file and directory before returning. SUP_MV reads calibrated pack-side SUP mV.
   No callback except SUP_MV returns positive on success. */
#ifndef SEQUENCE516_H
#define SEQUENCE516_H
enum op516 { LCD_DARK, PAUSE_LIVE, SAMPLE_SETTLED, SUP_MV, CAPTURE,
             QUIESCE, ENCODE, COMMIT, RESUME_LIVE, LCD_LOW, RELEASE_FRAME };
typedef int (*adapter516)(enum op516, void *);
enum result516 { OK516, LOW516, IO516, SAVED_STOP516 };
static inline int ready516(adapter516 call,void *arg,int minimum) {
    for(int i=0;i<3;i++){
        if(call(SAMPLE_SETTLED,arg))return -1; /* wait >=20 ms, reject USB mode */
        int v=call(SUP_MV,arg);
        if(v<1000||v>4650)return -1;
        if(v<minimum)return 0;
    }
    return 1;
}
static inline enum result516 cycle516(adapter516 call,void *arg,int take){
    enum result516 rc=IO516;
    int live=0, frame=0, saved=0, ok;
    if(!call || call(LCD_DARK,arg)||call(PAUSE_LIVE,arg))return IO516;
    ok=ready516(call,arg,3250);
    if(ok!=1)return ok==0?LOW516:IO516;
    if(take){
        frame=1;
        if(call(CAPTURE,arg))goto stop;
        if(call(QUIESCE,arg))goto stop;
        ok=ready516(call,arg,3200);
        if(ok!=1)goto voltage;
        if(call(ENCODE,arg))goto stop;
        ok=ready516(call,arg,3200);
        if(ok!=1)goto voltage;
        if(call(COMMIT,arg))goto stop;
        saved=1;
        frame=0;
        if(call(RELEASE_FRAME,arg))goto stop;
        ok=ready516(call,arg,3200);
        if(ok!=1)goto voltage;
    }
    live=1;
    if(call(RESUME_LIVE,arg))goto stop;
    ok=ready516(call,arg,3150);
    if(ok!=1)goto voltage;
    if(call(LCD_LOW,arg))goto stop;
    ok=ready516(call,arg,3120);
    if(ok!=1)goto voltage;
    return OK516;
voltage:
    rc=ok==0?LOW516:IO516;
stop:
    call(LCD_DARK,arg);
    if(live||frame)call(QUIESCE,arg);
    if(frame)call(RELEASE_FRAME,arg);
    return saved?SAVED_STOP516:rc;
}
#endif

// LCD の前段。画像は横320×縦180、上下に30行ずつ余白。実機出力は専用経路だけ。
static unsigned char lcd[240*320*2];
#ifndef HOST_TEST
#include "panel.h"
static int panel_enabled;
#endif
static void put565(int x,int y,const unsigned char *rgb) {
    unsigned word=((rgb[0]>>3)<<11)|((rgb[1]>>2)<<5)|(rgb[2]>>3);
    int i=((y+30)*320+x)*2;
    lcd[i]=word>>8; lcd[i+1]=word;
}
#include "gallery.h"
static int present(void) {
#ifndef HOST_TEST
    if (panel_enabled) return panel_send(lcd,sizeof lcd);
#endif
    return fwrite(lcd,1,sizeof lcd,stdout)==sizeof lcd && !fflush(stdout) ? 0:1;
}
static int display(const unsigned char *frame,double k,int review) {
    memset(lcd,0,sizeof lcd);
    for (int y=0;y<180;y++) for (int x=0;x<320;x++) {
        unsigned char rgb[3];
        pixel(frame,(2*x+1)*W/640,(2*y+1)*H/360,k,rgb);
        put565(x,y,rgb);
    }
    if (review) {
        // 保存と親ディレクトリの同期が両方成功した時だけ白い印を付ける。
        memset(lcd+220*640+280,255,80);
    }
    return present();
}

static int read_frame(const char *input,unsigned char *frame) {
    if (!input) {
        // 起動試験の灰色画像は RAM 内だけで扱う。
        memset(frame,128,BYTES);
        return 0;
    }
    if (!strcmp(input,"auto")) {
#ifdef HOST_TEST
        return 1;
#else
        return grab(input,frame,W,H);
#endif
    }
    FILE *file=fopen(input,"rb");
    if (!file) return 1;
    int bad=fread(frame,1,BYTES,file)!=BYTES || fgetc(file)!=EOF || ferror(file);
    return fclose(file) || bad;
}

// 入力は検証済みの操作イベント。GPIO の電圧・極性をここで仮定しない。
static int session(int dir,const char *input,unsigned char *frame,double k) {
    struct controls c={0};
    unsigned long long ms;
    int key,usb;
    unsigned current=0;
    static const unsigned demo[][3]={{0,1,0},{10,0,0},{50,1,0},{100,0,0},{1200,0,0},{1250,1,0},{3250,1,0}};
    for (unsigned i=0;;i++) {
#ifndef HOST_TEST
        if (panel_enabled) {
            if (panel_sample(&ms,&key,&usb)) return 1;
        } else
#endif
        if (!input) {
            if (i>=sizeof demo/sizeof demo[0]) return 1;
            ms=demo[i][0]; key=demo[i][1]; usb=demo[i][2];
        } else if (scanf("%llu %d %d",&ms,&key,&usb)!=3) return 2;
        enum action a=sample(&c,ms,key,usb);
        if (a==HALT) return fsync(dir) ? 1 : 0;
        if (a==REJECT) return 2;
        if (a==LATEST || a==OLDER || a==NEWER) {
            if (a==LATEST) current=0;
            if (gallery(&current,a==NEWER?1:-1)) {
                // 破損写真を残したまま赤い帯を出し、別の写真へ進める。
                memset(lcd,0,sizeof lcd);
                for (int x=0;x<320;x++) lcd[120*640+2*x]=0xf8;
            }
            if (present()) return 1;
            continue;
        }
        if (a!=VIEW && a!=TAKE) continue;
        // 確認画面の画像を再保存せず、短押しのたびに新しいフレームを取得。
        if (read_frame(input,frame)) return 1;
        if (a==TAKE) {
            int rc=save(dir,frame,k,0);
            if (rc) return rc;
        }
        if (display(frame,k,a==TAKE)) return 1;
#ifndef HOST_TEST
        // 転送自体が更新間隔を超えても、次のセンサー初期化より先にキーを読む。
        if (panel_enabled && panel_now(&ms)) return 1;
#endif
        if (a==VIEW) c.shown=ms;
        if (a==TAKE) {
            // 取得・同期・描画時間は確認の1秒に含めない。模擬入力は仮想時刻を維持。
            c.phase=REVIEW;
            c.reviewed=ms;
        }
    }
}

#define _GNU_SOURCE
#include "controls.h"
#include <stdio.h>
#include <jpeglib.h>
#include <errno.h>
#include <fcntl.h>
#include <math.h>
#include <stdlib.h>
#include <string.h>
#include <sys/file.h>
#include <sys/syscall.h>
#include <linux/fs.h>
#include <sys/stat.h>
#include <sys/vfs.h>
#include <sys/statvfs.h>
#include <linux/magic.h>
#include <unistd.h>

enum { W=2304, H=1296, N=W*H, BYTES=N*3/2 };
#ifdef HOST_TEST
static int fault(const char *s) {
    const char *f=getenv("SOC_TEST");
    return f && !strcmp(s,f);
}
#else
#define fault(s) 0
int grab(const char *, unsigned char *, unsigned, unsigned);
#endif

static unsigned char clamp(int x) { return x<0 ? 0 : x>255 ? 255 : x; }

static int full_range;
static inline void color(int luma,int u,int v,unsigned char *rgb) {
    int c=full_range ? 256*luma : 298*(luma-16);
    rgb[0]=clamp((c+(full_range?359:409)*v+128)>>8);
    rgb[1]=clamp((c-(full_range?88:100)*u-(full_range?183:208)*v+128)>>8);
    rgb[2]=clamp((c+(full_range?454:516)*u+128)>>8);
}

static inline void interpolate(const unsigned char *src,double sx,double sy,unsigned char *rgb) {
    int ix=(int)sx, iy=(int)sy;
    int nx=ix+(ix<W-1), ny=iy+(iy<H-1);
    double a=sx-ix, b=sy-iy;
    int luma=(int)(.5+(1-b)*((1-a)*src[iy*W+ix]+a*src[iy*W+nx])
          +b*((1-a)*src[ny*W+ix]+a*src[ny*W+nx]));
    // NV12 は2×2画素に U,V が1組。黒はフルレンジで0、限定レンジで16。
    int uv=N+((int)(sy+.5)/2)*W+((int)(sx+.5)&~1);
    int u=src[uv]-128, v=src[uv+1]-128;
    color(luma,u,v,rgb);
}

static inline void pair_pixel(const unsigned char *src,int x,int y,double k,unsigned char *rgb,unsigned char *mirror) {
    // 無補正なら元の画素中心に一致する。プレビューでも補間は不要。
    if (k==0) {
        int uv=N+(y/2)*W+(x&~1);
        color(src[y*W+x],src[uv]-128,src[uv+1]-128,rgb);
        return;
    }
    const double cx=(W-1)*.5, cy=(H-1)*.5;
    double dx=x-cx, dy=y-cy;
    double r2=(dx*dx+dy*dy)/(cx*cx+cy*cy);
    double scale=(1+k*r2)/(1+(k>0?k:0));
    double sx=cx+dx*scale, sy=cy+dy*scale;
    interpolate(src,sx,sy,rgb);
    // 左右の画素は半径と参照する行が同じ。左右の座標を独立に求め、元の補間精度を保つ。
    if (mirror) interpolate(src,cx-dx*scale,sy,mirror);
}

static void pixel(const unsigned char *src,int x,int y,double k,unsigned char *rgb) {
    pair_pixel(src,x,y,k,rgb,NULL);
}

static void convert_row(const unsigned char *src,int y,double k,unsigned char *row) {
    if (k==0) {
        // 隣の2画素で色差を共有する。色変換と丸めは補正経路と同じ。
        const unsigned char *l=src+y*W, *uv=src+N+(y/2)*W;
        for (int x=0;x<W;x+=2) {
            int u=uv[x]-128, v=uv[x+1]-128;
            color(l[x],u,v,row+x*3);
            color(l[x+1],u,v,row+x*3+3);
        }
    } else {
        for (int x=0;x<W/2;x++) pair_pixel(src,x,y,k,row+x*3,row+(W-1-x)*3);
    }
}

// 中心からの半径は対角線の半分を1とする。出力側から元画像を逆引きして穴を防ぐ。
// k=0 は無補正。測定していない係数を機種名から推測しない。
static void encode(FILE *out, const unsigned char *src, double k) {
    struct jpeg_compress_struct jpeg;
    struct jpeg_error_mgr err;
    jpeg.err=jpeg_std_error(&err);
    jpeg_create_compress(&jpeg);
    jpeg_stdio_dest(&jpeg,out);
    jpeg.image_width=W;
    jpeg.image_height=H;
    jpeg.input_components=3;
    jpeg.in_color_space=JCS_RGB;
    jpeg_set_defaults(&jpeg);
    jpeg_set_quality(&jpeg,93,TRUE);
    jpeg_start_compress(&jpeg,TRUE);
    // 64 MiB 機なので、RGB 全画面をもう1枚持たず走査線だけ作る。
    unsigned char row[W*3];
    for (int y=0;y<H;y++) {
        convert_row(src,y,k,row);
        if (y==H/2 && fault("mid")) _exit(9);
        JSAMPROW line=row;
        jpeg_write_scanlines(&jpeg,&line,1);
    }
    jpeg_finish_compress(&jpeg);
    jpeg_destroy_compress(&jpeg);
}

// 写真専用ディレクトリを排他取得したプロセスだけがこの一時名を使う。
static int save(int dir, const unsigned char *frame, double k,int announce) {
    const char *tmp=".soc513.pending";
    if (unlink(tmp) && errno!=ENOENT) return 1;
    int fd=open(tmp,O_WRONLY|O_CREAT|O_EXCL|O_NOFOLLOW,0600);
    if (fd<0) return 1;
    FILE *out=fdopen(fd,"wb");
    if (!out) { close(fd); unlink(tmp); return 1; }
    encode(out,frame,k);
    int bad=fflush(out) || ferror(out) || fault("full") || fsync(fd);
    if (fclose(out)) bad=1;
    if (fault("cut")) _exit(9);
    if (!bad) {
        // RTC が未設定でも既存写真を上書きしない。確定後は再試行を促さない。
        for (unsigned id=1;id<=99999999;id++) {
            char name[24];
            snprintf(name,sizeof name,"IMG%08u.JPG",id);
            if (!syscall(SYS_renameat2,dir,tmp,dir,name,RENAME_NOREPLACE)) {
                if (fault("published")) _exit(9);
                if (fault("sync") || fsync(dir)) return 3;
                if (announce) puts(name);
                return 0;
            }
            if (errno!=EEXIST) break;
        }
    }
    unlink(tmp);
    return 1;
}

static int export_one(const char *name,int framed) {
    // USB にブロックデバイスを渡さず確定したファイルの内容だけを読む。
    if (strlen(name)!=15 || strncmp(name,"IMG",3) ||
        strspn(name+3,"0123456789")!=8 || strcmp(name+11,".JPG")) return 2;
    int fd=open(name,O_RDONLY|O_NOFOLLOW|O_NONBLOCK);
    struct stat st;
    if (fd<0 || fstat(fd,&st) || !S_ISREG(st.st_mode) || st.st_size<=0) return 1;
    if (framed && printf("%lld\n",(long long)st.st_size)<0) { close(fd); return 1; }
    char buf[8192];
    off_t left=st.st_size;
    while (left>0) {
        ssize_t n=read(fd,buf,left>(off_t)sizeof buf ? sizeof buf : (size_t)left);
        if (n<=0 || fwrite(buf,1,n,stdout)!=(size_t)n) { close(fd); return 1; }
        left-=n;
    }
    return close(fd) || fflush(stdout);
}

// 1回の転送セッション全体で排他。固定長の写真名だけを読み、書込命令は持たない。
static int transfer(void) {
    char request[17];
    if (fputs("READY\n",stdout)<0 || fflush(stdout)) return 1;
    while (fgets(request,sizeof request,stdin)) {
        if (strlen(request)!=16 || request[15]!='\n') return 2;
        request[15]=0;
        int rc=export_one(request,1);
        if (rc) return rc;
    }
    return ferror(stdin) ? 1 : 0;
}

static int volume(int dir,const char *path,int readonly) {
    struct stat dest,dev;
    struct statfs fs;
    struct statvfs mount;
    return !strcmp(path,"/userdata/DCIM") && !fstat(dir,&dest) &&
        !fstatfs(dir,&fs) && fs.f_type==EXT4_SUPER_MAGIC &&
        !fstatvfs(dir,&mount) && !!(mount.f_flag&ST_RDONLY)==readonly &&
        !stat("/dev/mmcblk1p5",&dev) && S_ISBLK(dev.st_mode) && dest.st_dev==dev.st_rdev;
}

#include "session.h"

int main(int argc,char **argv) {
    if (argc<4 || argc>5) return 2;
    int streaming=!strcmp(argv[1],"transfer");
    int panel=!strcmp(argv[1],"panel");
    if (panel && (getppid()!=1 || strcmp(argv[3],"auto"))) return 2;
    int run=panel || !strcmp(argv[1],"run");
    int demo=!strcmp(argv[1],"ram-check");
    int exporting=!strcmp(argv[1],"export");
    int sensor=!strcmp(argv[1],"sensor");
    if (!streaming && !run && !demo && !exporting && !sensor && strcmp(argv[1],"fixture-full") && strcmp(argv[1],"fixture")) return 2;
    if ((streaming || exporting) && argc!=4) return 2;
    double k=0;
    if (argc==5) {
        char *end;
        k=strtod(argv[4],&end);
        if (end==argv[4] || *end || !isfinite(k) || fabs(k)>.20) return 2;
    }
    int dir=open(argv[2],O_RDONLY|O_DIRECTORY|O_NOFOLLOW);
    if (dir<0 || flock(dir,LOCK_EX|LOCK_NB)) return 4;
    if (streaming) {
        if (!strcmp(argv[3],"ro")) {
            if (!volume(dir,argv[2],1)) return 4;
        } else if (strcmp(argv[3],"fixture") || !strcmp(argv[2],"/userdata/DCIM")) return 2;
        return fchdir(dir) ? 1 : transfer();
    }
    if (exporting) return fchdir(dir) ? 1 : export_one(argv[3],0);
    unsigned char *frame=malloc(BYTES);
    if (!frame) return 1;
    full_range=sensor || (run && !strcmp(argv[3],"auto")) || !strcmp(argv[1],"fixture-full");
    if (sensor || (run && full_range)) {
#ifdef HOST_TEST
        return 2;
#else
        // 実機試験でのみ使う明示指定。写真用パーティション以外へ逃がさない。
        if (!volume(dir,argv[2],0) || (sensor && grab(argv[3],frame,W,H))) return 1;
#endif
    } else if (!run && !demo && read_frame(argv[3],frame)) return 1;
    if (run && !full_range && argv[3][0]!='/') return 2;
    if (fchdir(dir)) return 1;
#ifndef HOST_TEST
    panel_enabled=panel;
    if (panel && panel_start()) { panel_stop(); return 1; }
#endif
    int result=run || demo ? session(dir,demo?NULL:argv[3],frame,k) : save(dir,frame,k,1);
#ifndef HOST_TEST
    if (panel && panel_stop() && !result) result=1;
#endif
    free(frame);
    if (result==3) fprintf(stderr,"Published, durability unknown. Check before retry.\n");
    return result;
}

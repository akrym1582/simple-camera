// 一度の起動で新しい1枚だけを撮る。GPIO と電源制御はここでは行わない。
#define _GNU_SOURCE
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
    const double cx=(W-1)*.5, cy=(H-1)*.5;
    for (int y=0;y<H;y++) {
        for (int x=0;x<W;x++) {
            double dx=x-cx, dy=y-cy;
            double r2=(dx*dx+dy*dy)/(cx*cx+cy*cy);
            double scale=(1+k*r2)/(1+(k>0?k:0));
            double sx=cx+dx*scale, sy=cy+dy*scale;
            int ix=(int)sx, iy=(int)sy;
            int nx=ix+(ix<W-1), ny=iy+(iy<H-1);
            double a=sx-ix, b=sy-iy;
            int luma=(int)(.5+(1-b)*((1-a)*src[iy*W+ix]+a*src[iy*W+nx])
                          +b*((1-a)*src[ny*W+ix]+a*src[ny*W+nx]));
            // NV12 は2×2画素に U,V が1組。BT.601 の黒は16、無彩色は128。
            int uv=N+((int)(sy+.5)/2)*W+((int)(sx+.5)&~1);
            int c=298*(luma-16), u=src[uv]-128, v=src[uv+1]-128;
            row[x*3]=clamp((c+409*v+128)>>8);
            row[x*3+1]=clamp((c-100*u-208*v+128)>>8);
            row[x*3+2]=clamp((c+516*u+128)>>8);
        }
        if (y==H/2 && fault("mid")) _exit(9);
        JSAMPROW line=row;
        jpeg_write_scanlines(&jpeg,&line,1);
    }
    jpeg_finish_compress(&jpeg);
    jpeg_destroy_compress(&jpeg);
}

// 写真専用ディレクトリを排他取得したプロセスだけがこの一時名を使う。
static int save(int dir, const unsigned char *frame, double k) {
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
                puts(name);
                return 0;
            }
            if (errno!=EEXIST) break;
        }
    }
    unlink(tmp);
    return 1;
}

static int export_one(const char *name) {
    // USB にブロックデバイスを渡さず確定したファイルの内容だけを読む。
    if (strlen(name)!=15 || strncmp(name,"IMG",3) ||
        strspn(name+3,"0123456789")!=8 || strcmp(name+11,".JPG")) return 2;
    int fd=open(name,O_RDONLY|O_NOFOLLOW|O_NONBLOCK);
    struct stat st;
    if (fd<0 || fstat(fd,&st) || !S_ISREG(st.st_mode) || st.st_size<=0) return 1;
    char buf[8192];
    ssize_t n;
    while ((n=read(fd,buf,sizeof buf))>0)
        if (fwrite(buf,1,n,stdout)!=(size_t)n) return 1;
    return n<0 || fflush(stdout);
}

int main(int argc,char **argv) {
    if (argc<4 || argc>5) return 2;
    int exporting=!strcmp(argv[1],"export");
    int sensor=!strcmp(argv[1],"sensor");
    if (!exporting && !sensor && strcmp(argv[1],"fixture")) return 2;
    if (exporting && argc!=4) return 2;
    double k=0;
    if (argc==5) {
        char *end;
        k=strtod(argv[4],&end);
        if (end==argv[4] || *end || !isfinite(k) || fabs(k)>.20) return 2;
    }
    int dir=open(argv[2],O_RDONLY|O_DIRECTORY|O_NOFOLLOW);
    if (dir<0 || flock(dir,LOCK_EX|LOCK_NB)) return 4;
    if (exporting) return fchdir(dir) ? 1 : export_one(argv[3]);
    unsigned char *frame=malloc(BYTES);
    if (!frame) return 1;
    if (sensor) {
#ifdef HOST_TEST
        return 2;
#else
        // 実機試験でのみ使う明示指定。写真用パーティション以外へ逃がさない。
        struct stat dest,dev;
        if (strcmp(argv[2],"/userdata/DCIM") || fstat(dir,&dest) ||
            stat("/dev/mmcblk1p5",&dev) || !S_ISBLK(dev.st_mode) ||
            dest.st_dev!=dev.st_rdev || grab(argv[3],frame,W,H)) return 1;
#endif
    } else {
        FILE *input=fopen(argv[3],"rb");
        if (!input || fread(frame,1,BYTES,input)!=BYTES ||
            fgetc(input)!=EOF || ferror(input) || fclose(input)) return 1;
    }
    if (fchdir(dir)) return 1;
    int result=save(dir,frame,k);
    free(frame);
    if (result==3) fprintf(stderr,"Published, durability unknown. Check before retry.\n");
    return result;
}

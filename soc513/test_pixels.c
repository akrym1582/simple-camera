// SOC5.16の独立した1画素ずつの計算を基準に、色域・左右端・上下端まで照合。
#define HOST_TEST
#define main camera_entry
#include "camera.c"
#undef main
#include <assert.h>
static void reference(const unsigned char *src,int x,int y,double k,unsigned char *rgb) {
    const double cx=(W-1)*.5, cy=(H-1)*.5;
    double dx=x-cx, dy=y-cy;
    double r2=(dx*dx+dy*dy)/(cx*cx+cy*cy);
    double scale=(1+k*r2)/(1+(k>0?k:0));
    double sx=cx+dx*scale, sy=cy+dy*scale;
    int ix=(int)sx, iy=(int)sy;
    int nx=ix+(ix<W-1), ny=iy+(iy<H-1);
    double a=sx-ix, b=sy-iy;
    int luma=(int)(.5+(1-b)*((1-a)*src[iy*W+ix]+a*src[iy*W+nx])
          +b*((1-a)*src[ny*W+ix]+a*src[ny*W+nx]));
    // NV12 は2×2画素に U,V が1組。黒はフルレンジで0、限定レンジで16。
    int uv=N+((int)(sy+.5)/2)*W+((int)(sx+.5)&~1);
    int u=src[uv]-128, v=src[uv+1]-128;
    int c=full_range ? 256*luma : 298*(luma-16);
    rgb[0]=clamp((c+(full_range?359:409)*v+128)>>8);
    rgb[1]=clamp((c-(full_range?88:100)*u-(full_range?183:208)*v+128)>>8);
    rgb[2]=clamp((c+(full_range?454:516)*u+128)>>8);
}

int main(void) {
    unsigned char *src=malloc(BYTES), row[W*3], expected[3], preview[3];
    assert(src);
    unsigned state=1234;
    for (int i=0;i<BYTES;i++) {
        state=1664525u*state+1013904223u;
        src[i]=state>>24;
    }
    const double ks[]={0,-.20,.20,-.073,.132};
    for (full_range=0;full_range<=1;full_range++)
        for (unsigned i=0;i<sizeof ks/sizeof *ks;i++)
            for (int y=0;y<H;y++) {
                convert_row(src,y,ks[i],row);
                for (int x=0;x<W;x++) {
                    reference(src,x,y,ks[i],expected);
                    assert(!memcmp(expected,row+3*x,3));
                    pixel(src,x,y,ks[i],preview);
                    assert(!memcmp(expected,preview,3));
                }
            }
    free(src);
}

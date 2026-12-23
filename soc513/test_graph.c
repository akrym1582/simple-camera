// メディア機器は開かない。番号が変わった2つの仮想グラフで選択と拒否を検査。
#define _GNU_SOURCE
#include <assert.h>
#include <dirent.h>
#include <errno.h>
#include <fcntl.h>
#include <linux/media.h>
#include <linux/v4l2-subdev.h>
#include <stdio.h>
#include <string.h>
#include <sys/ioctl.h>
#include <sys/stat.h>
#include <sys/sysmacros.h>
#include <unistd.h>

static const char *files[]={"media4","media1","v4l-subdev7","video1","video42"};
static int cursors[2],depth;
static int disconnected, wrong_mode, wrong_device;
static DIR *fake_open(const char *path) {
    assert(!strcmp(path,"/dev") && depth<2);
    cursors[depth]=0;
    return (DIR *)&cursors[depth++];
}
static struct dirent *fake_read(DIR *dir) {
    int *i=(int *)dir;
    static struct dirent entries[2];
    if (*i==5) return NULL;
    struct dirent *e=&entries[depth-1];
    strcpy(e->d_name,files[(*i)++]);
    return e;
}
static int number(const char *s) {
    for (int i=0;i<5;i++) if (!strcmp(files[i],s)) return 10+i;
    return -1;
}
static int device(int fd,struct stat *st) {
    st->st_mode=S_IFCHR;
    st->st_rdev=makedev(81,fd);
    return 0;
}
static int query(int fd,unsigned long request,void *out) {
    if (request==MEDIA_IOC_ENUM_ENTITIES) {
        struct media_entity_desc *e=out;
        unsigned i=e->id & ~MEDIA_ENT_ID_FLAG_NEXT;
        const char *names[]={"rkcif-mipi-lvds","rkisp-isp-subdev","rkisp_mainpath"};
        if (i>=(fd==10?1:3)) { errno=EINVAL; return -1; }
        e->id=i+1;
        e->pads=2;
        e->links=1;
        strcpy(e->name,fd==10?"sensor":names[i]);
        e->dev.major=81;
        e->dev.minor=fd==10?12:14;
        return 0;
    }
    if (request==MEDIA_IOC_ENUM_LINKS) {
        struct media_links_enum *e=out;
        e->links[0].source.entity=e->entity;
        e->links[0].sink.entity=e->entity+1;
        e->links[0].flags=disconnected==(int)e->entity?0:MEDIA_LNK_FL_ENABLED;
        return 0;
    }
    assert(fd==12 && request==VIDIOC_SUBDEV_G_FMT);
    struct v4l2_subdev_format *f=out;
    f->format.width=wrong_mode?1280:2304;
    f->format.height=1296;
    f->format.code=MEDIA_BUS_FMT_SBGGR10_1X10;
    return 0;
}
#define opendir fake_open
#define readdir fake_read
#define closedir(d) ((void)--depth)
#define openat(dir,name,flags) number(name)
#define fstatat(dir,name,st,flags) device(number(name),st)
#define fstat(fd,st) device((fd)+wrong_device,st)
#define ioctl query
#define close(fd) ((void)(fd))
#include "graph.c"

int main(void) {
    char path[32];
    assert(mainpath("sensor",path)==14 && !strcmp(path,"/dev/video42"));
    assert(mainpath("other",path)==-1);
    for (disconnected=1;disconnected<=2;disconnected++) assert(mainpath("sensor",path)==-1);
    disconnected=0;
    wrong_mode=1;
    assert(mainpath("sensor",path)==-1);
    wrong_mode=0;
    wrong_device=1;
    assert(mainpath("sensor",path)==-1 && depth==0);
}

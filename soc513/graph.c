// /dev/video の番号は検出順で変わる。接続済みの主出力に限定し、他のリンクは変更しない。
#define _GNU_SOURCE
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

static int node(const char *prefix, unsigned maj, unsigned min,char *path) {
    DIR *d=opendir("/dev");
    if (!d) return -1;
    struct dirent *e;
    int fd=-1;
    size_t n=strlen(prefix);
    while ((e=readdir(d))) {
        const char *s=e->d_name;
        if (strncmp(s,prefix,n) || !s[n] || strspn(s+n,"0123456789")!=strlen(s+n)) continue;
        struct stat st;
        if (fstatat(dirfd(d),s,&st,AT_SYMLINK_NOFOLLOW) || !S_ISCHR(st.st_mode) ||
            major(st.st_rdev)!=maj || minor(st.st_rdev)!=min) continue;
        fd=openat(dirfd(d),s,O_RDWR|O_NONBLOCK|O_CLOEXEC|O_NOFOLLOW);
        if (fd>=0 && (fstat(fd,&st) || !S_ISCHR(st.st_mode) ||
                      st.st_rdev!=makedev(maj,min))) { close(fd); fd=-1; }
        if (fd>=0 && path) {
            if (strlen(s)>=26) { close(fd); fd=-1; }
            else { strcpy(path,"/dev/"); strcat(path,s); }
        }
        break;
    }
    closedir(d);
    return fd;
}

static int linked(int fd, struct media_entity_desc *from, unsigned to) {
    struct media_pad_desc pads[32];
    struct media_link_desc links[64];
    struct media_links_enum list={.entity=from->id,.pads=pads,.links=links};
    if (!from->id || !to || from->pads>32 || from->links>64 ||
        ioctl(fd,MEDIA_IOC_ENUM_LINKS,&list)) return 0;
    for (unsigned i=0;i<from->links;i++)
        if (links[i].source.entity==from->id && links[i].sink.entity==to &&
            (links[i].flags & MEDIA_LNK_FL_ENABLED)) return 1;
    return 0;
}

int mainpath(const char *sensor,char *path) {
    DIR *d=opendir("/dev");
    if (!d) return -1;
    struct dirent *entry;
    int result=-1, found=0;
    while ((entry=readdir(d))) {
        const char *s=entry->d_name;
        if (strncmp(s,"media",5) || !s[5] || strspn(s+5,"0123456789")!=strlen(s+5)) continue;
        int fd=openat(dirfd(d),s,O_RDONLY|O_CLOEXEC|O_NOFOLLOW);
        if (fd<0) goto fail;
        struct media_entity_desc e={0}, bridge={0}, isp={0}, mp={0};
        while (1) {
            e.id|=MEDIA_ENT_ID_FLAG_NEXT;
            if (ioctl(fd,MEDIA_IOC_ENUM_ENTITIES,&e)) break;
            e.name[sizeof e.name-1]=0;
            if (!strcmp(e.name,"rkcif-mipi-lvds")) bridge=e;
            if (!strcmp(e.name,"rkisp-isp-subdev")) isp=e;
            if (!strcmp(e.name,"rkisp_mainpath")) mp=e;
            if (!strcmp(e.name,sensor)) {
                int sub=node("v4l-subdev",e.dev.major,e.dev.minor,NULL);
                // カメラ側は既定の非 HDR 10 bit。別モードを推測で書き換えない。
                struct v4l2_subdev_format f={.which=V4L2_SUBDEV_FORMAT_ACTIVE};
                int ok=sub>=0 && !ioctl(sub,VIDIOC_SUBDEV_G_FMT,&f) &&
                    f.format.width==2304 && f.format.height==1296 &&
                    f.format.code==MEDIA_BUS_FMT_SBGGR10_1X10;
                if (sub>=0) close(sub);
                if (!ok || found++) { close(fd); goto fail; }
            }
        }
        if (errno!=EINVAL) { close(fd); goto fail; }
        if (mp.id) {
            if (result>=0 || !linked(fd,&bridge,isp.id) || !linked(fd,&isp,mp.id)) {
                close(fd); goto fail;
            }
            result=node("video",mp.dev.major,mp.dev.minor,path);
            if (result<0) { close(fd); goto fail; }
        }
        close(fd);
    }
    if (found==1) { closedir(d); return result; }
fail:
    if (result>=0) close(result);
    closedir(d);
    return -1;
}

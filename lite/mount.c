// Restrict device mode to the dedicated TF partition and its private directory.
#define _GNU_SOURCE
#include <fcntl.h>
#include <stdio.h>
#include <string.h>
#include <sys/stat.h>
#include <sys/sysmacros.h>
#include <unistd.h>

static int matches(FILE *fp, unsigned maj, unsigned min) {
    char line[4096], root[256], path[256], flags[256], type[32], src[256], opts[256];
    unsigned a, b;
    int seen=0;
    while (fgets(line,sizeof line,fp)) {
        if (!strchr(line,'\n')) return 0;
        if (sscanf(line,"%*u %*u %u:%u %255s %255s %255s",&a,&b,root,path,flags)!=5)
            return 0;
        if (!strcmp(path,"/userdata/photos")) return 0;
        if (strcmp(path,"/userdata")) continue;
        char *sep=strstr(line," - ");
        if (++seen!=1 || a!=maj || b!=min || strcmp(root,"/") ||
            strncmp(flags,"rw,",3) || !sep ||
            sscanf(sep+3,"%31s %255s %255s",type,src,opts)!=3 ||
            strcmp(type,"ext4") || strcmp(src,"/dev/mmcblk1p5") ||
            (strcmp(opts,"rw") && strncmp(opts,"rw,",3))) return 0;
    }
    return !ferror(fp) && seen==1;
}

#ifdef TEST_MOUNT
int main(void) { return !matches(stdin,179,13); }
#else
int mounted_store(int fd, const char *path) {
    struct stat store, parent, dev;
    if (strcmp(path,"/userdata/photos") || fstat(fd,&store) ||
        lstat("/userdata",&parent) || !S_ISDIR(parent.st_mode) ||
        stat("/dev/mmcblk1p5",&dev) || !S_ISBLK(dev.st_mode) ||
        store.st_dev!=parent.st_dev || store.st_dev!=dev.st_rdev ||
        (store.st_mode & 0022)) return 0;
    FILE *fp=fopen("/proc/self/mountinfo","r");
    if (!fp) return 0;
    int ok=matches(fp,major(store.st_dev),minor(store.st_dev));
    fclose(fp);
    return ok;
}
#endif

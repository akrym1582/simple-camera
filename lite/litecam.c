// L3 / RV1106 only. No GPIO writes, network listener or system power operations.
#define _GNU_SOURCE
#include <dirent.h>
#include <errno.h>
#include <fcntl.h>
#include <stdbool.h>
#include <stdint.h>
#include <signal.h>
#include <pthread.h>
#include <stdatomic.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <unistd.h>
#include <jpeglib.h>

enum { WIDTH=2592, HEIGHT=1944, PIXELS=WIDTH*HEIGHT, BYTES=PIXELS*3/2 };
static unsigned char frame[BYTES];

// 停止通知で保存を中断しない。シグナル処理ではフラグだけを立てる。
static volatile sig_atomic_t stopping;
static void stop_requested(int signo) {
    (void)signo;
    stopping=1;
}

static int latest(void) {
    DIR *dir = opendir(".");
    if (!dir) return -1;
    int max = 0;
    errno = 0;
    struct dirent *entry;
    while ((entry = readdir(dir))) {
        const char *s = entry->d_name;
        if (strlen(s) == 12 && strspn(s, "0123456789") == 8 && !strcmp(s+8, ".jpg")) {
            int id = atoi(s);
            if (id > max) max = id;
        }
    }
    int error = errno;
    closedir(dir);
    return error ? -1 : max;
}

// 入力は隙間のない NV12。Y と UV は BT.601 limited range を仮定。
static unsigned char clip(int value) {
    return value < 0 ? 0 : value > 255 ? 255 : value;
}

static void encode(unsigned char **data, size_t *size) {
    struct jpeg_compress_struct c;
    struct jpeg_error_mgr err;
    c.err = jpeg_std_error(&err);
    jpeg_create_compress(&c);
#if JPEG_LIB_VERSION >= 90
    jpeg_mem_dest(&c, data, size);
#else
    unsigned long length = 0;
    jpeg_mem_dest(&c, data, &length);
#endif
    c.image_width = WIDTH;
    c.image_height = HEIGHT;
    c.input_components = 3;
    c.in_color_space = JCS_RGB;
    jpeg_set_defaults(&c);
    jpeg_set_quality(&c, 90, TRUE);
    jpeg_start_compress(&c, TRUE);
    unsigned char row[WIDTH*3];
    while (c.next_scanline < HEIGHT) {
        unsigned y = c.next_scanline;
        for (int x=0; x<WIDTH; x++) {
            unsigned pos = PIXELS + y/2*WIDTH + (x & ~1);
            int u = frame[pos]-128, v = frame[pos+1]-128;
            int l = 298*(frame[y*WIDTH+x]-16)+128;
            row[x*3] = clip((l+409*v)>>8);
            row[x*3+1] = clip((l-100*u-208*v)>>8);
            row[x*3+2] = clip((l+516*u)>>8);
        }
        JSAMPROW p = row;
        jpeg_write_scanlines(&c, &p, 1);
    }
    jpeg_finish_compress(&c);
    jpeg_destroy_compress(&c);
#if JPEG_LIB_VERSION < 90
    *size = length;
#endif
}

#ifdef TEST_FAULTS
static bool fault(const char *name) {
    const char *mode = getenv("TEST_FAULT");
    return mode && !strcmp(mode, name);
}
#else
#define fault(name) false
#endif

// Capture may block in V4L2, compression or fsync. Keep warning sampling independent.
// A latched warning is never cleared while this process is alive.
static atomic_bool monitor_done, warning, monitor_error;
int sample(int, unsigned long *, int *, int *, int *);
int mounted_store(int, const char *);
#ifdef TEST_FAULTS
static atomic_bool writing;
#endif
static void *monitor(void *ptr) {
    int fd=*(int *)ptr;
    while (!atomic_load(&monitor_done)) {
        unsigned long ms;
        int s,p,w;
#ifdef TEST_FAULTS
        if (fault("warn")) {
            if (!atomic_load(&writing)) { usleep(1000); continue; }
            w=1;
        } else
#endif
        if (sample(fd,&ms,&s,&p,&w)) {
            atomic_store(&monitor_error,true);
            w=1; // 読み出せない時も受付を閉じる
        }
        if (w) {
            atomic_store(&warning,true);
            break;
        }
    }
    return NULL;
}

// link で同名を置換せず公開。公開後の失敗は再撮影可能な失敗と区別する。
static int save(int dir, const unsigned char *data, size_t size) {
    char temp[] = ".pending-XXXXXX", name[16];
    int fd = mkstemp(temp);
    if (fd < 0) return 1;
    while (size) {
        ssize_t n = write(fd, data, size > 4096 ? 4096 : size);
        if (n < 0 && errno == EINTR) continue;
        if (n <= 0) goto fail;
#ifdef TEST_FAULTS
        if (fault("warn") && !atomic_exchange(&writing,true)) {
            while (!atomic_load(&warning)) usleep(1000);
            puts("warning during write");
        }
#endif
        if (fault("term")) raise(SIGTERM);
        if (fault("interrupt")) _exit(9);
        if (fault("full")) { errno = ENOSPC; goto fail; }
        data += n;
        size -= n;
    }
    if (fault("io") || fsync(fd)) goto fail;
    int rc = close(fd);
    fd = -1;
    if (rc) goto fail;
    int last = latest();
    if (last < 0) goto fail;
    while (last < 99999999) {
        snprintf(name, sizeof name, "%08d.jpg", ++last);
        if (link(temp, name) == 0) {
            int dirty = unlink(temp);
            if (fsync(dir) || dirty || fault("dir")) return 3;
            puts("saved");
            return 0;
        }
        if (errno != EEXIST) break;
    }
fail:
    if (fd >= 0) close(fd);
    unlink(temp);
    return 1;
}

int grab(const char *, unsigned char *, unsigned, unsigned);

static int capture(int dir, bool mock, const char *device) {
    if (mock) {
        static const unsigned char colors[][3] = {
            {16,128,128},{82,90,240},{145,54,34},{41,240,110},{235,128,128}
        };
        for (int p=0; p<PIXELS; p++) {
            const unsigned char *c = colors[(p%WIDTH)*5/WIDTH];
            frame[p] = c[0];
            if (p < PIXELS/2) frame[PIXELS+p] = c[1+(p&1)];
        }
    } else if (device) {
        if (grab(device, frame, WIDTH, HEIGHT)) return 1;
    } else if (fread(frame, 1, BYTES, stdin) != BYTES || getchar() != EOF || ferror(stdin)) {
        return 1;
    }
    unsigned char *data = NULL;
    size_t size = 0;
    encode(&data, &size);
    int rc = save(dir, data, size);
    free(data);
    return rc;
}

static int export_latest(void) {
    int id = latest();
    if (id <= 0) return 1;
    char name[16];
    snprintf(name, sizeof name, "%08d.jpg", id);
    int fd = open(name, O_RDONLY|O_NOFOLLOW|O_NONBLOCK);
    struct stat st;
    if (fd < 0 || fstat(fd, &st) || !S_ISREG(st.st_mode) || st.st_size < 4 ||
        st.st_size > 16*1024*1024) return 1;
    unsigned char buf[8192];
    ssize_t n;
    while ((n=read(fd,buf,sizeof buf)) > 0)
        if (fwrite(buf,1,n,stdout) != (size_t)n) return 1;
    return n < 0 || fflush(stdout) || close(fd);
}

// 単調時計の標本。入力は押下・警告を 1 に正規化済み。初回は解放を待つ。
int open_inputs(const char *);

static int events(int dir, const char *device, int inputs) {
    unsigned long t, last=0, edge=0, held=0;
    int s, p, w, raw=-1;
    bool armed=false, power_ready=false, pressing=false;
    char line[128], extra;
    puts("waiting for input");
    for (;;) {
        if (stopping || atomic_load(&warning)) goto drain;
        if (inputs>=0) {
            if (sample(inputs,&t,&s,&p,&w)) return 1;
        } else {
            if (!fgets(line, sizeof line, stdin)) {
                if (stopping || atomic_load(&warning)) goto drain;
                return ferror(stdin) ? 1 : 0;
            }
            if (sscanf(line,"%lu %d %d %d %c",&t,&s,&p,&w,&extra)!=4 ||
                ((s|p|w)&~1) || line[0]=='-') return 1;
        }
        if (t<last) return 1;
        last=t;
        if (!p) { power_ready=true; pressing=false; }
        if (p && power_ready && !pressing) { held=t; pressing=true; }
        if (w || (pressing && t-held>=2000)) {
drain:
            puts("stop intake");
            if (fsync(dir)) return 3;
            puts("directory synced");
            puts("shutdown requested (mock)");
            return 0;
        }
        if (s!=raw) { raw=s; edge=t; }
        if (t-edge<30) continue;
        if (!s) armed=true;
        if (s && armed) {
            if (stopping || atomic_load(&warning)) goto drain;
            armed=false;
            int rc=capture(dir,!device,device);
            if (rc) return rc;
        }
    }
}

int main(int argc, char **argv) {
    struct sigaction action = {.sa_handler=stop_requested};
    sigemptyset(&action.sa_mask);
    if (sigaction(SIGTERM,&action,NULL)) return 1;
    if (argc<3) return 2;
    bool sensor=!strcmp(argv[1],"sensor");
    if (argc!=(sensor ? 5 : 3)) return 2;
    int dir=open(argv[2], O_RDONLY|O_DIRECTORY|O_NOFOLLOW);
    if (dir<0 || fchdir(dir)) return 1;
    int rc=2;
    if (sensor && !mounted_store(dir,argv[2])) return 1;
    if (sensor || fault("warn")) {
        int inputs=sensor ? open_inputs(argv[4]) : -1;
        if (sensor && inputs<0) return 1;
        pthread_t thread;
        if (pthread_create(&thread,NULL,monitor,&inputs)) return 1;
        rc=events(dir,sensor ? argv[3] : NULL,inputs);
        atomic_store(&monitor_done,true);
        pthread_join(thread,NULL);
        if (atomic_load(&monitor_error) && !rc) rc=1;
        if (inputs>=0) close(inputs);
    } else if (!strcmp(argv[1],"mock")) rc=events(dir,NULL,-1);
    if (!strcmp(argv[1],"nv12")) rc=capture(dir,false,NULL);
    if (!strcmp(argv[1],"export")) rc=export_latest();
    if (rc) fprintf(stderr,"%s\n",rc==3?"published or sync uncertain; inspect before retry":"operation failed");
    close(dir);
    return rc;
}

// J3 のピン番号と GPIO バンク内のオフセットを混同しない。HOLD は確保しない。
#define _GNU_SOURCE
#include "panel.h"
#include <dirent.h>
#include <fcntl.h>
#include <linux/gpio.h>
#include <linux/spi/spidev.h>
#include <stdint.h>
#include <string.h>
#include <sys/ioctl.h>
#include <time.h>
#include <unistd.h>

static int spi=-1, signals=-1, keys=-1, detect=-1;
static int lit;

static int lines(const char *bank,const unsigned *pins,unsigned count,int output) {
    DIR *d=opendir("/dev");
    if (!d) return -1;
    struct dirent *entry;
    int handle=-1;
    while ((entry=readdir(d))) {
        if (strncmp(entry->d_name,"gpiochip",8)) continue;
        int chip=openat(dirfd(d),entry->d_name,O_RDONLY|O_CLOEXEC|O_NOFOLLOW);
        if (chip<0) continue;
        struct gpiochip_info info={0};
        if (!ioctl(chip,GPIO_GET_CHIPINFO_IOCTL,&info) && !strcmp(info.label,bank)) {
            struct gpiohandle_request req={.lines=count,.consumer_label="soc513"};
            req.flags=output?GPIOHANDLE_REQUEST_OUTPUT:
                (GPIOHANDLE_REQUEST_INPUT|GPIOHANDLE_REQUEST_BIAS_PULL_UP);
            for (unsigned i=0;i<count;i++) req.lineoffsets[i]=pins[i];
            if (output) req.default_values[2]=1; // BL 消灯、DC Low、RST High
            if (!ioctl(chip,GPIO_GET_LINEHANDLE_IOCTL,&req)) handle=req.fd;
            close(chip);
            break;
        }
        close(chip);
    }
    closedir(d);
    return handle;
}

static int output(int dc,int reset) {
    struct gpiohandle_data v={.values={lit,dc,reset}};
    return ioctl(signals,GPIOHANDLE_SET_LINE_VALUES_IOCTL,&v);
}
static int battery_mode(void) {
    struct gpiohandle_data v={0};
    return !ioctl(detect,GPIOHANDLE_GET_LINE_VALUES_IOCTL,&v) && v.values[0]==1;
}
static int command(unsigned char cmd,const unsigned char *data,size_t len) {
    if (output(0,1) || write(spi,&cmd,1)!=1) return 1;
    return len && (output(1,1) || write(spi,data,len)!=(ssize_t)len);
}

int panel_permitted(void) {
    const unsigned usb[]={4};
    detect=lines("gpio0",usb,1,0);
    if (detect<0) return 0;
    int allowed=battery_mode();
    close(detect); detect=-1;
    return allowed;
}

int panel_start(void) {
    const unsigned usb[]={4}, buttons[]={24,25,26,27}, pins[]={19,20,21};
    detect=lines("gpio0",usb,1,0);
    if (detect<0 || !battery_mode()) return 1;
    keys=lines("gpio1",buttons,4,0);
    spi=open("/dev/spidev0.0",O_WRONLY|O_CLOEXEC|O_NOFOLLOW);
    uint8_t mode=SPI_MODE_0,bits=8;
    uint32_t hz=4000000;
    if (keys<0 || spi<0 || ioctl(spi,SPI_IOC_WR_MODE,&mode) ||
        ioctl(spi,SPI_IOC_WR_BITS_PER_WORD,&bits) || ioctl(spi,SPI_IOC_WR_MAX_SPEED_HZ,&hz) ||
        ioctl(spi,SPI_IOC_RD_MODE,&mode) || mode!=SPI_MODE_0 ||
        ioctl(spi,SPI_IOC_RD_BITS_PER_WORD,&bits) || bits!=8 ||
        ioctl(spi,SPI_IOC_RD_MAX_SPEED_HZ,&hz) || !hz || hz>4000000) return 1;
    signals=lines("gpio1",pins,3,1);
    if (signals<0 || usleep(100000) || output(0,0) || usleep(100000) ||
        output(0,1) || usleep(120000) || !battery_mode()) return 1;
    // ST7789V の横向き、RGB565。電圧・ガンマ調整はパネル固有で未検証。
    const unsigned char landscape=0x70, rgb565=5;
    return command(0x11,NULL,0) || usleep(120000) ||
           command(0x36,&landscape,1) || command(0x3a,&rgb565,1) ||
           command(0x21,NULL,0) || command(0x29,NULL,0);
}

int panel_send(const unsigned char *bytes,size_t n) {
    const unsigned char cols[]={0,0,1,63}, rows[]={0,0,0,239};
    if (n!=320*240*2 || !battery_mode() || command(0x2a,cols,4) ||
        command(0x2b,rows,4) || command(0x2c,NULL,0) || output(1,1)) return 1;
    // 1回を4 KiB以下に抑える。CS0 は SPI が管理する。
    while (n) {
        size_t m=n<4096?n:4096;
        if (write(spi,bytes,m)!=(ssize_t)m) return 1;
        n-=m; bytes+=m;
    }
    if (!battery_mode()) return 1;
    lit=1;
    return output(1,1);
}

int panel_sample(unsigned long long *ms,int *key,int *usb) {
    int previous=-1;
    for (unsigned stable=0;stable<3;) {
        struct gpiohandle_data v={0};
        if (usleep(10000) || ioctl(keys,GPIOHANDLE_GET_LINE_VALUES_IOCTL,&v)) return 1;
        *usb=!battery_mode();
        // 上面は Q4 の反転後に High、背面は直接 GND に落とす。
        *key=v.values[3] | (!v.values[0]<<1) | (!v.values[1]<<2) | (!v.values[2]<<3);
        if (*usb) break;
        stable=previous==*key ? stable+1 : 1;
        previous=*key;
    }
    return panel_now(ms);
}

int panel_now(unsigned long long *ms) {
    struct timespec t;
    if (clock_gettime(CLOCK_MONOTONIC,&t)) return 1;
    *ms=(unsigned long long)t.tv_sec*1000+t.tv_nsec/1000000;
    return 0;
}

int panel_stop(void) {
    lit=0;
    int bad=signals>=0 && output(0,1);
    int fds[]={spi,signals,keys,detect};
    for (unsigned i=0;i<4;i++) if (fds[i]>=0 && close(fds[i])) bad=1;
    return bad;
}

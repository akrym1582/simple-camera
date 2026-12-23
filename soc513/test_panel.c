// この試験では機器を開かない。GPIO の読み値と SPI 書込みはメモリだけで再現する。
#define _GNU_SOURCE
#include <assert.h>
#include <dirent.h>
#include <fcntl.h>
#include <linux/gpio.h>
#include <linux/spi/spidev.h>
#include <stdint.h>
#include <string.h>
#include <sys/ioctl.h>
#include <time.h>
#include <unistd.h>
static unsigned samples,delays,bytes,dc,backlight;
static int usb_present,broken;
static unsigned char commands[4];
static unsigned count;
static struct gpiohandle_data buttons;
static int mock_ioctl(int fd,unsigned long op,struct gpiohandle_data *d) {
    if (op==GPIOHANDLE_SET_LINE_VALUES_IOCTL) {
        assert(fd==41);
        dc=d->values[1]; backlight=d->values[0];
    } else {
        assert(op==GPIOHANDLE_GET_LINE_VALUES_IOCTL);
        if (fd==42) { samples++; *d=buttons; }
        else { assert(fd==43); d->values[0]=!usb_present; }
    }
    return 0;
}
static ssize_t mock_write(int fd,const void *p,size_t n) {
    assert(fd==40 && n<=4096);
    if (broken) return -1;
    if (dc) bytes+=n;
    else {
        assert(n==1 && count<4);
        commands[count++]=*(const unsigned char *)p;
    }
    return n;
}
static int delay(unsigned us) { assert(us>=10000); delays++; return 0; }
#define write mock_write
#define ioctl(fd,op,p) mock_ioctl(fd,op,(struct gpiohandle_data *)(p))
#define usleep delay
#include "panel.c"
int main(void) {
    spi=40; signals=41; keys=42; detect=43;
    unsigned long long ms=0;
    int mask,usb;
    for (int i=0;i<16;i++) {
        buttons.values[0]=!(i&2); buttons.values[1]=!(i&4);
        buttons.values[2]=!(i&8); buttons.values[3]=i&1;
        assert(!panel_sample(&ms,&mask,&usb) && mask==i && !usb);
    }
    assert(delays==48 && samples==48);
    static unsigned char image[320*240*2];
    assert(!panel_send(image,sizeof image));
    assert(count==3 && !memcmp(commands,"\x2a\x2b\x2c",3));
    assert(backlight==1 && bytes==sizeof image+8);
    usb_present=1;
    assert(panel_send(image,sizeof image));
    assert(!panel_sample(&ms,&mask,&usb) && usb);
    usb_present=0; broken=1;
    assert(panel_send(image,sizeof image));
}

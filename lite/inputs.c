// Optional read-only bench adapter. Never request OFF, LEDs or buzzer.
#define _GNU_SOURCE
#include <fcntl.h>
#include <linux/gpio.h>
#include <stdint.h>
#include <string.h>
#include <sys/ioctl.h>
#include <time.h>
#include <unistd.h>

int open_inputs(const char *chip) {
    if (strncmp(chip, "/dev/gpiochip", 13) || !chip[13] ||
        strspn(chip+13,"0123456789") != strlen(chip+13)) return -1;
    int fd = open(chip, O_RDONLY|O_CLOEXEC|O_NOFOLLOW);
    if (fd<0) return -1;
    struct gpiochip_info info = {0};
    // Bank 1 offsets C7, C6, C4. Device numbering can change.
    struct gpiohandle_request request = {
        .lineoffsets={23,22,20}, .flags=GPIOHANDLE_REQUEST_INPUT,
        .consumer_label="litecam", .lines=3
    };
    int ok = !ioctl(fd,GPIO_GET_CHIPINFO_IOCTL,&info) && !strcmp(info.label,"gpio1")
             && !ioctl(fd,GPIO_GET_LINEHANDLE_IOCTL,&request);
    close(fd);
    return ok ? request.fd : -1;
}

int sample(int fd, unsigned long *ms, int *shutter, int *power, int *warning) {
    struct gpiohandle_data data;
    struct timespec ts;
    if (usleep(5000) || ioctl(fd,GPIOHANDLE_GET_LINE_VALUES_IOCTL,&data)
        || clock_gettime(CLOCK_MONOTONIC,&ts)) return -1;
    *ms=(unsigned long)ts.tv_sec*1000 + ts.tv_nsec/1000000;
    *shutter=!data.values[0];
    *power=!data.values[1];
    *warning=!data.values[2];
    return 0;
}

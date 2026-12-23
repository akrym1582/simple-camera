// Device path is supplied only after checking the media graph and ISP setup.
// The unverified board must never select a device automatically.
#define _GNU_SOURCE
#include <fcntl.h>
#include <linux/videodev2.h>
#include <poll.h>
#include <string.h>
#include <sys/ioctl.h>
#include <sys/mman.h>
#include <unistd.h>

#include <stdlib.h>
#include <rk_aiq_user_api2_sysctl.h>
#include <rk_aiq_user_api2_imgproc.h>
#include <rk_aiq_user_api2_ae.h>
#include <rk_aiq_user_api2_awb.h>

static int frames(rk_aiq_sys_ctx_t *ctx, const char *device, unsigned char *frame, unsigned width, unsigned height) {
    if (strncmp(device, "/dev/video", 10) || !device[10] ||
        strspn(device+10, "0123456789") != strlen(device+10)) return -1;
    int fd = open(device, O_RDWR|O_NONBLOCK|O_CLOEXEC|O_NOFOLLOW);
    if (fd < 0) return -1;
    enum v4l2_buf_type type = V4L2_BUF_TYPE_VIDEO_CAPTURE_MPLANE;
    struct v4l2_format fmt = {.type=type};
    struct v4l2_pix_format_mplane *p = &fmt.fmt.pix_mp;
    struct v4l2_requestbuffers req = {.count=3, .type=type, .memory=V4L2_MEMORY_MMAP};
    void *mapped[3] = {0};
    size_t lengths[3] = {0};
    int result = -1;
    // 既に設定された ISP 出力だけを読む。RAW や色域違いを黙って変換しない。
    if (ioctl(fd, VIDIOC_G_FMT, &fmt) || p->width!=width || p->height!=height ||
        p->pixelformat!=V4L2_PIX_FMT_NV12 || p->num_planes!=1 ||
        p->plane_fmt[0].bytesperline!=width || p->ycbcr_enc!=V4L2_YCBCR_ENC_601 ||
        p->quantization!=V4L2_QUANTIZATION_LIM_RANGE) goto done;
    if (ioctl(fd, VIDIOC_REQBUFS, &req) || req.count<2 || req.count>3) goto done;
    for (unsigned i=0; i<req.count; ++i) {
        struct v4l2_plane plane = {0};
        struct v4l2_buffer buf = {.index=i, .type=type, .memory=req.memory,
                                  .length=1, .m.planes=&plane};
        if (ioctl(fd, VIDIOC_QUERYBUF, &buf)) goto done;
        lengths[i] = plane.length;
        mapped[i] = mmap(NULL, plane.length, PROT_READ|PROT_WRITE, MAP_SHARED,
                         fd, plane.m.mem_offset);
        if (mapped[i]==MAP_FAILED || ioctl(fd, VIDIOC_QBUF, &buf)) goto done;
    }
    if (ioctl(fd, VIDIOC_STREAMON, &type)) goto done;
    struct pollfd pollfd = {.fd=fd,.events=POLLIN};
    struct v4l2_plane plane = {0};
    struct v4l2_buffer buf = {.type=type, .memory=req.memory, .length=1, .m.planes=&plane};
    size_t n = width*height*3/2;
    // 起動直後の未収束画像を避ける。90枚以内に収束しなければ保存しない。
    for (unsigned i=0, stable=0;i<90;i++) {
        if (poll(&pollfd, 1, 2000)==1 && (pollfd.revents & POLLIN) &&
            !ioctl(fd, VIDIOC_DQBUF, &buf) && buf.index<req.count &&
            !(buf.flags & V4L2_BUF_FLAG_ERROR) && plane.data_offset==0 &&
            plane.bytesused==n && lengths[buf.index]>=n) {
            Uapi_ExpQueryInfo_t ae = {0};
            rk_aiq_wb_querry_info_t wb = {0};
            if (rk_aiq_user_api2_ae_queryExpResInfo(ctx,&ae) ||
                rk_aiq_user_api2_awb_QueryWBInfo(ctx,&wb)) break;
            stable = ae.IsConverged && wb.awbConverged ? stable+1 : 0;
            if (stable<4) {
                if (ioctl(fd,VIDIOC_QBUF,&buf)) break;
                continue;
            }
            // バッファをドライバーに返す前に今回のフレームを退避する。
            memcpy(frame, mapped[buf.index], n);
            result=0;
        }
        break;
    }
    if (ioctl(fd, VIDIOC_STREAMOFF, &type)) result=-1;
done:
    for (unsigned i=0; i<3; ++i)
        if (mapped[i] && mapped[i]!=MAP_FAILED) munmap(mapped[i], lengths[i]);
    close(fd);
    return result;
}

// SDK と同じ通常露光モード。推測した色温度や手動ゲインは重ねない。
int grab(const char *device, unsigned char *frame, unsigned width, unsigned height) {
    rk_aiq_static_info_t info = {0};
    if (setenv("HDR_MODE","0",1) ||
        rk_aiq_uapi2_sysctl_enumStaticMetasByPhyId(0,&info)) return -1;
    const char *name=info.sensor_info.sensor_name;
    if (!strstr(name,"sc3336 ") ||
        rk_aiq_uapi2_sysctl_preInit_scene(name,"normal","day")) return -1;
    rk_aiq_sys_ctx_t *ctx=rk_aiq_uapi2_sysctl_init(name,"/etc/iqfiles",NULL,NULL);
    if (!ctx) return -1;
    int result=-1;
    if (!rk_aiq_uapi2_sysctl_prepare(ctx,width,height,RK_AIQ_WORKING_MODE_NORMAL) &&
        !rk_aiq_uapi2_sysctl_start(ctx)) {
        if (!rk_aiq_uapi2_setExpMode(ctx,OP_AUTO) && !rk_aiq_uapi2_setWBMode(ctx,OP_AUTO))
            result=frames(ctx,device,frame,width,height);
        if (rk_aiq_uapi2_sysctl_stop(ctx,false)) result=-1;
    }
    rk_aiq_uapi2_sysctl_deinit(ctx);
    return result;
}

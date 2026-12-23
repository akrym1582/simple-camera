// 実際の戻り値だけを信用し、バッファのサイズを計算し直す。
#include <linux/videodev2.h>
static size_t checked_layout(const struct v4l2_pix_format_mplane *p,unsigned width,unsigned height) {
    if (p->width!=width || p->height!=height ||
        p->pixelformat!=V4L2_PIX_FMT_NV12 || p->num_planes!=1 ||
        p->field!=V4L2_FIELD_NONE || p->colorspace!=V4L2_COLORSPACE_JPEG ||
        p->ycbcr_enc!=V4L2_YCBCR_ENC_601 ||
        p->quantization!=V4L2_QUANTIZATION_FULL_RANGE) return 0;
    size_t stride=p->plane_fmt[0].bytesperline;
    if (stride<width || stride>4096 || stride%2) return 0;
    size_t n=stride*height*3/2;
    if (p->plane_fmt[0].sizeimage<n) return 0;
    return n;
}

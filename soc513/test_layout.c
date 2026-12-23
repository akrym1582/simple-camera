#include <assert.h>
#include <stddef.h>
#include <time.h>
#include "layout.h"

int main(void) {
    struct v4l2_pix_format_mplane p={
        .width=2304,.height=1296,.field=V4L2_FIELD_NONE,.num_planes=1,
        .pixelformat=V4L2_PIX_FMT_NV12,.colorspace=V4L2_COLORSPACE_JPEG,
        .quantization=V4L2_QUANTIZATION_FULL_RANGE,.ycbcr_enc=V4L2_YCBCR_ENC_601,
        .plane_fmt={{.bytesperline=2368,.sizeimage=2368*1944}}};
    assert(checked_layout(&p,2304,1296)==2368*1944);
#define BAD(member,value) do { struct v4l2_pix_format_mplane bad=p; bad.member=value; \
    assert(!checked_layout(&bad,2304,1296)); } while (0)
    BAD(width,1920);
    BAD(num_planes,2);
    BAD(colorspace,V4L2_COLORSPACE_REC709);
    BAD(ycbcr_enc,V4L2_YCBCR_ENC_709);
    BAD(quantization,V4L2_QUANTIZATION_LIM_RANGE);
    BAD(pixelformat,V4L2_PIX_FMT_NV21);
    BAD(plane_fmt[0].bytesperline,2303);
    BAD(plane_fmt[0].sizeimage,2368*1944-1);
}

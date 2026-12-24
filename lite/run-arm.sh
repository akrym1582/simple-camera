#!/bin/sh
set -eu
t=arm-rockchip830-linux-uclibcgnueabihf
exec qemu-arm -L "${SDK:?}/tools/linux/toolchain/$t/$t/sysroot" \
  -E LD_LIBRARY_PATH="$SDK/project/app/component/third_libs/lib/$t" build/litecam-arm "$@"

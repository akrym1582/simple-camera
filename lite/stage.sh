#!/bin/sh
# Prepare a private, local tree only. Never enable a service or access media.
set -eu
t=arm-rockchip830-linux-uclibcgnueabihf
out=build/stage
mkdir "$out"
mkdir -p "$out/usr/bin" "$out/usr/lib"
install -m 755 build/litecam-arm "$out/usr/bin/litecam"
install -m 644 "${SDK:?}/project/app/component/third_libs/lib/$t/libjpeg.so.9" "$out/usr/lib/libjpeg.so.9"
readelf -d "$out/usr/lib/libjpeg.so.9" | grep NEEDED

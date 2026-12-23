#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
work=$1
test -d "$work/brmin/target"
cp build/camera-arm image/{init.c,pack.sh,audit.py} test.py "$work/"
cd "$work"
export PATH="$SDK/tools/linux/toolchain/arm-rockchip830-linux-uclibcgnueabihf/bin:$PATH"
bash pack.sh
mv sd_update.img SOC513-MiniA-INSPECTION-ONLY.img
xz -T2 -2 -k SOC513-MiniA-INSPECTION-ONLY.img
xz -t SOC513-MiniA-INSPECTION-ONLY.img.xz
sha256sum SOC513-MiniA-INSPECTION-ONLY.img SOC513-MiniA-INSPECTION-ONLY.img.xz manifest.txt > SHA256SUMS
sha256sum -c SHA256SUMS

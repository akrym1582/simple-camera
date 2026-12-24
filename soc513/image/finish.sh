#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
work=$1
test -d "$work/brmin/target"
case "${PROFILE:-inspection}" in
    inspection) name=SOC513-MiniA-INSPECTION-ONLY ;;
    panel) name=SOC${BOARD:-513}-MiniA-PANEL-LAB ;;
    bench) name=SOC513-MiniA-BENCH-RAM ;;
    *) exit 2 ;;
esac
echo "${BOARD:-513}" > "$work/board"
echo "${PROFILE:-inspection}" > "$work/profile"
echo 0.000000000 > "$work/lens-k"
if [[ -n "${CALIBRATION_CSV:-}" ]]; then
    test "$name" != SOC513-MiniA-INSPECTION-ONLY
    fit=$(python3 fit.py "$CALIBRATION_CSV")
    k=${fit%% *}
    echo "${k#k=}" > "$work/lens-k"
fi
cp panel.c panel.h image/{storage.h,media.h,bench-init.c} "$work/"
cp build/camera-arm image/{init.c,pack.sh,audit.py} test.py "$work/"
cd "$work"
export PATH="$SDK/tools/linux/toolchain/arm-rockchip830-linux-uclibcgnueabihf/bin:$PATH"
bash pack.sh
mv sd_update.img $name.img
xz -T2 -2 -k $name.img
xz -t $name.img.xz
sha256sum $name.img $name.img.xz manifest.txt > SHA256SUMS
sha256sum -c SHA256SUMS

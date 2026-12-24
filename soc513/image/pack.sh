#!/bin/bash
# Inputs produced by image/build.sh. Never takes an output device or disk path.
set -euo pipefail
umask 022
t=arm-rockchip830-linux-uclibcgnueabihf
kernel=sysdrv/source/kernel
uboot=sysdrv/source/uboot/u-boot
iq=sc3336_CMK-OT2119-PC1_30IRC-F16.json
mkdir images root data
mkdir -p root/{dev,proc,sbin,lib,userdata,usr/bin,usr/lib,etc/iqfiles} data/DCIM
chmod 0750 data/DCIM
for setting in VIDEO_SC3336 VIDEO_ROCKCHIP_CIF VIDEO_ROCKCHIP_ISP PHY_ROCKCHIP_CSI2_DPHY GPIO_CDEV_V1 CMDLINE_PARTITION EXT4_FS DEVTMPFS_MOUNT; do
    grep -Fx "CONFIG_$setting=y" "$kernel/.config"
done
"${t}-nm" "$kernel/vmlinux" | grep ' sc3336_probe' >driver.txt
# Only the runtime closure, no skeleton scripts, accounts, or upstream overlays.
cp -L brmin/target/lib/libc.so.0 brmin/target/lib/ld-uClibc.so.0 root/lib/
cp -L "$SDK/project/app/component/third_libs/lib/$t/libjpeg.so.9" root/usr/lib/
cp "$SDK/media/isp/release_camera_engine_rkaiq_rv1106_$t/isp_iqfiles/$iq" root/etc/iqfiles/
cp -L "$SDK/media/isp/release_camera_engine_rkaiq_rv1106_$t/lib/librkaiq.so" root/usr/lib/
cp -L brmin/target/lib/ld-uClibc.so.1 brmin/target/lib/libgcc_s.so.1 root/lib/
cp -L brmin/target/lib/libstdc++.so.6 root/usr/lib/
chmod 644 root/etc/iqfiles/* root/lib/* root/usr/lib/*
cp camera-arm root/usr/bin/camera
init=init.c
if [[ $(cat profile) != inspection ]]; then
    grep -Fx CONFIG_TMPFS=y "$kernel/.config"
    mkdir root/run root/sys
    init=bench-init.c
fi
k=$(cat lens-k)
[[ "$k" =~ ^-?0[.][0-9]{9}$ ]] || exit 2
extra=()
opts=()
if [[ $(cat profile) == panel ]]; then
    for setting in SPI_ROCKCHIP SPI_SPIDEV GPIO_CDEV_V1; do
        grep -Fx "CONFIG_$setting=y" "$kernel/.config"
    done
    python3 - <<'ID'
import uuid
from pathlib import Path
value=uuid.uuid4()
Path("photo-id").write_text(str(value))
Path("identity.h").write_text('#define PHOTO_ID "'+str(value)+'"\n#define PHOTO_UUID {'+
                              ','.join(map(str,value.bytes))+'}\n')
ID
    extra=(-DPANEL -include identity.h panel.c)
    if [[ $(cat board) == 516 ]]; then extra+=(-DM516); fi
    if [[ $(cat board) == 517 ]]; then extra+=(-DSOC517); fi
fi
"$t-gcc" "${extra[@]}" -Os -Wall -Werror "-DLENS_K=\"$k\"" "$init" -o root/sbin/init
cp "$kernel/boot.img" "$uboot/uboot.img" images/
cp "$uboot"/rv1106_idblock_v*.img images/idblock.img
grep -Fx 'export RK_BOOT_MEDIUM=sd_card' mini.mk
layout='32K(env),512K@32K(idblock),256K(uboot),32M(boot),256M(userdata),-(rootfs)'
grep -Fx "export RK_PARTITION_CMD_IN_ENV=\"$layout\"" mini.mk
cat > images/.env.txt <<CONFIG
blkdevparts=mmcblk1:$layout
sys_bootargs= root=/dev/mmcblk1p6 rootfstype=ext4 ro rootwait rk_dma_heap_cma=24M
sd_parts=mmcblk0:16K@512(env),512K@32K(idblock),4M(uboot)
CONFIG
mkenvimage -s 32768 -p 0 -o images/env.img images/.env.txt
for pair in 'root rootfs 32' 'data userdata 256'; do
    read -r dir name size <<< "$pair"
    truncate -s "${size}M" "images/$name.img"
    if [[ $dir == data && $(cat profile) == panel ]]; then opts=(-U "$(cat photo-id)"); fi
    fakeroot mke2fs "${opts[@]}" -q -t ext4 -d "$dir" -L "$name" -E root_owner=0:0 "images/$name.img"
done
python3 "$SDK/tools/linux/Linux_Pack_Firmware/lf_blkenvpackage" --trim -i images -o sd_update.img
python3 audit.py

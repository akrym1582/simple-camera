#!/bin/bash
# Inputs produced by image/build.sh. Never takes an output device or disk path.
set -euo pipefail
t=arm-rockchip830-linux-uclibcgnueabihf
kernel=sysdrv/source/kernel
uboot=sysdrv/source/uboot/u-boot
iq=mis5001_CMK-OT2115-PC1_30IRC-F16.json
mkdir images root data
mkdir -p root/{dev,proc,sbin,lib,userdata,usr/bin,usr/lib,usr/share/iqfiles} data/photos
chmod 0750 data/photos
for setting in VIDEO_MIS5001 VIDEO_ROCKCHIP_CIF VIDEO_ROCKCHIP_ISP PHY_ROCKCHIP_CSI2_DPHY GPIO_CDEV_V1 CMDLINE_PARTITION EXT4_FS DEVTMPFS_MOUNT; do
    grep -Fx "CONFIG_$setting=y" "$kernel/.config"
done
"${t}-nm" "$kernel/vmlinux" | grep ' mis5001_probe' >driver.txt
# Only the runtime closure, no skeleton scripts, accounts, or upstream overlays.
cp -L brmin/target/lib/libc.so.0 brmin/target/lib/ld-uClibc.so.0 root/lib/
cp -L "$SDK/project/app/component/third_libs/lib/$t/libjpeg.so.9" root/usr/lib/
cp "$SDK/media/isp/release_camera_engine_rkaiq_rv1106_$t/isp_iqfiles/$iq" root/usr/share/iqfiles/
cp litecam-arm root/usr/bin/litecam
"$t-gcc" -Os -Wall -Werror init.c mount.c -o root/sbin/init
cp "$kernel/boot.img" "$uboot/uboot.img" images/
cp "$uboot"/rv1106_idblock_v*.img images/idblock.img
grep -Fx 'export RK_BOOT_MEDIUM=sd_card' lite.mk
layout='32K(env),512K@32K(idblock),256K(uboot),32M(boot),256M(userdata),-(rootfs)'
grep -Fx "export RK_PARTITION_CMD_IN_ENV=\"$layout\"" lite.mk
cat > images/.env.txt <<CONFIG
blkdevparts=mmcblk1:$layout
sys_bootargs= root=/dev/mmcblk1p6 rootfstype=ext4 ro rootwait rk_dma_heap_cma=66M
sd_parts=mmcblk0:16K@512(env),512K@32K(idblock),4M(uboot)
CONFIG
mkenvimage -s 32768 -p 0 -o images/env.img images/.env.txt
for pair in 'root rootfs 32' 'data userdata 256'; do
    read -r dir name size <<< "$pair"
    truncate -s "${size}M" "images/$name.img"
    fakeroot mke2fs -q -t ext4 -d "$dir" -L "$name" -E root_owner=0:0 "images/$name.img"
done
python3 "$SDK/tools/linux/Linux_Pack_Firmware/lf_blkenvpackage" --trim -i images -o sd_update.img
python3 inspect.py

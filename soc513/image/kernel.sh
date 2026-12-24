#!/bin/bash
# Run only on a Linux build host. All writes stay in the private build directory.
set -euo pipefail
umask 022
cd "$(dirname "$0")/.."
app=$PWD
: "${SDK:?absolute path to complete SDK}"
[[ "$SDK" = /* && "$SDK" != *[[:space:]]* && "$app" != *[[:space:]]* ]] || exit 2
test "$(git -C "$SDK" rev-parse HEAD)" = 824b817f889c2cbff1d48fcdb18ab494a68f69d1
test "$(git -C "$SDK" config --bool core.sparseCheckout || echo false)" = false
git -C "$SDK" diff --quiet HEAD
cfg="$SDK/project/cfg/BoardConfig_IPC/BoardConfig-SD_CARD-Buildroot-RV1103_Luckfox_Pico_Mini-IPC.mk"
grep -Fx 'export RK_KERNEL_DTS=rv1103g-luckfox-pico-mini.dts' "$cfg"
mkdir -p build
work=$(mktemp -d "$app/build/sd-XXXXXX")
echo "$work"
echo "$work" >build/current
cp image/mini.dts "$work"
if [[ ${PROFILE:-inspection} == panel ]]; then cat image/panel.dtsi >> "$work/mini.dts"; fi
if [[ ${BOARD:-513} == 51[67] ]]; then
    echo '/ { kidscamera-revision = "M516"; };' >> "$work/mini.dts"
    if [[ $BOARD == 517 ]]; then echo '/ { kidscamera-case = "SOC517"; };' >> "$work/mini.dts"; fi
fi
cp "$cfg" "$work/mini.mk"
cp "$SDK/sysdrv/tools/board/buildroot/luckfox_pico_defconfig" "$work/mini_defconfig"
cd "$work"
t=arm-rockchip830-linux-uclibcgnueabihf
export ARCH=arm CROSS_COMPILE="$t-" PATH="$SDK/tools/linux/toolchain/$t/bin:$PATH"
test "$("$t-gcc" -dumpmachine)" = "$t"
mkdir -p sysdrv/source
cp -a "$SDK/sysdrv/source/"{uboot,kernel} sysdrv/source/
(
    cd sysdrv/source/uboot/u-boot
    make luckfox_rv1106_uboot_defconfig rk-emmc.config
    ./make.sh --spl-new CROSS_COMPILE="$CROSS_COMPILE"
)
(
    cd sysdrv/source/kernel
    cp "$work/mini.dts" arch/arm/boot/dts/
    make luckfox_rv1106_linux_defconfig
    scripts/config --enable VIDEO_SC3336 --enable VIDEO_ROCKCHIP_ISP \
        --enable VIDEO_ROCKCHIP_CIF
    make olddefconfig
    scripts/config --enable PHY_ROCKCHIP_CSI2_DPHY --enable ROCKCHIP_DVBM
    make olddefconfig
    make -j4 mini.img BOOT_ITS="$PWD/boot.its"
)
grep -Fx "CONFIG_ENV_IS_NOWHERE=y" sysdrv/source/uboot/u-boot/.config
# Keep the SoC/ABI choices, strip all optional packages and login paths.
sed -n '/^BR2_\(arm=\|cortex_a7=\|TOOLCHAIN_EXTERNAL\)/p' mini_defconfig |
    sed "s|../../../../tools|$SDK/tools|" >minimal
cat >>minimal <<'CONFIG'
BR2_INIT_NONE=y
# BR2_PACKAGE_BUSYBOX is not set
BR2_SYSTEM_BIN_SH_NONE=y
# BR2_TARGET_ENABLE_ROOT_LOGIN is not set
# BR2_TARGET_GENERIC_GETTY is not set
# BR2_TARGET_ROOTFS_TAR is not set
BR2_PRIMARY_SITE="https://sources.buildroot.net"
CONFIG
tar -xf "$SDK/sysdrv/tools/board/buildroot/buildroot-2023.02.6.tar.gz"
make -C buildroot-2023.02.6 O="$work/brmin" BR2_DEFCONFIG="$work/minimal" defconfig
make -C brmin -j4

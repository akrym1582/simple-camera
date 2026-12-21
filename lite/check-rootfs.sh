#!/bin/sh
# Resolve Kconfig only. No SDK flashing scripts or package downloads.
set -eu
base="${SDK:?}/sysdrv/tools/board/buildroot"
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
tar -xzf "$base/buildroot-2023.02.6.tar.gz" -C "$work"
make -C "$work/buildroot-2023.02.6" O="$work/out" \
  BR2_DEFCONFIG="$PWD/build/profile/lite_defconfig" defconfig
config="$work/out/.config"
for key in BR2_arm BR2_cortex_a7 BR2_TOOLCHAIN_EXTERNAL BR2_PACKAGE_LIBV4L_UTILS; do
    grep -Fx "$key=y" "$config"
done
if grep -Eq '^BR2_(TARGET_ENABLE_ROOT_LOGIN|TARGET_GENERIC_GETTY|PACKAGE_OPENSSH|PACKAGE_DROPBEAR)=y|^BR2_TARGET_GENERIC_ROOT_PASSWD=".+"' "$config"; then
    echo 'Unexpected login setting' >&2
    exit 1
fi
echo "Buildroot config only: OK"

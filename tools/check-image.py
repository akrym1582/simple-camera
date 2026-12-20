#!/usr/bin/env python3
"""Inspect the final SD card without root privileges or loop mounts."""
import json
import re
import struct
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

MIB = 1024 * 1024


def require(condition, message):
    if not condition:
        raise SystemExit(f"Invalid image: {message}")


def run(*args):
    return subprocess.check_output(args, text=True)


def check_layout(image):
    with image.open("rb") as disk:
        mbr = disk.read(512)
    require(mbr[510:] == b"\x55\xaa", "MBR signature")
    # Active flag, type, start and length in MiB.
    layout = [(128, 12, 1, 64), (0, 131, 65, 192), (0, 131, 257, 1024)]
    for index, (flag, kind, start, size) in enumerate(layout):
        entry = struct.unpack_from("<B3xB3xII", mbr, 446 + index * 16)
        require(entry == (flag, kind, start * 2048, size * 2048),
                f"partition {index + 1}: {entry}")
    require(mbr[494:510] == bytes(16), "unexpected fourth partition")
    require(image.stat().st_size == 1281 * MIB, "disk length")


def check_boot(image):
    fat = f"{image}@@{MIB}"
    for name in ("bootcode.bin", "start.elf", "fixup.dat", "Image",
                 "bcm2710-rpi-zero-2-w.dtb", "overlays/disable-bt.dtbo",
                 "overlays/disable-wifi.dtbo", "overlays/imx708.dtbo"):
        run("mdir", "-i", fat, "::/" + name)
    board = Path(__file__).resolve().parents[1] / "external/board/kidscam"
    files = run("mdir", "-b", "-i", fat, "::/").splitlines()
    require(not any(line.upper().endswith("/KIDSCAM.JSON") or
                    "/KC-" in line.upper() for line in files), "unexpected setup data")
    for name in ("KIDSCAM.VER", "config.txt", "cmdline.txt"):
        require(run("mtype", "-i", fat, "::/" + name) == (board / name).read_text(), name)


def check_ext4(image, folder, name, offset, size):
    volume = folder / name
    run("dd", f"if={image}", f"of={volume}", "bs=1M", f"skip={offset}",
        f"count={size}", "conv=sparse", "status=none")
    run("e2fsck", "-fn", volume)
    info = run("dumpe2fs", "-h", volume)
    require(re.search(r"Filesystem features:.*\bextent\b", info), name + " ext4")
    if name == "photos":
        require(re.search(r"Filesystem volume name:\s+PHOTOS\b", info), "photo label")
        return

    def debug(command):
        return run("debugfs", "-R", command, volume)

    require(re.search(r'Fast link dest: "(?:\.\.)?/bin/busybox"',
                      debug("stat /sbin/init")), "BusyBox init link")
    for path in ("/bin/busybox", "/etc/init.d/S99kidscam",
                 "/etc/init.d/S10udevd", "/usr/bin/kidscam"):
        mode = re.search(r"Type: regular\s+Mode:\s+([0-7]+)", debug("stat " + path))
        require(mode and int(mode[1], 8) & 0o100, path)
    for path in ("/usr/lib/libcamera/ipa/ipa_rpi_vc4.so",
                 "/usr/share/libcamera/ipa/rpi/vc4/imx708.json"):
        require("Type: regular" in debug("stat " + path), path)
        print("rootfs:", path)
    tuning = json.loads(debug("cat /usr/share/libcamera/ipa/rpi/vc4/imx708.json"))
    require(tuning["target"] == "bcm2835" and
            any("rpi.af" in item for item in tuning["algorithms"]), "VC4 IMX708 AF")
    program = folder / "kidscam"
    debug(f"dump /usr/bin/kidscam {program}")
    elf = program.read_bytes()
    require(elf[:6] == b"\x7fELF\x02\x01" and elf[18:20] == b"\xb7\x00", "AArch64 ELF")
    for library in ("libcamera.so", "libturbojpeg.so"):
        require(library in run("readelf", "-d", program), library)
    print("OK: experimental AArch64 kidscam, libcamera, turbojpeg, VC4 IPA, IMX708 tuning and overlay")
    init = debug("cat /etc/inittab")
    require("::sysinit:/bin/mount -a" in init and "::sysinit:/etc/init.d/rcS" in init,
            "inittab startup")
    require(not re.search(r"^[^#\n].*remount,rw /$", init, re.M), "writable root")
    require("Type: directory" in debug("stat /photos"), "photo mount point")
    mounts = debug("cat /etc/fstab").splitlines()
    for source, path, fs, option in (("/dev/root", "/", "ext4", "ro"),
                                     ("tmpfs", "/tmp", "tmpfs", "mode=1777"),
                                     ("tmpfs", "/run", "tmpfs", "mode=0755"),
                                     ("/dev/mmcblk0p3", "/photos", "ext4", "rw")):
        require(any(fields[:3] == [source, path, fs] and option in fields[3].split(",")
                    for fields in map(str.split, mounts)), path)


if __name__ == "__main__":
    disk = Path(sys.argv[1])
    check_layout(disk)
    check_boot(disk)
    with TemporaryDirectory() as tmp:
        check_ext4(disk, Path(tmp), "root", 65, 192)
        check_ext4(disk, Path(tmp), "photos", 257, 1024)
    print("OK: MBR, boot files, BusyBox init, mounts, root and photo filesystems")

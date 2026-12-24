"""Read the final regular file; do not mount a filesystem or access a block device."""
import hashlib
import os
from pathlib import Path
import re
import subprocess
import tempfile
import zlib

disk = Path("sd_update.img")
kernel = Path("sysdrv/source/kernel")
sdk = Path(os.environ["SDK"])
triple = "arm-rockchip830-linux-uclibcgnueabihf"
iq = "mis5001_CMK-OT2115-PC1_30IRC-F16.json"


def require(ok, what):
    if not ok:
        raise ValueError(what)


def read(*args):
    return subprocess.check_output(args, text=True).strip()


def files(root):
    return {str(p.relative_to(root)) for p in root.rglob("*") if not p.is_dir()}


def verify_fit(boot, tmp):
    def prop(path, field):
        return read("fdtget", boot, path, field)

    conf = "/configurations/" + prop("/configurations", "default")
    for kind, expected in [("kernel",kernel/"arch/arm/boot/zImage"),
                           ("fdt",kernel/"arch/arm/boot/dts/lite.dtb")]:
        node = "/images/" + prop(conf, kind)
        require(prop(node,"arch") == "arm", kind)
        start = int(prop(node,"data-position"))
        size = int(prop(node,"data-size"))
        blob = boot.read_bytes()[start:start+size]
        require(blob and blob == expected.read_bytes(), kind)
        require(prop(node+"/hash","algo") == "sha256", node)
        words = read("fdtget","-t","bx",boot,node+"/hash","value").split()
        require(hashlib.sha256(blob).digest() == bytes(int(x,16) for x in words), node)
        if kind == "fdt":
            dtb = tmp/"selected.dtb"
            dtb.write_bytes(blob)
            require("dht11_sensor" not in read("fdtget","-l",dtb,"/").split(), "DHT11")
            for node in ["pwm@ff490000","pwm@ff490020","pwm@ff490030","serial@ff4e0000",
                         "spi@ff500000","mmc@ff9a0000","pwm@ff350020","pwm@ff360000","pwm@ff360010"]:
                require(read("fdtget",dtb,"/"+node,"status")=="disabled",node)
            for node in ["i2c@ff470000/mis5001@31","mmc@ffaa0000","ethernet@ffa80000"]:
                require(read("fdtget",dtb,"/"+node,"status")=="okay",node)
    # Confirm built-in probe in the uncompressed kernel, not just its config.
    require(b"imagedesign,mis5001" in (kernel/"arch/arm/boot/Image").read_bytes(), "sensor")
    require("mis5001_probe" in read(triple+"-nm",kernel/"vmlinux"),"probe")
    print("FIT default kernel, DTB, sensor and mux checks OK")


def verify_root(tmp):
    for name in ["rootfs","userdata"]:
        img = tmp/(name+".img")
        dest = tmp/name
        dest.mkdir()
        subprocess.run(["e2fsck","-fn",img],check=True,stdout=subprocess.DEVNULL)
        subprocess.run(["fakeroot","debugfs","-R","rdump / "+str(dest),img],check=True)
        require(not any(p.is_symlink() for p in dest.rglob("*")),name)
    root = tmp/"rootfs"
    allowed = {"sbin/init","usr/bin/litecam","lib/libc.so.0","lib/ld-uClibc.so.0",
               "usr/lib/libjpeg.so.9","usr/share/iqfiles/"+iq}
    require(files(root)==allowed, "unexpected rootfs payload")
    require(not files(tmp/"userdata") and (tmp/"userdata/photos").is_dir(), "photos")
    for path in allowed:
        src = Path("root")/path
        require((root/path).read_bytes()==src.read_bytes(),path)
    require((root/"usr/bin/litecam").read_bytes()==Path("litecam-arm").read_bytes(),"app")
    source = sdk/f"media/isp/release_camera_engine_rkaiq_rv1106_{triple}/isp_iqfiles"/iq
    require((root/"usr/share/iqfiles"/iq).read_bytes()==source.read_bytes(),iq)
    for path in ["sbin/init","usr/bin/litecam","usr/lib/libjpeg.so.9"]:
        elf = root/path
        header = read("readelf","-h",elf)
        require("ELF32" in header and "ARM" in header,path)
        for lib in re.findall(r'NEEDED.*?\[(.*?)\]',read("readelf","-d",elf)):
            require(any((root/d/lib).is_file() for d in ("lib","usr/lib")),lib)
    for path in ["sbin/init","usr/bin/litecam"]:
        require(os.access(root/path,os.X_OK),path)
        require("/lib/ld-uClibc.so.0" in read("readelf","-l",root/path),path)
    print("Two ext4 filesystems, empty photo directory, six-file allowlist, ARM dependencies and IQ OK")


require(disk.is_file() and not disk.is_symlink(), "not a regular file")
with tempfile.TemporaryDirectory(dir=".") as work, disk.open("rb") as src:
    tmp = Path(work)
    for name,kib in [("env",0),("idblock",32),("uboot",544),("boot",800),
                     ("userdata",33568),("rootfs",295712)]:
        ref = Path("images")/(name+".img")
        require(ref.is_file() and ref.stat().st_size,name)
        src.seek(kib*1024)
        with ref.open("rb") as f, (tmp/ref.name).open("wb") as out:
            while chunk := f.read(1<<20):
                actual = src.read(len(chunk))
                require(chunk==actual,name)
                out.write(actual)
    env = (tmp/"env.img").read_bytes()
    require(zlib.crc32(env[4:])==int.from_bytes(env[:4],"little"),"env CRC")
    require(b"root=/dev/mmcblk1p6 " in env and b"blkdevparts=mmcblk1:32K(env),512K@32K(idblock),256K(uboot),32M(boot),256M(userdata),-(rootfs)" in env,"TF layout")
    verify_fit(tmp/"boot.img",tmp)
    verify_root(tmp)
print(read("sha256sum",disk))

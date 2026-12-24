"""Read the final regular file; do not mount a filesystem or access a block device."""
import hashlib
import os
from pathlib import Path
import re
import subprocess
import tempfile
import zlib

board=Path("board").read_text().strip()
profile=Path("profile").read_text().strip()
names={"panel":"PANEL-LAB","bench":"BENCH-RAM","inspection":"INSPECTION-ONLY"}
suffix=names[profile]
disk = Path("sd_update.img")
if not disk.exists():
    disk = Path(f"SOC{board}-MiniA-{suffix}.img")
kernel = Path("sysdrv/source/kernel")
sdk = Path(os.environ["SDK"])
triple = "arm-rockchip830-linux-uclibcgnueabihf"
iq = "sc3336_CMK-OT2119-PC1_30IRC-F16.json"


def require(ok, what):
    if not ok:
        raise ValueError(what)


def read(*args):
    return subprocess.check_output(args, text=True).strip()


def files(root):
    return {str(p.relative_to(root)) for p in root.rglob("*") if not p.is_dir()}


def verify_pins(dtb):
    flat = subprocess.check_output(["dtc", "-q", "-I", "dtb", "-O", "dts", dtb], text=True)
    stack, nodes = [], []
    for line in flat.splitlines():
        line = line.strip()
        if line.endswith(" {"):
            node = {"name": line[:-2], "parents": stack[:]}
            stack.append(node)
            nodes.append(node)
        elif line == "};":
            stack.pop()
        elif " = " in line:
            key, value = line.split(" = ", 1)
            stack[-1][key] = value.rstrip(";")


    def cells(value):
        return [int(s, 0) for s in value.strip("<>").split()]


    pads = {(1, n) for n in range(16,28)} | {(0,4),(4,17)}
    groups = {}
    for node in nodes:
        if "rockchip,pins" in node and "phandle" in node:
            values = cells(node["rockchip,pins"])
            if len(values) % 4:
                raise ValueError(node["name"])
            if set(zip(values[::4], values[1::4])) & pads:
                groups[cells(node["phandle"])[0]] = node["name"]
    if profile=="panel":
        specs={"spi0m0-clk":[1,17,4],"spi0m0-mosi":[1,18,6],"spi0m0-cs0":[1,16,4]}
        for node in nodes:
            if node["name"] in specs:
                pins=cells(node["rockchip,pins"])
                require(len(pins)==4 and pins[:3]==specs[node["name"]],"unexpected SPI mux")
    claimed=set()
    for node in nodes:
        if any(n.get("status", '"okay"') not in ('"ok"', '"okay"') for n in node["parents"]+[node]):
            continue
        for pin in cells(node.get("pinctrl-0", "")):
            if pin in groups:
                if profile=="panel" and node["name"]=="spi@ff500000":
                    claimed.add(groups[pin])
                else:
                    raise ValueError((node["name"], groups[pin]))
    if profile=="panel":
        require(claimed=={"spi0m0-clk","spi0m0-mosi","spi0m0-cs0"},"SPI0 pin ownership")
        path="/spi@ff500000"
        require(read("fdtget","-l",dtb,path)=="spidev@0","sole CS0")
        require(read("fdtget",dtb,path+"/spidev@0","compatible")=="rockchip,spidev","spidev")
        require(read("fdtget",dtb,path+"/spidev@0","status")=="okay","SPI enabled")


def verify_fit(boot, tmp):
    def prop(path, field):
        return read("fdtget", boot, path, field)

    conf = "/configurations/" + prop("/configurations", "default")
    for kind, expected in [("kernel",kernel/"arch/arm/boot/zImage"),
                           ("fdt",kernel/"arch/arm/boot/dts/mini.dtb")]:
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
            for node in ["sc4336@30","sc530ai@30"]:
                require(read("fdtget",dtb,"/i2c@ff470000/"+node,"status")=="disabled",node)
            require(board=="513" or (board in ("516","517") and profile=="panel"),"revision")
            if board in ("516","517"):
                require(read("fdtget",dtb,"/","kidscamera-revision")=="M516","M516 DTB")
                if board=="517":
                    require(read("fdtget",dtb,"/","kidscamera-case")=="SOC517","case DTB")
            else:
                require("kidscamera-revision" not in read("fdtget","-p",dtb,"/").split(),"old DTB")
            verify_pins(dtb)
            require("root=/dev/mmcblk1p6 " in read("fdtget",dtb,"/chosen","bootargs"),"root")
            for node in ["ethernet@ffa80000","spi@ffac0000","fiq-debugger","usbdrd","pwm@ff490000","pwm@ff490020","pwm@ff490030","serial@ff4e0000",
                         "spi@ff500000","mmc@ff9a0000","pwm@ff350020","pwm@ff360000","pwm@ff360010"]:
                expected_status="okay" if profile=="panel" and node=="spi@ff500000" else "disabled"
                require(read("fdtget",dtb,"/"+node,"status")==expected_status,node)
            for node in ["i2c@ff470000/sc3336@30","mmc@ffaa0000"]:
                require(read("fdtget",dtb,"/"+node,"status")=="okay",node)
            sensor="/i2c@ff470000/sc3336@30"
            for key,value in [("name","CMK-OT2119-PC1"),("lens-name","30IRC-F16")]:
                require(read("fdtget",dtb,sensor,"rockchip,camera-module-"+key)==value,key)
    # Confirm built-in probe in the uncompressed kernel, not just its config.
    require(b"smartsens,sc3336" in (kernel/"arch/arm/boot/Image").read_bytes(), "sensor")
    require("sc3336_probe" in read(triple+"-nm",kernel/"vmlinux"),"probe")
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
    init=(root/"sbin/init").read_bytes()
    require((b"ram-check" in init)==(profile!="inspection"),"init profile")
    if profile=="panel":
        identity=Path("photo-id").read_text().strip()
        require(identity.encode() in init and f"soc{board}.lab=".encode() in init,"supervisor")
        require(read("blkid","-p","-s","UUID","-o","value",tmp/"userdata.img")==identity,"UUID")
        for rev in ("513","516","517"):
            require(f"soc{rev}.lab=".encode() not in (tmp/"env.img").read_bytes()+(tmp/"selected.dtb").read_bytes(),"default off")
    if profile!="inspection":
        require((root/"run").is_dir() and b"/usr/bin/camera" in init,"bench")
        require(b"/run/control" in init and b"transfer" in init and b"/userdata/DCIM" in init,"session")
        require(Path("lens-k").read_bytes().strip() in init,"lens coefficient")
    allowed = {"usr/lib/librkaiq.so","lib/libgcc_s.so.1","usr/lib/libstdc++.so.6","lib/ld-uClibc.so.1","sbin/init","usr/bin/camera","lib/libc.so.0","lib/ld-uClibc.so.0",
               "usr/lib/libjpeg.so.9","etc/iqfiles/"+iq}
    require(files(root)==allowed, "unexpected rootfs payload")
    require(not files(tmp/"userdata") and (tmp/"userdata/DCIM").is_dir(), "DCIM")
    for path in allowed:
        src = Path("root")/path
        require((root/path).read_bytes()==src.read_bytes(),path)
    require((root/"usr/bin/camera").read_bytes()==Path("camera-arm").read_bytes(),"app")
    source = sdk/f"media/isp/release_camera_engine_rkaiq_rv1106_{triple}/isp_iqfiles"/iq
    require((root/"etc/iqfiles"/iq).read_bytes()==source.read_bytes(),iq)
    for path in sorted(allowed - {"etc/iqfiles/"+iq}):
        elf = root/path
        header = read("readelf","-h",elf)
        require("ELF32" in header and "ARM" in header,path)
        for lib in re.findall(r'NEEDED.*?\[(.*?)\]',read("readelf","-d",elf)):
            require(any((root/d/lib).is_file() for d in ("lib","usr/lib")),lib)
    for path in ["sbin/init","usr/bin/camera"]:
        require(os.access(root/path,os.X_OK),path)
        require("/lib/ld-uClibc.so.0" in read("readelf","-l",root/path),path)
    Path("manifest.txt").write_text(f"SOC5.{board[1:]} EXPERIMENTAL Mini A TF {suffix}, no hardware startup\n" +
        "lens_k="+Path("lens-k").read_text().strip()+"\n"+
        "SDK 824b817f889c2cbff1d48fcdb18ab494a68f69d1\n" +
        "".join(hashlib.sha256(p.read_bytes()).hexdigest()+"  "+str(p.relative_to(tmp))+"\n"
                for p in sorted(tmp.rglob("*")) if p.is_file()))
    env = dict(os.environ, CAMERA=f"qemu-arm -L {root} {root}/usr/bin/camera")
    subprocess.run(["python3","test.py"],env=env,check=True)
    print("Two ext4 filesystems, empty photo directory, ten-file allowlist, ARM dependencies and IQ OK")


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
                # 空の写真領域も全バイトを比較し、検査用コピーだけ疎にする。
                if actual.count(0)==len(actual):
                    out.seek(len(actual),1)
                else:
                    out.write(actual)
            out.truncate()
    env = (tmp/"env.img").read_bytes()
    require(zlib.crc32(env[4:])==int.from_bytes(env[:4],"little"),"env CRC")
    require(b"root=/dev/mmcblk1p6 " in env and b"blkdevparts=mmcblk1:32K(env),512K@32K(idblock),256K(uboot),32M(boot),256M(userdata),-(rootfs)" in env,"TF layout")
    verify_fit(tmp/"boot.img",tmp)
    verify_root(tmp)
print(read("sha256sum",disk))

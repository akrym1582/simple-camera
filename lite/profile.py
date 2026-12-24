"""Generate standalone SDK inputs for review only, never change the vendor tree."""
from pathlib import Path
import csv
import os
import subprocess

sdk = Path(os.environ["SDK"]).resolve()
kernel = sdk / "sysdrv/source/kernel"
dts = kernel / "arch/arm/boot/dts"
cfg = sdk / "project/cfg/BoardConfig_IPC"
board = cfg / "BoardConfig-SD_CARD-Buildroot-RV1106_Luckfox_Pico_Pro_Max-IPC.mk"
out = Path("build/profile")
out.mkdir(parents=True, exist_ok=True)
source = "rv1106g-luckfox-pico-pro-max.dts"
dtb = out / "lite.dtb"


def read(*args):
    return subprocess.check_output(args, text=True).strip()


if read("git", "-C", sdk, "rev-parse", "HEAD") != "824b817f889c2cbff1d48fcdb18ab494a68f69d1":
    raise ValueError("unexpected SDK")
# Custom overlay startup can reassign the pads after boot. Drop that overlay.
orig = board.read_text()
if 'export RK_POST_OVERLAY="overlay-luckfox-config ' not in orig or source not in orig:
    raise ValueError("unexpected profile")
# All three upstream overlay trees can enable unreviewed services or accounts.
overlays = orig.split('export RK_POST_OVERLAY="')[1].split('"')[0].split()
if overlays != ["overlay-luckfox-config", "overlay-luckfox-buildroot-init",
                "overlay-luckfox-buildroot-shadow"]:
    raise ValueError(overlays)
for folder in overlays:
    print("excluded", folder, sorted(f.name for f in (cfg/"overlay"/folder/"etc/init.d").glob("S*")))
review = orig.replace(" ".join(overlays), "").replace(source, "lite.dts")
review = review.replace("RK_BUILDROOT_DEFCONFIG=luckfox_pico_defconfig",
                        "RK_BUILDROOT_DEFCONFIG=lite_defconfig")
base = (sdk/"sysdrv/tools/board/buildroot/luckfox_pico_defconfig").read_text()
# No default remote account or network server in the offline profile.
keys = ("BR2_TARGET_GENERIC_ROOT_PASSWD", "BR2_TARGET_ENABLE_ROOT_LOGIN",
        "BR2_PACKAGE_OPENSSH", "BR2_PACKAGE_DROPBEAR", "BR2_TARGET_GENERIC_GETTY")
lines = [line for line in base.splitlines()
         if not any(line.startswith(k+"=") or line.startswith("# "+k+" ") for k in keys)]
if any("PASSWD=" in l or "PASSWORD=" in l for l in lines):
    raise ValueError("review upstream credential fields")
lines.extend("# "+k+" is not set" for k in keys[1:])
(out / "lite_defconfig").write_text("\n".join(lines)+"\n")
(out / "lite.mk").write_text(review)

excluded = ["sdio", "pwm2", "pwm4", "pwm5", "pwm8", "pwm10", "pwm11", "uart4", "spi0"]
text = f'#include "{source}"\n/ {{ /delete-node/ dht11_sensor; }};\n'
for name in excluded:
    text += '&' + name + ' { status = "disabled"; };\n'
(out / "lite.dts").write_text(text)
subprocess.run(["cpp", "-nostdinc", "-undef", "-D__DTS__", "-x", "assembler-with-cpp",
                "-I", kernel/"include", "-I", dts, out/"lite.dts", "-o", out/"input.dts"], check=True)
with (out/"warnings.log").open("w") as log:
    subprocess.run(["dtc", "-@", "-I", "dts", "-O", "dtb", "-o", dtb, out/"input.dts"],
                   check=True, stderr=log)
if "dht11_sensor" in read("fdtget","-l",dtb,"/").split():
    raise ValueError("DHT11")
for name in excluded + ["mis5001","sdmmc","gmac"]:
    path = read("fdtget", dtb, "/__symbols__", name)
    status = read("fdtget","-d","okay",dtb,path,"status")
    print(name, path, status)
    if status != ("disabled" if name in excluded else "okay"):
        raise ValueError(name)
print("Inspect build/profile/warnings.log. No image installed.")

# Scan actual default pinctrl references, skipping children of disabled devices.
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


pads = {(1, n) for n in (16, 17, 18, 20, 22, 23)} | {(2, 3)}
groups = {}
for node in nodes:
    if "rockchip,pins" in node and "phandle" in node:
        values = cells(node["rockchip,pins"])
        if len(values) % 4:
            raise ValueError(node["name"])
        if set(zip(values[::4], values[1::4])) & pads:
            groups[cells(node["phandle"])[0]] = node["name"]
for node in nodes:
    if any(n.get("status", '"okay"') not in ('"ok"', '"okay"') for n in node["parents"]+[node]):
        continue
    for pin in cells(node.get("pinctrl-0", "")):
        if pin in groups:
            raise ValueError((node["name"], groups[pin]))
print("No active pinctrl-0 reference to", sorted(groups.values()))

# Cross-check board headers against the vendor Pro/Max table, not the Pico table.
tool = cfg/"overlay/overlay-luckfox-config/usr/bin/luckfox-config"
rows = tool.read_text().split("function luckfox_pico_pro_max_pin_diagram_file()",1)[1]
rows = [line.split("|") for line in rows.split("EOF")[1].splitlines() if "|" in line]
if len(rows) != 20:
    raise ValueError("pin table format")
with open("../hardware/lite/l3-a3-p32a2/Board/Pins.csv",encoding="utf-8-sig") as f:
    for desc, number, net, spec in list(csv.reader(f))[1:]:
        if not spec.startswith("GPIO"):
            continue
        n = int(number)
        actual = rows[n-1][0] if n<=20 else rows[40-n][2]
        if spec.split()[0] not in actual:
            raise ValueError((desc, number, actual))
        print(net, n, spec.split()[0])

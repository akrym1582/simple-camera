"""Check the selected camera path in a built image, never on a card."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile


def read(*args):
    return subprocess.check_output(args, text=True).strip()


def check(ok, field):
    if not ok:
        raise ValueError(field)


def verify(dtb, iq):
    def prop(node, key, fmt="s"):
        return read("fdtget", "-t", fmt, dtb, node, key)

    sensor = "/i2c@ff470000/sc3336@30"
    phy = "/csi2-dphy0"
    csi = "/mipi0-csi2"
    cif = "/rkcif-mipi-lvds"
    bridge = cif + "-sditf"
    isp = "/rkisp-vir0"
    for node in (sensor, phy, csi, cif, bridge, isp, "/csi2-dphy-hw@ff3e8000",
                 "/mipi-csi2-hw@ffa20000", "/rkcif@ffa10000", "/rkisp@ffa00000"):
        check(prop(node, "status") == "okay", node)
    check(prop(bridge, "rockchip,cif", "x") == prop(cif, "phandle", "x"), "CIF")
    for a, b in (
        (sensor+"/port/endpoint", phy+"/ports/port@0/endpoint@0"),
        (phy+"/ports/port@1/endpoint@0", csi+"/ports/port@0/endpoint@1"),
        (csi+"/ports/port@1/endpoint@0", cif+"/port/endpoint"),
        (bridge+"/port/endpoint", isp+"/port@0/endpoint"),
    ):
        for x, y in ((a,b), (b,a)):
            check(prop(x,"remote-endpoint","x")==prop(y,"phandle","x"), x)
            if a.startswith(sensor):
                check(prop(x,"data-lanes","u")=="1 2", x)
    doc=json.loads(iq)
    main,=doc["main_scene"]
    sub,=main["sub_scene"]
    check((main["name"], sub["name"])==("normal","day"),"scene")
    params=sub["scene_isp32"]
    check(params["ae_calib"] and params["wb_v32"],"AE/AWB")
    check(params["aldch"]["param"]["ldch_en"]==0,"possible double correction")
    matrix=params["csm"]["TuningPara"]
    check(matrix["full_range"]==1 and params["cgc"]["TuningPara"]["cgc_yuv_limit"]==0,
          "quantization")
    check(matrix["coeff"]==[.299,.587,.114,-.169,-.331,.5,.5,-.419,-.081],"BT.601")


def audit(out):
    paths=list(out.glob("SOC51[367]-MiniA-*.img"))
    check(len(paths)==1 and paths[0].is_file() and not paths[0].is_symlink(),"regular file")
    expected={name:digest for digest,name in
              (line.split("  ",1) for line in (out/"manifest.txt").read_text().splitlines()
               if "  " in line)}
    with paths[0].open("rb") as src, tempfile.TemporaryDirectory() as temp:
        dtb=Path(temp)/"selected.dtb"
        boot=Path(temp)/"boot.img"
        root=Path(temp)/"rootfs.img"
        src.seek(800*1024)
        boot.write_bytes(src.read(32<<20))
        src.seek(295712*1024)
        root.write_bytes(src.read(32<<20))
        conf=read("fdtget",boot,"/configurations","default")
        node="/images/"+read("fdtget",boot,"/configurations/"+conf,"fdt")
        pos,size=[int(read("fdtget",boot,node,k)) for k in ("data-position","data-size")]
        dtb.write_bytes(boot.read_bytes()[pos:pos+size])
        path="etc/iqfiles/sc3336_CMK-OT2119-PC1_30IRC-F16.json"
        iq=subprocess.check_output(["debugfs","-R","cat /"+path,root])
        for key,data in [("selected.dtb",dtb.read_bytes()),("rootfs/"+path,iq)]:
            check(hashlib.sha256(data).hexdigest()==expected[key],key)
        verify(dtb,iq)
    print("Mini A DTB endpoints, 2 lanes, IQ normal/day, BT.601 full and LDCH off: OK")


if __name__=="__main__":
    audit(Path(sys.argv[1]))

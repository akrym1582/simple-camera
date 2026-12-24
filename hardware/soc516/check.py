"""Offline revision check. Electrical numbers describe a static model only."""
import csv
import json
import math
from pathlib import Path
import zipfile

root = Path(__file__).resolve().parent
new = root / "M516"
old = root.parent / "soc513/M513"
parts = json.loads((new / "parts.json").read_text())
previous = json.loads((old / "parts.json").read_text())
assert set(parts) == set(previous)
assert {k for k in parts if parts[k] != previous[k]} == {"J1"}
assert parts["J1"][3:] == [33.55,41,180,{"1":"CELL","2":"GND"}]
assert parts["U1"][-1]["3"] == parts["U2"][-1]["3"] == parts["Q2"][-1]["3"] == "SUP"
assert parts["U2"][-1] == {"1":"GND","2":"EN","3":"SUP"}
assert parts["U3"][-1] == {"1":"GND","2":"DEL","3":"VBUS_SENSE"}
assert parts["U2"][1] == parts["U3"][1] == "C347371"
assert parts["R6"][0] == "220k" and parts["R7"][0] == "100k"
assert parts["R6"][-1] == {"1":"SUP","2":"ADC"}
assert parts["J3"][-1]["20"] == "ADC"

for name in ("BOM.csv","CPL.csv"):
    assert (new/name).read_bytes() == (old/name).read_bytes()
bom = list(csv.DictReader((new/"BOM.csv").open()))
pos = list(csv.DictReader((new/"CPL.csv").open()))
codes = {ref:r["JLCPCB Part #"] for r in bom for ref in r["Designator"].split(",")}
assert codes == {k:p[1] for k,p in parts.items() if p[1]}
assert len(bom)==23 and len(pos)==len(codes)==64
assert set(codes)=={r["Designator"] for r in pos} and all(r["Layer"]=="Top" for r in pos)
with zipfile.ZipFile(new/"Gerber516.zip") as z:
    assert z.testzip() is None and len(z.namelist())==10
    assert all(p.startswith("M516") and "/" not in p for p in z.namelist())
    layers = json.loads(z.read("M516-job.gbrjob"))["GeneralSpecs"]
    assert layers["LayerNumber"]==2 and layers["BoardThickness"]==1.6
    copper=z.read("M516-F_Cu.gtl").decode().splitlines()
    for pin,net,x in [(1,"CELL",33550000),(2,"GND",31010000)]:
        i=copper.index(f"%TO.P,J1,{pin}*%")
        assert copper[i+1:i+3]==[f"%TO.N,{net}*%",f"X{x}Y-41000000D03*"]
    outline=z.read("M516-Edge_Cuts.gm1").decode().splitlines()
    assert {s.split("D")[0] for s in outline if s.startswith("X")} == {
        f"X{x}Y{y}" for x in (0,64000000) for y in (0,-52000000)}
print("M516: 23 types, 64 top placements, J1 left GND / right CELL, Mini IO unchanged")


def supply(voc, resistance, efficiency, ma):
    # 昇圧器を定電力負荷と仮定し、高電圧側の解を使う。負の判別式は解なし。
    watts=5*ma/1000/efficiency
    disc=voc*voc-4*resistance*watts
    if disc<0:
        return None
    return (voc+math.sqrt(disc))/2


assert supply(2,.5,.85,700) is None
assert round(supply(3.3,.375,.90,500),3)==2.946
assert round(supply(3.6,.5,.85,700),3)==2.887
print("Voc R eff mA SUP input_A  rise_margin_mV(typ,25Cmax,fullmax) fall_margin_mV(typ)")
for v,r,eta in [(3.6,.375,.9),(3.3,.375,.9),(3.6,.5,.85),(3.3,.5,.85)]:
    for ma in (300,400,500,700):
        u=supply(v,r,eta,ma)
        if u is None:
            print(v,r,eta,ma,"no solution")
            continue
        margins=[round(1000*(u-limit)) for limit in (2.93,3.003,3.08,.95*2.93)]
        print(v,r,eta,ma,round(u,3),round(ma*.005/eta/u,3),*margins)

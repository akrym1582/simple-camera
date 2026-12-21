"""P3.2A2: check KiCad 10 exports in isolation."""
import csv
import json
import shutil
import subprocess
import tempfile
import xml.etree.ElementTree as ET
from decimal import Decimal
from pathlib import Path
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parent / "Board"
REVIEW = ROOT / "Quote"


def require(ok, message):
    if not ok:
        raise ValueError(message)


def rows(path):
    with path.open(newline="", encoding="utf-8-sig") as stream:
        return list(csv.DictReader(stream))


def compare_parts(work):
    sch = ET.parse(work / "net.xml")
    parts = {p.get("ref"): (p.findtext("value"), p.findtext("footprint").split(":")[-1],
                            p.findtext("fields/field[@name='LCSC']"))
             for p in sch.findall("components/comp") if p.findtext("fields/field[@name='LCSC']")}
    bom = rows(REVIEW / "BOM.csv")
    purchases = rows(ROOT / "Purchase_check.csv")
    codes = {p["JLC code"]: p for p in purchases}
    require(len(bom) == len(purchases) == len(codes) == 26, "part count")
    seen = set()
    for b in bom:
        code = b["JLCPCB Part #"]
        buy = codes.pop(code)
        refs = b["Designator"].split(",")
        require(buy["Device"] == b["Comment"] and sorted(buy["Designators"].split(",")) == sorted(refs)
                and int(buy["Per PCB"]) == len(refs) == int(buy["Two assembled"]) / 2, code)
        for ref in refs:
            require(ref not in seen and parts[ref] == (b["Comment"], b["Footprint"], code), ref)
            seen.add(ref)
    pos = rows(work / "pos.csv")
    cpl = rows(REVIEW / "CPL.csv")
    require(len(seen) == len(parts) == len(pos) == len(cpl) == 106, "placement count")
    by_ref = {p["Ref"]: p for p in pos}
    for row in cpl:
        ref = row["Designator"]
        p = by_ref.pop(ref)
        require(p["Side"] == row["Layer"].lower() == "top"
                and (p["Val"], p["Package"]) == parts[ref][:2]
                and abs(Decimal(p["PosX"]) - Decimal(row["Mid X"].removesuffix("mm"))) <= Decimal("0.00005")
                and abs(Decimal(p["PosY"]) + 45 - Decimal(row["Mid Y"].removesuffix("mm"))) <= Decimal("0.00005")
                and (Decimal(p["Rot"]) - Decimal(row["Rotation"])) % 360 == 0, ref)
    model = json.loads((ROOT / "Sim/parts.json").read_text())
    pins = {(p.get("ref"), int(p.get("pin"))): t.get("name").lstrip("/")
            for t in sch.findall("nets/net") for p in t.findall("node")}
    require(len(model) == 115 and len(pins) == 296, "model count")
    for ref, item in model.items():
        if item[1]:
            require(parts[ref] == (item[0], item[2].split(":")[-1], item[1]), ref)
        for i, name in enumerate(item[6], 1):
            actual = pins.pop((ref, i))
            require(actual.startswith("unconnected-") if name.startswith("NC_")
                    else actual == name, (ref, i, name, actual))
    require(not pins, "extra pins")
    nets = {(n.get("ref"), int(n.get("pin"))): net.get("name")
            for net in sch.findall("nets/net") for n in net.findall("node")
            if n.get("ref") in {"J5", "J7"}}
    for item in rows(ROOT / "Pins.csv"):
        ref, number = item["P3.2A2端子"].split(".")
        pin = int(number)
        physical = pin if ref == "J5" else 41 - pin
        require(physical == int(item["Pico Pro物理番号"]), item)
        expected = item["P3.2A2ネット"]
        actual = nets.pop((ref, pin))
        require(actual.startswith("unconnected-") if expected == f"NC_{physical}"
                else actual == "/" + expected, (item, actual))
    require(not nets and not codes, "incomplete pin or purchase list")
    print("26 SKUs, 106 positions, rotations and 40 header nets OK")


def content(data):
    headers = (b"%TF.GenerationSoftware,", b"%TF.CreationDate,", b"G04 Created by KiCad ",
               b"; DRILL file KiCad ", b"; #@! TF.CreationDate,", b"; #@! TF.GenerationSoftware,")
    return [line for line in data.splitlines() if not line.startswith(headers)]


def main():
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp) / "KiCad"
        shutil.copytree(ROOT / "KiCad", work)

        def run(*args):
            subprocess.run(["kicad-cli", *args], cwd=work, check=True)

        run("version")
        pcb = "KidsCam.kicad_pcb"
        sch = "KidsCam.kicad_sch"
        run("sch", "erc", "--exit-code-violations", sch)
        run("pcb", "drc", "--schematic-parity", "--exit-code-violations", pcb)
        run("sch", "export", "netlist", "--format", "kicadxml", "-o", "net.xml", sch)
        run("pcb", "export", "pos", "--format", "csv", "--units", "mm", "--side", "front",
            "--smd-only", "-o", "pos.csv", pcb)
        compare_parts(work)
        run("pcb", "export", "gerbers", "--use-drill-file-origin", "--layers",
            "F.Cu,In1.Cu,In2.Cu,B.Cu,F.Mask,B.Mask,F.Paste,F.Silkscreen,B.Silkscreen,Edge.Cuts",
            "-o", "cam/", pcb)
        run("pcb", "export", "drill", "--excellon-separate-th", "--drill-origin", "plot",
            "-o", "cam/", pcb)
        files = [p for p in (work / "cam").iterdir() if p.suffix != ".gbrjob"]
        with ZipFile(REVIEW / "Gerber.zip") as archive:
            require(len(files) == 12 and sorted(archive.namelist()) == sorted(p.name for p in files),
                    "CAM file list")
            for p in files:
                require(content(archive.read(p.name)) == content(p.read_bytes()), p.name)
        print("12 CAM files OK (timestamps, tool versions and line endings excluded)")


if __name__ == "__main__":
    main()

"""Compare P2.5 review files with fresh KiCad 10 exports in a temporary tree."""
import csv
import shutil
import subprocess
import tempfile
import xml.etree.ElementTree as ET
from decimal import Decimal
from pathlib import Path
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parent
REVIEW = ROOT / "review"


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
    purchases = rows(REVIEW / "Purchase_check.csv")
    codes = {p["JLC code"]: p for p in purchases}
    require(len(bom) == len(purchases) == len(codes) == 20, "part count")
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
    require(len(seen) == len(parts) == len(pos) == len(cpl) == 60, "placement count")
    by_ref = {p["Ref"]: p for p in pos}
    for row in cpl:
        ref = row["Designator"]
        p = by_ref.pop(ref)
        require(p["Side"] == row["Layer"].lower() == "top"
                and (p["Val"], p["Package"]) == parts[ref][:2]
                and Decimal(p["PosX"]) == Decimal(row["Mid X"].removesuffix("mm"))
                and Decimal(p["PosY"]) + 30 == Decimal(row["Mid Y"].removesuffix("mm"))
                and (Decimal(p["Rot"]) - Decimal(row["Rotation"])) % 360 == 0, ref)
    nets = {(n.get("ref"), int(n.get("pin"))): net.get("name")
            for net in sch.findall("nets/net") for n in net.findall("node")
            if n.get("ref") in {"J1", "J3", "J4", "J5", "J6", "D1", "BZ1", "U4", "R25"}}
    u4 = {int(n.get("pin")): (n.get("pinfunction"), n.get("pintype"))
          for n in sch.findall("nets/net/node[@ref='U4']")}
    expected = [("VDD", "power_in"), ("PA6", "output"), ("PA7", "input"), ("PA1", "input"),
                ("PA2", "input"), ("PA0", "bidirectional"), ("PA3", "output"), ("GND", "passive")]
    require(u4 == {i: (f"{name}_{i}", direction)
                   for i, (name, direction) in enumerate(expected, 1)}, "U4 pin functions and types")
    for ref, names in {
        "J1": "BAT MID GND", "J3": "USB GND SER UPDI", "J4": "VB KEY", "J6": "SHUT GND",
        "R25": "SER UPDI", "U4": "MCU TX MON KEY SAFE UPDI RUN GND",
        "D1": "LB OUT LG LR", "BZ1": "OUT BUZ",
        "J5": ("V33 OUT - OUT - GND - - GND RX SHUT SOUND BUTTON GND - - - - - GND "
               "- - - - GND - - - - GND - - - GND - RED OFF GREEN GND BLUE")
    }.items():
        for pin, name in enumerate(names.split(), 1):
            actual = nets.get((ref, pin), "")
            require(actual.startswith("unconnected-") if name == "-" else actual == "/" + name,
                    f"{ref} pin {pin} {actual}")
    print("20 parts, 60 placements and connector nets OK")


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

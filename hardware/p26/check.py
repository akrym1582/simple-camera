"""Offline P2.6 checks. Reuse the P2.5 net/placement and CAM comparisons."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import re
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parent
OLD = ROOT.parent / "revJ/Power"
spec = spec_from_file_location("previous", OLD / "check.py")
previous = module_from_spec(spec)
spec.loader.exec_module(previous)
previous.ROOT = ROOT
previous.REVIEW = ROOT / "review"
require = previous.require


def pads():
    # Read only the footprint blocks in this fixed KiCad 10 source format.
    text = (ROOT / "KiCad/KidsCam.kicad_pcb").read_text()
    blocks = {}
    for block in text.split('\n\t(footprint ')[1:]:
        ref = re.search(r'property "Reference" "([^"]+)"', block)[1]
        blocks[ref] = block.split('\n\t)')[0]
    require('(gr_text "P2.6"' in text and '(gr_text "P2.6  NO CHARGE"' in text
            and '(gr_text "P2.5' not in text and 'TPS61022' not in text, "wrong revision")
    for ref, expected in {
        "U2": "OK GND VB", "U4": "MCU TX MON KEY SAFE UPDI RUN GND",
        "U5": "GND MCU USB GND GND VB MCU unconnected-(U5-ST-Pad8)",
        "Q1": "GND VB FUSED", "Q2": "BK GND BUTTON", "Q3": "BO GND SAFE",
        "Q4": "BT GND RX", "Q5": "BRED GND LRK", "Q6": "BGREEN GND LGK",
        "Q7": "BBLUE GND LBK", "Q8": "BZ GND BUZ", "Q9": "BLOCK GND SAFE",
        "Q10": "BS GND STOP", "Q11": "STOP GND EN", "D1": "LB OUT LG LR",
        "BZ1": "OUT BUZ", "R1": "OUT FB", "R2": "FB GND", "L1": "VB SW",
    }.items():
        pins = re.findall(r'\(pad "(\d+)" smd.*?\(net "/?([^"]+)"', blocks[ref], re.S)
        require([(int(n), net) for n, net in pins] == list(enumerate(expected.split(), 1)), ref)
    u = blocks["U1"]
    require("(at 18 14 180)" in u and "TPS61023DRLR" in u, "wrong converter")
    require(re.findall(r'\(pad "(\d+)" smd.*?\(net "/(\w+)"', u, re.S) ==
            list(zip("123456", "FB EN VB GND SW OUT".split())), "U1 nets")
    for ref in "U1 U2 U4 U5 D1 BZ1".split() + [f"Q{i}" for i in range(1, 12)]:
        block = blocks[ref]
        angle = 180 if ref in {"U1", "Q1", "Q3", "Q11"} else 0
        first = re.search(r'\(pad "1" smd.*?\(at ([-.\d]+) ([-.\d]+)', block, re.S)
        x, y = map(float, first.groups())
        placement = re.search(r'\(at ([^)]+)', block)[1].split()
        require(int(placement[2] if len(placement) > 2 else 0) == angle, ref)
        require(x > 0 if ref == "BZ1" else x < 0 and y < 0, ref + " pin 1")
    holes = {re.search(r'\(at ([^)]+)', block)[1] for block in blocks.values()
             if block.startswith('"MountingHole_2.7mm_M2.5"')}
    require(holes == {f"{x} {y}" for x in (3.5, 61.5) for y in (3.5, 26.5)}, "holes")
    l1 = blocks["L1"]
    require(all(f"(at {x} 0)" in l1 for x in (-3.025, 3.025))
            and l1.count("(size 2.35 3.5)") == 2, "L1 lands")
    for filename in ("BOM.csv", "CPL.csv"):
        old, new = [previous.rows(base / "review" / filename) for base in (OLD, ROOT)]
        require([r for r in old if r not in new] == [r for r in old if r["Designator"] == "U1"]
                and [r for r in new if r not in old] == [r for r in new if r["Designator"] == "U1"],
                filename + " differences beyond U1")
    with ZipFile(ROOT / "review/Gerber.zip") as archive:
        drilled = archive.read("KidsCam-PTH.drl").decode().splitlines()
        require("T1C0.300" in drilled and "T2C1.000" in drilled, "PTH tools")
        for start, end, count in [("T1", "T2", 91), ("T2", "M30", 51)]:
            require(sum(s.startswith("X") for s in drilled[drilled.index(start):drilled.index(end)])
                    == count, "PTH count")
        edge = archive.read("KidsCam-Edge_Cuts.gm1")
        require(set(re.findall(rb'X(\d+)Y(\d+)D0[12]', edge)) ==
                {(x, y) for x in (b"0", b"65000000") for y in (b"0", b"30000000")}, "outline")
    print("P2.6 pin directions, holes, outline and L1 lands OK")


if __name__ == "__main__":
    pads()
    previous.main()

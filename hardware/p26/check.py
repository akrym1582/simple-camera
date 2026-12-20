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
        edge = archive.read("KidsCam-Edge_Cuts.gm1")
        require(set(re.findall(rb'X(\d+)Y(\d+)D0[12]', edge)) ==
                {(x, y) for x in (b"0", b"65000000") for y in (b"0", b"30000000")}, "outline")
    print("P2.6 pin directions, holes, outline and L1 lands OK")


if __name__ == "__main__":
    pads()
    previous.main()

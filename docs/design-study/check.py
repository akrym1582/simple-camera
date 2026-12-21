"""Run from any directory with Python 3. No device, network or CAD access."""
from itertools import combinations
from math import atan, degrees, dist
from pathlib import Path
from xml.etree import ElementTree as ET

here = Path(__file__).resolve().parent
note = (here / "README.md").read_text()


def check(ok, label):
    if not ok:
        raise ValueError(label)


# US cents. The resistor pack covers both cameras.
common = 2 * (1995 + 150) + 75
core = {"Pi W": 1905 + 2925 + 595, "Pi WH": 1980 + 2925 + 595,
        "Pro": 3299 + 1199, "Sense": 1399, "Sense AF": 1399 + 1199}
for model, unit in core.items():
    cost = unit * 2 + common
    row = f"| {model} | {unit/100:.2f} | {unit*2/100:.2f} | {cost/100:.2f} |"
    check(row in note, row)
    print(row)

# x from left when looking at the front, y from top, z from front.
# Each interval is a reserved volume, not a solid or a tolerance.
volumes = {
    "finder": ((28, 68), (2, 30), (2, 34)),
    "camera": ((36, 60), (39, 66), (2, 25)),
    "switch": ((69, 93), (2, 44), (6, 30)),
    "usb": ((38, 58), (66, 94), (10, 26)),
}
for name, box in volumes.items():
    if name != "usb":
        check(all(2 <= lo < hi <= limit-2 for (lo, hi), limit in zip(box, (100, 68, 36))), name)
for a, b in combinations(volumes, 2):
    gaps = [max(0, lo-v, u-hi) for (lo, hi), (u, v) in zip(volumes[a], volumes[b])]
    clearance = dist(gaps, [0]*3)
    print(a, b, f"{clearance:.1f} mm")
    if {a, b} == {"camera", "usb"}:
        check(volumes["camera"][1][1] == volumes["usb"][1][0], "USB interface")
    else:
        check(clearance > 0, "overlap or contact")

# Centered eye; sharp rectangular, zero-thickness apertures. No corner test.
for eye in (6, 12):
    angles = [2*degrees(atan(min(front/(36+eye), rear/eye)/2))
              for front, rear in [(36, 11), (24, 8)]]
    print("eye", eye, "mm", *(round(a, 1) for a in angles))

for name in ("outside.svg", "inside.svg"):
    check(f"]({name})" in note, name)
    svg = ET.parse(here / name)
    for element in svg.iter():
        check(element.tag.split("}")[-1] not in ("image", "script", "foreignObject"), name)
        check(not any("href" in k for k in element.attrib), name)
print("OK")

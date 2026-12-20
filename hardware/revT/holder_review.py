"""Compare Rev T STEP sections with BH-311-1A drawing 3111A-1099 (mm)."""
from pathlib import Path

import cadquery as cq


def check(parts):
    rear, door = parts[1:3]
    boxes = [s.BoundingBox() for s in parts[5:8]]
    centers = [b.center.x for b in boxes]
    pitch = centers[1] - centers[0]

    def near(actual, expected):
        assert abs(actual - expected) < .001, (actual, expected)

    near(pitch, 16.45)
    near(centers[2] - centers[1], pitch)
    for b in boxes:
        for actual, expected in zip((b.xlen, b.ylen, b.zlen), (15.7, 57.7, 15.2)):
            near(actual, expected)

    # Thin sections through the bay, away from slots and corner radii.
    def section(x, y, z, w, h, d):
        probe = cq.Workplane().box(w, h, d).translate((x, y, z)).val()
        return rear.intersect(probe)

    x = centers[1]
    left, right = sorted(section(x, 0, 8, 56, .1, .1).Solids(), key=lambda s: s.Center().x)
    width = right.BoundingBox().xmin - left.BoundingBox().xmax
    near(width, 49.8)
    lower, upper = sorted(section(x+8, 0, 8, .1, 66, .1).Solids(), key=lambda s: s.Center().y)
    length = upper.BoundingBox().ymin - lower.BoundingBox().ymax
    near(length, 60.6)
    depth = section(x, 0, 17, .1, .1, 5).BoundingBox().zmin
    near(depth, 16.8)
    pad = door.BoundingBox().zmax
    near(pad, 1.22)
    print(f"CAD only: bay {width:.2f} x {length:.2f} x {depth:.2f}, pitch {pitch:.2f}")
    print(f"End height budget before tolerances: {depth-pad:.2f} mm; loaded height UNKNOWN")

    # Width and length only. The drawing's 13.9 +/- 0.5 is for the empty holder.
    for w, l, shortage, overlap in [(16.9, 57, .9, .45), (17.4, 58, 2.4, .95)]:
        near(3*w - width, shortage)
        near(w - pitch, overlap)
        print(f"KNOWN BLOCKER: BH-311-1A 3 x {w} = {3*w:.2f}, short {3*w-width:.2f}, "
              f"adjacent overlap {w-pitch:.2f}, centered end gap {(length-l)/2:.2f} mm")

    # Probe only for matching floor slots, not for actual cable routing.
    for cx in centers:
        assert section(cx, 28.35, 17.5, 1, 1, 1).Volume() < .001
        near(section(cx, -28.35, 17.5, 1, 1, 1).Volume(), 1)
    print("KNOWN BLOCKER: slots only at +Y; opposite-end UL1007 AWG26 leads unverified")

    # Independent full-width fixture budget, not a modification to the shell.
    gap = .75
    side = .60
    print(f"Study only: pitch {17.4+gap:.2f}, width {3*17.4+2*gap+2*side:.2f} mm "
          "before manufacturing allowances")


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Run without -O")
    path = Path(__file__).resolve().parent / "CAD" / "KidsCamera_T.step"
    check(cq.importers.importStep(str(path)).solids().vals())

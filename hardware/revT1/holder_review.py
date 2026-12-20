"""T1 fixture assumptions, mm. Loaded height and wire bend are NOT ratings."""
from pathlib import Path
from math import sqrt
import cadquery as cq


def near(a, b):
    assert abs(a-b) < .001, (a, b)


def block(x, y, z, w, h, d):
    return cq.Workplane().box(w, h, d).translate((x, y, z)).val()


def lead(x, sign):
    # One assumed exit. Quarter turn from +/-Y toward +Z, then a short tail.
    y = 3.7 + sign*29
    curve = (cq.Workplane("YZ", origin=(x, y, 16))
             .moveTo(0, 0).threePointArc((sign*sqrt(8), 4-sqrt(8)), (sign*4, 4))
             .lineTo(sign*4, 9))
    return cq.Workplane("XZ", origin=(x, y, 16)).circle(.8).sweep(curve).val()


def check(parts):
    rear, door = parts[1:3]
    wires = []
    # +/-0.30 on each SLS surface is an assumed budget, not a supplier guarantee.
    for i, x in enumerate((-69.6, -50, -30.4)):
        holder = parts[5+i]
        b = holder.BoundingBox()
        near(b.center.x, x)
        near(b.xlen, 17.4)
        near(b.ylen, 58)
        near(b.zlen, 18)
        near(door.distance(holder), .65)
        near(rear.distance(holder), .5)
        # Continuous straight insertion/removal of an oversize gauge.
        # +0.30 per side in XY. Include 0.30 extra reach toward floor.
        assert rear.intersect(block(x, 3.7, -0.1, 18, 58.6, 39.8)).Volume() < .0001
        for sign in (-1, 1):
            wire = lead(x+5.5, sign)
            assert wire.isValid()
            wires.append(wire)
            # Conservative swept volume for the first bend during insertion.
            sweep = block(x+5.5, 3.7+sign*31.4, 2.5, 2.2, 5.4, 45)
            assert rear.intersect(sweep).Volume() < .0001
            for j, part in enumerate(parts):
                assert abs(wire.intersect(part).Volume()) < .0001, (i, sign, j)
        print("T1 seated and straight sweep clear", x)
    # Measure rear wall, lane pitch and floor from actual STEP sections.
    walls = sorted(rear.intersect(block(-50, 3.7, 10, 63, .1, .1)).Solids(),
                   key=lambda s: s.Center().x)
    assert len(walls) == 4
    for wall, thickness in zip(walls, (1.8, 1.2, 1.2, 1.8)):
        near(wall.BoundingBox().xlen, thickness)
    for left, right in zip(walls, walls[1:]):
        near(right.BoundingBox().xmin - left.BoundingBox().xmax, 18.4)
    near(rear.intersect(block(-50, 3.7, 21, .1, .1, 5)).BoundingBox().zlen, 1.8)
    near(door.BoundingBox().zmax, .85)
    bundle = cq.Compound.makeCompound(wires)
    for angle, dy in [(8, -i*.25) for i in range(12, 0, -1)]+[(i*.5, 0) for i in range(16, -1, -1)]:
        lid = door.rotate((0,39,0), (1,39,0), angle).translate((0,dy,0))
        assert abs(bundle.intersect(lid).Volume()) < .0001
    print("T1 wire bends vs 20 parts and 29 lid poses clear; assumed lead geometry only")
    return bundle


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Run without -O")
    path = Path(__file__).resolve().parent / "CAD" / "KidsCamera_T1.step"
    bundle = check(cq.importers.importStep(str(path)).solids().vals())
    cq.exporters.export(bundle, "LeadStudy.step")

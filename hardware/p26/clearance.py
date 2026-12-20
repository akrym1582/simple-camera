"""Check bounded component envelopes against the original M assembly (mm)."""
from pathlib import Path
import cadquery as cq

if not __debug__:
    raise RuntimeError("Run without -O")
model = Path(__file__).resolve().parents[1] / "revM/CAD/KidsCamera_M.step"
parts = cq.importers.importStep(str(model)).solids().vals()
assert len(parts) == 20
rear, pcb, pi = parts[1], parts[8], parts[3]
for body, z in [(pcb, 23.1), (pi, 27.2)]:
    assert abs(body.BoundingBox().zmax - z) < .001
for i, spacer in enumerate(parts[16:20]):
    box = spacer.BoundingBox()
    assert abs(box.zmin - 14.6) < .001 and abs(box.zmax - 25.6) < .001
    x, y = box.center.x, box.center.y
    assert abs(abs(x - 15) - 29) < .001 and abs(abs(y + 21.5) - 11.5) < .001
    for body in (pi, pcb, spacer):
        assert body.intersect(cq.Solid.makeCylinder(1.34, 16, (x, y, 12))).Volume() < .0001

# CPL origin lower left. Ignore the board solid (contains nominal packages)
# and replace LED/buzzer proxies individually. No solder or assembly tolerance.
blocks = []
for ref, u, v, w, h, depth, proxy in [
    ("L1", 11.6, 16, 7.5, 6.8, 3, None), ("U1", 18, 16, 1.7, 1.7, .6, None),
    ("D1", 48, 27.8, 3.7, 3, 2, 11), ("BZ1", 52, 13.8, 9.9, 9.9, 5.5, 12)
]:
    # Board local y down = 30 - v. Component face at Z=13.
    x, y = 47.5 - u, v - 36.5
    block = cq.Workplane().box(w, h, depth).translate((x, y, 13-depth/2)).val()
    if proxy is not None:
        center = parts[proxy].BoundingBox().center
        assert abs(center.x-x) < .001 and abs(center.y-y) < .001
    for i, other in enumerate(parts + blocks):
        if i not in (8, proxy):
            assert block.intersect(other).Volume() < .0001, (ref, i)
    blocks.append(block)
    print(ref, "rear clearance mm", round(block.distance(rear), 3))
print("LED to lens mm", round(blocks[2].distance(parts[15]), 3))

# Reconstruct the original J3 connector space, including four pin holes.
plug = cq.Workplane().box(10.6, 2.8, 32).translate((11.49, -8.15, -5.56))
for i in range(4):
    plug = plug.cut(cq.Workplane().box(.85, .85, 6.5).translate((14.3-2.54*i, -8.15, 7.61)))
overlap = plug.val().intersect(rear).Volume()
assert abs(overlap - 56.392) < .001
assert all(plug.val().intersect(shape).Volume() < .0001
           for shape in parts + blocks if shape is not rear)
print("FORBIDDEN: closed rear with service plug mm3", round(overlap, 3))

# Normal state has no service lead. Probe the four exposed ends on the STEP,
# then bound a separate WR-PHD header using independent worst dimensions.
for i in range(4):
    assert pcb.isInside((14.3-2.54*i, -8.15, 4.46))
for label, width, thickness, height in [
    ("CAD", 10.16, 2.54, 8.55),
    ("61300411121 nominal", 10.16, 2.54, 11.54-3),
    ("61300411121 bound", 10.51, 2.69, 11.74-2.80)
]:
    # Solid bounding prism from the component face back toward the hatch.
    envelope = cq.Workplane().box(width, thickness, height).translate(
        (11.49, -8.15, 13-height/2)).val()
    for shape in [rear, parts[2], *blocks]:
        assert envelope.intersect(shape).Volume() < .0001
    print("Unplugged J3", label, "rear clearance mm", round(envelope.distance(rear), 3))

"""Non-production clearance study. Outputs go to a new directory outside the originals."""
from pathlib import Path
import sys
import cadquery as cq

root = Path(__file__).resolve().parents[1]
out = Path(sys.argv[1])
out.mkdir(exist_ok=False)
front = cq.importers.importStep(str(root/'Check/FrontA2.step')).val()
rear = cq.importers.importStep(str(root/'CAD/RearA3.step')).val()
parts = cq.importers.importStep(str(root/'Check/KidsCamera_L3_Keep.step')).solids().vals()


def check(condition, label):
    if not condition:
        raise ValueError(label)


def overlap(shape, a=front):
    return [round(s.intersect(shape).Volume(), 4) for s in (a, rear)]


# Board proxies in the archived assembly. Never use its old battery holders.
for i, name in [(3, 'Pro'), (4, 'MIS5001'), (8, 'power')]:
    check(overlap(parts[i]) == [0, 0], name)
    for axis in range(3):
        for d in [-.3, .3]:
            shift = tuple(d if a == axis else 0 for a in range(3))
            print(name, shift, overlap(parts[i].translate(shift)))

# Centre of the RJ45 proxy. Plug dimensions and latch motion are assumptions.
def tube(width, height):
    return cq.Workplane().box(20, width, height).translate((65, -37.89, 12.4))


plug = tube(16, 14).val()
print("Original plug overlap mm3", overlap(plug))
check(overlap(plug)[0] > 0, 'original geometry changed')
cut = tube(20, 17).edges('|X').fillet(1.5).val()
trial = front.cut(cut)
check(trial.isValid() and len(trial.Solids()) == 1, 'front')
path = out / 'StudyOnly-LAN.step'
cq.exporters.export(trial, str(path))
trial = cq.importers.importStep(str(path)).val()
check(trial.isValid() and len(trial.Solids()) == 1, 'STEP')
for i in (3, 4, 8):
    check(overlap(parts[i], trial) == [0, 0], i)
for y in (-.3, 0, .3):
    for z in (-.3, 0, .3):
        check(overlap(plug.translate((0, y, z)), trial) == [0, 0], (y, z))
print('Trial plug clear at nine offsets. Removed mm3', front.Volume()-trial.Volume())
print('HOLD: real jack, latch, case strength, SD and FFC not verified')

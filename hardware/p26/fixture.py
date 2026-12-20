"""Isolated unpowered section of Rev M. No export to manufacturing formats."""
from pathlib import Path
from tempfile import TemporaryDirectory
import cadquery as cq

if not __debug__:
    raise RuntimeError("Run without -O")
cad = Path(__file__).resolve().parents[1] / "revM/CAD"
rear = cq.importers.importStep(str(cad / "Rear.step")).val()


def box(x, y, width, thickness, start, end):
    return cq.Solid.makeBox(width, thickness, end-start,
                            (x-width/2, y-thickness/2, start))


original = rear.intersect(box(-44, 0, 37.6, 63.6, -1, 24))
trial = original
sweeps = []
# X increases to the left seen from the hatch. Keep 15.72 between cell axes.
# Refill old slots only in the end walls, then cut three narrower channels.
for sign, x, width, tab, offset, length, tips in [
    (1, -44, 23.01, 3.99, 4.50, 18.49, (-37, -51)),
    (-1, -51.86, 11.20, 3, 5, 18.34, (-51.86,)),
    (-1, -36.14, 11.20, 3, 5, 18.34, (-36.14,))
]:
    y = sign * 28.725
    depth = 8.2 + 11.99 - offset
    # Existing wall starts at |Y|=26.85. Do not encroach on the cell pocket.
    trial = trial.fuse(box(x, sign*28.15, 30 if sign == 1 else 14, 2.6, 0, 14.55))
    trial = trial.cut(box(x, y, width+1, 1.15, -1, depth))
    trial = trial.cut(box(x, y, 5.1, 1.5, 14, 19))
    sweeps.extend([box(x, sign*29.05, width, .50, -2, depth),
                   box(x, sign*29.05, tab, .50, -2, depth+length-11.99)])
    for tip in tips:
        # Gauge only. The spring and rivet profiles require actual samples.
        trial = trial.cut(box(tip, sign*27, 10, 3, -1, depth))
        sweeps.append(box(tip, sign*23.55, 9.14, 11.50, -2, 8.2+4.57))
    print("X", x, "slot", width+1, "seat", round(depth, 2),
          "gap to original lid", round(depth-11.99-1.25, 2))

trial = trial.clean()
with TemporaryDirectory() as tmp:
    file = str(Path(tmp) / "empty-jig.step")
    cq.exporters.export(trial, file)
    restored = cq.importers.importStep(file).val()
    assert restored.isValid() and len(restored.Solids()) == 1
    assert abs(restored.Volume()-trial.Volume()) < .001
    for i, sweep in enumerate(sweeps):
        assert restored.intersect(sweep).Volume() < .00001, i
    for x, sign, depth in [(-44, 1, 15.69), (-51.86, -1, 15.19), (-36.14, -1, 15.19)]:
        for side in (-1, 1):
            probe = (x+side*3.5, sign*29.05)
            assert not restored.isInside((*probe, depth-.01))
            assert restored.isInside((*probe, depth+.01))
    print("temporary STEP, 10 sweeps, volume delta mm3",
          round(restored.Volume()-original.Volume(), 3))
    print("HOLD: pitch mismatch, open-lid retention, insulation and spring force")

"""Validate the shipped geometry first. Regenerate only in a scratch tree."""
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import cadquery as cq
import vtk

ROOT = Path(__file__).resolve().parent


def require(ok, detail):
    if not ok:
        raise ValueError(detail)


def step(path):
    shape = cq.importers.importStep(str(path))
    require(len(shape.solids().vals()) == 1 and shape.val().isValid(), path)
    return shape.val()


def dims(s):
    b = s.BoundingBox()
    return b.xlen, b.ylen, b.zlen


def probe(s, xyz, sizes, target=0):
    box = cq.Workplane("XY").box(*sizes).translate(xyz).val()
    v = box.intersect(s).Volume()
    require(abs(v - target) < 0.0001, (xyz, sizes, target, v))


def measure():
    rear, door, lock = [step(ROOT / "CAD" / (p + "A3.step")) for p in ("Rear", "Door", "Lock")]
    for a, b in [(rear, door), (rear, lock), (lock, door)]:
        require(a.intersect(b).Volume() < 0.0001, "closed assembly")
    # The source skips the old LED/buzzer proxies (indices 11..13).
    parts = cq.importers.importStep(str(ROOT / "Check/KidsCamera_L3_Keep.step")).solids().vals()
    require(len(parts) == 18, "reference assembly")
    for i in (11, 12, 13):
        for shape in (rear, door, lock):
            require(shape.intersect(parts[i]).Volume() < .0001, ("proxy", i))
    # At mid-height, a 1 mm² probe traverses the pocket and both side walls.
    probe(rear, (-52, 0, 10), (56, 1, 1), 56 - 53.8)
    probe(rear, (-52, 0, 10), (1, 63, 1), 63 - 61.4)
    for x in (-69.8, -52, -34.2):
        probe(rear, (x, 0, 9.6), (17.4, 58, 14.4))
        for sign in (-1, 1):
            y = 29.15 * sign
            for dx in (-3.1, 3.1):
                probe(rear, (x + dx, y, 19), (5, 1, 1), 5 - 4.15)
                probe(rear, (x + dx, y, 13.4), (3, 1, 15))
            probe(rear, (x, y, 19), (3, 1, 1), 2.05)
        # Section above the foot of the ring, across both sides of the opening.
        probe(lock, (x, -25.125, 8.7), (13, .8, .01), (11.7 - 6.7) * .008)
        opening = cq.Workplane("XZ").circle(3.34).extrude(1).translate((x, -24.6, 8.7)).val()
        require(opening.intersect(lock).Volume() < .0001, ("ring", x))
        probe(lock, (x, -25.125, 13), (1, 2, 1), .85)
    print("53.8 x 61.4, three holder boxes, 12 channels, six webs and three ring sections OK")


def front():
    shape = step(ROOT / "Check/FrontA2.step")
    reader = vtk.vtkSTLReader()
    reader.SetFileName(str(ROOT / "Order/FrontA2.stl"))
    reader.Update()
    bounds = reader.GetOutput().GetBounds()
    mesh = [bounds[i+1] - bounds[i] for i in (0, 2, 4)]
    mass = vtk.vtkMassProperties()
    mass.SetInputConnection(reader.GetOutputPort())
    mass.Update()
    print("FrontA2 STEP/STL", dims(shape), mesh, shape.Volume(), mass.GetVolume())
    require(all(abs(a-b) < .05 for a, b in zip(dims(shape), mesh))
            and abs(mass.GetVolume()/shape.Volume() - 1) < .001, "front")


def main():
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        for folder in ("Check", "CAD"):
            shutil.copytree(ROOT / folder, work / folder)
        meshes = list((ROOT / "Order").glob("*.stl")) + [ROOT / "CAD/LockA3.stl"]
        for mesh in meshes:
            shutil.copy(mesh, work / "CAD")

        def run(name):
            shutil.copy(ROOT / name, work)
            out = subprocess.check_output([sys.executable, "-I", name], cwd=work, text=True)
            print(out)
            return out

        result = run("check.py")
        require("HIT" not in result and result.count("boundary/nonmanifold 0") == 5
                and result.strip().endswith("complete"), "distributed assembly")
        measure()
        front()
        run("design.py")
        run("runner.py")
        for mesh in meshes:
            if mesh.stem == "FrontA2":
                continue
            require(mesh.read_bytes() == (work / "CAD" / mesh.name).read_bytes(), mesh)
            name = mesh.with_suffix(".step").name
            a, b = [step(p / "CAD" / name) for p in (ROOT, work)]
            for s in (a, b):
                require(s.isValid(), name)
            require(abs(a.Volume()-b.Volume()) < .001 and abs(a.Area()-b.Area()) < .001
                    and all(abs(x-y) < .0001 for x, y in zip(dims(a), dims(b))), name)
        print("4 regenerated A3 STEP metrics and STL bytes OK")


if __name__ == "__main__":
    main()

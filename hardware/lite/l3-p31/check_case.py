"""Regenerate only in scratch. Check distributed L3 STEP and meshes, not real parts."""
from pathlib import Path
from tempfile import TemporaryDirectory
import subprocess
import sys

import cadquery as cq

CAD = Path(__file__).resolve().parent / "CAD"


def solids(path):
    parts = cq.importers.importStep(str(path)).solids().vals()
    assert parts and all(p.isValid() for p in parts)
    return parts


def metrics(part):
    b = part.BoundingBox()
    return (part.Volume(), part.Area(), *part.Center().toTuple(),
            b.xmin, b.ymin, b.zmin, b.xmax, b.ymax, b.zmax)


def check_bay(parts):
    rear = parts[1]

    def probe(x, y, z, width):
        box = cq.Workplane().box(width, 1, 1).translate((x, y, z)).val()
        return rear.intersect(box)

    walls = sorted(probe(-52, 0, 10, 56).Solids(), key=lambda p: p.Center().x)
    left, right = walls
    width = right.BoundingBox().xmin - left.BoundingBox().xmax
    assert abs(width - 49.8) < .001
    centers = [p.Center().x for p in parts[5:8]]
    for i, x in enumerate(centers):
        assert abs(parts[5+i].BoundingBox().xlen - 15.7) < .001
        assert probe(x, 28.35, 17.5, 1).Volume() < .001
        assert abs(probe(x, -28.35, 17.5, 1).Volume() - 1) < .001
    for pitch in (centers[1]-centers[0], centers[2]-centers[1]):
        assert abs(pitch - 16.45) < .001
    for w in (16.9, 17.4):
        print(f"BLOCKED: BH-311-1A width {w}, short {3*w-width:.2f} mm, "
              f"adjacent overlap {w-pitch:.2f} mm")
    print("Only +Y slots. Opposite-end leads and loaded height unverified.")


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Run without -O")
    with TemporaryDirectory() as tmp:
        work = Path(tmp)
        for p in CAD.glob("*.py"):
            (work / p.name).write_bytes(p.read_bytes())
        subprocess.run([sys.executable, "-I", "design.py"], cwd=work, check=True)
        for ext in ("stl", "step"):
            originals = sorted(CAD.glob("*." + ext))
            assert len(originals) == len(list(work.glob("*." + ext))) == 6
            for source in originals:
                target = work / source.name
                if ext == "stl":
                    assert source.read_bytes() == target.read_bytes(), source
                else:
                    for a, b in zip(solids(source), solids(target), strict=True):
                        assert max(abs(x-y) for x,y in zip(metrics(a), metrics(b))) < .00001, source
                    target.write_bytes(source.read_bytes())
        for script in ("validate.py", "lid_path.py"):
            subprocess.run([sys.executable, "-I", script], cwd=work, check=True)
        print((work / "checks.txt").read_text())
        check_bay(solids(CAD / "KidsCamera_L3_Keep.step"))

"""Offline Rev T1 review. Run the original scripts only in a temporary directory."""
import hashlib
import itertools
import shutil
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

import cadquery as cq
import holder_review

ROOT = Path(__file__).resolve().parent
CAD = ROOT / "CAD"


def read(path):
    solids = cq.importers.importStep(str(path)).solids().vals()
    assert solids and all(s.isValid() for s in solids), path
    return solids


def signature(s):
    b = s.BoundingBox()
    return (s.Volume(), s.Area(), *s.Center().toTuple(),
            b.xmin, b.ymin, b.zmin, b.xmax, b.ymax, b.zmax)


def run(folder, script):
    subprocess.run([sys.executable, "-I", script], cwd=folder, check=True)


def review():
    if not __debug__:
        raise RuntimeError("Run without -O")
    with TemporaryDirectory() as tmp:
        work = Path(tmp) / "CAD"
        work.mkdir()
        for script in ("camera.py", "validate.py", "hardware.py", "measure.py",
                       "lid_path.py", "paths.py", "separate.py"):
            shutil.copyfile(CAD / script, work / script)
        run(work, "camera.py")
        for line in (ROOT / "SHA256SUMS").read_text().splitlines():
            digest, name = line.split()
            assert hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == digest, name
        for name in ("Front", "Rear", "Door", "Frame", "Runner", "Gauge", "FitTest"):
            source = (CAD / f"{name}.stl" if name in ("Gauge", "FitTest")
                      else ROOT / "Print" / f"T1_{name}.stl")
            assert source.read_bytes() == (work / f"{name}.stl").read_bytes(), name
        # STEP timestamps, assembly UUID and presentation order can vary.
        for generated in sorted(work.glob("*.step")):
            source = CAD / generated.name
            for a, b in zip(read(source), read(generated), strict=True):
                assert all(abs(x-y) < 1e-5 for x, y in zip(signature(a), signature(b))), source
            shutil.copyfile(source, generated)
        assert len(list(work.glob("*.step"))) == 8
        # Re-open the distributed STEP files with the byte-matched meshes.
        run(work, "validate.py")
        print((work / "checks.txt").read_text())
        run(work, "hardware.py")
        for script in ("measure.py", "lid_path.py", "paths.py", "separate.py"):
            run(work, script)
        for name in ("Power", "Shutter", "Holder", "Keeper"):
            path = Path("Separate") / f"{name}.stl"
            assert (ROOT / path).read_bytes() == (work.parent / path).read_bytes(), name

    parts = read(CAD / "KidsCamera_T1.step")
    assert len(parts) == 20
    wires = holder_review.check(parts)
    for wire, exported in zip(wires.Solids(), read(CAD / "LeadStudy.step"), strict=True):
        assert all(abs(x-y) < 1e-5 for x, y in zip(signature(wire), signature(exported)))
    worst = max(abs(a.intersect(b).Volume()) for a, b in itertools.combinations(parts, 2))
    print("190 pairs, max overlap (mm³)", worst)
    assert worst < .001
    # Indices follow camera.py assembly order. PlugSpace is outside the 20 parts.
    for i, j, mm in [(1, 8, .32), (1, 13, .42), (3, 4, 2.638),
                     (5, 6, 2.2), (6, 7, 2.2),
                     *((1, k, .50) for k in (5, 6, 7)),
                     *((2, k, .65) for k in (5, 6, 7))]:
        gap = parts[i].distance(parts[j])
        print("gap (mm)", i, j, round(gap, 4))
        assert abs(gap - mm) < .001
    plug, = read(CAD / "PlugSpace.step")
    overlaps = [abs(plug.intersect(s).Volume()) for s in parts]
    print("KNOWN BLOCKER: plug vs rear (mm³)", overlaps[1])
    assert abs(overlaps[1] - 59.36) < .001
    assert all(v < .001 for i, v in enumerate(overlaps) if i != 1)
    print("Rev T1 data checks complete. Not cleared for manufacture.")


if __name__ == "__main__":
    review()

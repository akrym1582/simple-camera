"""Compare the Rev K/L front sections in exported STL coordinates (mm)."""
import hashlib
import importlib.util
from math import dist
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

import vtk

ROOT = Path(__file__).resolve().parent
K = ROOT.parent / "revK"
spec = importlib.util.spec_from_file_location("rev_k", K / "verify.py")
shared = importlib.util.module_from_spec(spec)
spec.loader.exec_module(shared)


def sections(path, grooved):
    reader = vtk.vtkSTLReader()
    reader.SetFileName(str(path))
    reader.Update()
    mesh = reader.GetOutput()
    locator = vtk.vtkOBBTree()
    locator.SetDataSet(mesh)
    locator.BuildLocator()

    def hits(start, end):
        points = vtk.vtkPoints()
        locator.IntersectWithLine(start, end, points, None)
        return sorted((points.GetPoint(i) for i in range(points.GetNumberOfPoints())),
                      key=lambda p: dist(start, p))

    # Same transverse line in both versions. The old groove adds two crossings.
    front = hits((10.120498, -18, .216667), (10.120498, -22, .216667))
    assert len(front) == (3 if grooved else 1)
    assert abs(front[-1][1] + 20.57027) < .001
    if grooved:
        assert abs(dist(*front[-2:]) - .57478) < .001
    # A local chord at the sloping rear lip, not a minimum wall guarantee.
    lip = hits((-2.583453, -33.083216, 37), (-2.583453, -33.083216, 34))
    assert len(lip) == 2 and abs(dist(*lip) - .77373) < .001
    print(path.name, "front Y", [round(p[1], 5) for p in front],
          "lip Z", [round(p[2], 5) for p in lip], "chord mm", round(dist(*lip), 5))


def main():
    if not __debug__:
        sys.exit("Run without -O")
    files = sorted((ROOT / "Print").glob("*/*.stl"))
    assert len(files) == 7
    assert (ROOT / "SHA256SUMS").read_text().splitlines() == [
        f"{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.relative_to(ROOT).as_posix()}" for p in files]
    front = Path("Print/01_MJF_PA12")
    old, new = K / front / "K_Front.stl", ROOT / front / "L_Front.stl"
    sections(old, True)
    sections(new, False)
    for path, expected in [(old, 63.628), (new, 63.712)]:
        value = shared.volume(path)
        print(path.name, "cm³", value)
        assert abs(value - expected) < .001

    with TemporaryDirectory() as tmp:
        orig, regen = Path(tmp) / "original", Path(tmp) / "regen"
        orig.mkdir()
        regen.mkdir()
        for script in (ROOT / "CAD").glob("*.py"):
            shutil.copy(script, regen)
        shutil.copy(ROOT / "CAD/validate.py", orig)
        shutil.copy(ROOT / "CAD/KidsCamera_L.step", orig)
        for path in files:
            if path != new:
                assert path.read_bytes() == (K / path.relative_to(ROOT)).read_bytes(), path.name
            shutil.copy(path, orig / path.name.removeprefix("K_").removeprefix("L_"))
        shared.interfaces(orig, "KidsCamera_L.step")
        env = os.environ.copy()
        env.pop("PREVIEW", None)
        for path in [orig / "validate.py", regen / "camera.py", regen / "validate.py"]:
            subprocess.run([sys.executable, path], cwd=path.parent, check=True, env=env)
        for path in [*orig.glob("*.stl"), orig / "checks.txt"]:
            assert path.read_bytes() == (regen / path.name).read_bytes(), path.name
        print((orig / "checks.txt").read_text())


if __name__ == "__main__":
    main()

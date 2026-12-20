"""Verify Rev K in temporary directories without changing the archived models."""
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

import cadquery as cq
import vtk

ROOT = Path(__file__).resolve().parent
J = ROOT.parent / "revJ"


def volume(path):
    reader = vtk.vtkSTLReader()
    reader.SetFileName(str(path))
    stats = vtk.vtkMassProperties()
    stats.SetInputConnection(reader.GetOutputPort())
    stats.Update()
    assert stats.GetVolume() > 0
    return stats.GetVolume() / 1000  # mm³ → cm³


def interfaces(work, assembly="KidsCamera_K.step"):
    # Assembly order follows CAD/camera.py. All dimensions are in mm.
    solids = cq.importers.importStep(str(work / assembly)).solids().vals()
    rear, pi, cradle, board, led, lens = [solids[i] for i in (1, 3, 5, 8, 11, 15)]
    with ZipFile(J / "Power/review/Gerber.zip") as z:
        drill = z.read("KidsCam-NPTH.drl").decode().splitlines()
    assert "T1C2.700" in drill
    holes = [tuple(map(float, line[1:].split("Y"))) for line in drill if line.startswith("X")]
    assert sorted(holes) == [(x, y) for x in (3.5, 61.5) for y in (3.5, 26.5)]
    for x, y in holes:
        # Excellon uses a bottom-left origin. Board faces the back of the case.
        a, b = 47.5 - x, y - 36.5
        spacer, = [p for p in solids[16:] if abs(p.Center().x-a) < .001 and abs(p.Center().y-b) < .001]
        bounds = spacer.BoundingBox()
        assert abs(bounds.zmin - 14.6) < .001 and abs(bounds.zlen - 11) < .001
        probe = cq.Solid.makeCylinder(1.34, 15, (a, b, 12.9))
        for part in (board, spacer, pi):
            assert probe.intersect(part).Volume() < .001
    assert abs(led.BoundingBox().zmin - lens.BoundingBox().zmax - 1) < .001
    for dx, dy in [(0, 0), (3, 0), (-3, 0), (0, 3), (0, -3)]:
        probe = cq.Solid.makeCylinder(.94, 8, (-4.5+dx, -22.7+dy, -1))
        assert probe.intersect(rear).Volume() < .001
    # Straight insertion envelope only, without springs, wires, fingers or door.
    for x in (-53.8, -34.2):
        probe = cq.Solid.makeBox(14.5, 50.5, 17, (x-7.25, -25.25, -2))
        for part in (rear, cradle, solids[13], solids[14]):
            assert probe.intersect(part).Volume() < .001
    print("Mounts, LED gap, sound holes and nominal cell openings OK")


def main():
    if not __debug__:
        sys.exit("Run without -O")
    with TemporaryDirectory() as tmp:
        orig, regen = [Path(tmp) / name for name in ("original", "regen")]
        orig.mkdir()
        regen.mkdir()
        for script in (ROOT / "CAD").glob("*.py"):
            shutil.copy(script, regen)
        shutil.copy(ROOT / "CAD/validate.py", orig)
        shutil.copy(ROOT / "CAD/KidsCamera_K.step", orig)
        files = sorted((ROOT / "Print").glob("*/*.stl"))
        assert len(files) == 7
        assert (ROOT / "SHA256SUMS").read_text().splitlines() == [
            f"{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.relative_to(ROOT).as_posix()}" for p in files]
        for path in files:
            shutil.copy(path, orig / path.name.removeprefix("K_"))
        names = ["Front", "Rear", "Door", "Cradle"]
        j, k = [sum(volume(base / (n + ".stl")) for n in names) for base in (J / "Print", orig)]
        print(f"STL cm³ J={j:.4f}, K={k:.4f}, reduction={100*(1-k/j):.1f}%", flush=True)
        interfaces(orig)
        env = os.environ.copy()
        env.pop("PREVIEW", None)
        for path in [orig / "validate.py", regen / "camera.py", regen / "validate.py"]:
            subprocess.run([sys.executable, path], cwd=path.parent, check=True, env=env)
        for path in [*orig.glob("*.stl"), orig / "checks.txt"]:
            assert path.read_bytes() == (regen / path.name).read_bytes(), path.name
        print((orig / "checks.txt").read_text())


if __name__ == "__main__":
    main()

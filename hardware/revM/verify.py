"""Offline checks of the supplied Rev M geometry, not contact qualification."""
import hashlib
import importlib.util
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

import cadquery as cq

ROOT = Path(__file__).resolve().parent
L = ROOT.parent / "revL"
spec = importlib.util.spec_from_file_location("rev_l", L / "verify.py")
previous = importlib.util.module_from_spec(spec)
spec.loader.exec_module(previous)


def check_assembly(work):
    parts = cq.importers.importStep(str(work / "KidsCamera_M.step")).solids().vals()
    assert len(parts) == 20
    rear, lid, dual, negative, positive = [parts[i] for i in (1, 2, 5, 13, 14)]
    standalone = cq.importers.importStep(str(work / "Rear.step")).val()
    assert abs(standalone.Volume() - rear.Volume()) < .001
    # Viewed from the rear, +X points to the viewer's left. Probe inside
    # each nominal spring cylinder and each short positive contact.
    left, right = -36.14, -51.86
    for part, x, sign, spring in [(dual, left, 1, True), (dual, right, 1, False),
                                  (positive, left, -1, False), (negative, right, -1, True)]:
        assert part.isInside((x, sign * 28, 8.2))
        assert part.isInside((x, sign * 25, 8.2)) == spring
        assert lid.isInside((x, sign * 28.25, 1.2))
    for part, x, sign, width in [(dual, -44, 1, 28.5), (negative, right, -1, 12.7),
                                 (positive, left, -1, 12.7)]:
        assert abs(part.BoundingBox().xlen - width) < .001
        assert part.isInside((x, sign * 29.045, 20.8))
        assert abs(part.BoundingBox().zmin - lid.BoundingBox().zmax - .60) < .001
    assert abs(parts[11].BoundingBox().zmin - parts[15].BoundingBox().zmax - 1) < .001
    for dx, dy in [(0, 0), (3, 0), (-3, 0), (0, 3), (0, -3)]:
        hole = cq.Solid.makeCylinder(.94, 8, (-4.5+dx, -22.7+dy, -1))
        assert hole.intersect(rear).Volume() < .001
    print("Nominal geometry only. HOLD: contact drawings differ from CAD.")


def main():
    if not __debug__:
        sys.exit("Run without -O")
    files = sorted((ROOT / "Print").glob("*/*.stl"))
    assert len(files) == 6
    assert (ROOT / "SHA256SUMS").read_text().splitlines() == [
        f"{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.relative_to(ROOT).as_posix()}" for p in files]
    for name in ("Print/01_MJF_PA12/L_Front.stl", "Print/02_SLA_Transparent8001/K_Lens.stl"):
        assert (ROOT / name).read_bytes() == (L / name).read_bytes()
    previous.sections(ROOT / "Print/01_MJF_PA12/L_Front.stl", False)
    with TemporaryDirectory() as tmp:
        orig, regen = Path(tmp) / "original", Path(tmp) / "regen"
        orig.mkdir()
        regen.mkdir()
        for path in (ROOT / "CAD").glob("*"):
            shutil.copy(path, orig)
            if path.suffix == ".py":
                shutil.copy(path, regen)
        for path in files:
            shutil.copy(path, orig / path.name.split("_")[-1])
        env = os.environ.copy()
        env.pop("PREVIEW", None)
        for directory in (orig, regen):
            def run(script):
                subprocess.run([sys.executable, script], cwd=directory, check=True, env=env)
            if directory == regen:
                run("camera.py")
            check_assembly(directory)
            run("validate.py")
            run("check_insertion.py")
        for path in [*orig.glob("*.stl"), orig / "checks.txt"]:
            assert path.read_bytes() == (regen / path.name).read_bytes(), path.name
        print((orig / "checks.txt").read_text())


if __name__ == "__main__":
    main()

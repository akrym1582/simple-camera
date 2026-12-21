"""Rebuild all three manufacturing sets in a disposable copy of E8."""
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile
import csv
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
SOURCE = ROOT / "P31"


def layers(path):
    with ZipFile(path) as z:
        names = z.namelist()
        assert len(set(names)) == len(names) == 12
        assert all(Path(n).name == n and n.startswith("KidsCam-") for n in names)
        assert sum(i.file_size for i in z.infolist()) < 5_000_000
        return {n: z.read(n) for n in names}


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Run without -O")
    with TemporaryDirectory() as tmp:
        work = Path(tmp)
        shutil.copy(SOURCE / "variants.py", work)
        base = SOURCE / "Quote/E8"
        common = layers(base / "Gerber.zip")
        shutil.copytree(base, work / "Quote/E8")
        subprocess.run([sys.executable, "-I", "variants.py"], cwd=work, check=True)
        with (ROOT / "Manual.csv").open(encoding="utf-8-sig") as f:
            manual = list(csv.DictReader(f))
        for version in ("E5", "E6", "E8"):
            src = SOURCE / "Quote" / version
            generated = work / "Quote" / version
            for name in ("BOM.csv", "CPL.csv"):
                assert (src / name).read_bytes() == (generated / name).read_bytes(), src
            files = layers(src / "Gerber.zip")
            assert files == layers(generated / "Gerber.zip"), src
            changed = {n for n in files if files[n] != common[n]}
            assert changed == (set() if version == "E8" else {"KidsCam-F_Paste.gtp"})
            with (src / "CPL.csv").open() as f:
                placed = {row["Designator"] for row in csv.DictReader(f)}
            for row in manual:
                assert (row["Ref"] not in placed) == (version in row["Applies to"].split("/"))
        print("Distributed CSV and all 36 archive members match regenerated E8/E6/E5 sets.")

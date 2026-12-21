"""Offline regression only. Never connect hardware."""
import csv
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

SOURCE = Path(__file__).resolve().parent / "Board/Sim"


def main():
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        for path in [*SOURCE.glob("*.py"), SOURCE / "parts.json"]:
            shutil.copy(path, work)
        # Original drivers call 'python' for the ngspice worker.
        (work / "python").symlink_to(sys.executable)
        env = dict(os.environ, PATH=tmp + os.pathsep + os.environ["PATH"])
        for script, log, output, count in [("test.py", "log", "tests.csv", 31),
                                            ("short.py", "leadlog", "leads.csv", 15)]:
            subprocess.run([sys.executable, script], cwd=work, check=True, env=env)
            messages = (work / log).read_text().lower()
            if any(x in messages for x in ("error", "aborted", "timestep too small")):
                raise RuntimeError(log)
            path = work / output
            rows = list(csv.DictReader(path.read_text().splitlines()))
            if len(rows) != count or path.read_bytes() != (SOURCE / output).read_bytes():
                raise ValueError(f"{output} differs from reference")
            print(output, count, "cases match")
        for pair in [("0", "APOS"), ("BNEG", "BPOS"), ("CNEG", "BAT")]:
            row = next(r for r in rows if (r["from"], r["to"]) == pair)
            if abs(float(row["fault_A"]) - 1.2 / .13) > .00001 or any(
                    float(row[k]) for k in ("F1_A", "F2_A", "F3_A")):
                raise ValueError(row)
            print("UNPROTECTED", pair, row["fault_A"], "A (model)")


if __name__ == "__main__":
    main()

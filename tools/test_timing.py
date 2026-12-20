import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

HERE = Path(__file__).parent
SAMPLE = HERE / "fixtures/synthetic.csv"


def run(path):
    return subprocess.run([sys.executable, HERE / "timing.py", path],
                          capture_output=True, text=True, timeout=5)


class Timing(unittest.TestCase):
    def test_sample(self):
        result = run(SAMPLE)
        self.assertEqual(result.returncode, 0)
        bright, dim = json.loads(result.stdout)
        self.assertEqual(bright["first_saved_ms"], dict(
            attempts=4, failures=2, failure_rate=0.5, median_ms=320, p95_ms=340))
        self.assertEqual(bright["first_frame_ms"]["median_ms"], 120)
        self.assertEqual(bright["ap_ready_ms"]["failure_rate"], 0.25)
        self.assertIsNone(dim["ap_ready_ms"]["median_ms"])
        self.assertIsNone(dim["ap_ready_ms"]["p95_ms"])
        self.assertEqual(dim["ap_ready_ms"]["failure_rate"], 1)
        self.assertEqual(dim["first_saved_ms"]["failures"], 0)

    def test_nearest_rank_and_invalid(self):
        header = SAMPLE.read_text().splitlines()[0] + "\n"
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "runs.csv"
            path.write_text(header + "".join(
                f"synthetic,mock,dim,{i},{i},,,\n" for i in range(1, 21)))
            metric = json.loads(run(path).stdout)[0]["first_frame_ms"]
            self.assertEqual((metric["median_ms"], metric["p95_ms"]), (10.5, 19))
            for data in ("", "a,b,c,1,20,10,,", "a,b,c,1,,10,,", "a,b,c,1,-1,,,",
                         "a,b,c,1,,,,\na,b,c,1,,,,", "a,b,c,1,NaN,,,"):
                path.write_text(header + data)
                self.assertNotEqual(run(path).returncode, 0)


if __name__ == "__main__":
    unittest.main()

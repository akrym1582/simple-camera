import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image

with tempfile.TemporaryDirectory() as folder:
    path = Path(folder) / "bars.jpg"
    cmd = [sys.argv[1], path]
    subprocess.run(cmd, check=True)
    with Image.open(path) as image:
        image.load()
        assert image.format == "JPEG" and image.size == (4608, 2592)
        for i, color in enumerate(("000", "001", "010", "011", "100", "101", "110", "111")):
            for y in (0, 1250, 2591):
                pixel = image.getpixel((288 + 576 * i, y))
                assert all(abs(a - 255 * int(b)) <= 5 for a, b in zip(pixel, color)), pixel
    path.write_bytes(b"existing")
    assert subprocess.run(cmd).returncode == 1
    assert path.read_bytes() == b"existing"

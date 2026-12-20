import os
import signal
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image

normal, injected = sys.argv[1:]


def run(folder, fault=None, expected=0):
    cmd = [injected if fault else normal, "--auto", folder]
    result = subprocess.run(cmd, capture_output=True, timeout=20,
                            env=dict(os.environ, KIDSCAM_TEST_FAULT=fault or "", LC_ALL="C"))
    assert result.returncode == expected, (fault, result)
    if expected:
        assert not result.stdout, result
    return result.stderr


def photo(folder, number):
    return folder / f"IMG_{number:08}.jpg"


def verify(path):
    with Image.open(path) as image:
        image.load()
        assert image.format == "JPEG" and image.size == (4608, 2592)


with tempfile.TemporaryDirectory() as tmp:
    folder = Path(tmp)
    # Each invocation starts a fresh process with no in-memory numbering state.
    ids = set()
    for number in range(1, 101):
        run(folder)
        path = photo(folder, number)
        verify(path)
        identifier = os.getxattr(path, "user.kidscam.id")
        assert len(identifier) == 16 and identifier not in ids
        ids.add(identifier)
        # Simulate a clock moving backwards without setting the host clock.
        timestamp = 2_000_000_000 - number * 86400
        os.utime(path, (timestamp, timestamp))
    assert photo(folder, 100).stat().st_mtime < photo(folder, 1).stat().st_mtime
    assert len(list(folder.iterdir())) == 100
    previous = {p: (p.stat().st_ino, p.stat().st_mtime_ns) for p in folder.iterdir()}
    for fault, message in [("space", b"No space left"), ("write-error", b"Input/output"),
                           ("random-error", b"photo ID randomness"), ("file-sync", b"fsync JPEG")]:
        assert message in run(folder, fault, 1)
        assert set(folder.iterdir()) == previous.keys()
    assert {os.getxattr(p, "user.kidscam.id") for p in previous} == ids
    run(folder, "interrupt", 70)
    orphan, = set(folder.iterdir()) - previous.keys()
    assert orphan.name.endswith(".tmp") and orphan.stat().st_size == 1024
    assert not photo(folder, 101).exists()
    run(folder)
    verify(photo(folder, 101))
    assert orphan.stat().st_size == 1024

    error = run(folder, "dir-sync", 3)
    assert b"do not retry" in error and b"IMG_00000102.jpg" in error
    verify(photo(folder, 102))
    run(folder, "after-rename", 74)
    verify(photo(folder, 103))
    run(folder)
    verify(photo(folder, 104))
    assert not photo(folder, 105).exists()
    for path, identity in previous.items():
        assert (path.stat().st_ino, path.stat().st_mtime_ns) == identity

with tempfile.TemporaryDirectory() as tmp:
    folder = Path(tmp)
    photo(folder, 20).write_bytes(b"corrupt")
    (folder / "IMG_99999999.jpg.tmp").write_bytes(b"ignore")
    # Pause at rename, after the first writer has already chosen number 21.
    writer = subprocess.Popen([injected, "--auto", folder],
                              env=dict(os.environ, KIDSCAM_TEST_FAULT="race"))
    try:
        _, status = os.waitpid(writer.pid, os.WUNTRACED)
        assert os.WIFSTOPPED(status), status
        run(folder)
        verify(photo(folder, 21))
        winner = photo(folder, 21).stat().st_ino
        writer.send_signal(signal.SIGCONT)
        assert writer.wait(timeout=20) == 0
        assert photo(folder, 21).stat().st_ino == winner
        verify(photo(folder, 22))
        assert photo(folder, 20).read_bytes() == b"corrupt"
    finally:
        if writer.poll() is None:
            writer.kill()
            writer.wait()
    photo(folder, 99999999).write_bytes(b"last")
    assert b"exhausted" in run(folder, expected=1)
    assert photo(folder, 99999999).read_bytes() == b"last"
    assert not list(folder.glob(".kidscam-*"))

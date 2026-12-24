"""Synthetic process startup, three presses and gallery-free return to preview."""
import hashlib
import shlex
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from test import fixture


def trial(app, k):
    with tempfile.TemporaryDirectory() as tmp:
        raw = Path(tmp, "bar.nv12")
        raw.write_bytes(fixture())
        start = time.perf_counter_ns()
        with subprocess.Popen(app + ["run", tmp, str(raw), k],
                              stdin=subprocess.PIPE, stdout=subprocess.PIPE) as p:
            def event(ms, key, screen=True):
                p.stdin.write(f"{ms} {key} 0\n".encode())
                p.stdin.flush()
                if screen:
                    if len(p.stdout.read(320*240*2)) != 320*240*2:
                        raise RuntimeError("missing display")
                    return time.perf_counter_ns()
            ready = event(0, 0)
            result = [(ready-start)/1e6]
            for i in range(3):
                t = 1100*i
                event(t+50, 1, False)
                begin = time.perf_counter_ns()
                shown = event(t+100, 0)
                again = event(t+1100, 0)
                result.extend([(shown-begin)/1e6, (again-shown)/1e6])
            p.stdin.write(b"3400 0 1\n")
            p.stdin.close()
            if p.wait(timeout=10):
                raise RuntimeError("session failed")
        shots = sorted(Path(tmp).glob("*.JPG"))
        hashes = {hashlib.sha256(f.read_bytes()).hexdigest() for f in shots}
        if len(shots) != 3 or len(hashes) != 1:
            raise RuntimeError("bad capture")
        return result, hashes.pop()


if __name__ == "__main__":
    apps = [shlex.split(a) for a in sys.argv[1:]] or [["build/camera"]]
    for k in ("0", "-0.10"):
        samples = [[] for _ in apps]
        hashes = set()
        for i in range(6):
            for j in (range(len(apps)) if i % 2 else reversed(range(len(apps)))):
                times, sha = trial(apps[j], k)
                hashes.add(sha)
                if i:
                    samples[j].append(times)
        if len(hashes) != 1:
            raise RuntimeError("output changed")
        print("k", k, "median ms: ready, (release to review, resume) x3", hashes.pop())
        for j, rows in enumerate(samples):
            print(j, *[round(statistics.median(column), 2) for column in zip(*rows)], flush=True)

    # 起動時の RAM 自己試験だけも独立測定。ブートローダーや Linux 起動を含まない。
    boot = [[] for _ in apps]
    for i in range(6):
        for j in (range(len(apps)) if i % 2 else reversed(range(len(apps)))):
            with tempfile.TemporaryDirectory(dir="/dev/shm") as tmp:
                start = time.perf_counter_ns()
                subprocess.run(apps[j]+["ram-check",tmp,"internal"],
                               check=True, stdout=subprocess.DEVNULL)
                elapsed = (time.perf_counter_ns()-start)/1e6
                if i:
                    boot[j].append(elapsed)
    print("ram-check ms", *[round(statistics.median(row), 2) for row in boot])

"""Summarize one row per cold boot. No hardware access or third-party packages."""
import argparse
import csv
import json
from collections import defaultdict
from pathlib import Path
from statistics import median

GROUP = ("build", "hardware", "light")
EVENTS = ("first_frame_ms", "ready_ms", "first_saved_ms", "ap_ready_ms")


def stats(values):
    valid = sorted(v for v in values if v is not None)
    failures = len(values) - len(valid)
    return {
        "attempts": len(values),
        "failures": failures,
        "failure_rate": failures / len(values),
        "median_ms": median(valid) if valid else None,
        "p95_ms": valid[(95 * len(valid) - 1) // 100] if valid else None,
    }


def summarize(stream):
    rows = csv.reader(stream, strict=True)
    if next(rows, []) != [*GROUP, "run", *EVENTS]:
        raise ValueError("Unexpected header")
    groups = defaultdict(list)
    seen = set()
    for row in rows:
        if len(row) != 8 or not all(value.strip() for value in row[:4]):
            raise ValueError("Incomplete record")
        key = tuple(row[:4])
        if key in seen:
            raise ValueError("Duplicate run")
        seen.add(key)
        times = []
        for field in row[4:]:
            if field and not (field.isascii() and field.isdecimal()):
                raise ValueError("Expected nonnegative milliseconds")
            times.append(int(field) if field else None)
        # AP startup is independent of the three sequential camera milestones.
        for before, after in zip(times[:2], times[1:3]):
            if after is not None and (before is None or after < before):
                raise ValueError("Invalid event sequence")
        groups[key[:3]].append(times)
    if not groups:
        raise ValueError("No attempts")
    return [
        {**dict(zip(GROUP, group)), **dict(zip(EVENTS, map(stats, zip(*runs))))}
        for group, runs in sorted(groups.items())
    ]


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("csv", type=Path)
    args = parser.parse_args()
    try:
        with args.csv.open(encoding="utf-8", newline="") as stream:
            print(json.dumps(summarize(stream), indent=2))
    except (OSError, ValueError, csv.Error):
        parser.error("Cannot read timing CSV or invalid record")

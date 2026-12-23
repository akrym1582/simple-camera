"""Fit the camera's one-parameter inverse map from registered pixel pairs."""
import csv
import math
import sys


def fit(rows):
    cx, cy = 1151.5, 647.5
    samples = []
    quadrants = set()
    radii = []
    for x, y, u, v in rows:
        if not (0 <= x <= 2303 and 0 <= u <= 2303 and 0 <= y <= 1295 and 0 <= v <= 1295):
            raise ValueError("outside native frame")
        dx, dy = x-cx, y-cy
        r = (dx*dx + dy*dy)/(cx*cx + cy*cy)
        radii.append(r)
        if r > .5:
            quadrants.add((dx > 0, dy > 0))
        samples.extend(((dx, u-x, r), (dy, v-y, r)))
    if len(radii) < 12 or len(quadrants) < 4 or min(radii) > .1:
        raise ValueError("need center and outer points in all quadrants")
    # k>0 では端を切らないための縮尺も含め、t=k/(1+k) として線形化する。
    candidates = []
    for offset in (0, 1):
        pairs = [(d*(r-offset), error) for d, error, r in samples]
        t = sum(a*b for a,b in pairs)/sum(a*a for a,b in pairs)
        if (offset and not 0 <= t < 1) or (not offset and t > 0):
            continue
        k = t/(1-t) if offset else t
        rms = math.sqrt(sum((a*t-b)**2 for a,b in pairs)/len(radii))
        candidates.append((rms,k))
    if not candidates:
        raise ValueError("inconsistent correspondence")
    rms,k = min(candidates)
    if abs(k) > .2 or rms > 2:
        raise ValueError("outside model range or residual > 2 pixels")
    return k,rms


if __name__ == "__main__":
    with open(sys.argv[1], newline="") as f:
        k,rms = fit(tuple(map(float,row)) for row in csv.reader(f))
    print(f"k={k:.9f} RMS_px={rms:.3f}")

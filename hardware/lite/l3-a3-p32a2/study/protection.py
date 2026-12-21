"""Screening only: constant power plus series resistance, no fuse time model."""
from math import sqrt

r = 0.016  # nominal cold ohms per supplemental 0451004.MRL
for cell, internal in [(1.2, .08), (1.0, .18)]:
    fault = cell / (internal + .05 + r)
    print(f"{cell} V, single-cell fault {fault:.3f} A")
    for load in (.35, .8, 1.2):
        # P = I (V - I R). The lower current root represents the normal branch.
        v, loss = 3 * cell, 3 * (internal + .02 + r)
        delta = v*v - 4*loss*4.96*load/.85
        if delta < 0:
            print(load, "A output: no DC solution")
            continue
        i = (v - sqrt(delta))/(2*loss)
        print(f"{load} A output: {i:.3f} A input, {v-loss*i:.3f} V at converter, "
              f"extra {3*r*i:.3f} V, {3*r*i*i:.3f} W")

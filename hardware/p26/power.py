"""Sensitivity examples only. No measured loads or power control."""
for fb, high, low in [(.580, .99, 1.01), (.595, 1, 1), (.610, 1.01, .99)]:
    print("PWM V", round(fb * (1 + 220*high/(30*low)), 4))

print("Vin V, Iout A, efficiency, L uH, Iavg A, ripple pp A, valley A, peak A, loss W")
for vin, load, efficiency, inductance in [
    (2.4, .8, .85, 1), (2.2, .8, .85, 1), (2, 1.2, .80, .7), (1.8, 1.2, .80, .7)
]:
    # Ideal boost duty for ripple, efficiency-adjusted mean. Fixed 1 MHz.
    out = 5 * load
    mean = out / (vin * efficiency)
    ripple = vin * (1 - vin/5) / inductance
    print(vin, load, efficiency, inductance,
          *(round(v, 3) for v in (mean, ripple, mean-ripple/2,
                                  mean+ripple/2, out/efficiency-out)))

# Hypothetical 5 V ±5% screening band. Not a Pi rating.
print("R1 kOhm, tol %, PWM min/nom/max V, low/high margin mV, PFM typical V")
for r, tol in [(220, .01), (220, .001), (222, .001), (225, .001)]:
    ratio = r/30
    lo = .580 * (1 + ratio*(1-tol)/(1+tol))
    hi = .610 * (1 + ratio*(1+tol)/(1-tol))
    print(r, tol*100, round(lo, 4), round(.595*(1+ratio), 4), round(hi, 4),
          round((lo-4.75)*1000, 1), round((5.25-hi)*1000, 1), round(.601*(1+ratio), 4))
    # Low side: 50 mV drop, 20 mV ripple amplitude, 50 mV undershoot.
    # High side: assume no load drop, 20 mV ripple and 50 mV overshoot.
    print("illustrative endpoint V", round(lo-.12, 4), round(hi+.07, 4))

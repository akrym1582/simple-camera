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

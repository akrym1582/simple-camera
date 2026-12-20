"""Rev M desktop sizing exercise. No device or electrical operations."""
from math import isclose

# A viewer's right = forward cross up. Axes are those of CAD/camera.py.
def cross(a,b):
    return tuple(a[i-2]*b[i-1]-a[i-1]*b[i-2] for i in range(3))

assert cross((0,0,1),(0,1,0)) == cross((0,1,0),(0,0,-1)) == (-1,0,0)
# Left/right are seen through the open hatch with the finder above.
lower=('+','-')
for part, upper in [('5210',('+','-')), ('5211',('-','+'))]:
    ok=all(a!=b for a,b in zip(upper,lower))
    print(part,'orientation only:',ok)
    assert ok == (part=='5211')
for part,width,slot,offset,overall,tab in [('5211',23.01,29.3,4.50,18.49,3.99),
                                        ('5201',11.20,13.5,5,18.34,3.0),
                                        ('5223',11.20,13.5,5,18.34,3.0)]:
    z=14.55-11.99+offset
    print(part, 'slot minus plate, tab passage minus tab, axis Z, axis error, lug exit, lid gap:',
          *(round(v,3) for v in (slot-width,5.1-tab,z,z-8.2,14.55-11.99+overall-17.7,14.55-11.99-1.25)))
assert isclose((15.72-14)/2,.86)
# 5211 and 5223 dimensions are BOTH taken from the outer backs of the plates.
# Y = ±29.30 assumes each rests against the far side of its nominal slot.
gap=2*29.30
cell=50.50
compression=10.52+cell+1.45-gap
print('Left nominal compression estimate',round(compression,2))
print('Left spring dimension tolerance alone', [round(compression+d,2) for d in (-.81,.81)])
print('Right compression unresolved without dual positive button height.')

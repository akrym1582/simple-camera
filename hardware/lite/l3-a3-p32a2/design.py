"""KidsCamera L3-Keep / MIS5001 A concept fit study. mm, +Z optical axis."""
import cadquery as cq,itertools,os
from pathlib import Path
os.chdir(Path(__file__).parent)
def box(x,y,z,w,h,d,r=0):
 a=cq.Workplane('XY').box(w,h,d).translate((x,y,z+d/2))
 return a.edges('|Z').fillet(r) if r else a
def c(x,y,z,r,h):
 return cq.Workplane('XY').circle(r).extrude(h).translate((x,y,z))
def bore(x,y,z,r,h):
 return cq.Workplane('XZ').circle(r).extrude(h).translate((x,y,z))
def grid(x,y,a,b):
 return list(itertools.product([x-a/2,x+a/2],[y-b/2,y+b/2]))
def drill(s,pts,z,r,d):
 for x,y in pts:s=s.cut(c(x,y,z,r,d))
 return s
from pathlib import Path
os.chdir(Path(__file__).parent)
def get(n):return cq.importers.importStep('Check/'+n+'.step')
BX=-52.
cells=[BX-17.8,BX,BX+17.8]
b=get('Rear')
# Enlarge existing rack, preserve screw and door hooks.
b=b.union(box(BX,0,1.75,57.6,65,16.55,1.8)).cut(box(BX,0,-2,53.8,61.4,18.8))
# restore door nut slot and screw clearance
def nut(x,y,z,h):return cq.Workplane('XY').polygon(6,6.05*2/3**.5).extrude(h).rotate((0,0,0),(0,0,1),30).translate((x,y,z))
b=b.cut(nut(BX,-35.7,3.9,3.1).rotate((BX,-35.7,0),(BX,-35.7,1),30)).cut(box(BX+4,-35.7,3.9,8,6,3.1)).cut(c(BX,-35.7,-1,1.75,11))
# Insulated passages for each lead; accommodate alternate lead exit ends
for x in cells:
 for sign in [-1,1]:
  for dx in (-3.1,3.1):
   X=x+dx; Y=sign*29.15
   b=b.union(box(X,Y,18.05,6.95,7.2,3.35,1.3))
   b=b.cut(box(X,Y,16.4,4.15,4.8,6,1.15))
   # Wire pass at end walls. Both colors remain separated by a central rib
   b=b.cut(box(X,sign*29.48,5.4,4.15,4.1,12.1,.62))
b=b.cut(box(-21.15,30,15.9,6.4,11,9))
# Door: preserve upper pressure pads, widen pitch
lid=get('Door').cut(box(BX,0,0,55,61,3))
for x in cells:lid=lid.union(box(x,28.25,-.2,11,1.65,1.42,.5))
# Fixed crossbar. x tangential, positive battery button faces -Y
arm=box(BX,-27.4,.38,48.5,5.5,1.45,.5)
for x in cells:
 ring=bore(x,-24.7,8.7,5.85,.85).cut(bore(x,-24.5,8.7,3.35,1.3))
 ring=ring.union(box(x,-25.125,1.52,7.1,.85,3.18))
 arm=arm.union(ring)
for x in (BX-17.8,BX+17.8):
 y=-36.4
 b=b.union(c(x,y,1.7,4.7,11.3))
 # pocket for stepped tab
 b=b.cut(box(x,-35.6,-1,10.3,12.8,6.15,.85))
 b=b.cut(c(x,y,4.9,1.77,10)).cut(nut(x,y,10.15,4))
 arm=arm.union(box(x,-32.6,.38,9.35,9.25,1.45,.55)).union(box(x,-35.95,.38,9.35,10.3,4.77,.55))
 arm=arm.cut(c(x,y,-1,3.35,4.35)).cut(c(x,y,3,1.74,4))
# bracket and door at rest, nominal dummy cell and holder
for key,a in [('RearA3',b),('DoorA3',lid),('LockA3',arm)]:
 print(key,len(a.solids().vals()),a.val().isValid(),a.val().Volume(),flush=True)
 cq.exporters.export(a,'CAD/'+key+'.step')
 cq.exporters.export(a.translate((0,0,-a.val().BoundingBox().zmin)),'CAD/'+key+'.stl',tolerance=.025)
for key,a,o in [('lid/rear',lid,b),('arm/rear',arm,b),('arm/lid',arm,lid)]:
 print(key,a.val().intersect(o.val()).Volume(),flush=True)

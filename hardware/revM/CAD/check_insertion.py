"""Run with CadQuery 2.7.0. Continuous swept envelopes, not a force simulation."""
import cadquery as cq
import os
from pathlib import Path
os.chdir(Path(__file__).parent)
rear=cq.importers.importStep("Rear.step").val()
def sweep(x,y,w,t,z):
 return cq.Workplane("XY").box(w,t,z+2).translate((x,y,(z-2)/2)).val()
for name,x,d,w in [('5210',-44,1,28.50),('5201',-51.86,-1,12.70),('5223',-36.14,-1,12.70)]:
 items=[sweep(x,d*29.045,w,.51,14.55),sweep(x,d*29.045,3.18,.51,20.90)]
 for u,spring in ([(-51.86,False),(-36.14,True)] if name=='5210' else [(x,name=='5201')]):
  depth=12.70 if spring else 1.78
  items.append(sweep(u,d*(29.30-depth/2),9.14 if spring else 4.2,depth,8.2+(4.57 if spring else 2.1)))
 for item in items:
  v=rear.intersect(item).Volume()
  print(name,'swept interference mm^3',round(v,7))
  assert v<1e-5

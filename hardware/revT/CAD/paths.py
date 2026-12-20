# Conservative swept boxes and cylinders in case coordinates, mm.
import os,cadquery as cq
from pathlib import Path
os.chdir(Path(__file__).parent)
f=cq.importers.importStep('Front.step').val()
def box(x,y,z,w,h,d):return cq.Workplane().box(w,h,d).translate((x,y,z+d/2)).val()
for x in (-52,39.15):
 for name,y,w,h,z in [('wing',48.8,20.8,2.4,27.5),('body',52,13.8,4.6,27.5),('switch',52.7,6,4.3,27),('pins',49,7.3,4,24)]:
  vol=f.intersect(box(x,y,-6,w,h,z+6)).Volume()
  print(x,name,vol,flush=True);assert vol<.0001
 for name,y,r in [('flange',56.8,7.6 if x<0 else 6.15),('cap',61.6,6 if x<0 else 4.25)]:
  a=cq.Workplane('XZ').circle(r).extrude(y-33).translate((x,y,22.5)).val()
  vol=f.intersect(a).Volume()
  print(x,name,vol,flush=True);assert vol<.0001

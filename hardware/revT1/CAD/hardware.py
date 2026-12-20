import cadquery as cq,os
from pathlib import Path
os.chdir(Path(__file__).parent)
items=cq.importers.importStep('KidsCamera_T1.step').solids().vals()
for x,y,z,nz in [(-76.8,52.5,0,6.15),(53.9,52.5,0,6.15),(-50,-35.7,-2.5,4.0)]:
 def cyl(r,z,h):return cq.Workplane().circle(r).extrude(h).translate((x,y,z))
 screw=cyl(1.5,z,10).union(cyl(2.75,z-2,2))
 nut=cq.Workplane().polygon(6,5.5*2/3**.5).extrude(2.4).rotate((0,0,0),(0,0,1),30 if y>0 else 60).translate((x,y,nz))
 for o in [screw.val(),nut.val()]:
  for i,a in enumerate(items):
   v=o.intersect(a).Volume()
   assert v<.0001,(x,y,i,v)
 for k in range(17):
  o=nut.val().translate((0,-k*.6,0) if y>0 else (k*.6,0,0))
  assert o.intersect(items[int(y<0)]).Volume()<.0001
 print(x,y,'M3 nominal clear, nut insertion checked at 17 positions')

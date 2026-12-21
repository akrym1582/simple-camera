"""Discrete engagement sweep, mm, pivot around top of battery door."""
import cadquery as cq,os
from pathlib import Path
os.chdir(Path(__file__).parent)
a=cq.importers.importStep('KidsCamera_L3_Keep.step').solids().vals()
lid=a[2]
# Contact tips, cells and rear plate. Stock positions listed in checks.txt
for angle,dy in [(8,-i*.25) for i in range(12,0,-1)]+[(i*.5,0) for i in range(16,-1,-1)]:
 s=lid.rotate((0,39,0),(1,39,0),angle).translate((0,dy,0))
 for i in [1,5,6,7]:
  v=s.intersect(a[i]).Volume()
  assert v<.0001,(angle,dy,i,v)
 print(angle,dy,'clear')

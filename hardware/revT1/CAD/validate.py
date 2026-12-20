import os
from pathlib import Path
os.chdir(Path(__file__).parent)
import cadquery as cq, vtk, glob, itertools
a=cq.importers.importStep('KidsCamera_T1.step')
sol=a.solids().vals()
assert len(sol)==20 and all(s.isValid() for s in sol)
with open("checks.txt","w") as f:
 for i,s in enumerate(sol):
  if os.getenv("PREVIEW"):cq.exporters.export(s,f"part{i}.stl")
  print(i,[round(k,2) for k in s.Center().toTuple()],file=f)
 for s,t in itertools.combinations(sol,2):assert s.intersect(t).Volume()<.001
 print('STEP reimport: 20 valid solids, 190 pairs below 0.001 mm^3 overlap.',file=f)
 for p in [s+".stl" for s in ("Front","Rear","Door","Gauge","FitTest","Frame","Runner")]:
  r=vtk.vtkSTLReader();r.SetFileName(p);r.Update()
  e=vtk.vtkFeatureEdges();e.SetInputConnection(r.GetOutputPort());e.FeatureEdgesOff();e.ManifoldEdgesOff();e.Update()
  n=e.GetOutput().GetNumberOfCells()
  print(p, 'boundary/nonmanifold edges:',n,file=f);assert n==0
# Sight clearance through the printed front and back at the design eye point.
from math import atan,degrees
with open('checks.txt','a') as f:
 for part in ['Front','Rear']:
  reader=vtk.vtkSTLReader();reader.SetFileName(part+".stl");reader.Update() 
  reader.SetFileName(part+'.stl');reader.Update()
  tree=vtk.vtkOBBTree();tree.SetDataSet(reader.GetOutput());tree.BuildLocator()
  count=0
  for a in range(-28,29):
   for b in range(-16,17):
    pts=vtk.vtkPoints()
    start,end=(5,37.5,-6),(5+a*47/46,37.5+b*47/46,41)
    if part=="Rear":start,end=[(x,y,z+4.6) for x,y,z in (start,end)]
    if part=="Front":start,end=[(x,-y,40-z) for x,y,z in (start,end)]
    tree.IntersectWithLine(start,end,pts,None)
    assert not pts.GetNumberOfPoints(),(part,a,b)
    count+=1
  print(part,count,'clear rays from pupil through 56 x 32 mm field at front',file=f)
 print('Ideal full angle, degrees',*[round(2*degrees(atan(v/92)),2) for v in [59,34]],file=f)

import vtk,os
from pathlib import Path
os.chdir(Path(__file__).parent)
for n in ['Front','Rear','Door','Frame','Runner']:
 r=vtk.vtkSTLReader();r.SetFileName(n+'.stl');r.Update()
 m=vtk.vtkMassProperties();m.SetInputData(r.GetOutput());m.Update()
 assert abs(m.GetVolume()-m.GetVolumeProjected())<0.1
 print(n,m.GetVolume()/1000,r.GetOutput().GetBounds())
 tree=vtk.vtkOBBTree(); tree.SetDataSet(r.GetOutput());tree.BuildLocator()
 for a,b in {'Front':[((0,25,-1),(0,25,10)),((50,0,15),(62,0,15)),((45,-44,15),(62,-61,15))],'Rear':[((20,10,-1),(20,10,7)),((-50,3.7,22),(-50,3.7,28))],'Door':[((-52,14,-1),(-52,14,6)),((-52,0,-1),(-52,0,6))]}.get(n,[]):
  p=vtk.vtkPoints();tree.IntersectWithLine(a,b,p,None)
  assert p.GetNumberOfPoints() >= 2 and p.GetNumberOfPoints() % 2 == 0, (n,a,b)
  print(a,b, [round(vtk.vtkMath.Distance2BetweenPoints(p.GetPoint(i),p.GetPoint(i+1))**0.5,3) for i in range(0,p.GetNumberOfPoints()-1,2)])

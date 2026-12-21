import cadquery as cq, itertools,glob,vtk
from pathlib import Path
import os
os.chdir(Path(__file__).parent)
def step(p):return cq.importers.importStep(p+'.step').val()
front=step('Check/FrontA2')
b,lid,arm=[step('CAD/'+p+'A3') for p in ['Rear','Door','Lock']]
parts=cq.importers.importStep('Check/KidsCamera_L3_Keep.step').solids().vals()
def check(name,f,g):
 a=f.BoundingBox();b=g.BoundingBox()
 if a.xmin>b.xmax or a.xmax<b.xmin or a.ymin>b.ymax or a.ymax<b.ymin or a.zmin>b.zmax or a.zmax<b.zmin:return
 v=f.intersect(g).Volume()
 if v>.0001:print('HIT',name,v,flush=True)
for p in glob.glob('CAD/*.stl'):
 r=vtk.vtkSTLReader();r.SetFileName(p);r.Update()
 e=vtk.vtkFeatureEdges();e.SetInputConnection(r.GetOutputPort());e.FeatureEdgesOff();e.ManifoldEdgesOff();e.Update()
 print(p,'boundary/nonmanifold',e.GetOutput().GetNumberOfCells(),flush=True)
def box(x,y,z,w,h,d):return cq.Workplane('XY').box(w,h,d).translate((x,y,z+d/2)).val()
def cyl(x,y,z,r,h):return cq.Workplane('XZ').circle(r).extrude(h).translate((x,y,z)).val()
holders=[]
for x in [-69.8,-52,-34.2]:
 holders.append(box(x,0,2.4,17.4,58,14.4).cut(box(x,0,2,14.7,51.3,13.9)))
 for w in [holders[-1],cyl(x,24.85,8.7,7.25,49.5),cyl(x,-24.65,8.7,2.75,1)]:
  for n,s in [('lock',arm),('door',lid),('rear',b)]:check((x,n),w,s)
for n,a in [('rear',b),('lock',arm),('door',lid)]:
 for i in [0,3,4,8,9,10,14,15,16,17]:
  check((n,i),a,front if not i else parts[i])
for x in [-69.8,-34.2]:
 screw=cq.Workplane('XY').circle(2.97).extrude(2.35).translate((x,-36.4,1)).union(cq.Workplane('XY').circle(1.5).extrude(10).translate((x,-36.4,3.35))).val()
 for n,s in [('lock',arm),('lid',lid),('body',b)]:check(('m3',n),screw,s)
for ang,dy in [(8,-i*.5) for i in range(6,0,-1)]+[(i,0) for i in range(8,-1,-1)]:
 s=lid.rotate((0,39,0),(1,39,0),ang).translate((0,dy,0))
 for i,a in enumerate([arm,b]+holders):check((ang,dy,i),s,a)
print('complete')

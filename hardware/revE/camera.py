"""KidsCamera E. CadQuery 2.7.0; mm; +Z scene, +Y up. See plan for limits."""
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
W,H,D=128,102,40
BX=-40
CX,CY=10,5.5
P=grid(15,-21.5,58,23);K=grid(CX,CY+6.25,21,12.5)
T=grid(0,8,110,90)
f=box(0,8,3,W,H,37,10).edges('>Z').fillet(2.6).cut(box(0,8,1,123,97,36,7.5))
b=box(0,8,0,W,H,3,10).edges('<Z').fillet(1.1)
for x,y in T:
 f=f.union(c(x,y,3,3.8,35)).cut(c(x,y,2,1.2,10))
 b=b.cut(c(x,y,-1,1.65,5))
# AA bay and cable exit
b=b.cut(box(BX,0,-1,35,61,6,2))
lid=box(BX,0,-2.5,40,74,2.5,4).edges('<Z').fillet(.7)
for x,y in T:lid=lid.cut(c(x,y,-3,4.2,5))
for y in (-33.5,33.5):
 b=b.union(c(BX,y,2.8,3.3,7)).cut(c(BX,y,-1,1.04,10))
 lid=lid.cut(c(BX,y,-3,1.45,4))
bay=box(BX,0,2.95,38,64,17.55,3).cut(box(BX,0,1,35,61,18,1.5))
bay=bay.cut(box(-22,-15,9,6,8,6,1))
b=b.union(bay)
# Enclosed sight. Rear lip radius 1 mm, front flare aligned to pupil at z=-6.
FX,FY=5,37.5
def funnel(delta):
 def section(z):
  w=14+(z-3)*45/37+delta
  h=10+(z-3)*24/37+delta
  return box(FX,FY,z,w,h,1,2+delta/2).faces('<Z').wires().val()
 return cq.Workplane().newObject([cq.Solid.makeLoft([section(z) for z in ([3.25,37.6] if delta else [2,41])],True)])
f=f.union(funnel(4)).cut(funnel(0))
b=b.cut(box(FX,FY,-1,14,10,6,2))
b=b.edges(cq.selectors.BoxSelector((-3,31,-.05),(13,44,.05))).fillet(1)
for x in [-48,-43,-38,-33]:
 f=f.union(box(x,-4,39.6,2.8,43,2.1,1.35).edges('>Z').fillet(.8))
f=f.union(c(CX,CY,39.6,14.5,3).edges('>Z').fillet(1)).cut(c(CX,CY,36,10.6,8))
for x,y in K:f=f.union(c(x,y,28,2.15,9.2)).cut(c(x,y,27,.83,7))
for x,y in P:f=f.union(c(x,y,31,2.7,7)).cut(c(x,y,30,1.05,7))
cam=drill(box(CX,CY+14.5-23.862/2,26.88,25,23.862,1.12,1),K,26,1.1,4).union(c(CX,CY,27.8,6.3,10.38))
pi=drill(box(15,-21.5,29.4,65,30,1.6,3),P,29,1.4,3)
def button(x):
 return bore(x,64,30,3.4,10).union(bore(x,56.5,30,5.6,17))
for x in (-40,43):f=f.cut(bore(x,61,30,3.7,6))
b=b.cut(c(43,23,-1,2.65,6))
for x in [6,10,14]:
 for y in [9,13,17]:b=b.cut(c(x,y,-1,1,6))
# Power board keepout on rear cover
for x in (-8,38):
 for y in (-24,-6):b=b.union(box(x,y,2.8,2,6,5))
holder=box(BX,0,.5,34,60,18,1).cut(box(BX,0,-1,31,54,18,1))
parts={}
def add(n,s,col):parts[n]=(s,col)
add('Front',f,'teal');add('Rear',b,'ivory');add('Door',lid,'teal')
add('Zero2W',pi,'green');add('IMX708',cam,'black')
add('Holder',holder,'gray')
for i,x in enumerate([-47.6,-32.4]):add('AA'+str(i),bore(x,25.25,8.8,7.25,50.5),'orange')
add('PowerKeepout',box(15,-15,4,43,28,12,1),'green')
add('Shutter',button(-40),'orange');add('Power',button(43),'black')
add('LED',c(43,23,-.6,2.5,4).union(c(43,23,3,3.2,5)),'orange')
add('Piezo',c(10,13,3.5,7,6),'black')
g=box(0,0,0,55,16,3,2)
for x,d in zip([-22,-15,-8,0,9,20],[1.66,2.1,2.4,3.3,5.3,7.4]):g=g.cut(c(x,0,-1,d/2,6))
a=cq.Assembly()
for n,(s,col) in parts.items():
 assert len(s.solids().vals())==1 and s.val().isValid(),n
 a.add(s,name=n,color=cq.Color(col))
for n,m in itertools.combinations(parts,2):
 v=parts[n][0].val().intersect(parts[m][0].val()).Volume()
 assert v<.0001,(n,m,v)
a.export('KidsCamera_E.step')
for n,s in [('Front',f),('Rear',b),('Door',lid),('Gauge',g)]:
 cq.exporters.export(s,n+'.stl',tolerance=.04)
 if n!='Gauge':cq.exporters.export(s,n+'.step')
print('OK',len(parts),'solids')

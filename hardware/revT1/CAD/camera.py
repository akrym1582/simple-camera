"""KidsCamera T1 mechanical study. CadQuery 2.7.0; mm; +Z scene, +Y up. See plan for limits."""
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
W,H,D=144,102,40
BX=-50
CX,CY=10,5.5
P=grid(15,-21.5,58,23);K=grid(CX,CY+6.25,21,12.5)
T=grid(-12,8,129.6,89)
f=box(-12,8,3,W,H,37,10).edges('>Z').fillet(2.6).cut(box(-12,8,1,139.6,97.6,37,9.6))
b=box(-12,8,0,W,H,2,10).edges('<Z').fillet(.65)
# P: continuous 2 mm panels, 2.2 mm side walls, 2.95 mm at diagonal.
# Return flange and rear panel webs. Z=3 remains the mating plane.
b=b.union(box(-12,8,1.8,W,H,1.2,10).cut(box(-12,8,1.7,138.4,96.4,2,7.2)))
b=b.union(box(BX,0,1.8,59,64,1.2,3))
for x,y,w,h in [(20,-37,77,1.5),(21,-2,72,1.5),(32,26,1.5,59),(6,19,102,1.5),(1,53,92,1.5),(-20,6,1.5,93)]:
 b=b.union(box(x,y,1.52,w,h,3.08 if x in (32,21) or y==53 else 1.48,.55))
b=b.union(box(5,37.5,1.8,20,16,1.2,3))
# Front stiffeners, central lens annulus and four narrow grip rails
for x,y,w,h in [(-27,2,1.6,83),(36,0,1.6,82),(15,-33,60,1.6),(15,-10,60,1.6),(44,1,1.6,77),(-14,0,1.6,40)]:
 f=f.union(box(x,y,35.9,w,h,2.65,.55))
f=f.union(c(CX,CY,37,16.1,1.2))
# T: M3 nuts. Across flats 5.5 + 0.50 clearance. Insert from -Y.
def hexagon(x,y,z,af,h):
 return cq.Workplane('XY').polygon(6,af*2/3**.5).extrude(h).rotate((0,0,0),(0,0,1),30).translate((x,y,z))
for x,y in T:
 if y<0:continue
 if x>0:x=53.9
 sx=1 if x>0 else -1
 f=f.union(box(x+sx*3.1,y,3,3.2,2,12.5)).union(box(x,y+3.1,3,2,3.2,12.5))
 b=b.union(c(x,y,1.8,4.45,1.2))
 f=f.union(c(x,y,3,4.65,12.5)).cut(c(x,y,2,1.75,11))
 f=f.cut(hexagon(x,y,6.0,6,3.1)).cut(box(x,y-3,6,6,6,3.1))
 b=b.cut(c(x,y,-1,1.75,5))
# Bottom edge snap beams with release windows, straight insertion.
for x in [-68,-34,43]:
 f=f.cut(box(x,-42,13.2,10,5,5.7,.8))
 b=b.union(box(x,-39.65,1.75,8,1.5,12.1,.35))
 ramp=cq.Workplane('YZ').polyline([(-39.1,13.6),(-41.95,13.6),(-41.95,14.95),(-40.2,18.35),(-39.1,18.35)]).close().extrude(8).translate((x-4,0,0))
 b=b.union(ramp)
# Three independent BH-311-1A. Door opens to -Z, lead exits at both ends.
cells=[BX-19.6,BX,BX+19.6]
BY=3.7
lid=box(BX,0,-2.5,61,78,2.5,4).edges('<Z').fillet(.7)
for y in (-14,14):lid=lid.cut(box(BX,y,-.5,51,25,1.2,3))
for x in [-57,-37.4]:
 b=b.union(box(x,40.65,-4.6,10,2.3,6.9,.55)).union(box(x,38.9,-4.6,10,4.7,1.6,.6))
y=-35.7
b=b.union(c(BX,y,1.8,4.68,7.2)).cut(c(BX,y,-1,1.75,11))
lid=lid.cut(c(BX,y,-3,1.75,4))
# T1: 18.4 clear per lane. Full-depth dividers. Keep the nut channel below.
b=b.union(box(BX,BY,1.75,61.2,71.8,20.25,1.6))
for x in cells:
 b=b.cut(box(x,BY,-1,18.4,68.8,21.2))
 for sign in (-1,1):
  # End stop on the centre of the short face, cable exits off-axis.
  b=b.union(box(x,BY+sign*32.2,2,5,4.8,18.5,.6))
  b=b.cut(box(x+5.5,BY+sign*31.5,19,4.6,5.8,5,.65))
  lid=lid.union(box(x,BY+sign*27,-.8,11,2,1.65,.5))
b=b.cut(hexagon(BX,y,3.9,6,3.1).rotate((BX,y,0),(BX,y,1),30)).cut(box(BX+4,y,3.9,8,6,3.1)).cut(c(BX,y,-1,1.75,9.2))
# Pads support the module stack between case halves. Opposing pilots enter H-frame.
for x,y in P:
 b=b.union(c(x,y,1.8,2.6,10.8)).union(c(x,y,12.4,1.03,5.3))
# Rear-facing power board. Local KiCad (u,v) -> (47.5-u,-6.5-v).
power=drill(box(15,-21.5,13,65,30,1.6),P,12,1.35,4)
power=power.union(box(11.49,-8.15,10.46,10.16,2.54,2.56))
for i in range(4):power=power.union(box(14.3-2.54*i,-8.15,4.45,.64,.64,13.15))
cable=box(11.49,-8.15,-21.56,10.6,2.8,32)
for i in range(4):cable=cable.cut(box(14.3-2.54*i,-8.15,4.36,.85,.85,6.5))
power=power.union(box(35.9,-20.5,9.95,7.4,6.6,3.06)).union(box(11.5,-19.5,11.2,5.9,5,1.81))
power=power.union(box(15,-33,14.59,50.8,5.08,8.51))
for i in range(20):
 for y in (-31.73,-34.27):power=power.union(box(-9.13+2.54*i,y,11.5,.64,.64,1.55))
# Enclosed sight. Rear lip radius 1 mm, front flare aligned to pupil at z=-6.
FX,FY=5,37.5
def funnel(delta):
 def section(z):
  w=14+(z-3)*45/37+delta
  h=10+(z-3)*24/37+delta
  return box(FX,FY,z,w,h,1,2+delta/2).faces('<Z').wires().val()
 return cq.Workplane().newObject([cq.Solid.makeLoft([section(z) for z in ([3.6,38.5] if delta else [2,41])],True)])
f=f.union(funnel(3.2)).cut(funnel(0))
b=b.cut(box(FX,FY,-1,14,10,6,2))
b=b.edges(cq.selectors.BoxSelector((-3,31,-.05),(13,44,.05))).fillet(1)
for x in [-64,-59,-54,-49]:
 f=f.cut(box(x,-4,39.5,2.8,43,1.5,1.35))
f=f.cut(c(CX,CY,36,8.15,8)) # Rev L: solid rim beside finder
for x,y in K:f=f.union(c(x,y,35,3,3.4)).union(c(x,y,28,2.15,10.35)).union(c(x,y,24.6,.78,3.7))
for x,y in P:f=f.union(c(x,y,34.7,4.15,3.7)).union(c(x,y,27.2,2.8,11.2)).union(c(x,y,21.9,1.03,5.55))
cam=drill(box(CX,CY+14.5-23.862/2,26.88,25,23.862,1.12,1),K,26,1.1,4).union(c(CX,CY,27.8,6.3,10.38))
pi=drill(box(15,-21.5,25.6,65,30,1.6,3),P,25,1.4,3).union(box(15,-33,23.1,50.8,5.08,2.51))
# R: caps install along +Y; keyed slides along +Z; rear ribs lock slides.
stations=(-52,39.15)
def cap(x):
 r=6 if x<0 else 4.25
 a=bore(x,56.8,25.5,7.6 if x<0 else 6.15,1.8)
 a=a.union(bore(x,60.7 if x<0 else 60,25.5,r,4.4 if x<0 else 3.7))
 if x<0:
  for u in [-2.5,0,2.5]:a=a.union(box(x+u,61,22.6,1.3,1.2,5.8,.45))
 else:a=a.cut(bore(x,61,25.5,2.35,1.8))
 return a
def holder(x):
 a=box(x,48.8,20.5,20.8,2.4,10,.55).union(box(x,52,20.5,13.8,4.6,10,.55))
 a=a.cut(box(x,53.55,23.45,6.55,6,4.1,.25))
 for sign in (-1,1):
  a=a.cut(box(x+sign*3.25,51,24.05,2.9,10,2.9,.4))
 return a
def button(x):
 sw=box(x,52.2,23.75,6,3.3,3.5).union(bore(x,54.85,25.5,1.1,1.15))
 for sign in [-1,1]:
  sw=sw.union(box(x+sign*3.25,49.1,25,0.55,3.6,1)).union(box(x+sign*2.85,50.75,25,1.25,.5,1))
 return sw
# centerline z22.5 for sight clearance
cap0,holder0,button0=cap,holder,button
def cap(x):return cap0(x).translate((0,0,-3))
def holder(x):return holder0(x).translate((0,0,-3))
def button(x):return button0(x).translate((0,0,-3))
for x in stations:
 f=f.cut(bore(x,63,22.5,6.45 if x<0 else 4.7,8))
 for sign in (-1,1):
  f=f.union(box(x+sign*11.65,51.5,16.3,1.7,11.4,9.5))
  for y in [46.75,51.25]: f=f.union(box(x+sign*9.65,y,16.3,3.3,1.7,9.5))
  b=b.union(box(x+sign*5.6,50.6,1.8,2.2,5,15.35,.45))
 f=f.union(box(x+6.8,49,27.85,1.8,2.8,10.65))
 if x>0:
  for z in [16.2,28.8]:f=f.union(box(x,59.9,z-.8,11,2.3,1.6,.65))
# Two keeper rails. Rear stops hold the rails on the camera locator pins.
def keeper(x):
 a=box(x,11.75,22.25,3.4,12.5,2,.5)
 for y in [5.5,18]:
  a=a.union(c(x,y,22.25,2.25,2)).union(c(x,y,24,1.86,2.45)).cut(c(x,y,22,1.15,6))
 return a
for x,y in K:
 b=b.union(c(x,y,1.85,2.6,20.25).cut(c(x,y,2.8,1.25,20)))
# Runner spine along Z, gates approach flange or web side along X
runner=c(0,55.9,-2,1.6,65)
for sign in [-1,1]:
 for which,z,dist,r in [(-52,0,14,7.6),(40,19,14,6.15),(0,39,17,10.4)]:
  if which:
   obj=cap(which).translate((sign*dist-which,0,z-22.5))
  else:obj=holder(0).translate((sign*dist,7.1,z-22.5))
  length=dist-r+.35
  gate=box(sign*length/2,55.9,z-1,length,1.8,2)
  runner=runner.union(gate).union(obj)
for sign in [-1,1]:
 k=keeper(0).translate((0,-11.75,-23.25)).rotate((0,0,0),(1,0,0),-90).translate((sign*9,55.9,56))
 runner=runner.union(box(3.85*sign,55.9,55.05,7.7,1.8,1.9)).union(k)
assert runner.val().isValid() and len(runner.solids().vals())==1
# Integrated open LED tunnel
b=b.union(c(-.5,-8.7,1.8,4.4,8.5)).cut(c(-.5,-8.7,-1,2.65,12))
for dx,dy in [(0,0),(3,0),(-3,0),(0,3),(0,-3)]:b=b.cut(c(-4.5+dx,-22.7+dy,-1,.95,5))
# Short locator fences, kept clear of side connectors
for x in [-11,41]:
 for sign in [-1,1]:
  f=f.union(box(x,-21.5+sign*16.15,22.6,5,1.5,16.0,.45))
for x in [CX-13.55,CX+13.55]:
 f=f.union(box(x,CY+6.25,27,1.4,5,11.6,.38))
# Alternating side-entry hooks for two insulated bundles running along X.
for y in [5,16]:
 for u,d in [(-17.2,1),(-12.6,-1),(-8,1)]:
  b=b.union(box(u,y+d*3.2,1.7,3.4,1.6,6.4,.5)).union(box(u,y+d*.9,6.5,3.4,6,1.6,.45))
# Bounding boxes include installed cells. No wires in the static envelopes.
holders=[box(x,BY,1.5,17.4,58,18) for x in cells]
for x in cells:
 assert b.val().intersect(box(x,BY,-10,17.4,58,29.5).val()).Volume()<1e-5
parts={}
def add(n,s,col):parts[n]=(s,col)
add('Front',f,'teal');add('Rear',b,'ivory');add('Door',lid,'teal')
add('Zero2W',pi,'green');add('IMX708',cam,'black')
for i,h in enumerate(holders):add('BH311_'+str(i),h,'gray')
cq.exporters.export(power,'PowerEnvelope.step')
add('PowerEnvelope',power,'green')
add('Shutter',button(-52),'orange');add('Power',button(39.15),'black')
add('LED',box(-.5,-8.7,11.1,3.5,2.8,1.9,.2),'orange')
add('Buzzer',box(-4.5,-22.7,7.5,9.6,9.6,5.5,.35).cut(c(-4.5,-22.7,7,1.2,1.4)),'black')
g=box(0,0,0,55,16,3,2)
for x,d in zip([-22,-15,-8,0,9,20],[1.66,2.1,2.4,3.3,5.3,7.4]):g=g.cut(c(x,0,-1,d/2,6))
trial=b.intersect(box(BX,0,-6,64,85,31))
# H frame clears GPIO socket and J3 tips
frame=box(15,-22,19.25,58,2,2,.5)
for x in [-14,44]:frame=frame.union(box(x,-21.5,19.25,2,23,2,.5))
for x,y in P:frame=frame.union(c(x,y,14.6,2.65,11)).cut(c(x,y,14,1.45,13))
add('Frame',frame,'gray')
for x in stations:
 add('Cap'+str(x),cap(x),'gray')
 add('Holder'+str(x),holder(x),'gray')
 # Sweep clearance under cap to clear top aperture, and slides entering from rear.
 for d in [0,0.7,3,6,10,15,21]:
  assert f.val().intersect(cap(x).val().translate((0,-d,0))).Volume()<1e-5,('cap',x,d)
 for d in [0,1,3,7,10,14,17,19,22,25,32]:
  for part in [holder(x),button(x)]:
   assert f.val().intersect(part.val().translate((0,0,-d))).Volume()<1e-5,('slide',x,d)
for i in ['PowerEnvelope','LED','Buzzer' ,'Frame']:
 assert cable.val().intersect(parts[i][0].val()).Volume()<.001,i
for x in [-.5,20.5]:add('Keeper'+str(x),keeper(x),'gray')
cq.exporters.export(cable,'PlugSpace.step')
a=cq.Assembly()
for n,(s,col) in parts.items():
 print(n,flush=True);assert len(s.solids().vals())==1 and s.val().isValid(),n
 a.add(s,name=n,color=cq.Color(col))
for n,m in itertools.combinations(parts,2):
 v=parts[n][0].val().intersect(parts[m][0].val()).Volume()
 assert v<.0001,(n,m,v)
a.export('KidsCamera_T1.step')
for n,s in [('Front',f),('Rear',b),('Frame',frame),('Runner',runner),('Door',lid),('Gauge',g),('FitTest',trial)]:
 flat=s.rotate((0,0,0),(1,0,0),180) if n in ('Front',) else s
 flat=flat.translate((0,0,-flat.val().BoundingBox().zmin))
 cq.exporters.export(flat,n+'.stl',tolerance=.025)
 if n not in ('Gauge','FitTest'):cq.exporters.export(s,n+'.step')
print('OK',len(parts),'solids')

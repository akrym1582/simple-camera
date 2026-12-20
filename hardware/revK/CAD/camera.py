"""KidsCamera K. CadQuery 2.7.0; mm; +Z scene, +Y up. See plan for limits."""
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
W,H,D=136,102,40
BX=-44
CX,CY=10,5.5
P=grid(15,-21.5,58,23);K=grid(CX,CY+6.25,21,12.5)
T=grid(0,8,121.6,89)
f=box(0,8,3,W,H,37,10).edges('>Z').fillet(2.6).cut(box(0,8,1,132.2,98.2,37.1,8.1))
b=box(0,8,0,W,H,1.9,10).edges('<Z').fillet(.65)
# Return flange and rear panel webs. Z=3 remains the mating plane.
b=b.union(box(0,8,1.8,W,H,1.2,10).cut(box(0,8,1.7,130.4,96.4,2,7.2)))
b=b.union(box(BX,0,1.8,43,64,1.2,3))
for x,y,w,h in [(20,-37,77,1.5),(25,-2,80,1.5),(32,26,1.5,59),(10,19,110,1.5),(5,53,100,1.5),(-20,6,1.5,93)]:
 b=b.union(box(x,y,1.82,w,h,2.78 if x in (32,25) or y==53 else 1.18,.55))
b=b.union(box(5,37.5,1.8,20,16,1.2,3))
# Front stiffeners, central lens annulus and four narrow grip rails
for x,y,w,h in [(-27,2,1.6,83),(36,0,1.6,82),(15,-33,60,1.6),(15,-10,60,1.6),(44,1,1.6,77),(-14,0,1.6,40)]:
 f=f.union(box(x,y,35.9,w,h,2.4,.55))
f=f.union(c(CX,CY,37,16.1,1.2))
# Tie both walls into each corner post
for x,y in T:
 sx=1 if x>0 else -1;sy=1 if y>8 else -1
 f=f.union(box(x+sx*3.4,y,3,4.6,1.6,12.5)).union(box(x,y+sy*3.4,3,1.6,4.6,12.5))
 b=b.union(c(x,y,1.8,4.45,1.2))
 f=f.union(c(x,y,3,3.6,12.5)).cut(c(x,y,2,1.2,15))
 b=b.cut(c(x,y,-1,1.65,5))
# Dual 2460 cradle. Rear exterior z=0. Fitting clearances per pocket.
BW,BL,BZ,WEB=18.2,59.4,18.5,1.4
span=2*BW+WEB
cells=[BX-(BW+WEB)/2,BX+(BW+WEB)/2]
E=grid(BX,0,20,66)
b=b.cut(box(BX,0,-1,span,BL,6,1.3))
lid=box(BX,0,-2.5,43,78,2.5,4).edges('<Z').fillet(.7)
for x,y in T:lid=lid.cut(c(x,y,-3,4.25,5))
# Shallow windows in inner face of lid, full thickness near screw seats
for y in (-14,14):lid=lid.cut(box(BX,y,-.8,35,25,1.2,3))
for y in [-35.5,35.5]:
 b=b.union(c(BX,y,1.8,3.3,8.2)).cut(c(BX,y,-1,1.04,10))
 lid=lid.cut(c(BX,y,-3,1.45,4))
tray=box(BX,0,3,span+3.6,BL+3.6,BZ-1,2)
for x in cells:
 tray=tray.cut(box(x,0,2,BW,BL,BZ-2,.8))
 for sign in [-1,1]:tray=tray.cut(box(x,sign*25.8,BZ-1,8,6.5,5,1))
for x,y in E:
 b=b.union(c(x,y,1.8,3.15,13.7)).cut(c(x,y,5.5,1.04,11))
 tray=tray.cut(c(x,y,2,3.45,13.5)).union(c(x,y,15.5,3.45,5)).cut(c(x,y,15,1.48,7))
# Holder support rails keep central divider and terminal ends intact
for x in cells:
 for y in (-11,11):tray=tray.cut(box(x,y,16,11,17,7,3))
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
for x in [-48,-43,-38,-33]:
 f=f.cut(box(x,-4,39.5,2.8,43,1.5,1.35))
f=f.cut(c(CX,CY,39.35,14.5,1).cut(c(CX,CY,39,13,2))).cut(c(CX,CY,36,8.15,8))
for x,y in K:f=f.union(c(x,y,28,2.15,10.35)).cut(c(x,y,27,.83,7))
for x,y in P:f=f.union(c(x,y,27.2,2.8,11.2)).cut(c(x,y,26.2,1.05,9.2))
cam=drill(box(CX,CY+14.5-23.862/2,26.88,25,23.862,1.12,1),K,26,1.1,4).union(c(CX,CY,27.8,6.3,10.38))
pi=drill(box(15,-21.5,25.6,65,30,1.6,3),P,25,1.4,3).union(box(15,-33,23.1,50.8,5.08,2.51))
def button(x):
 return bore(x,64,30,3.4,10).union(bore(x,56.5,30,5.6,17))
for x in (-40,43):f=f.union(bore(x,58,30,7.25,1.5)).cut(bore(x,61,30,3.7,6))
# Optical baffle and captive diffuser (insert from inside)
b=b.union(c(-.5,-8.7,1.8,4.4,1.2)).cut(c(-.5,-8.7,-1,2.34,5))
b=b.union(c(-.5,-8.7,2.9,4.35,7.6).cut(c(-.5,-8.7,2.8,3.1,8.2)))
lens=c(-.5,-8.7,.2,2,9.8).union(c(-.5,-8.7,3.35,2.7,6.75))
for dx,dy in [(0,0),(3,0),(-3,0),(0,3),(0,-3)]:b=b.cut(c(-4.5+dx,-22.7+dy,-1,.95,5))
# Short locator fences, kept clear of side connectors
for x in [-11,41]:
 for sign in [-1,1]:
  f=f.union(box(x,-21.5+sign*16.15,22.6,5,1.5,15.8,.45))
for x in [CX-13.55,CX+13.55]:
 f=f.union(box(x,CY+6.25,27,1.4,5,11.4,.38))
# Two wire tie bridges, through-slot along x
for y in [5,19]:
 b=b.union(box(-15,y,1.8,4,10,6.2,.6).cut(box(-15,y,2,6,5,4)))
def holder(x):
 h=box(x,0,BZ-13.89,16.89,57,13.89,.8).cut(box(x,0,1,15.1,53.4,BZ-2.65,.6))
 for y in [-26,26]:h=h.union(c(x,y,BZ-.2,.41,4.2))
 return h
parts={}
def add(n,s,col):parts[n]=(s,col)
add('Front',f,'teal');add('Rear',b,'ivory');add('Door',lid,'teal')
add('Zero2W',pi,'green');add('IMX708',cam,'black')
add('Cradle',tray,'gray')
for i,x in enumerate(cells):add('AA'+str(i),bore(x,25.25,9.3,7.25,50.5),'orange')
cq.exporters.export(power,'PowerP25.step')
add('PowerP25',power,'green')
add('Shutter',button(-40),'orange');add('Power',button(43),'black')
add('LED',box(-.5,-8.7,11.1,3.5,2.8,1.9,.2),'orange')
add('Buzzer',box(-4.5,-22.7,7.5,9.6,9.6,5.5,.35).cut(c(-4.5,-22.7,7,1.2,1.4)),'black')
for i,x in enumerate(cells):add('Holder'+str(i),holder(x),'gray')
g=box(0,0,0,55,16,3,2)
for x,d in zip([-22,-15,-8,0,9,20],[1.66,2.1,2.4,3.3,5.3,7.4]):g=g.cut(c(x,0,-1,d/2,6))
trial=tray.intersect(box(BX,0,14.5,48,80,7))
add('Lens',lens,'white')
for i,(x,y) in enumerate(P):add('Spacer'+str(i),c(x,y,14.6,2.5,11).cut(c(x,y,14,1.4,13)),'gray')
for i in ['PowerP25','LED','Buzzer','Cradle','Lens']:
 assert cable.val().intersect(parts[i][0].val()).Volume()<.001,i
cq.exporters.export(cable,'PlugSpace.step')
a=cq.Assembly()
for n,(s,col) in parts.items():
 print(n,flush=True);assert len(s.solids().vals())==1 and s.val().isValid(),n
 a.add(s,name=n,color=cq.Color(col))
for n,m in itertools.combinations(parts,2):
 v=parts[n][0].val().intersect(parts[m][0].val()).Volume()
 assert v<.0001,(n,m,v)
a.export('KidsCamera_K.step')
for n,s in [('Front',f),('Rear',b),('Lens',lens),('Door',lid),('Cradle',tray),('Gauge',g),('FitTest',trial)]:
 flat=s.rotate((0,0,0),(1,0,0),180) if n in ('Front','Cradle','FitTest','Lens') else s
 flat=flat.translate((0,0,-flat.val().BoundingBox().zmin))
 cq.exporters.export(flat,n+'.stl',tolerance=.025)
 if n not in ('Gauge','FitTest'):cq.exporters.export(s,n+'.step')
print('OK',len(parts),'solids')

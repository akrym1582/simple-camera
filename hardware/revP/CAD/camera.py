"""KidsCamera P. CadQuery 2.7.0; mm; +Z scene, +Y up. See plan for limits."""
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
BX=-52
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
# Tie both walls into each corner post
for x,y in T:
 sx=1 if x>0 else -1;sy=1 if y>8 else -1
 f=f.union(box(x+sx*3.4,y,3,4.6,2,12.5)).union(box(x,y+sy*3.4,3,2,4.6,12.5))
 b=b.union(c(x,y,1.8,4.45,1.2))
 f=f.union(c(x,y,3,3.85,12.5)).cut(c(x,y,2,1.2,15))
 b=b.cut(c(x,y,-1,1.65,5))
# Keystone 5210 at +Y; 5211 at -Y, 5201 at -Y left and 5223 at +Y right (CAD +X right).
cells=[BX-15.72,BX,BX+15.72]
Z=8.2
lid=box(BX,0,-2.5,59,78,2.5,4).edges('<Z').fillet(.7)
for x,y in T:lid=lid.cut(c(x,y,-3,4.25,5))
# Shallow windows in inner face of lid, full thickness near screw seats
for y in (-14,14):lid=lid.cut(box(BX,y,-.5,51,25,1.2,3))
for y in [-35.5,35.5]:
 b=b.union(c(BX,y,1.8,3.65,8.2)).cut(c(BX,y,-1,1.04,10))
 lid=lid.cut(c(BX,y,-3,1.45,4))
# Open from the door. Flat channel stops at z14.55, solder lug passes through.
b=b.union(box(BX,0,1.75,53.72,63.4,16.55,2.1))
b=b.cut(box(BX,0,-1,48.12,53.7,16.9))
# Two low longitudinal shoulders keep cells from migrating towards centre
for dx in [-7.86,7.86]:b=b.union(box(BX+dx,0,13.1,2.8,49,3.1,.65))
for d,x,width in [(1,BX-7.86,29.3),(-1,cells[0],13.5),(-1,BX+7.86,29.3),(1,cells[2],13.5)]:
 b=b.cut(box(x,d*28.725,-1,width,1.15,15.55))
 b=b.cut(box(x,d*28.725,14,5.1,1.5,5))
for x in cells:
 for d in (-1,1):
  b=b.cut(box(x,d*27,-1,10.7,3,15.55))
  lid=lid.union(box(x,d*28.25,-.2,9,1.6,1.45))
# lug guards on sides of solder exits
for x,d in [(BX-7.86,1),(cells[0],-1),(BX+7.86,-1),(cells[2],1)]:
 for side in (-1,1):b=b.union(box(x+side*4,d*28.6,17.5,1.6,5,4.8,.45))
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
for x,y in K:f=f.union(c(x,y,35,3,3.4)).union(c(x,y,28,2.15,10.35)).cut(c(x,y,27,.83,7))
for x,y in P:f=f.union(c(x,y,34.7,4.15,3.7)).union(c(x,y,27.2,2.8,11.2)).cut(c(x,y,26.2,1.05,9.2))
cam=drill(box(CX,CY+14.5-23.862/2,26.88,25,23.862,1.12,1),K,26,1.1,4).union(c(CX,CY,27.8,6.3,10.38))
pi=drill(box(15,-21.5,25.6,65,30,1.6,3),P,25,1.4,3).union(box(15,-33,23.1,50.8,5.08,2.51))
def button(x):
 return bore(x,64,30,3.4,10).union(bore(x,56.5,30,5.6,17))
for x in (-52,43):f=f.union(bore(x,58,30,7.25,1.5)).cut(bore(x,61,30,3.7,6))
# Optical baffle and captive diffuser (insert from inside)
b=b.union(c(-.5,-8.7,1.8,4.4,1.2)).cut(c(-.5,-8.7,-1,2.34,5))
b=b.union(c(-.5,-8.7,2.9,4.35,7.6).cut(c(-.5,-8.7,2.8,3.1,8.2)))
lens=c(-.5,-8.7,.2,2,9.8).union(c(-.5,-8.7,3.35,2.7,6.75))
for dx,dy in [(0,0),(3,0),(-3,0),(0,3),(0,-3)]:b=b.cut(c(-4.5+dx,-22.7+dy,-1,.95,5))
# Short locator fences, kept clear of side connectors
for x in [-11,41]:
 for sign in [-1,1]:
  f=f.union(box(x,-21.5+sign*16.15,22.6,5,1.5,16.0,.45))
for x in [CX-13.55,CX+13.55]:
 f=f.union(box(x,CY+6.25,27,1.4,5,11.6,.38))
# Two wire tie bridges, through-slot along x
for y in [5,19]:
 b=b.union(box(-15,y,1.5,4,10,6.5,.6).cut(box(-15,y,2,6,5,4)))
# Compressed contact envelopes, independent of print geometry. No force model.
def plate(x,d,w):
 return box(x,d*29.045,1.85,w,.51,12.7).union(box(x,d*29.045,14.4,3.18,.51,6.5))
def tip(x,d,spring):
 h=5.90 if spring else 1.30
 return bore(x,28.85 if d==1 else -28.85+h,Z,4.57 if spring else 2.1,h)
dual=plate(BX-7.86,1,28.5).union(tip(cells[0],1,False)).union(tip(cells[1],1,True))
neg=plate(cells[0],-1,12.7).union(tip(cells[0],-1,True))
pos=plate(cells[2],1,12.7).union(tip(cells[2],1,False))
dual2=plate(BX+7.86,-1,28.5).union(tip(cells[1],-1,False)).union(tip(cells[2],-1,True))
# Test the sliding path from the battery hatch including tab, with spring diameter envelope.
for item in [dual,neg,pos,dual2]:
 for dz in range(0,23,2):assert b.val().intersect(item.val().translate((0,0,-dz))).Volume()<1e-5
parts={}
def add(n,s,col):parts[n]=(s,col)
add('Front',f,'teal');add('Rear',b,'ivory');add('Door',lid,'teal')
add('Zero2W',pi,'green');add('IMX708',cam,'black')
add('Keystone5210',dual,'gray')
for i,x in enumerate(cells[:2]):
 d=1-2*i
 aa=bore(x,26.55 if d==1 else 22.95,Z,7.25,49.5).union(bore(x,27.55 if d==1 else -26.45,Z,2.5,1.1))
 add('AA'+str(i),aa,'orange')
cq.exporters.export(power,'PowerEnvelope.step')
add('PowerEnvelope',power,'green')
add('Shutter',button(-52),'orange');add('Power',button(43),'black')
add('LED',box(-.5,-8.7,11.1,3.5,2.8,1.9,.2),'orange')
add('Buzzer',box(-4.5,-22.7,7.5,9.6,9.6,5.5,.35).cut(c(-4.5,-22.7,7,1.2,1.4)),'black')
add('Keystone5201',neg,'gray')
add('Keystone5223',pos,'gray')
g=box(0,0,0,55,16,3,2)
for x,d in zip([-22,-15,-8,0,9,20],[1.66,2.1,2.4,3.3,5.3,7.4]):g=g.cut(c(x,0,-1,d/2,6))
trial=b.intersect(box(BX,0,-1,53.6,63.6,25))
add('Lens',lens,'white')
for i,(x,y) in enumerate(P):add('Spacer'+str(i),c(x,y,14.6,2.5,11).cut(c(x,y,14,1.4,13)),'gray')
add('AA2',parts['AA0'][0].translate((31.44,0,0)),'orange')
add('Keystone5211',dual2,'gray')
for i in ['PowerEnvelope','LED','Buzzer','Lens']:
 assert cable.val().intersect(parts[i][0].val()).Volume()<.001,i
cq.exporters.export(cable,'PlugSpace.step')
a=cq.Assembly()
for n,(s,col) in parts.items():
 print(n,flush=True);assert len(s.solids().vals())==1 and s.val().isValid(),n
 a.add(s,name=n,color=cq.Color(col))
for n,m in itertools.combinations(parts,2):
 v=parts[n][0].val().intersect(parts[m][0].val()).Volume()
 assert v<.0001,(n,m,v)
a.export('KidsCamera_P.step')
for n,s in [('Front',f),('Rear',b),('Lens',lens),('Door',lid),('Gauge',g),('FitTest',trial)]:
 flat=s.rotate((0,0,0),(1,0,0),180) if n in ('Front','FitTest','Lens') else s
 flat=flat.translate((0,0,-flat.val().BoundingBox().zmin))
 cq.exporters.export(flat,n+'.stl',tolerance=.025)
 if n not in ('Gauge','FitTest'):cq.exporters.export(s,n+'.step')
print('OK',len(parts),'solids')

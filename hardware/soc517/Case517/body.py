"""SOC5.17 3AA. All dimensions mm. Viewed from rear: +X right, +Y up, +Z rear."""
import cadquery as q, math, os, sys, json
from cadquery import exporters as ex
P=q.Workplane
def box(x,y,z,w,h,d,r=0):
 b=P('XY',origin=(x,y,z)).box(w,h,d,centered=(True,True,False))
 return b.edges('|Z').fillet(r) if r else b
def cy(x,y,z,r,d):return P('XY',origin=(x,y,z)).circle(r).extrude(d)
def slot(x,y,z,w,h,d,r):
 return P('YZ',origin=(x,y,z)).box(w,h,d,centered=(True,True,False)).edges('|X').fillet(r)
def save(m,name):
 if name[:2] in ('02','05','06','07','08','09'):m=m.translate((0,0,-4))
 assert m.val().isValid() and len(m.solids().vals())==1,name
 print(name,round(m.val().Volume()/1000,2),flush=True)
 ex.export(m,'Print/'+name+'.stl',tolerance=.035,angularTolerance=.16)
 ex.export(m,name+'.step')
def union(m,ls):
 return m.union(q.Compound.makeCompound([i.val() for i in ls]))
seats=[(x,y) for x in [-4,52,112] for y in (5.5,70.5)]
mount=[(37.5,56),(64,62),(64,16.5),(16.5,27.6)]
cam=[(35+dy,41.5+dx) for dx in (-10.5,10.5) for dy in (-6.75,6.75)]
bezel=[(16.2,41.5),(53.8,41.5),(35,22.7)]
door=[(87,5.35),(87,70.65)]
keys=[(27,17.5),(37,17.5),(47,17.5)]
def front():
 m=box(54.1,38.5,0,127.8,75,29,9).edges('<Z').fillet(2.1)
 m=m.cut(box(54.1,38.5,2.3,123.2,70.4,33,6.7))
 m=m.union(box(87,38,1,53.8,63.4,16.4,3.3)).cut(box(87,38,-1,49.6,59.4,16.3,1.15))
 m=m.cut(box(72,13,14.3,5.8,3.6,5,1.3))
 for x,y in door:
  m=m.union(cy(x,y,1,3,9)).cut(cy(x,y,-.1,1.03,8.8))
 for x,y in seats:m=m.union(cy(x,y,1.4,3.45,27.6)).cut(cy(x,y,18.8,1.03,11))
 m=m.cut(box(87,38,-1,49.6,59.4,16.3,1.15))
 for x,y in mount:m=m.union(cy(x,y,17 if x==64 else 1.5,2.65,3 if x==64 else 18.5)).cut(cy(x,y,16.9 if x==64 else (17.25 if x==37.5 else 11),.82,10))
 m=m.cut(box(37.5,52.0,11.8,7,4.9,4.0))
 for x,y in cam:m=m.union(cy(x,y,1.5,2.05,12.9)).cut(cy(x,y,7,.65,8))
 m=m.cut(cy(35,41.5,-1,11.0,4))
 for x,y in bezel:m=m.cut(cy(x,y,-1,1.17,5))
 m=m.cut(slot(-12,58.8,23.25,15.6,8.8,14,1.4))
 m=m.cut(box(-6.3,41.5,14.4,3.8,14.6,20,0.6))
 for yy in (33.9,49.1):m=m.union(box(-5.8,yy,14,4.6,1.65,14,0.45))
 # fixed wrist strap eyelet
 edge=118
 m=m.union(box(edge-5,39,17.0,10,17,12,1))
 m=m.cut(box(edge-3,39,19.2,9,13,7.6,1.2))
 m=m.union(cy(edge-2.5,39,18.7,2.2,9.6))
 # Top shutter, rear view. Clamp seats for a separately printed switch carrier.
 def yc(y,r,h):return P("XZ",origin=(97,y,22.1)).circle(r).extrude(-h)
 m=m.union(yc(75.3,6.84,1.7)).cut(yc(72.5,5.42,7))
 for x in [87.8,106.2]:
  m=m.union(cy(x,64.6,17.0,2.65,6.7)).cut(cy(x,64.6,18.2,.82,7))
 save(m,'01_Front')
def rear():
 m=box(54.1,38.5,33,127.8,75,9,9).edges('>Z').fillet(2)
 m=m.cut(box(54.1,38.5,31,123.2,70.4,8.8,6.7))
 for x,y in seats:
  m=m.union(cy(x,y,33,3.5,7.5)).cut(cy(x,y,32,1.5,12)).cut(cy(x,y,39.65,2.6,4))
 # screen locators, clear ends for harness, 58x35
 m=m.cut(box(35,46,38,42.6,32.3,6,1.35))
 for y in [27.1,64.9]:m=m.union(box(35,y,36.65,52,1.7,3.7,.6))
 for x in [4.65,65.35]:
  for y in [32,60]:m=m.union(box(x,y,36.65,1.6,6,3.7,.45))
 for i,(x,y) in enumerate(keys):
  r=3.35 if i==3 else 2.8
  m=m.union(cy(x,y,30,4.85,10))
  m=m.cut(cy(x,y,29, r+.33,15)).cut(cy(x,y,29, r+1.02,8.3))
 m=m.union(box(37,17.5,30.3,20,3,10))
 for x,y in keys:m=m.cut(cy(x,y,29,3.13,15)).cut(cy(x,y,29,3.82,8.3))
 m=m.cut(cy(61,22,38,1.45,6))
 # grip lines
 for j in range(7):
  m=m.union(box(89,27+3.6*j,41.85,26-abs(j-3)*2,1.75,.95,.8).edges('>Z').fillet(.52))
 # diagonal loads carried by perimeter, cross-web ties two panels
 for x in [77,102]:
  for y,h in [(20,28),(53.5,33)]:
   m=m.cut(box(x,y,39.4,24,h,1.1,3))
 for x,y,w,h in [(10,17,9,15),(35,7,44,7),(35,69.5,48,5)]:
  m=m.cut(box(x,y,39.4,w,h,1.1,1.6))
 for side in (1,-1):
  m=m.union(box(89,35.5,37.7,1.6,53,2.7,.5)) if side==1 else m.union(box(89,35.5,37.7,45,1.6,2.7,.5))

 save(m,'02_Back')
def grip():
 m=box(87,38,-4,55,70.5,4,6).edges('<Z').fillet(.75)
 # sculpted raised handhold
 b=box(87,38,-8.2,50,69,5.2,7).edges('<Z').fillet(3.9)
 m=m.union(b).cut(box(87,38,-6.50,45.9,54,9,5).edges('<Z').fillet(2.5))

 for x,y in door:
  m=m.cut(cy(x,y,-11,1.33,13)).cut(box(x,y+(-2.6 if y<38 else 2.6),-11,6.2,11.4,7.6,2.8))
 m=m.cut(box(87,38,-2.15,49.6,59.4,3,1.15))
 for x in (71.6,87,102.4):
  for y in (24,52):m=m.union(box(x,y,-6.8,4.4,6.5,4.05,1.4))
 for i in range(8):
  m=m.union(box(87,21.2+4.8*i,-9.06,19,2,1.2,.95).edges('<Z').fillet(.6))
 save(m,'03_Grip')
def ring():
 m=cy(35,41.5,-4,23.7,4).edges('<Z').fillet(1.2)
 m=m.union(cy(35,41.5,-8.3,20.8,5).edges('<Z').fillet(.7))
 m=m.union(cy(35,41.5,-9.25,17.5,1.75).edges('<Z').fillet(.5)).cut(cy(35,41.5,-11,9.65,13))
 m=m.cut(cy(35,41.5,-11,11.9,3.75))
 m=m.cut(cy(35,41.5,-11,14.45,2.55))
 # back-open annular cavity with radial webs and bolt islands
 cavity=cy(35,41.5,-6.45,18.35,7).cut(cy(35,41.5,-7,12,9))
 for x,y in bezel:cavity=cavity.cut(cy(x,y,-7,3.35,9))
 for angle in (0,45,90,135):cavity=cavity.cut(box(35,41.5,-7,44,2,9).rotate((35,41.5,0),(35,41.5,1),angle))
 m=m.cut(cavity)
 for x,y in bezel:m=m.cut(cy(x,y,-6.5,.82,8))
 for i in range(36):
  a=i*math.pi/18
  m=m.cut(cy(35+21.15*math.cos(a),41.5+21.15*math.sin(a),-8.45,.93,4.4))
 save(m,'04_Ring')
def buttons():
 for i,(x,y) in enumerate(keys):
  r=3.35 if i==3 else 2.8
  m=cy(x,y,27.45,1.8,9.1).union(cy(x,y,36,r+.73,1.3)).union(cy(x,y,37,r,6.4).edges('>Z').fillet(.8))
  if i==0:
   for yy in [-1.25,0,1.25]:m=m.cut(box(x,y+yy,42.92,2.85,.62,1,.23))
  elif i<3:
   s=1 if i==2 else -1
   m=m.cut(P('XY',origin=(x,y,42.85)).polyline([(-.85*s,-1.45),(1.4*s,0),(-.85*s,1.45)]).close().extrude(1))
  else:m=m.cut(P('XY',origin=(x,y,42.85)).circle(2.05).circle(1.3).extrude(1))
  save(m,str(5+i).zfill(2)+'_'+['Mode','Prev','Next','Shutter'][i])

def top():
 s=P('XZ',origin=(97,73.7,26.1)).circle(5.05).extrude(-5.2).edges('>Y').fillet(1.15)
 s=s.union(P('XZ',origin=(97,73.7,26.1)).circle(6.18).extrude(1.3))
 s=s.cut(P('XZ',origin=(97,79,26.1)).circle(3.5).circle(2.95).extrude(.53))
 save(s,'08_TopKey')
 c=box(97,67,21.15,12.5,1.6,9.9,.35)
 for dx in [-3.25,3.25]:
  for dz in [-2.25,2.25]:
   c=c.cut(P('XZ',origin=(97+dx,69,26.1+dz)).circle(.74).extrude(4))
 for sign in [-1,1]:
  x=97+sign*9.2
  c=c.union(box(97+sign*4.96,69.65,22.45,2.45,4.45,7.3,.35))
  ear=box(97+sign*7.95,64.7,27.7,7.9,4.3,2.6,.85).cut(cy(x,64.6,27,1.18,5))
  c=c.union(ear)
 c=c.cut(box(97,67,15,35,20,6.95))
 save(c,'09_SwitchSeat')
if __name__=='__main__':
 for f in [front,rear,grip,ring,buttons,top]:
  if len(sys.argv)==1 or f.__name__ in sys.argv:f()

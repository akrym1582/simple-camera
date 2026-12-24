from pathlib import Path
import trimesh as t, numpy as np, itertools as it
parts={p.stem:t.load(p) for p in sorted(Path('Print').glob('*.stl'))}
def box(x,y,z,l,h,d):
 m=t.creation.box((l,h,d));m.apply_translation([x,y,z+d/2]);return m
def shift(m,v):
 n=m.copy();n.apply_translation(v);return n
def test(a,b):
 if (np.min([a.bounds[1],b.bounds[1]],axis=0)-np.max([a.bounds[0],b.bounds[0]],axis=0)<.0001).any():return 0
 r=t.boolean.intersection([a,b],engine='manifold')
 if r.volume>.001:print(r.bounds)
 return abs(r.volume)
print('Part | closed positive manifold | shell count | cm3')
for k,m in parts.items(): print(k,m.is_volume,m.body_count,round(m.volume/1000,2));assert m.is_volume and m.body_count==1
print('Total polymer volume cm3',round(sum(m.volume for m in parts.values())/1000,2))
print('Overlap test, mm3. Nominal geometry, nonzero results above 0.001 only.')
checks=0;issues=0
def run(k,l,m,n):
 global checks,issues
 checks+=1;v=test(m,n)
 if v>.001:print('OVERLAP',k,l,round(v,4));issues+=1
for (k,m),(l,n) in it.combinations(parts.items(),2):run(k,l,m,n)
extras={'PCB':box(35,39,24,64,52,1.6),'AA':box(87,38,-1.7,48.3,58,17),'CameraPCB':box(31.75,41.5,14.4,24,25,1.2),'Lens':shift(t.creation.cylinder(radius=7,height=22.75),[35.35,41.5,3.025]),'LCD':box(35,46,35.8,58,35,4),'B3F':box(97,69.5,23.1,6,3.4,6),'Actuator':box(97,71.65,24.35,3.5,.9,3.5),'Mini_A_allowance':box(17.9,41.5,28.14,28.14,21,7.16),'USB_nose':box(32.8,41.5,28.6,1.66,10,4.2),'internal_plug':box(44.63,41.5,27.6,22,12,6),'Q2':box(40,43,25.6,3.4,3.4,1.3),'J5':box(6.23,58.8,25.6,8.2,9.3,3.4),'inductor':box(47.6,53,25.6,7.4,7.4,3.5)}
# 0.3 mm cable envelope between PCB edges. Connector insertion accounted separately.
def cable(length):
 R=4.9
 x=(19.75+3.83+np.pi*R+7-length)/2
 a=np.linspace(-np.pi/2,np.pi/2,100)
 def side(r):
  return [(19.75,21.5-r)]+[(x-r*np.cos(u),21.5+r*np.sin(u)) for u in a]+[(3.83,21.5+r)]
 v=np.array(side(R+.15)+side(R-.15)[::-1])
 import manifold3d as mf
 u=mf.CrossSection([v[::-1]]).extrude(10.5).to_mesh();m=t.Trimesh(u.vert_properties[:,:3],u.tri_verts);assert m.is_volume
 m.apply_transform(t.transformations.rotation_matrix(np.pi/2,[1,0,0]))
 m.apply_translation([0,46.75,0])
 print('FFC length / tangent / wall clearance / free straight Mini end',length,round(x,3),round(x-R-.15+8.2,3),round(3.83-x,3))
 return m
for k in extras:
 if k not in ('AA','CameraPCB','Lens'):extras[k]=shift(extras[k],[0,0,-4])
extras['FFC']=cable(50.8)
import json
for k,(v,c,ft,x,y,a,n) in json.load(open('../../soc516/M516/parts.json')).items():
 if k in ('Q2','J5','L1') or not c or k.startswith('SW'):continue
 w,h,d={'SOIC-8_3.9x4.9mm_P1.27mm':(6.2,5,1.75),'SOT-23-6':(3.1,3.1,1.45),'D_SMA':(5.4,2.85,2.5),'SOT-23':(3.1,3.1,1.3),'SOT-563':(1.7,1.7,.7),'D_SOD-123':(3.8,1.9,1.45),'C_0805_2012Metric':(2.1,1.35,1.5),'Fuse_Littelfuse-NANO2-451_453':(6.2,2.7,2.7)}.get(ft,(1.7,.9,.95))
 if a%180:w,h=h,w
 extras[k]=box(x+3,65-y,21.6,w,h,d)
for k,m in extras.items():
 for l,n in parts.items():run(k,l,m,n)
for (k,m),(l,n) in it.combinations(extras.items(),2):run(k,l,m,n)
for k,m in parts.items():
 if k[:2] not in ['05','06','07','08']:continue
 for l,n in parts.items():
  if l!=k:run(k+' travel',l,shift(m,[0,-.45,0] if k.startswith('08') else [0,0,-.5]),n)
plug=box(-7,58.8,19.25,18,14,8)
for l,n in {**parts,**extras}.items():run('plug',l,plug,n)
for length in [49,50,51,52,53,54,55,60]:
 f=cable(length)
 print('Alternate length',length,'front housing overlap mm3',round(test(f,parts['01_Front']),3))
print('Checks' ,checks,'Issues',issues)
print('Simplified envelopes only. Excludes fasteners, wiring, plugs, actual 3D component details, tolerances and print distortion.')

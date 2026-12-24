import trimesh as t,numpy as np,glob
g=[]
def block(x,y,z,w,h,d):g.append(t.creation.box([w,h,d]).apply_translation([x,y,z]))
block(32,-10,0,66,2,2)
for i,x in enumerate([0,11,22,36,57],5):
 m=t.load(glob.glob('Print/0%d*'%i)[0])
 if i==8:m.apply_transform(t.transformations.rotation_matrix(np.pi/2,[1,0,0]))
 m.apply_translation([x,0,0]-m.bounds.mean(axis=0))
 if i<8:m.apply_translation([0,0,-1.2])
 if i==8:m.apply_translation([0,0,2.6])
 if i==9:m.apply_translation([0,0,-3])
 g.append(m)
 block(x if i!=9 else x+7,-6,0,1.6,8.8,1.6)
a=t.boolean.union(g,engine='manifold');print(a.volume,a.body_count,a.is_volume);assert a.is_volume and a.body_count==1;a.export('Quote/Runner517.stl')

import trimesh as t,numpy as np,sys
m=t.load(sys.argv[1])
a,i=t.sample.sample_surface(m,150000,seed=2); n=m.face_normals[i]
bad=[]
for p,v in zip(np.array_split(a,50),np.array_split(n,50)):
 hits,k,b=m.ray.intersects_location(p-v*0.001,-v,multiple_hits=False)
 L=np.linalg.norm(hits-p[k],axis=1)
 bad.extend(np.c_[p[k],L][(L<1.205)&(L>0.001)])
print(len(bad),len(a));print(np.around(bad[:15],3))

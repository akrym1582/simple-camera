import trimesh as t,numpy as np,sys
m=t.load(sys.argv[1])
a,i=t.sample.sample_surface(m,150000,seed=2); n=m.face_normals[i]
hits,k,b=m.ray.intersects_location(a-n*0.001,-n,multiple_hits=False)
L=np.linalg.norm(hits-a[k],axis=1)
bad=(L<1.205)&(L>0.001)
v=a[k][bad];print(len(v),len(L));print(np.around(np.c_[v,L[bad]][::max(1,len(v)//14)][:16],2))

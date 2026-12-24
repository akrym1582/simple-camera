import verify_case as vc
from verify_case import *
for length in [49,50,50.8,51.3]:
 f=cable(length)
 for k,v in {**parts,**extras}.items():
  if k!='FFC':run(str(length),k,f,v)
for k,v in parts.items():
 run('battery expanded',k,box(87,38,-2,48.9,58.6,17.3),v)
print('checks including sensitivity',vc.checks,'issues',vc.issues)
print('envelope',t.util.concatenate(list(parts.values())).extents)

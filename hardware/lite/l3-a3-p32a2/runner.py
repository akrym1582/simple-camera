import cadquery as cq
a=cq.importers.importStep('Check/Runner.step')
p=cq.importers.importStep('CAD/LockA3.step')
q=p.translate((52,0,-1.105)).rotate((0,0,0),(1,0,0),180).rotate((0,0,0),(0,1,0),-90).translate((0,40.35,21))
assert a.val().intersect(q.val()).Volume()==0
for z in [12.1,29.9]:
 g=cq.Workplane('XY').box(1.45,10,1.65).translate((0,60.6,z))
 a=a.union(g)
a=a.union(q)
assert a.val().isValid() and len(a.solids().vals())==1
print(a.val().Volume())
cq.exporters.export(a,'CAD/RunnerA3.step')
cq.exporters.export(a.translate((0,0,-a.val().BoundingBox().zmin)),'CAD/RunnerA3.stl',tolerance=.025)

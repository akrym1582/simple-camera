import cadquery as cq,glob
a=cq.Assembly(name='SOC516')
for f in sorted(glob.glob('[01]*.step')):
 i=int(f[:2])
 c='orange' if i==8 else 'goldenrod' if i<3 else 'darkslategray'
 a.add(cq.importers.importStep(f),name=f[:-5],color=cq.Color(c))
a.export('Housing.step')

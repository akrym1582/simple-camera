# Optional individual STLs in case connected parts are refused
from pathlib import Path
import os
os.chdir(Path(__file__).parent)
s=Path('camera.py').read_text()
exec(s[:s.index('W,H,D=')]+s[s.index('# R:'):s.index('for x in stations:')]+s[s.index('def keeper'):s.index('for x,y in K:',s.index('def keeper'))]+s[s.index('# Runner'):s.index('# Integrated open')])
d=Path('../Separate');d.mkdir(exist_ok=True)
for name,a in [('Shutter',cap(-52)),('Power',cap(39.15)),('Holder',holder(0)),('Keeper',keeper(0))]:
 a=a.rotate((0,0,0),(1,0,0),90)
 a=a.translate((0,0,-a.val().BoundingBox().zmin))
 cq.exporters.export(a,str(d/(name+'.stl')),tolerance=.025)
 print(name,a.val().Volume())
print('Runner',runner.val().Volume())

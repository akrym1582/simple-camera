import csv,json,subprocess as s,tempfile,xml.etree.ElementTree as ET
parts=json.load(open('parts.json'));bom=list(csv.DictReader(open('BOM.csv')));positions=list(csv.DictReader(open('CPL.csv')))
refs={r:q['JLCPCB Part #'] for q in bom for r in q['Designator'].split(',')}
assert refs=={k:v[1] for k,v in parts.items() if v[1]}
assert len(refs)==len(positions)==64 and len(bom)==23
with tempfile.TemporaryDirectory() as dir:
 f=dir+'/net.xml'
 s.run(['kicad-cli','sch','export','netlist','--format','kicadxml','M516.kicad_sch','-o',f],check=True)
 nets={(a.get('ref'),a.get('pin')):q.get('name') for q in ET.parse(f).findall('.//nets/net') for a in q.findall('node')}
 for ref,v in parts.items():
  for i,name in v[-1].items():assert nets[ref,i]==name
 pos=dir+'/pos.csv'
 s.run(['kicad-cli','pcb','export','pos','--units','mm','--format','csv','--side','front','--smd-only','-o',pos,'M516.kicad_pcb'],check=True)
 placed={x['Ref']:x for x in csv.DictReader(open(pos))}
 assert set(placed)==set(refs)
 for row in positions:
  v=placed[row['Designator']]
  for a,b in [('Mid X','PosX'),('Mid Y','PosY')]:assert abs(float(row[a][:-2])-float(v[b]))<.0001
  assert float(row['Rotation'])==float(v['Rot'])%360
print('PASS: 23 part numbers, 64 placements, schematic pin names vs parts.json and CPL vs KiCad. No functional test.')
assert {p for p,n in nets.items() if n=='VBUS_SENSE'}=={('J5',q) for q in ['A4','A9','B4','B9']}|{('Q5','1'),('Q6','1'),('R11','1'),('U5','1'),('U4','8'),('C11','1'),('R24','1'),('U3','3'),('C9','1')}
assert nets['J3','1']=="MINI5" and nets["Q5","3"]=="RUN" and nets['J3','18']==nets['Q6','3']=='USB_NDET'
for i,a,b in [('1','7','DM'),('2','6','DP')]:
 assert nets['J5','A'+a]==nets['J5','B'+a]==nets['J6',i]==b
print('PASS VBUS sense endpoints, wake, detect, data pairs. No cable or hardware tests.')
for k,pins in {'U4':'WAIT MON REF GND WAIT VTH PASS VBUS_SENSE','U5':'VBUS_SENSE GND PASS - ILIM SAFE','D3':'MINI5 SAFE','Q13':'PASS GND MON','R20':'MINI5 MON','R21':'MON GND','R22':'DEL WAIT','R23':'WAIT GND','R26':'ILIM GND','U3':'GND DEL VBUS_SENSE'}.items():
 for i,net in enumerate(pins.split(),1):
  if net!='-': assert nets[k,str(i)]==net
print('PASS sensor, dwell, voltage latch, current switch and blocking diode pin mapping.')
assert parts['J1'][3:6]==[33.55,41,180] and nets['J1','1']=='CELL' and nets['J1','2']=='GND'
assert [nets['U2',str(i)] for i in (1,2,3)]==['GND','EN','SUP']
assert refs['R13']=='C23186' and all(refs['Q'+str(i)]=='C15127' for i in [1,2,9,10])
print('PASS J1, U2 and P-channel switch codes')

from pathlib import Path
import csv,re,zipfile,os
os.chdir(Path(__file__).parent)
def rows(p):return list(csv.reader(open(p)))
bom,cpl=[rows(Path('Quote/E8')/x) for x in ['BOM.csv','CPL.csv']]
with zipfile.ZipFile('Quote/E8/Gerber.zip') as z:files={k:z.read(k) for k in z.namelist()}
key='KidsCam-F_Paste.gtp'
pattern=rb'%TO.C,(\w+)\*%([\s\S]*?)%TD\*%'
for code,hand in [('E5',{'BZ1','F1','U4'}),('E6',{'BZ1','F1'}),('E8',set())]:
 out=Path('Quote')/code;out.mkdir(exist_ok=True,parents=True)
 for data,name,i in [(bom,'BOM.csv',1),(cpl,'CPL.csv',0)]:
  with open(out/name,'w',newline='') as f:csv.writer(f).writerows(r for r in data if r[i] not in hand)
 paste=re.sub(pattern,lambda m:b'' if m[1].decode() in hand else m[0],files[key])
 with zipfile.ZipFile(out/'Gerber.zip','w',8) as z:
  for k,v in files.items():z.writestr(k,paste if k==key else v)
 with zipfile.ZipFile(out/'Gerber.zip') as z:
  assert all(z.read(k)==v for k,v in files.items() if k!=key)
  refs={m[0].decode() for m in re.findall(pattern,z.read(key))}
  assert files[key].count(b'D03*')-z.read(key).count(b'D03*')==sum(8 if r=='U4' else 2 for r in hand)
 b=rows(out/'BOM.csv')[1:];c=rows(out/'CPL.csv')[1:]
 assert refs=={r[0] for r in c}=={q for r in b for q in r[1].split(',')}
 assert refs.isdisjoint(hand) and len(refs)==len(c)==59-len(hand)
 assert len(refs & set('F1 BZ1 U4 U5 L1 U1 U2 Q1'.split()))==int(code[1])
 print(code,len(b),'SKUs',len(c),'placements, BOM/CPL/paste references agree. Manual:',sorted(hand))

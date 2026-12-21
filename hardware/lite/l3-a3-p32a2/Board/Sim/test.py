from base import deck
import itertools,subprocess,numpy as np,csv
from pathlib import Path
cases=[]
def test(name,abc=(1.2,1.2,1.2),usb=0,press=True,short=None,mode='normal'):
 s=deck(mode).replace('P32A1', 'P32A2').replace('VA T1 0 1.2','VA APOS 0 '+str(abc[0])).replace('VB T2 T1 1.2','VB BPOS BNEG '+str(abc[1])).replace('VC BAT T2 1.2','VC BAT CNEG '+str(abc[2])).replace('VB T2 T1','VB BPOS BNEG').replace('VA T1 0','VA APOS 0').replace('VC BAT T2','VC BAT CNEG')
 s=s.replace('Rbat BAT VB .06','''RF2 APOS BNEG .02
RF3 BPOS CNEG .02
Cvv VB 0 44u
Cpp P5 0 10n
RF1 BAT FUSED .02
M1 FUSED 0 VB VB pf
Dq FUSED VB dio
Rz VB 0 100meg
.model schott d(is=1u n=1.08 rs=.065)
Dusb USB SYS39 schott
Vsource USB 0 '''+str(usb)).replace('D12 P5 SYS39 dio','D12 P5 SYS39 schott').replace('Cl P5','Cl SYS39').replace('Rl P5','Rl SYS39').replace('v(P5)-.5','v(SYS39)-.5')
 if name.startswith('guard'):
  for i,src in enumerate(['VA APOS 0','VB BPOS BNEG','VC BAT CNEG']):
   if abc[i]<0:
    r,x,b=src.split()
    s=s.replace(src,r+' '+x+' gap'+r).replace('.control','Rgap'+r+' gap'+r+' '+b+' 1G\n.control')
 if not press:s=s.replace('Skey KEY VB PB 0 sw1','Ropen KEY VB 1T')
 if short:s=s.replace('.control','Rx '+short+' .05\n.control')
 t=36 if mode in ['uvlo','low'] else 2
 s=s.replace("Skey KEY VB PB 0 sw1","Bkey KEY VB i=v(KEY,VB)*(1e-10+5*(1+tanh((v(PB)-0.5)*40)))")
 s=s[:s.index('tran 1m')]+f'tran 1m {t}\nwrdata {name}.dat v(SYS39) v(P5) v(OUT) v(warn_n) i(Vsource) i(VA) i(VB) i(VC) v(T1) v(T2) v(BNEG) v(CNEG) v(VB)\n.endc\n.end\n'
 Path(name+'.cir').write_text(s);cases.append(name)
for bits in itertools.product([1,-1],repeat=3):test('cells'+''.join('R' if i<0 else 'F' for i in bits),[1.2*i for i in bits])
for bits in itertools.product([1,-1],repeat=3):
 if -1 in bits:test('guard'+''.join('R' if i<0 else 'F' for i in bits),[1.2*i for i in bits])
for i in range(3):
 a=[1.3]*3;a[i]=.7;test('weak'+str(i),a)
for u in [4.75,5,5.25]:
 test('both'+str(u),usb=u);test('usb'+str(u),usb=u,press=False)
for a,b in [('T1','0'),('T2','0'),('T1','T2'),('T1','BAT'),('T2','BAT')]:test('fault'+a+b,[1.5]*3,short=a+' '+b)
for m in ['low','uvlo']:test(m,mode=m)
with open('log','w') as f:subprocess.run(['python','run.py']+[n+'.cir' for n in cases],stdout=f)
w=csv.writer(open('tests.csv','w'));w.writerow('case,end_s,maxSYS_V,endSYS_V,endP5_V,endOUT_V,usb_in_uA,Ia_uA,Ib_uA,Ic_uA,maxR68_mA,maxR69_mA,WARN_to_2V5_s'.split(','))
for n in cases:
 t,y,p,o,warn,usb,a,b,c,l,h,j,k,v=np.loadtxt(n+'.dat',skiprows=1).T
 dt=''
 if n in ['low','uvlo']:
  m=t[(t>3)&(warn<.8)][0];dt=t[(t>m)&(y<2.5)][0]-m
 w.writerow([n]+[round(x,6) for x in [t[-1],max(y),y[-1],p[-1],o[-1],-usb[-1]*1e6,-a[-1]*1e6,-b[-1]*1e6,-c[-1]*1e6,max(abs(l-j))/.22,max(abs(h-k))/.22]]+[dt])

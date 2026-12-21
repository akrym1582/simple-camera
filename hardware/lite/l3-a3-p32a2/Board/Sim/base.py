import json,itertools, numpy as np
from pathlib import Path
d=json.load(open('parts.json'))
def deck(mode,cap=1.,leak=.01,vo=4.95833):
 lines=['P32A1 '+mode,' .options reltol=0.0001 method=gear gmin=1e-12'.strip(),'.model np npn(is=6.7f bf=180 vaf=75)','.model dio d(is=3n n=1.9 rs=1)','.model fet nmos(level=1 vto=1.1 kp=16 lambda=.001)','.model pf pmos(level=1 vto=-0.8 kp=14 lambda=.001)','.model sw1 sw(ron=0.1 roff=1e12 vt=0.5 vh=.05)']
 dyn=len(mode)>1 and mode not in ('standby','stress')
 for j,n in enumerate('ABC'):
  v='1.2'
  if mode.startswith('weak'):v='0.70' if n==mode[-1] else '1.3'
  if mode=='border' and n=='C':v='1.00'
  if mode=='uvlo':v='pwl(0 1.2 3 1.2 3.1 0.92)'
  if n=='B' and mode=='low':v='pwl(0 1.2 3 1.2 3.1 0.92)'
  if n=='B' and mode=='sag':v='pwl(0 1.2 3 1.2 3.1 0.92 3.4 0.92 3.5 1.2)'
  lines.append(f'V{n} '+['T1 0','T2 T1','BAT T2'][j]+' '+v)
 lines+=['Rbat BAT VB .06','Iidle VB 0 0.1u','Ipg VB PG 0','Iqs VB SUP '+str(leak)+'u','Iq10 PG 0 '+str(leak)+'u','Roo OUT 0 2200','Rv V33 0 2k','Bv V33 0 v=min(3.3,max(0,v(P5)-.5))','Voff OFF 0 '+('pwl(0 0 3 0 3.001 3.3 3.15 3.3 3.16 0)' if mode=='off' else '0')]
 key='0' if not dyn else ('pwl(0 0 .1 0 .101 1)' if mode=='held' else 'pwl(0 0 .1 0 .101 1 1 1 1.001 0)')
 lines+=['Vkey PB 0 '+key,'Skey KEY VB PB 0 sw1','Bsup UV 0 v=0.5+0.5*tanh((v(SUP)-2.93)*200)','Ruv UV UVT 200k','Cuv UVT 0 1u','Duv UVT UV dio','Ben EN 0 v=v(SUP)*(.5+.5*tanh((v(UVT)-.632)*100))']
 if len(mode)==1:lines+=['Vmain OUT 0 '+str(vo)]
 else:lines+=['Bboost VR 0 v='+str(vo)+'*(.5+.5*tanh((v(EN)-1.1)*15))','Sreg VR OUT EN 0 sw1']
 for r,(v,code,foot,x,y,a,ns,pins) in d.items():
  ns=['0' if n=='GND' else n for n in ns]
  if r[0]=='R' and int(r[1:]) not in (14,15,17,18,20):lines.append(r+' '+' '.join(ns)+' '+v.replace('M','meg'))
  if r[0]=='C' and r not in ['C1','C2','C11']:lines.append(r+' '+' '.join(ns)+' '+(str(22*cap)+'u' if v.startswith('22') else v.split()[0]))
  if r.startswith('D') and int(r[1:])>2:lines.append(r+' '+ns[1]+' '+ns[0]+' dio')
  if r in ['Q10','Q4','Q2','Q18','Q19']:lines.append(r+' '+ns[2]+' '+ns[0]+' 0 np')
  if r=='Q17':lines+=['ML P5 GATE OUT OUT pf','Dbody P5 OUT dio','Cl P5 0 47u','Rl P5 0 22']
  if r=='Q9':lines.append('M9 SUP PG VB VB pf')
  if v=='AO3400A':
   g,s,k=ns;lines+=['M'+r[1:]+' '+k+' '+g+' '+s+' '+s+' fet','Db'+r[1:]+' '+s+' '+k+' dio']
   if r!='Q11' and not dyn and len(mode)>1:lines.append('Il'+r[1:]+' '+k+' '+s+' '+str(leak)+'u')
  if r in ['U3','U4']:
   for out,neg,pos in [ns[:3],ns[4:7][::-1]]:
    lines+=['B'+out+' X'+out+' 0 v=max(0,v(out)-1.5)*(.5+.5*tanh((v('+pos+')-v('+neg+'))*3000))','Ro'+out+' X'+out+' '+out+' 80']
 lines+=['.control','set wr_singlescale','set wr_vecnames']
 if dyn:lines+=['tran 1m 45','wrdata @.txt v(key) v(sup) v(en) v(out) v(alarm) v(warn_n) v(del) v(timeout) v(kill) v(start) v(p5) v(qual) v(gate)']
 elif len(mode)==1:lines+=['dc V'+mode+' .8 1.3 .0002','wrdata @.txt v('+mode+'p) v('+mode+'m) v(wa) v(wb) v(wc)']
 else:lines+=['op','wrdata @.txt i(va) i(vb) i(vc) v(out) v(sup) v(en)']
 return '\n'.join(lines+['.endc','.end',''])


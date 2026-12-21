from pathlib import Path
import itertools,subprocess,csv,numpy as np
terms=['0','APOS','BNEG','BPOS','CNEG','BAT']
cs=[]
for i,(u,v) in enumerate(itertools.combinations(terms,2)):
 name='lead'+str(i)
 cs.append((name,u,v))
 Path(name+'.cir').write_text(f"""Wiring fault estimate - no melting
VA A 0 1.2
RA A APOS .08
VB B BNEG 1.2
RB B BPOS .08
VC C CNEG 1.2
RC C BAT .08
RF2 APOS BNEG .02
RF3 BPOS CNEG .02
RF1 BAT FUSED .02
Ridle FUSED 0 1meg
Rx {u} x .05
Vx x {v} 0
.control
op
set wr_singlescale
set wr_vecnames
wrdata {name}.dat i(Vx) v(APOS,BNEG) v(BPOS,CNEG) v(BAT,FUSED)
.endc
.end
""")
with open('leadlog','w') as f:subprocess.run(['python','run.py']+[n+'.cir' for n,u,v in cs],stdout=f,check=True)
w=csv.writer(open('leads.csv','w'));w.writerow('from,to,fault_A,F2_A,F3_A,F1_A'.split(','))
for n,u,v in cs:
 _,i,a,b,c=abs(np.loadtxt(n+'.dat',skiprows=1));w.writerow([u,v,*np.round([i,a/.02,b/.02,c/.02],5)])

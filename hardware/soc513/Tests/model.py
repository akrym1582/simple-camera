"""Ideal monotonic discharge model. No SPICE or physical validation."""
import math,csv,itertools as it
r=505
ref=5/101
trip=ref*4
dwell=-50*math.log(1-(30/130)/.5)
imin=25230/(68*1.01)**1.016
imax=22980/(68*.99)**.94
print(f'R26 current-limit design band {imin:.1f} to {imax:.1f} mA')
print(f'Nominal trip {trip:.4f} V, dwell {dwell:.2f} ms')
# Threshold sweep, 4.75-5.25 supply, DEL droop up to 0.3 V assumed.
# +/-9 mV, input bias up to 400 nA, assumed Q13 leakage 0 to 1uA.
corners=[]
for v,drop,vio,ibp,ibm,iq,a,b,c,d in it.product((4.75,5.25),(0,.3),(-.009,.009),(-4e-7,4e-7),(-4e-7,4e-7),(0,1e-6),*[(.99,1.01)]*4):
 top,bot,s,t=100000*a,1000*b,30000*c,10000*d
 vref=(v-drop)*bot/(top+bot)+ibp*top*bot/(top+bot)
 corners.append((vref+vio)*((s+t)/t)+(iq-ibm)*s)
print('Assumed trip range',min(corners),max(corners))
assert max(corners)<.30
with open('timing.csv','w') as f:
 w=csv.writer(f);w.writerow(['C_uF','leak_uA','V_at_140ms','trip_ms','USB_enable_ms','V_at_enable'])
 for cap,leak in it.product([22,47,100,150,220,470,1000],[0,200,500,1000]):
  tau=r*cap/1000
  floor=leak*1e-6*r
  def volt(ms):return floor+(5.25-floor)*math.exp(-ms/tau)
  row=[cap,leak,round(volt(140),4)]
  if floor>=trip:
   w.writerow(row+['blocked']*3);continue
  t=tau*math.log((5.25-floor)/(trip-floor))
  en=max(t,140)+dwell
  assert volt(en)<trip and en>140
  w.writerow(row+[round(t,2),round(en,2),round(volt(en),4)])
print('28 cases pass, including inhibited enable at 500 and 1000 uA.')

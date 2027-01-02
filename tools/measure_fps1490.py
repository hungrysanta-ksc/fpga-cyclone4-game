# SPDX-License-Identifier: MIT
"""Decode the 1489 or 1490 three-game stage 3 comparison in test order."""
import sys,json,struct,re,itertools,statistics
from pathlib import Path
from hashlib import sha256
from measure_fps1489 import phases
from arm_fps1490 import OUT
from check_fps1487 import stats
un=struct.unpack_from
edition=int(sys.argv[1]) if len(sys.argv)>1 else 1489
assert edition in (1489,1490)
d=Path(sys.argv[2]) if len(sys.argv)>2 else Path.home()/'Downloads'
results=[]
for i,tail in enumerate(['',' (1)',' (2)']):
 def raw(what,ext='txt'):return (d/f'nes-{what}-debug{edition}{tail}.{ext}').read_bytes()
 b=raw('frame','bin')
 last=dict(x.split('=') for x in raw('game-last').decode().split())
 stop=raw('stop','bin')
 stages=re.findall(rf'DEBUG{edition} seq=\d+ stage=(\w+) (\d+)/(\d+) elapsed_ms=(\d+)',raw('progress').decode())
 j=max(j for j,r in enumerate(stages) if r[0]=='DISPLAY_STOPPED')
 assert [r[0] for r in stages[j-1:j+3]]==['DISPLAY_NEXT','DISPLAY_STOPPED','STOP_START','STOP_DONE']
 assert stages[-1][:3]==('MENU_PREPARED','65536','65536') and len(stop)==328 and tuple(map(int,stages[j][1:3]))==un('<III',stop)[::2]
 magic,ver,n,ack,dwt,fail,part,gen=un('<8I',b)
 assert magic==0x3531425a and ver==edition and len(b)==7616 and dwt and not fail and n==int(last['frames']) and gen==int(last['gen'])
 assert last['rt']==last['start']==last['stop']=='1' and last['err']==last['e8reason']=='0' and last['menu']=='PREPARED_RESET_HELD' and last['crc']==['1f590c8c','a86bdda9','dbb3bc30'][i]
 sent,recv=map(int,last['io'].split('/'))
 assert 5980<=ack<=6000 and n<=2016
 # io is sent/retired. A deadline can interrupt a four-credit window.
 # Only count completed final ACKs. Check this extra in-flight case
 # independently of the 1489 capture and never count it as a display.
 if sent-recv not in (0,1):
  assert edition==1490 and part==1 and sent-recv==2
  assert (last['last'],last['ack'],last['win'],last['sink'],last['plan'])==('0203','00','3','2','0')
 if edition==1489:assert part==1 and ack>=5990
 if edition==1489:assert (last['plan'],last['video'],last['sink'],last['win'],sent-recv,last['last'])==[('2','7','0','0',0,'0100'),('2','0','0','0',1,'0700'),('0','0','2','2',1,'0300')][i]
 gaps=[v*2048/84000 for v in un(f'<{n}H',b,3008)]
 t=list(itertools.accumulate(gaps))
 assert abs(t[-1]-ack*10)<15
 bins=[un('<23I',b,464+92*j) for j in range(12)]
 assert sum(r[0] for r in bins)==n and all(r[12]==16*(r[11]+r[14]) for r in bins)
 hist,marks=stats(b,n)
 z=phases(b,n)
 for peak in z['peaks']:
  meta=un('<I',b,7472+peak['bin']*12)[0]
  peak.update(changed=(meta>>8)&255,paired=(meta>>16)&63)
 over=sum(g>60 for g in gaps)
 assert z['groups']['over60']['frames']==over
 def group(lo,hi):
  h=list(map(sum,zip(*hist[lo:hi])))
  vals=[g for m,g in zip(marks,gaps) if lo<=m<hi]
  c=len(vals)
  if c==0:return None
  return [c,round(statistics.mean(vals),3),sum(g>45 for g in vals),sum(g>60 for g in vals),round(h[1]/c,2),round(h[2]/c,3),*[round(v*256/84000/c,3) for v in h[3:]]]
 def window(a,L):
  gg=[g for g,e in zip(gaps,t) if a<=e/1000<a+L]
  mm=[m for m,e in zip(marks,t) if a<=e/1000<a+L]
  return [a,len(gg)/L,sum(g>60 for g in gg),round(max(gg),1),round(100*sum(m>=10 for m in mm)/len(mm),1)]
 windows=[window(a,5) for a in range(0,60,5)]
 # The first built-in window excludes the first second. The second
 # covers [30,60) and is independent of the quantized DWT gaps.
 assert sum(e>=30000 for e in t)==int(last['w2'])
 whole=[n,n/60,over,round(sorted(gaps)[(95*n-1)//100],2),round(max(gaps),2),t[-1],gen-n,un('<2I',b,7440)]
 groups={name:group(lo,hi) for name,lo,hi in [('all',0,16),('12-17',6,9),('18-19',9,10),('20+',10,16),('24+',12,16),('28+',14,16)]}
 print(i+1,whole)
 print('groups',groups)
 print('windows',windows)
 print('timing',z['groups'])
 print('top',[(round(t[p['frame']-1]/1000,3),2*marks[p['frame']-1],*[round(p[k] or -1,2) for k in ('gap','rx','plan','out','seal_ack','release_start','start_offer','offer_read','observed_dma','probes')]) for p in sorted(z['peaks'],key=lambda p:-p['gap'])[:5]])

 halves=[]
 for j in (0,6):
  b0=list(map(sum,zip(*bins[j:j+6])))
  w=windows[j:j+6]
  halves.append(dict(fps=round(sum(a[1] for a in w)/6,3),over60=sum(a[2] for a in w),
                     **{k:round(b0[v]/b0[0],3) for k,v in dict(dirty=18,obj=14,tile_bytes=12,e0=8).items()}))
 print('halves',halves)
 logs={name:sha256(raw(name,ext)).hexdigest() for name,ext in [('game-last','txt'),('progress','txt'),('stop','bin'),('frame','bin')]}
 results.append(dict(logs=logs,last=last,whole=whole,groups=groups,windows=windows,timing=z,halves=halves))
(OUT/f'physical{edition}.json').write_text(json.dumps(results,indent=2))

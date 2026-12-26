# SPDX-License-Identifier: MIT
"""Pace BOTH warm generations, using the same prior service calibration per variant."""
from feedback_fps1384 import inputs,service,OUT,flow,patch,sys,json,product,ProcessPoolExecutor
from clock_fps1378 import cpu
from results_fps1384 import signals


def job(arg):
    trial,mode,end,ready=arg[:4]
    phase=arg[4] if len(arg)>4 else 0
    folder=OUT/f'lag{phase}' if phase else OUT
    name=f'{mode}-{end}-16000-{ready}'
    dst=folder/'pair'/trial/name
    report=dst.with_suffix('.json')
    if report.exists():return
    fw=OUT/trial
    seq,slots,delays=inputs(end)
    raw=flow.run
    consume=cpu.run
    def gather(*a):
        r,rows,t=raw(*a)
        e=[z for op,z,_ in t.bus1379 if op==225]
        kind=[b[1] for b in t.trace if b[0]==225]
        s=t.seals
        origin=s[0]+8400-phase*84
        emit=[];need=[];size=[];tile=0
        overhead=flow.overhead(fw,mode)/84
        for j,(at,k,n) in enumerate(zip(e,kind,t.sizes,strict=True),1):
            if not s[0]<at<=s[1]:continue
            if not emit:
                first=j
                assert k==1 and at>origin
            emit.append(f'[{j}]={round((at-origin)/84*21.47727)}')
            size.append(f'[{j}]={round((overhead+8*n/5.25)*21.47727)}')
            prior=max(j-4,tile if k==7 else 0)
            if prior>=first:need.append(f'[{j}]={prior}')
            if k==7:tile=j
        assert kind[first+len(emit)-2]==3
        def paced(fw,m,*args,instrument,**kw):
            def wrap(s):
                s=instrument(s)
                a='if not packet and generation==2 then'
                b='event("final",generation);waiting=true'
                assert s.count(a)==s.count(b)==1
                s='local origin2=0;local wait2=0;local emit2={'+','.join(emit)+'};local pay2={'+','.join(size)+'};local prior2={'+','.join(need)+'}\n'+s
                s=s.replace(b,b+';if generation==1 then origin2=emu.getState().masterClock end')
                return s.replace(a,"""if not packet and generation==1 then
      local j=index+1
      local prior=prior2[j]
      local due=origin2+assert(emit2[j])+wait2
      if prior then
        local extra=math.max(0,assert(returned[prior])+ROUNDTRIP+pay2[j]-due)
        wait2=wait2+extra
        due=due+extra
      end
      if emu.getState().masterClock<due then return 0 end
    end
    """.replace('ROUNDTRIP',str(round((overhead+160/5.25)*21.47727)))+a)
            return consume(fw,m,*args,instrument=wrap,**kw)
        class Captured:
            def __init__(self,*args):
                self.uc,self.symbols,self.trace=t.uc,t.symbols,t.trace
            def restart(self,q):assert q is seq
            def play_frame(self,i):return len(t.seals)==3
        with patch.object(cpu,'run',paced),patch.object(flow.consumer,'Trial',Captured):
            flow.timed(fw,seq,dst,rows,overhead,0,round(r['first']),mode)
        events=[line.split() for line in (dst/'events').read_text().splitlines()]
        assert [int(q[4]) for q in events if q[0]=='head' and q[-1]=='2']==kind[first-1:first-1+len(emit)]
        times=[int(q[1]) for q in events if q[0]=='final']
        pub=[int(q[1]) for q in events if q[0]=='publish'][-3:]
        line=[int(q[2]) for q in events if q[0]=='publish'][-3:]
        assert len(times)==len(pub)==3 and all(y>x for x,y in zip(pub,times))
        old=t.seals[1]+16000*84
        d1=[z for op,z,_ in t.bus1379 if op==209][-len(seq[2])]
        m=dict(**signals(dst),lines=line,ack_pair_ms=(times[2]-times[0])/21477.27,
             display_ms=[(y-x)/21477.27 for x,y in zip(pub,pub[1:])],
             ahead=r['ahead'],ea_us=r['ea'],first_d1_end_us=(d1-old)/84,d2_us=r['d2'],seal_us=r['seal'])
        report.write_text(json.dumps(m,indent=2))
        print(trial,name,m['lines'],m['display_ms'],flush=True)
        return r,rows,t
    with patch.object(flow.Track,'extra_empty_steps',1024,create=True),patch.object(service,'OUT',folder),patch.object(service,'input_data',lambda *_:(seq,slots,delays)),patch.object(flow,'run',gather):
        service.feedback(*arg[:4],display=False,fw=fw,results=fw)
if __name__=='__main__':
    phases='--shift' in sys.argv
    args=[int(v) for v in sys.argv[2:] if v!='--shift']
    with ProcessPoolExecutor(2) as pool:
        list(pool.map(job,product(sys.argv[1].split(','),['debug','release'],args,
                  [34000] if phases else [7000,14000,32000,34000],
                  [500,1000,2000] if phases else [0])))

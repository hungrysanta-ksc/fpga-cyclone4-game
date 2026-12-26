# SPDX-License-Identifier: MIT
"""Controlled sensitivity to one missed capture on unchanged CHR.
The two versions receive the same 3 images. Mesen consumes the ARM packets
with real 65816 credit gates. These are not measured cartridge latencies.
"""
import json,sys
from unittest.mock import patch
from prepare_fps1375 import OUT,BASE,RTL,TREE
from clock_fps1374 import Clock,layout,ClockPeer,schedule,cases,make
from pace_fps1374 import paced,cpu
import consumer_galaga1310 as consumer

def replay(fw,root,delay,miss,phase):
    seq=make(*cases['late'])
    t=Clock(fw,'debug',layout(fw,'debug'))
    t.change=-60
    t.restart(seq[:2])
    # Fixed ROM workload on both sides. Use the same phase since the
    # source changed only the first available capture, not the ROM core.
    slots=schedule(RTL/'fit01'/('wide'+phase),'u3000')[1]
    peer=t.peer=ClockPeer(slots,0,0)
    t.packets=[]
    for g in (1,2):
        assert t.play_frame(g) and peer.sent==peer.retired
    assert t.cursor==2
    t.source=seq
    pos=len(t.packets)
    t.now=0;t.observe=True;t.starts1374=[];t.first=0
    t.ready=round(84*(delay+miss*341*262*4/21.47727))
    peer.generation=3;peer.rearmed=False;t.retired=True
    for i in range(1800):
        assert t.call('nes_runtime165_step',[t.runtime])
        if peer.rearmed:break
    assert peer.rearmed and t.ready<=t.starts1374[-1]<=t.first and peer.sent==peer.retired
    begin=t.packets[pos][1]
    plan=[(j,round((at-begin)*21.47727/84),kind) for j,at,kind in t.packets[pos:]]
    assert plan[0][2]==1 and plan[-1][2]==3
    class Captured:
        def __init__(self,*args):
            self.uc=t.uc; self.symbols=t.symbols; self.trace=t.trace
        def restart(self,stream):assert stream is seq
        def play_frame(self,i):
            return sum(tx[:2]==bytes([225,3]) for tx in self.trace)==3
    with patch.object(consumer,'Trial',Captured):
        v=paced(fw,root,seq,round(begin/84),plan)
    v.update(ready_us=t.ready/84,first_d1_us=t.first/84,begin_us=begin/84,d0=len(t.starts1374))
    return v

if __name__=='__main__':
    arm=OUT/'arm01'
    assert (cpu.RTL/cpu.TREE/'sink-program.hex').read_bytes()==(OUT/'fit03'/TREE/'sink-program.hex').read_bytes()
    run=arm/sys.argv[1]
    notes={}
    for phase in ('1','2'):
        for offset in (0,4000,8000,12000):
            key=phase+'-'+str(offset)
            pair=notes[key]={}
            for label,fw,miss in [('before',BASE,1),('after',arm,0)]:
                v=pair[label]=replay(fw,run/key/label,offset,miss,phase)
                print(key,label,v['d0'],v['first_d1_us'],v['ack_interval_ms'],v['last_dma_line'],flush=True)
            assert pair['before']['ports']==pair['after']['ports']
    (run/'result.json').write_text(json.dumps(notes,indent=2))

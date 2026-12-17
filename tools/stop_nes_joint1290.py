# SPDX-License-Identifier: MIT
"""Interrupt the second 192-byte map head with the first head already retired."""
import csv
from pathlib import Path
from unittest.mock import patch
from run_nes_joint1290 import ROOT,PREV,base

def main(*,root=ROOT,board=PREV/'budget1289',arm=ROOT/'parallel',after_map=False,expected_dma=384,generation=67,output=None):
    old=base.old.prev.old
    test=old.test
    read=Path.read_text
    def inject(file,*args,**kw):
        body=read(file,*args,**kw)
        if file.name!='nes_joint1276.lua':return body
        key='pb(0)==3 and pw(8)==@STOP@'
        assert body.count(key)==1
        # The status bit stays set until the consumer samples it, even if
        # the second packet has already retired by the next status read.
        body=body.replace('local function pb(i)', 'local latch1290=false\nlocal function pb(i)')
        head="record(st,'head',pb(0))"
        assert body.count(head)==1
        body=body.replace(head,head+"""
   if pb(0)==2 and pb(1)==2 and pw(8)==@GEN@ and pw(10)==2240 then
    latch1290=true
    record(st,'request1290',pw(10))
   end""")
        if after_map:
            body=body.replace('latch1290=true','latch1290=1')
            event="record(emu.getState(),'progress',v)"
            assert body.count(event)==1
            body=body.replace(event,event+";if latch1290==1 then latch1290=true end")
        return body.replace('@GEN@',str(generation)).replace('if packet and '+key,'if latch1290==true').replace("record(emu.getState(),'stop',pw(8))",f"record(emu.getState(),'stop',{generation})")
    class Idle(Exception):pass
    class Watch(test.Bus):
        def rpc(self,*args,**kw):
            super().rpc(*args,**kw)
            if self.generation!=generation:return
            cut=next((i for i,x in enumerate(self.history) if x[3]=='stop'),None)
            if cut is not None and self.history[-1][0]-self.history[cut][0]>=2*test.PERIOD:raise Idle
    folder=output or root/('progress_stop' if after_map else 'latchedstop')
    with patch.object(Path,'read_text',inject),patch.object(test,'BOARD',board), \
         patch.object(test,'Timed',old.ClockedGuard),patch.object(test,'Bus',Watch):
        try:test.run(folder,arm/'front/row/literal/paced/merge/B03','release',24,generation,driver=old.profile77,version=1278)
        except Idle:pass
        except AssertionError as ex:
            info=ex.args[0]
            assert len(info)==4 and info[0]==generation and info[2].startswith('e4'),info
        else:raise AssertionError('missing STOP')
    with (folder/'cpu.csv').open() as f:
        events=[x for x in csv.reader(f) if x[0]==str(generation)]
    print([x for x in events if x[4] not in ('map','stop')][-6:])
    assert any(x[4]=='stop' for x in events)
    at=next(i for i,x in enumerate(events) if x[4]=='stop')
    if after_map:
        progress=next(i for i,x in enumerate(events) if x[4]=='progress')
        assert progress<at and [int(x[5])&65535 for x in events[:at] if x[4]=='dma']==[expected_dma]
    else:assert not any(x[4] in ('dma','ppu') for x in events)
    assert not any(x[4] in ('dma','ppu','consume') for x in events[at:])
    assert len((folder/'records.jsonl').read_text().splitlines())==generation-1

if __name__=='__main__':main()

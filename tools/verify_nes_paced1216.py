# SPDX-License-Identifier: MIT
"""Validate the linked cooperative receiver with all empty D0 replies."""
from pathlib import Path
import struct
import re
import sys
from test_nes_paced1216 import ROOT, ELF, cadence, Receiver, reset, read_blocks
import verify_nes_wait1214 as old


class Paced(old.Busy):
    # Each retry may include 128 calls with no transfer. Emulate the DWT
    # counter across those calls, including rollover. Wire time has already
    # elapsed when an empty reply sets the epoch; only age since then matters.
    max_calls=129*1024

    def call(self,name,args):
        if name=="nes_native165_poll":
            age=getattr(self,"age",0)
            self.uc.mem_write(0xe0001004,struct.pack("<I",(0xfffff000+age)&0xffffffff))
        result=super().call(name,args)
        if name=="nes_native165_poll":
            if not self.events:
                assert result and self.index==0 and self.insns==33
            self.age=age+3*self.insns
        return result


def guards():
    # Service other work for just under the timer interval and then just
    # over it. A STOP/reset has to disarm the pause, even with a frozen DWT.
    tested=[]
    for elapsed,stop in ((0,False),(16383,False),(16384,False),(80000,False),(1,True)):
        cpu=Receiver(ELF)
        reset(cpu)
        cpu.blocks=[b""]
        cpu.prepared=False
        now=0xffffff80
        cpu.uc.mem_write(0xe0001004,struct.pack("<I",now))
        assert cpu.poll() and len(cpu.events)==1
        if stop:
            reset(cpu)
        cpu.uc.mem_write(0xe0001004,struct.pack("<I",(now+elapsed)&0xffffffff))
        assert cpu.poll()
        assert len(cpu.events)==int(stop or elapsed>=16384)
        tested.append([elapsed,stop,len(cpu.events)])
    return tested


def breakdown(folder,log):
    events,empty,_=old.infer(folder,log)
    starts={int(g):int(t) for g,t in re.findall(r"BEGIN1214 (\d+) (\d+)",log)}
    d1={g:t-starts[g] for g,j,op,t,_ in events if j==0 and op==209}
    assert len(d1)==71
    return dict(first=sum(v for (g,j),v in empty.items() if j==0),
                later=sum(v for (g,j),v in empty.items() if j!=0),
                first_D1_from_start=[d1[g] for g in range(907,976)])


def validate(root,log):
    old.WIRE=root/"direct.hex"
    old.CANDIDATE=ELF
    stats=old.validate(root,log,Paced)
    stats["gate_cases_elapsed_stop_queries"]=guards()
    before=root.parent/"nes-window1215"
    a=breakdown(before,(before/"cap02/capture.log").read_text())
    b=breakdown(root,log)
    assert b["first"]<a["first"] and b["first"]+b["later"]==stats["polls"]
    stats["empty_by_block_1215_1216"]=[a,b]
    stats["cooperative_returns"]=b["first"]*128
    stats["deferred_call_instructions"]=stats["cooperative_returns"]*33
    stats["instructions_excluding_deferred_calls"]=(
        stats["total_instructions_to_last_D2"]-stats["deferred_call_instructions"])
    stats["warm_first_D1_delta_clocks"]=[y-x for x,y in zip(a["first_D1_from_start"],b["first_D1_from_start"])]
    initial,later=cadence(read_blocks(old.WIRE)[905][0])
    stats["retry_instructions"]=[initial,later]
    stats["first_retry_period_us"]=round((old.wire(8)+initial*.767045)/21.477272,3)
    return stats


if __name__=="__main__":
    old.WIRE=ROOT/"direct.hex"
    old.CANDIDATE=ELF
    print(guards())
    print(old.validate(ROOT,(ROOT/sys.argv[1]/"capture.log").read_text(),Paced))

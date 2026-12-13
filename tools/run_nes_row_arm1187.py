# SPDX-License-Identifier: MIT
"""Cross-check the actual M4 planner's E1 transactions against the native run."""
import argparse
import json
import bisect
import re
import collections
from pathlib import Path
import probe_nes_planner285 as m4
from unicorn import UC_HOOK_CODE,UC_HOOK_BLOCK
from unicorn.arm_const import UC_ARM_REG_R0,UC_ARM_REG_R1,UC_ARM_REG_PC,UC_ARM_REG_LR
from measure_nes_aperture1164 import ROOT


def run(source,out,carry=False):
    out.mkdir()
    p=ROOT/"tools/nes_row_emit1187.c"
    m4.build(out,extension=p,carry1188=carry,roots=("begin1187","seal1187","ack1187","cancel1187"))
    arm=m4.Planner(out/"planner.elf",None)
    arm.uc.hook_del(arm.instruction_hook)
    stream=bytearray()
    events=[]
    insns=0
    # Count decoded Thumb instructions in the executed translation blocks.
    # This is an instruction budget, including predicated instructions.
    listing=(out/"objdump.log").read_text()
    addrs=sorted(int(v,16) for v in re.findall(r"^\s*([0-9a-f]+):\s+[0-9a-f]{4}\s",listing,re.M))
    table={}
    def block(uc,address,size,user):
        nonlocal insns
        if address not in table:
            table[address]=(size,bisect.bisect_left(addrs,address+size)-bisect.bisect_left(addrs,address))
        old,count=table[address]
        if old!=size:count=bisect.bisect_left(addrs,address+size)-bisect.bisect_left(addrs,address)
        insns+=count
    def batch(uc,address,size,user):
        if uc.reg_read(UC_ARM_REG_R0)==2:
            events.append([g,insns,"E9",arm.word("batch_size285")+8,uc.reg_read(UC_ARM_REG_R1)])
    ip=arm.symbols["trace259"]&~1
    arm.uc.hook_add(UC_HOOK_CODE,batch,begin=ip,end=ip)
    arm.uc.hook_add(UC_HOOK_BLOCK,block,begin=0x08000000,end=0x0800ffef)
    def io(uc,address,size,user):
        at=uc.reg_read(UC_ARM_REG_R0);n=uc.reg_read(UC_ARM_REG_R1)
        events.append([g,insns,"E1",n,0])
        stream.extend(uc.mem_read(at,n))
        uc.reg_write(UC_ARM_REG_R0,1);uc.reg_write(UC_ARM_REG_PC,uc.reg_read(UC_ARM_REG_LR))
    ip=arm.symbols["io259"]&~1
    arm.uc.hook_add(UC_HOOK_CODE,io,begin=ip,end=ip)
    arm.uc.hook_add(UC_HOOK_CODE,arm.hook,begin=0x0800fff0,end=0x0800fff1)
    arm.call("reset285",[]);arm.call("cancel1187",[])
    d=ROOT.parent/"probes/nes-delta231/test07"
    arm.uc.mem_write(arm.symbols["palette285"],(d/"palette.bin").read_bytes())
    packets=collections.defaultdict(bytes)
    src=(source/"wire.bin").read_bytes()
    while src:
        n=19+src[13];packets[int.from_bytes(src[9:11],"little")]+=src[:n];src=src[n:]
    for g in range(1,72):
        _,rec=m4.wire(904+g)
        arm.uc.mem_write(0x20028000,rec);assert arm.call("load285",[0x20028000,len(rec)])==1
        assert arm.call("begin285",[])==1
        insns=0
        arm.call("begin1187",[g]);before=len(stream)
        assert arm.call("plan285",[4])==1
        assert arm.call("seal1187",[])==(2 if g<=2 else 1)
        assert stream[before:]==(b"" if g<=2 else packets[g]),g
        assert arm.call("commit285",[])==1
        arm.call("ack1187",[])
    (out/"events.json").write_text(json.dumps(events))
    (out/"warm-wire.bin").write_bytes(stream)
    print("M4 slot callbacks and inherited changes checked on 69 warm generations:",len(stream),"wire bytes")
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("source",type=Path);p.add_argument("out",type=Path)
    p.add_argument("--carry",action="store_true")
    a=p.parse_args();run(a.source,a.out,a.carry)

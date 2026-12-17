# SPDX-License-Identifier: MIT
"""One M4 call from stop recovery to the third SEAL, with a recorded packet source."""
from pathlib import Path
import sys
from arm_nes_restart1244 import (
    Uc, UC_ARCH_ARM, UC_MODE_THUMB, UC_MODE_MCLASS, UC_HOOK_CODE,
    UC_ARM_REG_SP, UC_ARM_REG_LR, UC_ARM_REG_PC, UC_ARM_REG_R0, UC_ARM_REG_R1,
    UC_ARM_REG_R2, UC_ARM_REG_R3, ELFFile, RAM, ROM, IO, STOP,
)


def execute(arm,feedback,negative="",*,busy=None,cycles=None,minimum_sp=None,source=None):
    u=Uc(UC_ARCH_ARM,UC_MODE_THUMB|UC_MODE_MCLASS)
    u.mem_map(ROM,0x40000)
    u.mem_map(RAM,0x10000)
    u.mem_map(0xe0001000,4096)  # DWT timestamp, no wall-time interpretation
    with (arm/"image.elf").open("rb") as f:
        elf=ELFFile(f)
        symbols={s.name:s["st_value"] for s in elf.get_section_by_name(".symtab").iter_symbols()}
        for sec in elf.iter_segments():
            if sec["p_type"]=="PT_LOAD":u.mem_write(sec["p_vaddr"],sec.data())
    assert symbols["__bss_end__"]<=RAM+0x8000 and symbols["__data_load_end"]<=ROM+0x40000
    u.mem_write(IO,b"\x70\x47"*4)
    src=source if source is not None else arm.parents[1]/"bus01"
    records=[]
    for line in (src/"egress.tsv").read_text().splitlines():
        p,b=map(bytes.fromhex,line.split("\t"))
        if p[0]==9:p=p[:-4]+(5).to_bytes(4,"little")
        records.append(p+b)
    ref=src.parent.parent/"nes-window1244/arm04/wire.txt"
    wire=[bytes.fromhex(line.split(" ",1)[1]) for line in ref.read_text().splitlines()]
    assert len(wire)==228 and len(feedback)==116 and len(records)==112
    replies=iter(feedback)
    bus=[]
    i=j=0
    instructions=0
    left=7600 if busy else 0

    def count(uc,*args):
        nonlocal instructions
        instructions+=1
        if minimum_sp is not None:
            minimum_sp[0]=min(minimum_sp[0],uc.reg_read(UC_ARM_REG_SP))
    if cycles is not None:u.hook_add(UC_HOOK_CODE,count,begin=ROM+0xc200,end=ROM+0x3ffff)

    def hook(uc,addr,_,__):
        nonlocal i,j,left
        def ret(value):uc.reg_write(UC_ARM_REG_R0,value)
        if addr==IO+2:
            return ret(int(not(negative=="guard" and j==7)))
        if addr==IO+6:
            assert uc.reg_read(UC_ARM_REG_R2)==256
            if i==len(records) or (negative=="partial" and i==48) or (negative=="onebank" and i==47):
                return ret(0)
            if negative=="oversize" and i==1:return ret(257)
            data=records[i]
            if negative=="coverage" and i==3:data=data[:10]+bytes(2)+data[12:]
            uc.mem_write(uc.reg_read(UC_ARM_REG_R1),data)
            i+=1
            return ret(len(data))
        n=uc.reg_read(UC_ARM_REG_R3)
        tx=bytes(uc.mem_read(uc.reg_read(UC_ARM_REG_R1),n))
        assert tx==wire[j],(j,tx.hex(),wire[j].hex())
        if cycles is not None:cycles.append((tx[0],n,instructions))
        bus.append(tx)
        if tx[0]==224:
            if left and j==(7 if negative=="timeout" else 5):
                rx=busy
                if j==7:
                    from arm_nes_restart1244 import response
                    rx=response(1,2,retired=1)
                left-=1
                j-=1
            else:
                rx=next(replies)
                if negative=="crc" and j==0:rx=rx[:-1]+bytes([rx[-1]^1])
                if negative=="identity" and j==97:
                    from arm_nes_restart1244 import response
                    rx=response(2,47,rx[7:15]+bytes([rx[15]^1])+rx[16:19])
            uc.mem_write(uc.reg_read(UC_ARM_REG_R2),rx)
        j+=1
        ret(1)
    u.hook_add(UC_HOOK_CODE,hook,begin=IO,end=IO+6)
    sp=RAM+0xffe0
    for reg,val in zip([UC_ARM_REG_R0,UC_ARM_REG_R1,UC_ARM_REG_R2,UC_ARM_REG_R3],
                       [RAM+0x8000,IO+1,IO+3,0]):
        u.reg_write(reg,val)
    u.mem_write(sp,(64 if negative=="timeout" else 4096).to_bytes(4,"little")+(IO+7).to_bytes(4,"little"))
    u.reg_write(UC_ARM_REG_SP,sp)
    u.reg_write(UC_ARM_REG_LR,STOP+1)
    u.emu_start(symbols["recover1245"]|1,STOP,count=40000000)
    assert u.reg_read(UC_ARM_REG_PC)==STOP
    assert u.reg_read(UC_ARM_REG_R0)==int(not negative),(negative,i,j,left)
    if negative:
        assert j==dict(oversize=6,guard=7,crc=1,coverage=10,identity=98,partial=100,onebank=98,timeout=7)[negative]
        if negative=="timeout":assert left==7600-64
        return
    assert not left and i==112 and j==228 and next(replies,None) is None
    return bus,records


def check(arm,bus):
    from functools import partial
    from unittest.mock import patch
    import pace_nes_restart1244 as pace
    feedback=[bytes.fromhex(s) for s in (bus/"feedback.txt").read_text().splitlines()]
    run=partial(execute,source=bus)
    for case in ("oversize","guard","crc","coverage","identity","partial","onebank"):
        run(arm,feedback,case)
    with patch.object(pace,"execute",run):
        return pace.schedule(arm,bus)


def stack(arm,bus):
    minimum=[RAM+0xffe0]
    feedback=[bytes.fromhex(s) for s in (bus/"feedback.txt").read_text().splitlines()]
    execute(arm,feedback,source=bus,cycles=[],minimum_sp=minimum)
    assert minimum[0]>RAM+0x8100
    return RAM+0xffe0-minimum[0]


if __name__=="__main__":
    result=check(*map(Path,sys.argv[1:3]))
    print(len(result),sum(result))

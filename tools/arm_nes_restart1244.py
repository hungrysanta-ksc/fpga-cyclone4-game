# SPDX-License-Identifier: MIT
"""Execute the Cortex-M4 sender twice: predict, then use exact FPGA replies."""
import binascii
from pathlib import Path
import sys
import tempfile
from cost_nes_strip868 import GCC, run, ROOT, ELFFile
from unicorn import Uc,UC_ARCH_ARM,UC_MODE_MCLASS,UC_MODE_THUMB,UC_HOOK_CODE
from unicorn.arm_const import (UC_ARM_REG_SP,UC_ARM_REG_LR,UC_ARM_REG_PC,
    UC_ARM_REG_R0,UC_ARM_REG_R1,UC_ARM_REG_R2,UC_ARM_REG_R3)

FW=ROOT/"src/nes/firmware"
BASE=ROOT.parent/"probes/nes-window1244"
SOURCE=BASE/"segment02/stop-6"
RAM=0x20000000
ROM=0x08000000
IO=ROM+0x8000
STOP=IO+4


def build(out):
    with tempfile.TemporaryDirectory() as tmp:
        wd=Path(tmp)
        for n in ("nes_sink_window184.c","nes_sink_window184.h","nes_restart1244.inc"):
            (wd/n).write_bytes((FW/n).read_bytes())
        (wd/"run.c").write_text('#include "nes_sink_window184.c"\n#include "nes_restart1244.inc"\n')
        run([GCC/"arm-none-eabi-gcc.exe","-Os","-Wall","-Werror","-mcpu=cortex-m4","-mthumb",
             "-fstack-usage","-c","run.c","-o","run.o"],wd,"build")
        libc=GCC.parent/"arm-none-eabi/lib/thumb/v7e-m/nofp/libc.a"
        (wd/"libc.a").write_bytes(libc.read_bytes())
        run([GCC/"arm-none-eabi-ld.exe","-Ttext=0x08000000","-e","restart1244","run.o","libc.a","-o","test.elf"],wd,"link")
        for file in wd.iterdir():
            if file.suffix in (".elf",".su",".log"):(out/file.name).write_bytes(file.read_bytes())


def response(flags,i=0,ack=bytes(12),retired=None):
    data=bytes([247,flags])+i.to_bytes(2,"big")+(i if retired is None else retired).to_bytes(2,"big")+ack
    c=0
    for b in data:
        c^=b
        for _ in range(8):c=((c<<1)^(7 if c&128 else 0))&255
    return bytes([0])+data+bytes([c])


def execute(out,feedback=None,negative="",*,busy=None,cycles=None):
    u=Uc(UC_ARCH_ARM,UC_MODE_THUMB|UC_MODE_MCLASS)
    u.mem_map(ROM,0x10000)
    u.mem_map(RAM,0x10000)
    with (out/"test.elf").open("rb") as f:
        elf=ELFFile(f)
        symbols={s.name:s["st_value"] for s in elf.get_section_by_name(".symtab").iter_symbols()}
        for sec in elf.iter_segments():
            if sec["p_type"]=="PT_LOAD" and ROM<=sec["p_vaddr"]<IO:u.mem_write(sec["p_vaddr"],sec.data())
    u.mem_write(IO,b"\x70\x47"*3)
    bus=[]
    replies=iter(feedback) if feedback else None
    receipts=(SOURCE/"receipts.bin").read_bytes()
    tx_count=0
    waits=7600 if busy else 0
    instructions=0
    if cycles is not None:
        def count(*args):
            nonlocal instructions
            instructions+=1
        u.hook_add(UC_HOOK_CODE,count,begin=ROM,end=IO-1)

    def hook(uc,addr,_,__):
        nonlocal tx_count, waits
        if addr==IO+2:
            uc.reg_write(UC_ARM_REG_R0,int(not (negative=="guard" and tx_count==2)))
            return
        n=uc.reg_read(UC_ARM_REG_R3)
        tx=bytes(uc.mem_read(uc.reg_read(UC_ARM_REG_R1),n))
        if cycles is not None:
            cycles.append((tx[0],len(tx),instructions))
        if tx[0]==0xe0:
            if tx_count==(2 if negative=="timeout" else 1) and waits:
                waits-=1
                busy_rx=response(1,2,retired=1) if tx_count==2 else busy
                uc.mem_write(uc.reg_read(UC_ARM_REG_R2),busy_rx)
                bus.append(tx)
                uc.reg_write(UC_ARM_REG_R0,1)
                return
            if tx_count==0:
                flags=[32,32,48,0][len(bus)]
                rx=response(flags)
                if negative=="crc" and not bus:rx=rx[:-1]+bytes([rx[-1]^1])
            else:
                ack=receipts[12*tx_count-12:12*tx_count]
                if negative=="identity" and tx_count==47:ack=ack[:8]+bytes([ack[8]^1])+ack[9:]
                rx=response(2,tx_count,ack)
            if replies:
                actual=next(replies)
                assert actual[1:]==rx[1:],(len(bus),actual.hex(),rx.hex())
                rx=actual
            uc.mem_write(uc.reg_read(UC_ARM_REG_R2),rx)
        else:
            assert tx[0]==225 and binascii.crc_hqx(tx,65535)==0
            tx_count+=1
        bus.append(tx)
        uc.reg_write(UC_ARM_REG_R0,1)
    u.hook_add(UC_HOOK_CODE,hook,begin=IO,end=IO+2)
    def call(name,*args):
        sp=RAM+0xffe0
        for reg,val in zip([UC_ARM_REG_R0,UC_ARM_REG_R1,UC_ARM_REG_R2,UC_ARM_REG_R3],args):
            u.reg_write(reg,val)
        u.mem_write(sp,(64 if negative=="timeout" else 4096).to_bytes(4,"little"))
        u.reg_write(UC_ARM_REG_SP,sp);u.reg_write(UC_ARM_REG_LR,STOP+1)
        u.emu_start(symbols[name]|1,STOP,count=30000000)
        assert u.reg_read(UC_ARM_REG_PC)==STOP
        return u.reg_read(UC_ARM_REG_R0)

    if not call("restart1244",RAM,IO+1,IO+3,0):
        assert negative=="crc"
        return
    records=[]
    for i,row in enumerate((SOURCE/"arrivals.tsv").read_text().splitlines()):
        p,b=map(bytes.fromhex,row.split("\t"))
        data=p+b
        if p[0]==9:data=p[:-4]+(5).to_bytes(4,"little")
        if negative=="coverage" and i==3:data=data[:10]+bytes(2)+data[12:]
        u.mem_write(RAM+512,data)
        if not call("packet1244",RAM,RAM+512,len(data)):
            if negative=="timeout":
                assert i==1 and waits==7600-64 and len(bus)==71
                return
            assert (negative,i) in (("identity",46),("guard",1),("coverage",3)),(negative,i,len(bus))
            return
        sent=next(tx[1:-2] for tx in reversed(bus) if tx[0]==225)
        if p[0]==7:
            assert sent[:12]+b"\4"+sent[13:20]==p and sent[32:]==b
            assert sent[20:32]==bytes([1,p[1]])+p[14:16]+p[10:12]+p[8:10]+p[16:20]
        else:assert p==sent
        records.append(p+b+receipts[i*12:i*12+12])
    assert not waits and not negative and len(records)==112 and (not replies or next(replies,None) is None)
    return bus,records


def prepare(out):
    out.mkdir()
    build(out)
    for neg in ("crc","identity","guard","coverage"):execute(out,negative=neg)
    bus,records=execute(out)
    with (out/"wire.txt").open("w") as f:
        for tx in bus:print(len(tx),tx.hex(" "),file=f)
    with (out/"expected.txt").open("w") as f:
        for data in records:print(len(data),data.hex(" "),file=f)
    return len(bus)


if __name__=="__main__":
    print(prepare(Path(sys.argv[1])))

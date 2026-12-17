# SPDX-License-Identifier: MIT
"""Couple the 1173 M4 driver to 1172 output, collector and recovery guards."""
import argparse
from pathlib import Path
import json
import sys

import measure_nes_dma1173 as dma
from measure_nes_dma1173 import RX,TX,TC,SPI,DMA,CS,ROOT,sha,pair
import verify_nes_early1172 as linked


def guards(a,arm):
    # Stop the actual pair during each exchange. A failed DMA lease may
    # return to the old path only once both streams have stopped.
    engine=dma.Engine(arm)
    uc=arm.uc
    packets=dma.replies(a,957)
    original=pair.snapshot(arm),bytes(uc.mem_read(SPI,0x14000))
    def restore(record):
        state,io=record
        pair.restore(arm,state)
        uc.mem_write(SPI,io)
    def check_off():
        assert not (engine.get(RX)|engine.get(TX))&1
        assert engine.get(CS)==16 and engine.get(SPI+4)&3==0
    counts={}
    for i in range(20,26):
        restore(arm.samples[i])
        b=packets[i]
        target=engine.check(i,2,len(b))
        engine.call("begin",3,ok=0)
        engine.call("release",i,ok=0)
        engine.call("take",i,pair.SCRATCH,ok=0)
        uc.mem_write(target,b[:len(b)//2])
        engine.put(RX+4,len(b)//2)
        engine.call("stop")
        counts[str(i)]=engine.log[-1][1]
        check_off()
        engine.put(DMA,TC)
        engine.call("irq",ok=0)
        engine.call("take",i,pair.SCRATCH,ok=0)
        assert arm.call("cancel1170",[1])==1
        assert arm.call("seal1170",[])==0
        assert arm.call("open1170",[955,38,24])==0
        if i==25:
            one=pair.full(a,arm,957)
            pair.reply(arm,957)
            two=pair.full(a,arm,958)
            assert len(one)==len(two)==4096
        engine.call("begin",0x1234)
        engine.check(20,0x1234,70)
        assert not engine.get(DMA)&TC
        engine.call("irq",ok=0)
        engine.call("stop")
    faults=["partial_rx","partial_tx","tx_error","rx_error","no_tx_tc","overrun","tag","busy"]
    for fault in faults:
        restore(arm.samples[25])
        engine.complete(packets[25])
        if fault=="partial_rx":engine.put(RX+4,1)
        if fault=="partial_tx":engine.put(TX+4,1)
        if fault=="tx_error":engine.put(DMA,1<<25)
        if fault=="rx_error":engine.put(DMA,1<<3)
        if fault=="no_tx_tc":engine.put(DMA,32)
        if fault=="overrun":engine.put(SPI+8,64)
        if fault=="tag":uc.mem_write(engine.get(RX+12)+3,b"\xc0")
        if fault=="busy":engine.put(SPI+8,128)
        engine.call("irq",ok=0)
        check_off()
        engine.call("take",25,pair.SCRATCH,ok=0)
        if fault=="busy":
            engine.call("stop",ok=0)
            engine.call("begin",4,ok=0)
            engine.put(SPI+8,0)
        engine.call("stop")
        check_off()
    restore(original)
    return dict(stop_ins=counts,faults=faults,cold_after_rx25=[len(one),len(two)])


def measure(a,arm,f,cap,prior,irq,delay):
    held=pair.snapshot(arm)
    sensitivity={}
    for cost in (4,8):
        _,t=dma.measure(a,arm,f,cap,prior,irq,delay,cost)
        sensitivity[str(cost)]=t["staged"]
        pair.restore(arm,held)
    jobs,t=dma.measure(a,arm,f,cap,prior,irq,delay)
    t["staged_by_arbitration"]=sensitivity
    if f.g==957:t["guards"]=guards(a,arm)
    return jobs,t


def finalize(a,result,compare=True):
    ref=ROOT/"analysis/nes-early1172.json"
    old=json.loads(ref.read_bytes())
    # GCC's temporary stubs object has a random file symbol in .strtab.
    # Compare everything except that non-loadable string table.
    from elftools.elf.elffile import ELFFile
    import hashlib
    def image(path):
        data=bytearray(path.read_bytes())
        with path.open("rb") as stream:
            elf=ELFFile(stream)
            tab=elf.get_section_by_name(".strtab")
            assert not tab["sh_flags"]&2
            start,size=tab["sh_offset"],tab["sh_size"]
            assert all(seg["p_offset"]+seg["p_filesz"]<=start for seg in elf.iter_segments()
                       if seg["p_type"]=="PT_LOAD")
            data[start:start+size]=bytes(size)
        return hashlib.sha256(data).hexdigest()
    result["elf_without_strtab"]=image(a.out/"arm/planner.elf")
    assert result["elf_without_strtab"]==image(a.link/"arm/planner.elf")
    result["scope"]=__doc__
    result["limits"][1:2]=[
        "RX20..25 execute M4 DMA register, IRQ and slot code. RX0..19 and outputs retain 1172 costs.",
        "Peripheral completions, NVIC dispatch, 24 entry/exit clocks, 2 clocks/byte contention modeled.",
        "SPI1 exclusive lease. No physical IRQ jitter, board timing, installed firmware or FPS claim."]
    result["files"].update({p.name:sha(p) for p in (ref,Path(__file__),Path(dma.__file__),dma.DRIVER,
                              *sorted((a.out/"arm").glob("stm32f*.h")))})
    result["elf_text_data_bss"]=list(map(int,(a.out/"arm/size.log").read_text().splitlines()[-1].split()[:3]))
    for lead,case in result["phases"].items():
        prior=old["phases"][lead]
        case["ack_delta1172"]=[x["ack"]-y["ack"] for x,y in zip(case["cpu"],prior["cpu"])]
        case["side_delta1172"]=[x["side"]-y["side"] for x,y in zip(case["timing"],prior["timing"])]
        if compare:assert case["gap"]<=prior["gap"] and max(case["ack_delta1172"])<=0
        assert all(t["staged"]<=0 for t in case["timing"])


init=dma.init
if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("out","link","pair","capture","second","stimulus","inputs","wire","following","rom","board","bin",
              "mesen","legacy-client-trace","legacy-packets"):
        p.add_argument("--"+k,type=Path,required=True)
    linked.verify(p.parse_args(),sys.modules[__name__])

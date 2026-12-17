# SPDX-License-Identifier: MIT
"""Verify foreground SPI1, dual DMA, control traffic and cancellation."""
from pathlib import Path
import argparse
import json
import sys
import measure_nes_bus1174 as bus
import verify_nes_dma1173 as tail
import verify_nes_early1172 as linked
from measure_nes_bus1174 import pair, SPI, DMA, RX, TX, CS, ROOT
from measure_nes_dma1173 import sha

init=bus.init
ack_bus=bus.ack_bus


def guards(a,arm):
    result=tail.guards(a,arm)
    port=arm.port
    uc=arm.uc
    held=pair.snapshot(arm),bytes(uc.mem_read(SPI,0x14000))
    def restore(snapshot):
        pair.restore(arm,snapshot[0])
        uc.mem_write(SPI,snapshot[1])
    def refused():
        assert arm.call("seal1170",[])==0
        assert arm.call("open1170",[955,38,24])==0
        assert arm.call("send1174",[4,957,0,0])==0
        assert not port.get(SPI+4)&3 and port.get(CS)==16
        assert not (port.get(RX)|port.get(TX))&1
    errors=[]
    for label,state in arm.front_states.items():
        _,_,fn,args,tx,rx=state
        for failure in ("timeout","overrun"):
            if len(tx)<=8:continue
            restore(state)
            port.exchange(fn,args,tx,rx,failure)
            refused()
            errors.append([label,failure])
        if label=="rx0":
            restore(state)
            assert arm.call("front1174",[0,0,args[2]])==0
            assert arm.call("front1174",[1,1,args[2]])==0
            assert arm.call("acquire1174",[])==0
        if label=="approve":
            restore(state)
            assert arm.call("abort1174",[])==1
            refused()
    for i in range(20,26):
        restore(arm.samples[i])
        assert arm.call("send1174",[0,957,15,132])==0
        assert arm.call("detach1174",[])==0
        assert arm.call("abort1174",[])==1
        refused()
        if i==25:
            assert len(pair.full(a,arm,957))==4096
            pair.reply(arm,957)
            assert len(pair.full(a,arm,958))==4096
    # Delay the next ready watermark across an IRQ. Do not assert CS
    # or consume stale RAM. Owner cancels on expiry and retries cold.
    restore(arm.samples[20])
    uc.mem_write(arm.symbols["available1174"],bytes([21]))
    port.complete(bus.dma.replies(a,957)[20])
    port.call("irq")
    assert port.get(CS)==16 and not port.get(SPI+4)&3
    assert arm.call("take1173",[21,0])==0
    assert arm.call("abort1174",[])==1
    refused()
    restore(held)
    result.update(foreground=errors,late_watermark=True,abort_to_cold=True)
    return result


def measure(a,arm,f,cap,prior,irq,delay):
    held=pair.snapshot(arm)
    _,stress=bus.measure(a,arm,f,cap,prior,irq,delay,8)
    pair.restore(arm,held)
    jobs,t=bus.measure(a,arm,f,cap,prior,irq,delay)
    t["staged_at_8"]=stress["staged"]
    assert stress["staged"]<0
    if f.g==957:t["guards"]=guards(a,arm)
    return jobs,t


def finalize(a,result):
    tail.finalize(a,result,compare=False)
    ref=ROOT/"analysis/nes-dma1173.json"
    old=json.loads(ref.read_bytes())
    result["scope"]=__doc__
    result["limits"]=[
        "M4 firmware diagnostic, not a production link. SPI shift timing, readiness watermark, interrupt and register effects modeled.",
        "Four-byte output envelopes diagnostic. Output RTL consumes decoded data. E0 and E8 replies synthesized from measured ACK and reference status.",
        "Metadata omission checks and legacy fallback scope retained from 1172. No physical timing or FPS claim."]
    result["files"].update({p.name:sha(p) for p in
        (Path(__file__),Path(bus.__file__),bus.DRIVER,Path(linked.__file__),ref)})
    for lead,case in result["phases"].items():
        prior=old["phases"][lead]
        case["ack_delta1173"]=[x["ack"]-y["ack"] for x,y in zip(case["cpu"],prior["cpu"])]
        case["gap_delta1173"]=case["gap"]-prior["gap"]
        for t in case["timing"]:
            assert len(t["overhead"])==25 and len(t["spi"])==31
            assert t["staged"]<0


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("out","link","pair","capture","second","stimulus","inputs","wire","following","rom","board","bin",
              "mesen","legacy-client-trace","legacy-packets"):
        p.add_argument("--"+k,type=Path,required=True)
    linked.verify(p.parse_args(),sys.modules[__name__])

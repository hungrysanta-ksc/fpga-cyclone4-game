# SPDX-License-Identifier: MIT
"""Recheck the paired display after removing output and prefix staging copies."""
import argparse
import json
import sys
from pathlib import Path
import measure_nes_stream1175 as stream
import verify_nes_bus1174 as base
import verify_nes_early1172 as linked
from measure_nes_stream1175 import pair, ROOT, init, ack_bus
from measure_nes_dma1173 import SPI, CS, sha


def check_spans(arm):
    # Check real command and payload locations on the actual M4, including
    # the second span. Reject a short range before the first SPI clock.
    saved=pair.snapshot(arm),bytes(arm.uc.mem_read(SPI,0x14000))
    def restore(state):
        pair.restore(arm,state[0])
        arm.uc.mem_write(SPI,state[1])
    first=arm.front_states["rx19"]
    restore(first)
    args=first[3].copy()
    args[2]+=1
    assert not arm.call("front1174",args)
    assert arm.port.get(CS)==16
    for label,offset in (("OAM",20),("changes",164)):
        snap=arm.front_states[label]
        restore(snap)
        fn,args,tx,rx=snap[2:]
        assert not arm.call("send1174",args[:3]+[args[3]-1])
        assert arm.port.get(CS)==16
        # Force overrun on the first byte of the last span.
        arm.port.exchange(fn,args,tx,rx,("overrun",offset+1))
        assert not arm.call("seal1170",[])
        assert not arm.call("open1170",[955,38,24])
    restore(saved)
    return dict(unaligned_prefix=True,short_packet=2,last_span_overrun=2)


def measure(a,arm,f,cap,prior,irq,delay):
    held=pair.snapshot(arm)
    stress={}
    if f.g==957:
        # Extra service latency in host clocks at EACH of six TC events.
        # Bound readiness only. Do not extrapolate from readiness to FPS.
        for us in (50,60,70):
            _,t=stream.measure(a,arm,f,cap,prior,irq,delay,2,84*us)
            assert sum(op=="irq" for op,_ in t["dma"])==6
            stress[str(us)]=t["staged"]
            pair.restore(arm,held)
        print("IRQ sweep",delay,stress,flush=True)
    jobs,t=base.measure(a,arm,f,cap,prior,irq,delay)
    if stress:
        t["extra_us_per_irq"]=stress
        t["guards"].update(check_spans(arm))
    return jobs,t


def finalize(a,result):
    base.finalize(a,result)
    ref=ROOT/"analysis/nes-bus1174.json"
    old=json.loads(ref.read_bytes())
    result["scope"]=__doc__
    result["files"].update({p.name:sha(p) for p in
        (Path(__file__),Path(stream.__file__),stream.DRIVER,ref)})
    for lead,case in result["phases"].items():
        prior=old["phases"][lead]
        case["ack_delta1174"]=[x["ack"]-y["ack"] for x,y in zip(case["cpu"],prior["cpu"])]
        case["gap_delta1174"]=case["gap"]-prior["gap"]
        assert result["collector"][lead]["responses"]==old["collector"][lead]["responses"]
        for t,b in zip(case["timing"],prior["timing"]):
            assert t["staged"]<b["staged"]
            assert [(op,y-x) for op,x,y in t["spi"]]==[(op,y-x) for op,x,y in b["spi"]]
            t["saved_setup_host_clocks"]={x[0]:sum(y[1:])-sum(x[1:])
                for x,y in zip(t["overhead"],b["overhead"])}
        # JSON stores the generation keys of map_coverage as strings.
        assert json.loads(json.dumps(case["recovery"]))==prior["recovery"]


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("out","link","pair","capture","second","stimulus","inputs","wire","following","rom","board","bin",
              "mesen","legacy-client-trace","legacy-packets"):
        p.add_argument("--"+k,type=Path,required=True)
    linked.verify(p.parse_args(),sys.modules[__name__])

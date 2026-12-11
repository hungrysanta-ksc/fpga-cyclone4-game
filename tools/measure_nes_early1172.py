# SPDX-License-Identifier: MIT
"""Measure a bounded SPI input queue and early OAM for the retained pair."""
import argparse
import json
from pathlib import Path
from types import SimpleNamespace

import measure_nes_link1171 as link
import measure_nes_pair1170 as pair
import verify_nes_pair1170 as collector
from measure_nes_link1171 import FRAME, TB, ROOT, master, live, sha
import tempfile

SOURCE=ROOT/"tools/nes_early1172.c"


def generate(a,arm,f,cap):
    rows,seal=pair.rows.capture(cap/"rows1167.txt")
    stim=(a.stimulus/f"frame{f.g}.hex").read_text().splitlines()
    prev=(a.inputs/f"frame{f.g-1}.metadata").read_bytes()[5152:5173]
    fine=lambda y:(int(stim[(8+y)*341+1],16)>>86)&7
    a.side={f.g:(prev,fine(0))}
    jobs=pair.issue(a,arm,f.g,cap)
    assert jobs[1]==f.burst and jobs[2]==(a.pair/str(f.g)/"arm/plan.bin").read_bytes()
    packet=bytes(arm.uc.mem_read(arm.symbols["patch1172"],137))
    diff=[(k,x,y) for k,(x,y) in enumerate(zip(packet,f.side)) if x!=y]
    print("generated",f.g,diff[:12],jobs[0][-5:],flush=True)
    assert packet==f.side
    # Reconstruct the 224 expected scroll pairs from actual capture rows.
    trace=[]
    for r in rows:
        y=r["y"]
        if r["patch"]:
            x=0
            v=(sum(p["patch"] for p in rows[:y])-y-1)&1023
        else:
            if r["changed"]:col=r["column"]
            x=col*8+fine(y)
            v=((r["group"]+r["changed"]-1)*8+r["fine"]-y-1)&1023
        trace.append((x,v))
    expanded=[]
    for k in range(116,136,5):
        val=tuple(int.from_bytes(packet[p:p+2],"little") for p in (k+1,k+3))
        expanded.extend([val]*packet[k])
    assert len(expanded)==224 and expanded==trace,[(y,x,v) for y,(x,v) in enumerate(zip(expanded,trace)) if x!=v][:3]
    f.side=packet
    f.scroll=expanded
    return jobs


def schedule(jobs,previous,irq,delay,f,depth,cost=128):
    # Charge all work before rx19 as on 1170. After it the SPI engine
    # may fill only a free buffer. No CPU use before the last byte.
    t=pair.timeline(jobs,previous,irq,delay)
    work,burst,plan,_=jobs
    spi=t["spi"][:20]
    service=master(irq["entry_exit"]+3*irq["timer_ins"])
    tick=master(irq["entry_exit"]+3*max(irq["tick_ins"]))
    cpu=bus=spi[-1][2]+service
    free=[bus]*depth
    steps=[]
    tail=next(i for i,r in enumerate(work) if r["name"]=="prefix1168")
    for r in work[tail:]:
        n=r["rx"] if r["name"]!="prefix1168" else 0
        if n:
            begin=max(bus,free.pop(0),r["at"]+34)+master(cost)
            end=begin+master(n*256)
            spi.append([f"rx{len(spi)}",begin,end])
            bus=end+service
            # Delay CPU even if DMA overlapped useful work. Reserve bus
            # arbitration for both TX dummy and RX plus IRQ and setup.
            cpu=max(cpu,bus)+master(cost+2*n)+service
        start=cpu
        cpu+=master(r["ins"]*3)
        steps.append([r["name"],start,cpu])
        if n:free.append(cpu)
        if r["name"]=="issue1172":
            cpu+=master(f.ins*3)
            packed=cpu
    assert len(spi)==26
    # All input bytes must have arrived. Transmit before computing the
    # last row, without assuming an asynchronous output engine.
    def send(op,n,ready):
        nonlocal bus
        begin=max(bus,ready)
        end=begin+master(n*256)
        spi.append([op,begin,end])
        bus=end+service
    send("OAM",136,packed+master(cost))
    send("scroll",41,bus)
    side=bus
    # Defer the last row work until the scroll transaction completes.
    remaining=cpu-steps[-3][1]
    shift=side-steps[-3][1]
    for task in steps[-3:]:
        task[1:]=[x+shift for x in task[1:]]
    send("changes",len(burst)+4,side+remaining+master(177*2+cost)+service)
    send("E9",len(plan)+4,bus)
    staged=bus+2*tick
    send("approve",4,max(0,staged))
    offset=(f.g-956)*FRAME
    assert all(x[2]<=y[1] for x,y in zip(spi,spi[1:]))
    return dict(start=bus+offset,side=side+offset,spi=spi,staged=staged,packed=packed,
                tasks=steps,depth=depth,ack_delay=delay,extra_check=f.ins,
                assembly=next(r["ins"] for r in work if r["name"]=="issue1172"))
if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("out","pair","capture","second","stimulus","inputs","wire","following","rom","board","bin","mesen","legacy-client-trace","legacy-packets"):
        p.add_argument("--"+k,type=Path,required=True)
    a=p.parse_args()
    a.out=a.out.resolve()
    ref,frames=link.inputs(a)
    a.early1172=SOURCE
    arm=pair.init(a,a.out/"arm")
    prior=arm.prior
    cases={};jobs_list=[]
    for f,cap in zip(frames,(a.capture,a.second)):
        jobs=generate(a,arm,f,cap)
        jobs_list.append((jobs,prior))
        prior=pair.reply(arm,f.g)
    for lead in (6,24):
        ts=[schedule(job,prev,ref["irq"],0,f,2) for (job,prev),f in zip(jobs_list,frames)]
        key=str(lead)
        cpu=link.run_cpu(a,frames,lead,ts,True,a.out/key)
        cases[key]=dict(cpu=cpu,timing=ts,lead=lead,guards={})
        for fault in ("side","data","reference","stop"):
            bad=link.run_cpu(a,frames,lead,ts,True,a.out/(key+"-"+fault),fault)
            assert bad[0]==cpu[0] and bad[1]["show"]==-1
            assert bad[1]["opened"]==int(fault=="stop")
            cases[key]["guards"]["stop_upload" if fault=="stop" else fault]=bad[1]["opened"]
    link.rtl(a,frames,cases,origin=-80000)

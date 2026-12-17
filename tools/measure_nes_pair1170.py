# SPDX-License-Identifier: MIT
"""Sequential RAM/ARM/65816/RTL trace coupling for two successive NES pages."""
import argparse
import json
import os
import shutil
import struct
import tempfile
from pathlib import Path
from types import SimpleNamespace

import measure_nes_ram1169 as ram
import measure_nes_rows1167 as rows
import measure_nes_live1166 as live
from measure_nes_live1166 import m4, ROOT, sha, UC_HOOK_CODE, master
from measure_nes_dma1162 import FRAME_CLOCKS
from measure_nes_aperture1164 import independent_reference

SOURCE=ROOT/"tools/nes_pair1170.c"
SCRATCH=0x20028000
SHAPES={956:(8,8),957:(38,24)}


def init(a,out):
    out.mkdir()
    pilot=getattr(a,"early1172",None)
    extra=("issue1172",) if pilot else ()
    if getattr(a,"dma1173",False):
        extra+=("begin1173","irq1173","take1173","release1173","stop1173")
    if getattr(a,"bus1174",False):
        if getattr(a,"stream1175",False):extra+=("stream1175",)
        extra+=("start1174","abort1174","front1174","acquire1174","detach1174","send1174","control1174")
    m4.build(out,extension=pilot or SOURCE,roots=rows.ROOTS+extra+("open1170","seal1170","reply1170",
             "cancel1170","route1170","poll1170","rearm1170","suffix1168","prefix1168","tail1168"))
    arm=m4.Planner(out/"planner.elf",None)
    arm.uc.hook_del(arm.instruction_hook)
    arm.uc.hook_add(UC_HOOK_CODE,arm.hook,begin=0x0800fff0,end=0x0800fff1)
    arm.call("reset285",[])
    arm.uc.mem_write(arm.symbols["palette285"],(a.inputs/"palette.bin").read_bytes())
    arm.page=arm.symbols["video285"]+arm.call("layout285",[0])+2048
    for g in range(905,956):
        _,raw=m4.wire(g,a.wire)
        arm.uc.mem_write(SCRATCH,raw)
        for fn,args in (("load285",[SCRATCH,len(raw)]),("begin285",[]),("plan285",[4]),
                        ("commit285",[]),("acknowledge1166",[37])):
            if g==955 and fn=="commit285":
                arm.uc.hook_add(UC_HOOK_CODE,arm.hook,begin=0x08000000,end=0x0800ffef)
                arm.uc.ctl_remove_cache(0x08000000,0x0800ffff)
                start=arm.instructions
            assert arm.call(fn,args)==1,(g,fn)
    arm.prior=arm.instructions-start
    return arm


def issue(a,arm,g,cap,case=None):
    events,seal=rows.capture(cap/"rows1167.txt")
    if case:ram.verify(cap,events,case)
    tail=struct.unpack("<165H",arm.uc.mem_read(arm.symbols["input285"]+24*66,330))
    assert rows.valid(events,tail)
    cfg=SimpleNamespace(pair=g,shape=SHAPES[g],side=getattr(a,"side",None))
    work,burst,plan=rows.execute(cfg,arm,None,events,seal,arm.page,SCRATCH,SCRATCH+512,"compact")
    pages=[(a.inputs/f"frame{i}.metadata").read_bytes()[2048:3584] for i in (g-2,g)]
    actual=bytes(arm.uc.mem_read(arm.page,1536))
    assert actual==pages[1],(g,sum(x!=y for x,y in zip(actual,pages[1])))
    oracle=independent_reference(*pages)
    oracle=struct.pack("<4H",37,g-2,g,((g&1)<<15)+SHAPES[g][1])+oracle[8:]
    assert burst.endswith(oracle)
    applied=bytearray(pages[0])
    for k,v in struct.iter_unpack("<HH",burst[8:-len(oracle)]):
        struct.pack_into("<H",applied,2*k,v)
    assert applied==actual
    return work,burst,plan,pages


def reply(arm,g):
    t=arm.instructions
    assert arm.call("reply1170",[g,1])==1
    return arm.instructions-t

def snapshot(arm):
    return arm.uc.context_save(),bytes(arm.uc.mem_read(0x20000000,0x40000))


def restore(arm,state):
    arm.uc.context_restore(state[0])
    arm.uc.mem_write(0x20000000,state[1])


def save_arm(out,g,issued):
    work,burst,plan,pages=issued
    out.mkdir()
    for i,page in zip((g-2,g),pages):
        (out/f"page{i}.bin").write_bytes(page)
    (out/"plan.bin").write_bytes(plan)
    (out/"burst.bin").write_bytes(burst)
    rec=dict(work=work,burst=sha(out/"burst.bin"),plan=sha(out/"plan.bin"))
    (out/"arm.json").write_text(json.dumps(rec))


def timeline(issued,previous,irq,delay):
    work,burst,plan,_=issued
    t=ram.schedule(work,dict(commit=previous),irq,delay)
    t["staged"]+=master((len(burst)+4)*256)+master((len(plan)+4)*256)-master(296*256)-master(103*256)
    service=master(irq["entry_exit"]+3*irq["timer_ins"])
    t["prefix"]=max(0,t["staged"])+master(4*256)+service
    t["spi"]=[]
    origin=work[0]["at"]
    for i,p in enumerate(t["requests"]):
        t["spi"].append([f"rx{i}",p["start"]+origin,p["end"]+origin])
    cursor=t["requests"][-1]["end"]+origin+service
    cursor+=sum(master(x["ins"]*3) for x in work[max(i for i,s in enumerate(work) if s["rx"]):])
    for name,size in (("changes",len(burst)+4),("E9",len(plan)+4)):
        end=cursor+master(size*256)
        t["spi"].append([name,cursor,end])
        cursor=end+service
    assert cursor+2*master(irq["entry_exit"]+3*max(irq["tick_ins"]))==t["staged"]
    t["spi"].append(["approve",max(0,t["staged"]),t["prefix"]-service])
    del t["requests"]
    return t


def capture(a,arm,g,cap,previous,irq,delay,out):
    state=snapshot(arm)
    control=issue(a,arm,g,cap)
    restore(arm,state)
    expected=ram.schedule(control[0],dict(commit=previous),irq,delay)
    t=timeline(control,previous,irq,delay)
    req=out/"requests.txt"
    req.write_text("".join(f"{p['start']} {p['size']}\n" for p in expected["requests"]))
    with tempfile.TemporaryDirectory(prefix="pair1170-") as tmp:
        rtl=Path(tmp)/"rtl"
        ram.geometry.main(["--stimulus",str(a.stimulus),"--out",str(rtl),"--questa-bin",str(a.bin),
                           "--first",str(g-1),"--last",str(g),"--rows1167","--requests",str(req)])
        assert sha(rtl/"rows1167.txt")==sha(cap/"rows1167.txt")
        for j in (g-1,g):
            assert sha(rtl/f"frame{j}.wire")==sha(cap/f"frame{j}.wire")
        current=issue(a,arm,g,rtl,expected)
        assert current==control
        for name in ("responses.txt","vsim.log","result.json"):
            shutil.copyfile(rtl/name,out/name)
        t["response"]=sha(out/"responses.txt")
    save_arm(out/"arm",g,current)
    return t


def simulate(a,root,g,prefix,recover=None):
    cfg=SimpleNamespace(**vars(a))
    cfg.out=root/"bus"
    cfg.arm=root/"arm"
    return live.measure(cfg,early={"pair":prefix},gen=g,recover=recover)


def first(a,out,arm,irq):
    root=out/"956"
    root.mkdir()
    t=capture(a,arm,956,a.capture,arm.prior,irq,0,root)
    print("first",t["staged"],t["prefix"],flush=True)
    result=simulate(a,root,956,t["prefix"])
    result["timing"]=t
    (root/"first.json").write_text(json.dumps(result))
    return result

def crc(data):
    v=0
    for byte in data:
        v^=byte
        for _ in range(8):
            v=((v<<1)^(7 if v&128 else 0))&255
    return v


def ack_bus(arm,r,irq,g):
    # 65816 $6062 is the source of the ACK. Only a poll which starts
    # after the write can see it. Include IRQ and software validation gaps.
    token=1700 if g==956 else 1704
    count=12 if g==956 else 13
    service=master(irq["entry_exit"]+3*irq["timer_ins"])
    transfers=[]
    cursor=r["prefix"]
    def xfer(cmd,n):
        nonlocal cursor
        end=cursor+master(n*256)
        transfers.append([cmd,cursor,end])
        cursor=end+service
    while True:
        done=cursor>=r["ack_clocks"]
        rx=bytearray(20)
        rx[1]=0xf7
        if done:
            rx[2]=2
            rx[7:19]=struct.pack("<BBHIHBB",1,3,token,37,g,0x65,0x9a)
            arm.uc.mem_write(SCRATCH,bytes(rx[:19])+bytes([crc(rx[1:19])^1]))
            assert arm.call("poll1170",[SCRATCH,token])==0
        rx[19]=crc(rx[1:19])
        arm.uc.mem_write(SCRATCH,bytes(rx))
        xfer("E0",20)
        t=arm.instructions
        assert arm.call("poll1170",[SCRATCH,token])==(1 if done else 2)
        cursor+=master((arm.instructions-t)*3)
        if done:break
    valid=cursor
    rx=bytearray(20)
    rx[1:3]=bytes([0xd7,4])
    rx[19]=crc(rx[1:19])
    arm.uc.mem_write(SCRATCH,bytes(rx))
    t=arm.instructions
    assert arm.call("rearm1170",[SCRATCH,SCRATCH+32,g,count])==1
    tx=arm.uc.mem_read(SCRATCH+32,7)
    assert tx[5]==crc(tx[:5]) and tx[6]==165
    # Charge all CPU work serially. The E8 response is a rearm fixture.
    cursor+=master((arm.instructions-t)*3)
    xfer("EA",7)
    xfer("E8",20)
    return dict(spi=transfers,checked=valid,rearmed=cursor)


def full(a,arm,gen):
    _,raw=m4.wire(gen,a.wire if gen==957 else a.following)
    arm.uc.mem_write(SCRATCH,raw)
    for drained,run in ((0,1),(1,0)):
        assert arm.call("route1170",[SCRATCH,len(raw),drained,run])==0
    rc=arm.call("route1170",[SCRATCH,len(raw),1,1])
    assert rc==gen,(gen,rc,arm.word("error285"))
    page=bytes(arm.uc.mem_read(arm.page-2048,4096))
    assert arm.call("route1170",[SCRATCH,len(raw),1,1])==0
    return page


def recovery(a,arm,pending,lead,row,dirty,local):
    # Negative 65816 ACK enters the M4 recovery state. Simulate one
    # uninterrupted retry, plus STOP during the first full replacement.
    assert row["guards"]["stop_upload"]==1 and row["cancel_map_bytes"]==[0,16]
    # A rejected receipt and a stale generation must also force full
    # regeneration. Do not let a new pair open on the damaged bank.
    for gen,status in ((957,0),(956,1)):
        restore(arm,pending)
        assert arm.call("reply1170",[gen,status])==0
        assert arm.call("open1170",[955,38,24])==0
        rejected=full(a,arm,957)
    restore(arm,pending)
    assert arm.call("reply1170",[957,2])==0
    assert arm.call("open1170",[955,38,24])==0
    one=full(a,arm,957)
    assert one==rejected
    assert arm.call("reply1170",[957,2])==0
    assert one==full(a,arm,957)
    held=snapshot(arm)
    reply(arm,957)
    two=full(a,arm,958)
    restore(arm,held)
    pages=[one,two]
    result=live.cold_restore(a.mesen,a.legacy_client_trace,a.legacy_packets,dirty,local,
                             replacement=pages)
    assert result["final_status"]==1 and result["generations"]==[905,906]
    reply(arm,957)
    assert full(a,arm,958)==two
    reply(arm,958)
    assert arm.call("route1170",[SCRATCH,1,1,1])==0
    result["retry_maps"]=[sha(local/f"map-{g}.bin") for g in (905,906)]
    result["retry_packets"]=sha(local/"arrivals.tsv")
    result["source_generations"]=[957,958]
    return result

def pair(a,out,arm,irq,prior):
    held=snapshot(arm)
    pending={}
    timeline_by_lead={}
    root=out/"957"
    root.mkdir()
    prefix=set()
    for r in prior["trials"]:
        lead=r["lead"]
        folder=root/str(lead)
        folder.mkdir()
        restore(arm,held)
        status=ack_bus(arm,r,irq,956)
        previous=reply(arm,956)
        first_clock=FRAME_CLOCKS+prior["arm"]["work"][0]["at"]
        delay=max(0,status["rearmed"]-first_clock)
        t=capture(a,arm,957,a.second,previous,irq,delay,folder)
        pending[lead]=snapshot(arm)
        prefix.add(t["prefix"])
        print("second",lead,r["ack_clocks"],status["rearmed"],t["staged"],t["prefix"],flush=True)
        assert r["margin"]>=0 and r["period"]==1 and r["line"]<=246
        timeline_by_lead[lead]=dict(ack956=status,prior_copy=previous,input957=t,
                                    first_commit957=first_clock)
    assert len(prefix)==1
    shutil.copytree(root/"24"/"arm",root/"arm")
    for name in ("burst.bin","plan.bin","arm.json"):
        assert sha(root/"arm"/name)==sha(root/"6"/"arm"/name)
    def retry(lead,row,dirty,local):
        return recovery(a,arm,pending[lead],lead,row,dirty,local)
    last=simulate(a,root,957,prefix.pop(),retry)
    for r in last["trials"]:
        lead=r["lead"]
        restore(arm,pending[lead])
        status=ack_bus(arm,r,irq,957)
        reply(arm,957)
        summary=timeline_by_lead[lead]
        summary["ack957"]=status
        t=summary["input957"]
        axis=prior["timing"]["spi"]+summary["ack956"]["spi"]+[
            [op,begin+FRAME_CLOCKS,end+FRAME_CLOCKS] for op,begin,end in t["spi"]+status["spi"]]
        assert all(u[2]<=v[1] for u,v in zip(axis,axis[1:]))
        summary["spi_busy"]=sum(end-begin for _,begin,end in axis)
        summary["ack_to_first_rx"]=FRAME_CLOCKS+t["spi"][0][1]-next(
            p["ack_clocks"] for p in prior["trials"] if p["lead"]==lead)
        summary["show_gap"]=FRAME_CLOCKS+r["display_clocks"]-next(
            p["display_clocks"] for p in prior["trials"] if p["lead"]==lead)
        assert r["period"]==1 and r["line"]<=246 and r["margin"]>=0
    for item in (prior,last):
        del item["limits"]
        for r in item["trials"]:
            assert r["rtl"]["tile_during"] and r["rtl"]["core_reads"]
    report=dict(scope=__doc__,cpi=3,frame=FRAME_CLOCKS,irq=irq,first=prior,second=last,
                timing=timeline_by_lead,elf=sha(out/"elf/planner.elf"),
                files={p.name:sha(p) for p in (Path(__file__),SOURCE,rows.SOURCE,
                       Path(rows.__file__),Path(ram.__file__),Path(m4.__file__),ram.RTL,ram.TB,
                       Path(live.cold_restore.__code__.co_filename),a.following/"frame958.wire")},
                limits=["Sequential replay on a common clock, separate RTL resets. M4 state carried between displays.",
                        "Right page and tiles only. ROM competitor and status/rearm envelopes modeled.",
                        "Serial CPI3 and IRQ allocations, no pin CDC, physical timing or firmware integration.",
                        "Full map retry uses 957/958 cold M4 pages on legacy 905/906 envelope, non-map payloads unchanged."])
    (out/"result.json").write_bytes((json.dumps(report,indent=2)+"\n").encode())

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    for opt in ("out","capture","second","following","inputs","wire","rom","board","bin","mesen",
                "legacy-client-trace","legacy-packets","irq-elf","stimulus"):
        parser.add_argument("--"+opt,type=Path,required=True)
    a=parser.parse_args()
    out=a.out.resolve()
    out.mkdir()
    irq=ram.interrupts(a.irq_elf)
    arm=init(a,out/"elf")
    prior=first(a,out,arm,irq)
    pair(a,out,arm,irq,prior)

# SPDX-License-Identifier: MIT
"""Check the runtime list, emitted HDMA bytes and the 40 FPS candidate criterion."""
from collections import defaultdict
from pathlib import Path
import json
import sys

from nes_test_candidates import check, publication_sample, screen
from replay_nes_local1220 import RTL
from replay_nes_list1240 import Dynamic
from replay_nes_board1183 import transfers
from report_nes_permit1239 import base
from replay_nes_window1207 import load
from report_nes_residency1205 import P, digest, rows, scene, load_pages, supply, screen as audit

ROOT=P/"nes-window1240"
REF=P/"nes-window1239"/"combined"
RUNS=("list04","hdma04","retry04","double05","doubleRetry05")
FRAMES=range(907,976)


def read(path):
    table=defaultdict(list)
    for line in path.read_text().splitlines():
        g,kind,*data=line.split()
        table[int(g)].append((kind,*map(int,data)))
    return table


def verify(name,p,needed,side,cap,baseline):
    retry="retry" in name.lower()
    mode="retry" if retry else "normal"
    oracle=baseline[mode][str(p)]
    source=base.measurements(REF/("chain03" if retry else "normal/chain04"),p)
    edges=[]
    target=f"s1-p{p}-c1"
    d=ROOT/name/target
    prev=(REF/"cpu01" if retry else REF/"normal/cpu02")/target
    ev=rows(d/"events")
    old=rows(prev/"events")
    assert [x[:3] for x in ev]==[x[:3] for x in old]
    stats=audit(d,1,0,True)
    assert publication_sample(ev)==(68,stats["intervals"])
    lst=read(d/"list.log")
    dma=read(d/"dma-events")
    assert list(lst)==list(dma)==list(FRAMES)
    queue=defaultdict(list)
    for g,t,k,a,v in rows(d/"queue.log"):
        if a==0x6000:queue[g].append((t,v))
    slots,_=supply(RTL/f"tiles{p}-1.txt",1)
    # Recreate the test aperture from the independent plan and check
    # every byte against the observed range order used by the replay.
    aperture=Dynamic.__new__(Dynamic)
    aperture.log=cap
    total=bursts=hdma=0
    lengths=[]
    read_spans=[]
    margin=[]
    active=[]
    for e,poll in zip(ev,rows(d/"polls.txt"),strict=True):
        g,b,start,confirmed,first,last,shown,ack,line,_=e
        assert poll[0]==g and poll[-2]<poll[1]<=poll[-1]
        key,begin,end,size=lst[g][0]
        assert key=="L" and confirmed<start+poll[-1]<begin<end<first
        assert size==4*(5+len(slots[g]))
        lengths.append((first-begin,g,end-begin))
        read_spans.append((end-begin,g))
        ref=transfers(b,slots[g],b"",b"",False)
        _,payload=aperture.descriptor(g,b,slots[g],side,ref,needed)
        assert payload[:size//2]==payload[size//2:size] and len(payload)==size+21
        runs=[(a,len(v)) for k,a,v in ref]
        index=10
        for a,n in runs:
            addr=a-0x4000*b
            step=32 if addr>=0x9000 else 16
            for offset in range(0,n,step):
                key=addr+offset+int(step==32)
                assert payload[index:index+2]==key.to_bytes(2,"little")
                index+=2
        assert index==size//2
        total+=len(slots[g])
        bursts+=len(runs)
        emitted=[r for r in dma[g] if r[0]=="begin"]
        assert [r[6] for r in emitted[1:-1]]==[n for _,n in runs]
        assert emitted[-1][3:6]==(4,0,4)
        assert emitted[-1][6]==4*max(len(cap[j]["O"]) for j in (g-1,g))
        assert emitted[-1][2]<=243
        assert dma[g][-2][0]=="end"
        active.append(shown-dma[g][-2][1])
        actual=lst[g][1:]
        if name=="list04":
            assert not actual
        else:
            assert len(actual)==16
            for i,(op,t,y,addr,value) in enumerate(actual):
                assert op=="H" and y==(0,127,185,187)[i//4]
                assert addr==0x210d+(i%4)//2 and value==side[g][2][1+5*(i//4)+i%4]
                assert ack<t and (g==975 or t<ev[g-906][6])
                hdma+=1
        if g>=970:
            x=oracle["frames"][str(g)]
            # SPI is anchored at 970. The measured NES capture intervals
            # include the alternating short field, unlike the replay grid.
            edge=ev[-6][2]-305881+source[g][1]-source[970][1]+x["enqueued"]
            edges.append((min(t-edge for t,v in queue[g] if v),g))
            assert all(v==int(t>=edge+3) for t,v in queue[g])
            delay=256 if name.startswith("late") and source[g][9] and source[g][10] else 0
            assert x["ready"]+delay==305881+poll[1]
            if delay:
                assert poll[-2]>=x["ready"]-305881
            margin.append((poll[-1]-poll[1],g))
    assert len(margin)==6
    return dict(stats,ack_delta_1239=ev[-1][7]-old[-1][7],peak_list_to_dma=max(lengths),peak_read_span=max(read_spans),
                tile_slots=total,tile_commands=bursts,ppu_scroll_writes=hdma,
                first_positive_after_cs=min(edges),smallest_poll_margin=min(margin),last_oam_end_to_show=active[-1],
                last_list_read_span=lengths[-1][2],trace=digest(d/"list.log"))


def report():
    check()
    prior=json.loads((Path(__file__).resolve().parents[1]/"analysis/nes-window1239.json").read_bytes())
    pages,oracle,h=load_pages(P)
    assert pages==oracle
    _,needed,side=scene(P,oracle,h)
    cap=load(P/"nes-window1220/cap01/collected.txt")
    release=max((v[2]-v[1],g) for g in FRAMES for v in cap[g]["E"])
    assert release[0]<=35102
    data={name:{p:verify(name,p,needed,side,cap,prior) for p in (6,24)} for name in RUNS}
    for name,ref in (("late05","double05"),("lateRetry05","doubleRetry05")):
        data[name]={p:verify(name,p,needed,side,cap,prior) for p in (6,24)}
        for p,z in data[name].items():
            z["late_ack_delta"]=z["final_ack"]-data[ref][p]["final_ack"]
            assert z["intervals"]==data[ref][p]["intervals"]
    gates={}
    for name in ("fault04","fault05","stop04","stop05"):
        d=ROOT/name/"s1-p6-c1"
        g=907 if name.startswith("fault") else 975
        assert (d/"error").read_text().endswith(f"CPU rejected {g}")
        assert [x[0] for x in rows(d/"events")]==list(range(907,g))
        assert not any(a in (0x6062,0x6070,0x6071,0x6072,0x6073) for j,t,k,a,v in rows(d/"access") if j==g)
        bus=read(d/"dma-events")
        if g==975:
            assert bus[g][-1][0]=="end" and bus[g][-2][3:6]==(4,0,4)
        else:assert not bus
        gates[name]=g
    rates={k:screen({f"{name}_{p}":(68,z["intervals"]) for name in pair for p,z in data[name].items()})
           for k,pair in (("single",RUNS[1:3]),("double",RUNS[3:]+("late05","lateRetry05")))}
    for tag,control in (("double05","hdma04"),("doubleRetry05","retry04")):
        for p,z in data[tag].items():
            z["saved_vs_single"]=data[control][p]["final_ack"]-z["final_ack"]
            assert z["saved_vs_single"]>0 and z["ppu_scroll_writes"]==69*16
    return dict(results=data,nominal=rates,rejected_before_publication=gates,
                replay_release_max=release,board_release_1239=max(
                prior[m][p]["summary"]["release"] for m in ("normal","retry") for p in ("6","24")),
                scope="Static 65816 ROM replay. Descriptor aperture and timing supplied by test fixture. No new FPGA build, feedback, cold recovery or hardware FPS.",
                package_ready=False)


if __name__=="__main__":
    result=report()
    Path(sys.argv[1]).write_bytes((json.dumps(result,indent=2)+"\n").encode())

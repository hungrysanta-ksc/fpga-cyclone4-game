# SPDX-License-Identifier: MIT
"""Check every OAM write, the post-DMA poll, and the six live read schedules."""
from pathlib import Path
import json
import re
import sys
import tempfile

from build_nes_palette1242 import stage
from report_nes_list1241 import (
    ROOT as REF, PREV, LIVE as CONTROL, phase, area, rows, digest, stimulus,
    prepare, publication_sample, screen, bind, base,
)
from report_nes_list1240 import load, load_pages, scene, P

ROOT=P/"nes-window1242"
CPU=ROOT/"cpu03"
GUARDS=ROOT/"check02"
LIVE=ROOT/"chain03"


def cpu_check(cpu,p,mode,side,cap,*,reset=False):
    name=f"s1-p{p}-c1"
    f=cpu/name
    prev=PREV/("double05" if mode=="normal" else "doubleRetry05")/name
    events=rows(f/"events")
    ports=rows(f/"oam-port")
    if reset:
        for filename in ("events","dma-events","oam-port"):
            def tail(path):
                return [s for s in (path/filename).read_text().splitlines() if int(s.split()[0])>=970]
            assert tail(f)==tail(prev)
    else:
        assert events==rows(prev/"events")
        assert ports==rows(prev/"oam-port")
        assert (f/"dma-events").read_bytes()==(prev/"dma-events").read_bytes()
    writes={}
    for line in (f/"list.log").read_text().splitlines():
        g,kind,*fields=line.split()
        if kind=="O":
            writes.setdefault(int(g),[]).append(tuple(map(int,fields)))
    checks={}
    for g,t,op,a,v in rows(f/"access"):
        if a==0x606c:
            assert g not in checks and op==v==1
            checks[g]=t
    assert len(writes)==len(checks)==69
    gaps=active=hidden=0
    details={}
    for event,entry in zip(events,ports,strict=True):
        g,n,first,_,last,end_line=entry
        trace=writes[g]
        assert event[0]==g and len(trace)==n and trace[0][0]==first and trace[-1][0]==last
        assert event[5]<first<=last<checks[g]<event[6]<event[7]
        intervals=[b[0]-a[0] for a,b in zip(trace,trace[1:])]
        assert set(intervals)<={8,48},(g,set(intervals))
        gaps+=intervals.count(48)
        count=len(cap[g]["O"])
        assert n==4*max(count,len(cap[g-1]["O"]))
        data=bytes(v for _,v in trace)
        assert data==side[g][1][:n]
        assert data[4*count:]==bytes.fromhex("00f00000")*(n//4-count)
        active+=4*count
        hidden+=n-4*count
        details[g]=dict(size=n,hidden=n-4*count,line=end_line,
                        poll_after_last=checks[g]-last,show_after_poll=event[6]-checks[g],
                        window=[first-4,checks[g],event[6]])
    assert active==3872 and hidden==76
    return dict(sample=publication_sample(events),ack=events[-1][7],
                latest=max(e[8] for e in events),latest_oam=max(e[5] for e in ports),
                active=active,hidden=hidden,gaps40=gaps,
                hidden_by_screen={g:v["hidden"] for g,v in details.items() if v["hidden"]},
                min_poll_gap=min(v["poll_after_last"] for v in details.values()),
                min_show_gap=min(v["show_after_poll"] for v in details.values())),details


def readback(p,details):
    # The shared test uses the PPU write time minus four. Verify that offset
    # independently on the CPU's A bus, including the 40-clock refresh gaps.
    name=f"s1-p{p}-c1"
    cpu=ROOT/"cpu04"/name
    assert rows(cpu/"events")==rows(CPU/name/"events")
    trace=(cpu/"list.log").read_text().splitlines()
    assert [s for s in trace if s.split()[1]!="S"]==(CPU/name/"list.log").read_text().splitlines()
    # WRAM for 905 and 906 is filled via the Lua memory API. Keep the
    # replay warnings separate from any real cold-start evidence.
    mesen=(cpu/"mesen.log").read_bytes()
    assert mesen==(REF/"cpu02"/name/"mesen.log").read_bytes()
    uninit=re.findall(rb"Uninitialized memory read: \$([a-fA-F0-9]+)",mesen)
    assert all(0x7f0000<=int(a,16)<0x7f4000 for a in uninit)
    offset={}
    count={}
    for i,s in enumerate(trace):
        g,kind,*v=s.split()
        g=int(g)
        if kind=="S":
            t,a,value=map(int,v)
            assert a==0x42a000+offset.get(g,0)
            assert g not in count or trace[i+1].split()[1]=="O"
            offset[g]=a+1-0x42a000
        if kind=="O":
            assert trace[i-1].split()[:2]==[str(g),"S"]
            assert (int(v[0])-t,int(v[1]))==(4,value)
            if g not in count:
                assert t==details[g]["window"][0]
            count[g]=count.get(g,0)+1
    assert count=={g:r["size"] for g,r in details.items()}
    return dict(source_bytes=sum(offset.values()),oam_bytes=sum(count.values()),
                read_to_write=4,wram_seed_warnings=len(uninit),trace_sha256=digest(cpu/"list.log"))


def reference():
    from report_nes_sram1211 import placement
    work=ROOT/"fit01"
    cost=placement(work)
    assert cost["fit"] and cost["sta_report"]
    log=(work/"compile.log").read_text(errors="replace")
    report=(work/"output_files/board.sta.rpt").read_text(errors="replace")
    worst=min(map(float,re.findall(r"Worst-case setup slack is ([-.0-9]+)",log)))
    assert worst<0 and any(str(worst) in line and "|check_enable" in line and
                           "|check_busy" in line for line in report.splitlines())
    return dict(setup_ns=worst,path="check_enable -> check_busy",
                comb=cost["comb"],registers=cost["registers"],accepted=False)


def shared(p,details):
    z=phase(p,CPU,LIVE,tail=True,control=CONTROL)
    z["readback"]=readback(p,details)
    assert not any(z["feedback"]["queue_shift"].values())
    events=rows(CPU/f"s1-p{p}-c1/events")
    text=(LIVE/f"game-{p}.log").read_text()
    markers=re.findall(r"^# OAM1242 +([0-9 ]+)$",text,re.M)
    assert len(markers)==6
    for i,line in enumerate(markers):
        g,n,t,check,show=map(int,line.split())
        assert g==970+i and n==details[g]["size"]
        e=events[g-907]
        assert [t,check,show]==[a-e[2]+305881 for a in details[g]["window"]]
        assert show<z["live"][g]["ack"]
        z["live"][g].update(oam_bytes=n,first_oam_read=t,oam_receipt=check,show=show)
    assert sum(r["oam_bytes"] for r in z["live"].values())==440
    z["ack_delta_1241"]=z["ack"]-base.old.result(1241)["phases"][str(p)]["ack"]
    return z


def abort():
    f=ROOT/"stop01/s1-p6-c1"
    assert (f/"error").read_text().endswith("CPU rejected 975")
    assert [e[0] for e in rows(f/"events")]==list(range(907,975))
    ops=rows(f/"access")
    assert ops[-2][2:]==[1,0x606c,0] and ops[-1][2:]==[2,0x606b,1]
    assert not any(g==975 and a in (0x6070,0x6071,0x6072,0x6073,0x6062) for g,t,k,a,v in ops)
    end=(f/"dma-events").read_text().splitlines()[-1].split()
    assert end[:2]==["975","end"] and int(end[2])<ops[-2][1]
    return dict(frame=975,receipt=0,abort=True,published=False,ack=False)


def board():
    work=ROOT/"fit02"
    with tempfile.TemporaryDirectory() as tmp:
        wd=Path(tmp)
        prepare(work/"inputs",wd/"board")
        for path in (wd/"board").rglob("*"):
            if path.is_file():
                rel=path.relative_to(wd/"board")
                assert digest(path)==digest(ROOT/"pre2"/rel)
                if path.name!="nes_native_raster181.sv":
                    assert digest(path)==digest(ROOT/"pre"/rel)
        assert stimulus(ROOT/"cpu04",wd/"slots.txt")==3278
        assert stimulus(CPU,wd/"other.txt")==3278
        assert digest(wd/"slots.txt")==digest(wd/"other.txt")
    cost=area(work,stage,1241)
    inputs=work/"inputs"
    before=REF/"fit01/inputs"
    cost["changed_inputs"]={x.name:digest(x) for x in inputs.glob("*.sv")
                            if digest(x)!=digest(before/x.name)}
    assert set(cost["changed_inputs"])=={"nes_port1207.sv","nes_native_raster181.sv"}
    return cost


def report():
    bind()
    checks={}
    for path,marker in ((ROOT/"pal02/vsim.log","PASS1242 palette=39 rows=8736 early=1"),
                        (GUARDS/"vsim.log","PASS1242 tail=3948 faults=10 hide=128"),
                        (GUARDS/"vsim.log","PASS1241 screens=69 reads=3278"),
                        (GUARDS/"guards/late.log","PASS1215 late 20 cold 42"),
                        (GUARDS/"guards/guards.log","PASS1211 corrupt history, STOP write and two reseeds"),
                        (GUARDS/"guards/stall.log","PASS1211 stall 401 records 4812 bytes"),
                        (GUARDS/"guards/aborts.log","PASS1227 stop=28 direct=1 fallback=1"),
                        (LIVE/"abort.log","PASS1222 abort=7 restart=7")):
        log=path.read_text()
        assert marker in log and "** Fatal:" not in log
        checks[marker]=digest(path)
    pages,oracle,h=load_pages(P)
    assert pages==oracle
    _,_,side=scene(P,oracle,h)
    cap=load(P/"nes-window1220/cap01/collected.txt")
    results={}
    phases={}
    for p in (6,24):
        results[f"normal_{p}"],details=cpu_check(CPU,p,"normal",side,cap)
        results[f"retry_{p}"],_=cpu_check(ROOT/"retry01",p,"retry",side,cap)
        phases[p]=shared(p,details)
    return dict(area=board(),wide=reference(),cpu=results,phases=phases,checks=checks,stop=abort(),
                nominal=screen({k:v["sample"] for k,v in results.items()}),
                scope="69-screen Mesen replay and RAM test. Shared board simulation for 970..975 normal only. OAM reads verified four clocks before PPU writes in Mesen. No production boot or hardware FPS.",
                package_ready=False)


if __name__=="__main__":
    Path(sys.argv[1]).write_bytes((json.dumps(report(),indent=2)+"\n").encode())

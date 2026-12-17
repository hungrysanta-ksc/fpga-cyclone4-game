# SPDX-License-Identifier: MIT
"""Match shared port service to the actual 65816 poll, not just the DMA edge."""
import json
from pathlib import Path
import re
import sys

import report_nes_ppu1221 as old
from build_nes_defer1222 import stage

W=old.P/"nes-window1222"
FIRST=old.prior.FIRST-2*341*4


def supply(folder,lead):
    name=f"source1-{lead}"
    src,_,tr=old.replay(folder,name,FIRST)
    assert "PASS1221 alias row generation collision full STOP=6 cold=6" in (folder/"guards.log").read_text()
    assert [x[1:4] for x in tr]==list(json.loads((folder/"counts.json").read_text()).values())
    ref,_,orig=old.replay(old.W/"tail01",name)
    assert all(a[:7]==b[:7] for a,b in zip(src,ref,strict=True))
    assert all(a[-2:]==b[-2:] for a,b in zip(tr,orig,strict=True))
    return src,tr


def missing(folder,lead,kind,normal):
    name=f"{kind}-{lead}"
    src,_,tr=old.replay(folder,name,FIRST)
    n=1 if kind=="miss" else 2
    assert [a[0] for a in src]==[970,975] and src[0][6]==n
    assert tr[0][1:4]==normal[65][1:4] and tr[0][-2]+n==normal[65][-2]
    text=(folder/(name+".log")).read_text()
    holes=re.findall(r"HOLE 970 (\d+) (\d+) (\w+)",text)
    grants=re.findall(r"ROM 970 (\d+) (\d+) (\w+)",text)
    patches=re.findall(r"PATCH 970 (\d+) (\d+) (\d+)",text)
    assert len(holes)==len(grants)==n and len(patches)==n*2
    for i,((t,addr,key),(issue,cursor,physical)) in enumerate(zip(holes,grants)):
        assert int(physical,16)==0x200000+int(key,16)
        for offset in range(2):
            when,dest,end=map(int,patches[i*2+offset])
            assert int(addr)+offset==dest<int(end) and int(t)<int(issue)<when<src[0][5]
    if n==1:
        assert int(grants[0][1])==src[0][2]
    return src[0],dict(holes=holes,grants=grants,patches=patches,hits=tr[0][-2],ready=src[0][5])


def forced(lead):
    src,tr=supply(W/"tail03",lead)
    src[65],_=missing(W/"tail03",lead,"double",tr)
    return src


def check(cap,lead):
    key=str(lead)
    name=f"s1-p{lead}-c1"
    normal,tr=supply(W/"tail03",lead)
    assert normal[65][0]==970
    base=old.tail(lead)["missing_g970"]
    one,serial=missing(W/"tail02",lead,"miss",tr)
    single,early=missing(W/"tail03",lead,"miss",tr)
    double,two=missing(W/"tail03",lead,"double",tr)
    assert base["first"]==one[3] and single[5]<one[5]<base["ready"]
    for r in [serial,early,two]:
        r["delay"]=r["ready"]-normal[65][5]
    cpu=W/"cpu01"
    ref=old.W/"zero02"/name
    now=cpu/name
    src=forced(lead)
    assert src==old.rows(W/"forced"/f"source1-{lead}.txt")
    proof=old.audit(cpu,lead,cap,old.RTL,old.result(1210)["phases"][key])
    assert proof["intervals"]==68 and proof["latest_display_line"]<=246 and proof["min_ack_to_capture"]>0
    assert old.rows(now/"events")==old.rows(ref/"events")
    assert (now/"dma-events").read_bytes()==(ref/"dma-events").read_bytes()
    a=old.result(1221)["phases"][key]["zero_address"]
    assert proof["final_ack"]==a["final_ack"]
    bursts=old.bursts(now)
    slack=[]
    for event,poll,s in zip(old.rows(now/"events"),old.rows(now/"polls.txt"),src[2:],strict=True):
        g=event[0]
        assert g==s[0]==poll[0] and event[6]<event[7]
        _,seal,_,done,_=cap[g]["E"][0]
        ready=max(done,s[5])
        assert poll[1:3]==[ready-seal,s[2]] and poll[5]<poll[1]<=poll[6]
        first=bursts[g][0][0]+seal-event[2]
        assert first>=ready and sum(n for _,n in bursts[g])==s[2]
        slack.append(first-ready)
        if g==970:
            for r in (early,two):
                assert poll[5]<r["ready"]-seal<=poll[6]
                r.update(poll_slack=seal+poll[6]-r["ready"],dma_slack=first-r["ready"])
    return dict(trace_totals=[sum(c) for c in list(zip(*tr))[1:]],baseline970=base,
                deferred242=serial,deferred240=early,double240=two,
                normal_min_dma=old.check(lead,cap)["zero_address"]["min_actual_margin"],
                stressed_min_dma=min(slack),tile_bursts=sum(map(len,bursts.values())),
                ack_delta_1220=a["ack_delta_1220_window"],ack_delta_1217=a["ack_delta_1217"],
                ack_delta_1221=0,stressed_65816=proof)


def live(folder,lead):
    log=(folder/f"live-{lead}.log").read_text()
    assert "PASS1222 abort=7 restart=7" in (folder/"abort.log").read_text()
    assert "Errors: 0," in log and "** Fatal:" not in log
    vals=list(map(int,re.search(r"PASS1222 live ([0-9 ]+)",log)[1].split()))
    line,cycle,grant,cursor=map(int,re.search(r"GRANT1222 +([0-9 ]+)",log)[1].split())
    assert 240<=line<260 and grant==vals[5]<vals[6]
    assert vals[3]==120 and cursor==vals[7]==288 and min(vals)>0
    last=int(re.search(r"DONE1220 1 17 288 (\d+)",log)[1])
    assert last<grant
    return dict(zip("cpu_samples dma_samples ppu_pairs hits contention_ticks grant ready bytes".split(),vals,strict=True),
                beam=[line,cycle],cursor_at_grant=cursor,stream_end=last)


def report(folder):
    cap,info=old.prior.capture()
    return dict(scope="Immutable MMC3 image. Concurrent real NES diagnostic with DMC. Separate trace replay and 65816 execution, not measured hardware FPS.",
                area=old.area(W/"fit04",stage,1221),collector_1220=info,
                trace_columns=old.result(1221)["trace_columns"],
                phases={lead:check(cap,lead) for lead in (6,24)},
                concurrent={lead:live(folder,lead) for lead in (6,24)})


if __name__=="__main__":
    if sys.argv[1]=="prepare":
        out=W/"forced"
        out.mkdir()
        for lead in (6,24):
            (out/f"source1-{lead}.txt").write_text("".join(" ".join(map(str,r))+"\n" for r in forced(lead)))
    else:
        data=report(W/sys.argv[2])
        Path(sys.argv[1]).write_bytes((json.dumps(data,indent=2)+"\n").encode())
        for lead,test in data["phases"].items():
            cpu=test["stressed_65816"]
            print(lead,test["deferred240"]["delay"],test["double240"]["poll_slack"],
                  cpu["intervals"],cpu["latest_display_line"],cpu["final_ack"])

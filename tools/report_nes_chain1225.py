# SPDX-License-Identifier: MIT
"""Audit a continuous game against separately recorded CPU/PPU and output buses."""
from pathlib import Path
from collections import defaultdict
import re, sys, tempfile, json
from test_nes_local1220 import P, demands
import report_nes_split1224 as prior
from report_nes_split1224 import old

W=P/"nes-window1225"
FRAMES=range(970,976)


def oracle():
    cap,_=old.prior.capture()
    extent=max((r[1]>>5 & 31)+1 for g in range(905,970) for r in cap[g]["M"])
    assert extent==29
    result={}
    cpu=old.rows(W/"reference01/bus.tsv")
    with tempfile.TemporaryDirectory() as t:
        path=Path(t)/"local.txt"
        words=demands(path)
        lines=path.read_text().splitlines()
        for g in FRAMES:
            idx=next(i for i,s in enumerate(lines) if s.startswith(f"{g} "))
            slots=[0]+[w for f,_,w,_ in words if f==g]
            data=bytes(map(int,lines[idx+len(slots)].split()))
            taps={}
            raw=P/f"nes-geometry230/rtl02/frame{g}.hex"
            for i,s in enumerate(raw.read_bytes().splitlines()[2644:232*341+1]):
                x=int(s,16)
                if x>>54&3!=3:continue
                if (x>>49&1) or (x>>51&1 and x>>53&1):
                    taps[4*i]=(0x200000|(x&0x1ffff),bool(x>>49&1))
            result[g]=(cap[g],slots,data,taps,[r for r in cpu if r[0]==g])
    return result


def groups(folder,lead):
    out=defaultdict(list)
    g=None
    for fields in prior.entries(folder,lead):
        if fields[0]=="F":
            g=int(fields[1])
        if g is not None:out[g].append(fields)
    return out


def compare(g,rows,ref):
    cap,slots,data,taps,cpu=ref
    samples={int(r[1]):int(r[2],16) for r in rows if r[0]=="P"}
    assert not taps.keys()-samples.keys()
    extra=samples.keys()-taps.keys()
    bad=[divmod(2644+t//4,341) for t,(a,bg) in taps.items() if bg and samples.get(t)!=a]
    obj=sum(samples.get(t)!=a for t,(a,bg) in taps.items() if not bg)
    actual=[(int(y)*341+int(c),int(a,16),int(v,16)) for k,y,c,a,v in (x for x in rows if x[0]=="I")
            if 192<=int(y)<=194 and (0x2000<=int(a,16)<=0x2007 or int(a,16)>=0x8000)]
    expect=[(y*341+c,a,v) for _,_,y,c,k,a,v,*_ in cpu if k==3 and 192<=y<=194 and (0x2000<=a<=0x2007 or a>=0x8000)]
    assert [x[1:] for x in actual]==[x[1:] for x in expect]
    delta=[t-u for (t,_,_),(u,_,_) in zip(actual,expect,strict=True)]
    maps=[list(map(int,x[2:])) for x in rows if x[0]=="M"]
    records=[list(map(int,x[1:])) for x in rows if x[0]=="R"]
    sent=bytes(int(x[1],16) for x in rows if x[0]=="D")
    signals={int(x[2]):x for x in rows if x[0]=="V" and int(x[1])==192}
    tile=[int(signals[c][6],16) for c in (321,322,326)]
    if g==971:
        assert min(delta)==max(delta)==0 and (192,326) in bad
        assert tile==[0x2b14,0x2014,0x0050]
        nt=bytes.fromhex((prior.W/"state02/nt.hex").read_text())
        assert nt[tile[0]&0xfff]==0xa2 and nt[tile[1]&0xfff]==0x05
        assert taps[4*(192*341+326-2644)][0]==0x219220
    return dict(bg_mismatch=bad,obj_mismatch=obj,addr_192=tile,
                reference_taps=len(taps),extra_samples=len(extra),
                extra_dot254=sum((2644+t//4)%341==254 for t in extra),
                write_offset=[delta[0],delta[-1]],mask_on=divmod(max(t for t,a,v in actual if a==0x2001 and v),341),
                slots=[int(x[2],16) for x in rows if x[0]=="W"]==slots,tiles=sent==data,
                maps=maps==[x[1:4] for x in cap["M"]],records=records==[x[1:3] for x in cap["W"]])


def measurements(folder,lead):
    text=(folder/f"game-{lead}.log").read_text()
    rows=[list(map(int,s.split())) for s in re.findall(r"^# CHAIN1225 +([0-9 ]+)$",text,re.M)]
    assert [x[0] for x in rows]==list(FRAMES)
    assert "PASS1223 game CHAIN1225" in text and "Errors: 0," in text
    assert not re.search("Missing connection for port 'joypad",text)
    return {row[0]:row for row in rows}


def verify(folder,cpu,phase,ref):
    from replay_nes_chain1225 import bind
    stream=groups(folder,phase)
    bench=measurements(folder,phase)
    text=(folder/f"game-{phase}.log").read_text()
    commits={int(g):int(t) for g,t in re.findall(r"^# COMMIT1225 +(\d+) +(\d+)",text,re.M)}
    assert set(commits)==set(FRAMES) and all(5<=t<=1024 for t in commits.values())
    pads="".join(v[-1] for v in prior.entries(folder,phase) if v[0]=="C")
    assert len(pads)>=6*16 and pads=="11000001"*(len(pads)//8)
    assert "PASS1222 abort=7 restart=7" in (folder/"abort.log").read_text()
    assert all(b[1]-a[1] in (357364,357368) for a,b in zip(list(bench.values()),list(bench.values())[1:]))
    cap,_=old.prior.capture()
    bind(cap,phase,folder)
    stats=old.audit(cpu,phase,cap,old.RTL,old.result(1210)["phases"][str(phase)])
    path=cpu/f"s1-p{phase}-c1"
    events=old.rows(path/"events")
    polls=old.rows(path/"polls.txt")
    dma=old.bursts(path)
    def warnings(d):
        return re.findall(rb"Uninitialized memory read: \$([a-fA-F0-9]+)",(d/"mesen.log").read_bytes())
    baseline=prior.W/f"cpu01/s1-p{phase}-c1"
    assert warnings(path)==warnings(baseline)
    baseline_events=old.rows(baseline/"events")
    assert len(events)==69 and len(polls)==69
    access=defaultdict(list)
    control=defaultdict(list)
    for d,records in ((path,access),(W/f"cpu00/s1-p{phase}-c1",control)):
        for g,t,op,addr,value in old.rows(d/"access"):
            if g>=970:records[g].append((t,op,addr,value))
    previous,_=old.prior.capture()
    report={}
    for g in FRAMES:
        check=compare(g,stream[g],ref[g])
        _,start,release,ready,poll,first,ack,count,size,hits,misses,reads,writes,records,conflicts,prg,apu=bench[g]
        assert all(check[k] for k in ("tiles","maps","records","slots"))
        assert count==len(cap[g]["W"])==writes and size==len(ref[g][2])
        assert 0<release<=35102 and reads and records and prg>0
        e=events[g-907]
        p=polls[g-907]
        assert e[0]==p[0]==g and e[6]<e[7] and e[8]<=246
        assert p[5]<ready-305881<=p[6] and p[1]>=0
        assert p[5]<p[1]<=p[6]
        assert sum(n for _,n in dma[g])==size
        margin=dma[g][0][0]-e[2]+305881-ready
        assert margin>=0
        t=e[7]-e[2]+305881
        if g<975:assert max(ack,t)+commits[g]<bench[g+1][1]-start
        check.update(commit_delay=commits[g],ack_vs_1224=e[7]-baseline_events[g-907][7])
        assert t<357364
        check.update(start=start,release=release,ready=ready,old_poll_margin=poll-ready,
                     new_poll_margin=p[6]+305881-ready,dma_margin=margin,
                     ack_shift=t-ack,display_line=e[8],map_count=count,
                     size=size,hits=hits,misses=misses,history_reads=reads,
                     queue_records=records,conflicts=conflicts,prg=prg,apu=apu)
        # Identify the first changed read, and records moving across
        # its status snapshot. Addresses are map bytes, not game PCs.
        for pos,(a,b) in enumerate(zip(control[g],access[g])):
            if a==b:continue
            snap=next((x for x in reversed(access[g][:pos+1]) if x[2]==0x6069),None)
            t=snap[0]-e[2]+305881 if snap else None
            crossed=[] if t is None else [(x[1],x[0],y[0]) for x,y in
                zip(previous[g]["W"],cap[g]["W"],strict=True) if (x[0]<t)!=(y[0]<t)]
            check["first_change"]=dict(address=b[2],delta=b[0]-a[0],old=a[-1],new=b[-1],
                                       status=t,crossed=crossed)
            break
        report[g]=check
    return dict(pad_reads=len(pads)//8,intervals=stats["intervals"],latest=stats["latest_display_line"],ack=stats["final_ack"],
                delta=stats["final_ack"]-old.result(1224)["phases"][str(phase)]["last_ack"],
                trace=stats["trace_sha256"],frames=report)

def report(folder,cpu,*,retire973=None):
    ref=oracle()
    phases={phase:verify(folder,cpu,phase,ref) for phase in (6,24)}
    for phase,summary in phases.items():
        assert summary["intervals"]==68 and summary["latest"]<=246
        frames=summary["frames"]
        assert all(frames[g]["misses"]==8 for g in (970,971))
        assert all(f["obj_mismatch"]==0 for f in frames.values())
        assert not frames[970]["bg_mismatch"]
        assert sum(x["map_count"] for x in frames.values())==394
        assert sum(x["size"] for x in frames.values())==672
        assert sum(len(x["bg_mismatch"]) for x in frames.values())==26
        assert all(y in (192,193,194) for x in frames.values() for y,_ in x["bg_mismatch"])
    delay=phases[6]["frames"][973]["commit_delay"]
    if retire973 is None:
        assert delay>5
    else:
        # The receiver can issue its ACK later while SRAM retires on
        # the same edge. Require the exact absolute retirement deadline.
        assert measurements(folder,6)[973][6]+delay==retire973
    # A shared first pass is legitimate only when the second phase has
    # the same effective map production timestamps, not just identical bytes.
    for g in FRAMES:
        for key in ("map_count","records","size","ready","bg_mismatch","addr_192"):
            assert phases[6]["frames"][g][key]==phases[24]["frames"][g][key]
    a,b=groups(folder,6),groups(folder,24)
    for g in FRAMES:
        assert [x for x in a[g] if x[0] in ("H","T")]==[x for x in b[g] if x[0] in ("H","T")]
    return dict(scope="One initial diagnostic phase restore. Live game 970..975 with ready host. "
                "Map receipt uses a test bus. Independent continuous 65816 replay binds prefix times "
                "and tile polling to each phase. Not a physical frame rate or a pixel-equivalence test.",
                cpu_reference=old.digest(W/"reference01/bus.tsv"),
                board="1223 unchanged, 1224 fit01 and guard evidence reused",phases=phases)


if __name__=="__main__":
    result=report(Path(sys.argv[1]),Path(sys.argv[2]))
    Path(sys.argv[3]).write_bytes((json.dumps(result,indent=2)+"\n").encode())

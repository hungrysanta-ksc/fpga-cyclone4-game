# SPDX-License-Identifier: MIT
"""Check native 970 against the recorded capture, and reuse only identical poll decisions."""
import json
from pathlib import Path
import re
import sys
import tempfile
from build_nes_game1223 import stage
from test_nes_local1220 import P, demands
import report_nes_defer1222 as prev

W=P/"nes-window1223"
old=prev.old


def oracle():
    with tempfile.TemporaryDirectory() as tmp:
        path=Path(tmp)/"oracle.txt"
        words=[w for g,_,w,_ in demands(path) if g==970]
        lines=path.read_text().splitlines()
        at=next(i for i,line in enumerate(lines) if line.startswith("970 "))
        data=bytes(map(int,lines[at+len(words)+1].split()))
    stream=(P/"nes-window1219/timed01/stream.txt").read_text().split("B 970\n")[1].split("B 971")[0]
    maps=[list(map(int,line.split()[2:5])) for line in stream.splitlines() if line.startswith("M ")]
    return [0]+words,data,maps


def game(folder,lead,ref):
    text=(folder/f"game-{lead}.log").read_text()
    assert "PASS1222 abort=7 restart=7" in (folder/"abort.log").read_text()
    assert "PASS1223 game" in text and "Errors: 0," in text and "** Fatal:" not in text
    def records(name):
        return [list(map(int,v.split())) for v in re.findall(r"^# "+name+r" +([0-9 ]+)$",text,re.M)]
    ready,n,paid,hits,prg,dmc,reads,start,end,release,reject,failed,size=records("END1223")[0]
    grants=records("GRANT1222")
    assert re.findall(r"MISS1223 +[0-9]+ +([a-f0-9]+)",text)==["190c0","190c1"]
    assert not reject and not failed and paid==len(grants)==2 and prg>dmc>0
    assert all(240<=y<260 for y,_,_,_ in grants)
    assert end-start==305881 and 0<release-end<=35102
    rows=[x.split() for x in (folder/f"game-{lead}.txt").read_text().splitlines()]
    words=[int(x[2],16) for x in rows if x[0]=="W"]
    data=bytes(int(x[1],16) for x in rows if x[0]=="D")
    maps=[list(map(int,x[2:])) for x in rows if x[0]=="M"]
    assert words==ref[0] and n==len(words)
    assert data==ref[1] and len(data)==size==272
    assert maps==ref[2]
    assert [x[-1] for x in rows if x[0]=="J"][:8]==["52","1b","40","80","52","19","40","88"]
    a=[(int(y),int(c),int(addr,16)) for op,y,c,addr in (x for x in rows if x[0]=="A")]
    assert 2*len(a)==dmc and reads==512
    assert [addr for _,_,addr in a]==list(range(a[0][2],a[-1][2]+1))
    assert len([x for x in rows if x[0]=="I" and x[3]=="2004"])==512
    assert [x[4] for x in rows if x[0]=="I" and x[3]=="4014"]==["02","02"]
    tail=[[y,c] for y,c,addr in a if 232<=y<260 and addr>=0xeb89]
    assert tail and records("OWN1223")==[[305881,1,0,0,224,20,0,29,1]]
    bus={int(x[1]):int(x[2],16) for x in rows if x[0]=="P"}
    packed=(P/"nes-geometry230/rtl02/frame970.hex").read_bytes().splitlines()
    matches={}
    start_dot=7*341+257
    for bit,kind in [(49,"bg"),(51,"obj")]:
        refs={}
        for i in range(start_dot,232*341+1):
            v=int(packed[i],16)
            if v>>54&3==3 and v>>bit&1 and (bit==49 or v>>53&1):
                refs[4*(i-start_dot)]=0x200000 | (v&0x1ffff)
        diffs=[divmod(start_dot+t//4,341) for t,v in refs.items() if bus.get(t)!=v]
        assert len(refs)==(7360 if bit==49 else 144)
        if kind=="obj":
            assert not diffs
        else:
            assert all(y in (192,194) for y,_ in diffs)
        matches[kind]=dict(total=len(refs),different=diffs)
    assert hits==102
    done=re.findall(r"DONE1220 970 (\d+) (\d+) (\d+)",text)
    assert len(done)==n and int(done[-1][1])==size
    last=int(done[-1][2])
    assert grants[-1][2]<last<ready

    return dict(ready=ready,last=last,grants=grants,hits=hits,words=n,bytes=size,map_writes=len(maps),
                release_from_ownership=release-end,prg_samples=prg,dma_rom_samples=dmc,
                apu_reads=len(a),oam_ram_samples=reads,dmc_tail=tail,reference=matches)


def conservative(lead,live):
    # Use the measured game result on 970 and the 1222 reference on the
    # remaining frames. Prove every changed ready time against both polls.
    src=prev.forced(lead)
    r=src[65]
    assert r[:3]==[970,live["words"],live["bytes"]]
    r[3:6]=[live["grants"][0][2],live["last"],live["ready"]]
    return src


def prepare():
    out=W/"measured"
    out.mkdir()
    ref=oracle()
    for lead in (6,24):
        src=conservative(lead,game(W/"core09",lead,ref))
        (out/f"source1-{lead}.txt").write_text("".join(" ".join(map(str,r))+"\n" for r in src))


def check(lead,ref,cap):
    game970=game(W/"core09",lead,ref)
    cpudir=W/"cpu01"
    name=f"s1-p{lead}-c1"
    now=cpudir/name
    then=prev.W/"cpu01"/name
    table=old.rows(W/"measured"/f"source1-{lead}.txt")
    assert table==conservative(lead,game970)
    source,_,trace=old.replay(W/"tail01",f"source1-{lead}",prev.FIRST)
    assert "PASS1221 alias row generation collision full STOP=6 cold=6" in (W/"tail01/guards.log").read_text()
    assert [x[1:4] for x in trace]==list(json.loads((W/"tail01/counts.json").read_text()).values())
    base,prev_trace=prev.supply(prev.W/"tail03",lead)
    assert trace==prev_trace and len(trace)==71
    assert all(a[:4]==b[:4] and a[6]==b[6] and a[4]<=b[4] and a[5]<=b[5] for a,b in zip(source,base,strict=True))
    single,_=prev.missing(W/"tail01",lead,"miss",trace)
    double,stress=prev.missing(W/"tail01",lead,"double",trace)
    assert double[:7]==table[65][:7] and double[5]==game970["ready"]
    assert source[65][5]<=single[5]<=double[5] and double[6]==2
    proof=old.audit(cpudir,lead,cap,old.RTL,old.result(1210)["phases"][str(lead)])
    assert proof["intervals"]==68 and proof["latest_display_line"]<=246
    assert proof["min_ack_to_capture"]>0
    for path in ("events","dma-events"):
        assert (now/path).read_bytes()==(then/path).read_bytes(),path

    def warnings(folder):
        return re.findall(rb"Uninitialized memory read: \$([a-fA-F0-9]+)",(folder/"mesen.log").read_bytes())

    assert warnings(now)==warnings(then)
    bursts=old.bursts(now)
    margins=[]
    previous=old.result(1222)["phases"][str(lead)]
    for event,poll,src,limit in zip(old.rows(now/"events"),old.rows(now/"polls.txt"),
                                     source[2:],table[2:],strict=True):
        g=event[0]
        assert g==poll[0]==src[0]==limit[0] and event[6]<event[7]
        _,seal,_,done,_=cap[g]["E"][0]
        assert poll[1:3]==[max(done,limit[5])-seal,src[2]]
        first=bursts[g][0][0]+seal-event[2]
        assert sum(n for _,n in bursts[g])==src[2]
        for actual in ([src,single,double] if g==970 else [src]):
            ready=max(done,actual[5])
            assert poll[5]<ready-seal<=poll[6] and ready<=first,(g,ready,poll)
            margins.append(first-ready)
        if g==970:
            assert game970["ready"]>=done
            gain=previous["double240"]["ready"]-ready
            assert gain==game970["hits"]
            game970.update(first_poll=seal+poll[6],first_dma=first,
                poll_margin=seal+poll[6]-ready,dma_margin=first-ready,
                ready_gain_vs_1222=gain,zero_missing=src[5],one_missing=single[5],
                recorded_grant_times=[int(x[0]) for x in stress["grants"]])
    assert len(margins)==71 and proof["final_ack"]==previous["stressed_65816"]["final_ack"]
    return dict(native970=game970,trace_totals=[sum(c) for c in list(zip(*trace))[1:]],
                improved_ready_frames=sum(a[5]<b[5] for a,b in zip(source[2:],base[2:],strict=True)),
                min_dma_margin=min(margins),ack_delta_1220=previous["ack_delta_1220"],
                ack_delta_1222=proof["final_ack"]-previous["stressed_65816"]["final_ack"],
                checked_65816=proof)


def report():
    cap,collector=old.prior.capture()
    area=old.area(W/"fit02",stage,1222)
    # The legacy area helper's "changed_inputs" list compares to 1221.
    # Recompute against the immediate parent, including path and digest.
    before=prev.W/"fit04/inputs"
    inputs=W/"fit02/inputs"
    def files(root):
        return {x.relative_to(root).as_posix():old.digest(x) for x in root.rglob("*") if x.is_file()}
    a,b=files(before),files(inputs)
    assert a.keys()==b.keys()
    area["changed_inputs"]={n:b[n] for n in sorted(b) if b[n]!=a[n]}
    assert set(area["changed_inputs"])=={"rtl/ppu.sv","nes_source_tile192.sv"}
    ref=oracle()
    return dict(scope="One native game frame from a warm checkpoint. Ideal history port. "
                "Separate 69-frame trace with previous collector and measured 65816 polling bounds. "
                "No pin timing or hardware FPS claim.",area=area,collector_1220=collector,
                trace_columns=old.result(1222)["trace_columns"],
                phases={lead:check(lead,ref,cap) for lead in (6,24)})


if __name__=="__main__":
    if sys.argv[1]=="prepare":
        prepare()
    else:
        Path(sys.argv[1]).write_bytes((json.dumps(report(),indent=2)+"\n").encode())

# SPDX-License-Identifier: MIT
"""Cross-check the native split, asynchronous memory and 65816 visibility."""
from pathlib import Path
import sys
import re
import json
import struct
import report_nes_game1223 as parent
from report_nes_game1223 import P,prev,old,stage

W=P/"nes-window1224"


def entries(folder,lead):
    return [l.split() for l in (folder/f"game-{lead}.txt").read_text().splitlines()]


def timing(folder,lead,n):
    log=(folder/f"game-{lead}.log").read_text()
    assert "PASS1223 game" in log and "Errors: 0," in log and "** Fatal:" not in log
    assert "PASS1222 abort=7 restart=7" in (folder/"abort.log").read_text()
    def get(label):
        return [list(map(int,x.split())) for x in re.findall(r"^# "+label+r" +([0-9 ]+)$",log,re.M)]
    ready,count,paid,hits,prg,apu,oam,start,end,free,reject,fail,size=get("END1223")[0]
    assert end-start==305881 and 0<free-end<=35102 and not reject and not fail
    assert get("OWN1223")==[[305881,1,0,0,224,20,0,29,1]]
    assert hits+paid==104 and paid==n and count==15 and size==272
    assert prg>apu>0 and oam==512
    assert [int(x,16) for x in re.findall(r"MISS1223 +[0-9]+ +([a-f0-9]+)",log)]==list(range(0x190c0,0x190c0+n))
    grants=get("GRANT1222")
    assert len(grants)==n and all(240<=x[0]<260 for x in grants)
    last=get("DONE1220 970")[-1][-1]
    assert grants[-1][2]<last<ready
    reads,writes,qbytes,pushed,clashes,hwait,qwait=get("SRAM1224")[0]
    assert (reads,writes)==(12556,115)
    assert min(reads,writes,pushed,clashes)>0 and qbytes==pushed*12 and max(hwait,qwait)<=7
    rows=entries(folder,lead)
    words,data,maps=parent.oracle()
    assert [int(x[2],16) for x in rows if x[0]=="W"]==words
    assert bytes(int(x[1],16) for x in rows if x[0]=="D")==data
    assert [list(map(int,x[2:])) for x in rows if x[0]=="M"]==maps
    return dict(ready=ready,last=last,grants=grants,hits=hits,release=free-end,bytes=size,
                history_reads=reads,history_writes=writes,queue_bytes=qbytes,records=pushed,
                arbitration=clashes,max_wait=[hwait,qwait],prg_samples=prg,dma_samples=apu)


def measured(lead):
    src,_,_=old.replay(parent.W/"tail01",f"source1-{lead}",prev.FIRST)
    game=timing(W/"three01",lead,3)
    r=src[65]
    assert r[:3]==[970,15,272]
    r[3:7]=[game["grants"][0][2],game["last"],game["ready"],3]
    return src


def prepare():
    out=W/"measured"
    out.mkdir()
    for lead in (6,24):
        src=measured(lead)
        (out/f"source1-{lead}.txt").write_text("".join(" ".join(map(str,r))+"\n" for r in src))


def reference():
    folder=P/"nes-geometry230"
    def records(name,fmt):
        return struct.iter_unpack(fmt,(folder/"capture02"/name).read_bytes())
    pattern={}
    for f,y,c,a,_,z,_,v,*_ in records("ppu-fetch.bin","<IhHHBIHHHBBBBBBB"):
        if f==970 and y in (192,194) and c%8==5:
            pattern[y,c+1]=(v,a,z)
    expected=[]
    for kind,f,y,c,a,v in records("writes.bin","<BIhhHB"):
        if f==970 and 192<=y<=194 and kind<2:
            expected.append((y*341+c,a,v))
    packed=(folder/"rtl02/frame970.hex").read_bytes().splitlines()
    taps={"bg":{},"obj":{}}
    for i in range(2644,232*341+1):
        x=int(packed[i],16)
        if x>>54&3==3:
            if x>>49&1:
                taps["bg"][4*(i-2644)]=0x200000|(x&0x1ffff)
            if x>>51&1 and x>>53&1:
                taps["obj"][4*(i-2644)]=0x200000|(x&0x1ffff)
    assert len(taps["bg"])==7360 and len(taps["obj"])==144
    cpu=[list(map(int,s.split())) for s in (W/"reference01/bus.tsv").read_text().splitlines()]
    def load(a):
        return next((y,c) for g,_,y,c,k,addr,*_ in cpu if g==970 and k==2 and addr==a)
    assert load(0xfffe)==(191,284) and load(0xeb7e)==(190,301)
    return expected,pattern,taps


def split(folder,lead,ref):
    expected,pattern,taps=ref
    rows=entries(folder,lead)
    samples={int(x[1]):int(x[2],16) for x in rows if x[0]=="P"}
    assert all(samples.get(t)==addr for t,addr in taps["obj"].items())
    bad=[divmod(2644+t//4,341) for t,addr in taps["bg"].items() if samples.get(t)!=addr]
    dots={(int(x[1]),int(x[2])):x[3:] for x in rows if x[0]=="V"}
    writes=[(int(y)*341+int(c),int(a,16),int(d,16)) for _,y,c,a,d in (x for x in rows if x[0]=="I")
            if 192<=int(y)<=194 and (0x2000<=int(a,16)<=0x2007 or int(a,16)>=0x8000)]
    assert [x[1:] for x in writes]==[x[1:] for x in expected]
    delta=[a[0]-b[0] for a,b in zip(writes,expected,strict=True)]
    mask=[divmod(t,341) for t,a,_ in writes if a==0x2001]
    irq=max(c for (y,c),x in dots.items() if y==191 and x[-1]=="fffe")
    assert irq-284==delta[0] and len(set(delta[:5]))==1 and len(set(delta[5:]))==1
    dmc=[(int(y),int(c)) for _,y,c,a in (x for x in rows if x[0]=="A") if a=="eb7e"]
    assert len(dmc)==1
    if dmc[0]==(193,19):
        assert all(dots[193,c][-1]=="f817" for c in range(10,23,3))
        assert dots[192,321][0]=="0b14" and dots[192,323][0]=="0000"
        assert dots[194,14][3]=="0000"
    for y,c in bad:
        v,logical,addr=pattern[y,c]
        x=dots[y,c]
        assert taps["bg"][4*(341*y+c-2644)]==0x200000+addr
        if x[5]=="1":
            assert x[6]=="1" and int(x[3],16)!=logical
        else:
            assert (y,c)==(194,6) and x[7]=="00"
        if y==194 and c>14:
            assert int(x[0],16)==v-1 and int(x[3],16)==pattern[y,c-8][1]
    return dict(irq_vector_dot=irq,dmc_eb7e=dmc[0],write_lag_dots=[delta[0],delta[-1]],
                mask=mask,different=bad)


def verify(lead,cap,ref,folders):
    runs={}
    for name,n in folders:
        native=timing(W/name,lead,n)
        native["split"]=split(W/name,lead,ref)
        runs[name]=native
    baseline=runs["three01"]["split"]
    restored=runs["eight01"]["split"]
    assert baseline["write_lag_dots"]==[6,18] and baseline["dmc_eb7e"]==(193,19)
    assert restored["write_lag_dots"]==[6,6] and restored["dmc_eb7e"]==(190,298)
    assert len(baseline["different"])==12 and restored["different"]==[(192,326),(194,6)]
    shifted=runs["phase01"]["split"]
    assert shifted["write_lag_dots"]==[3,3] and shifted["irq_vector_dot"]==287
    assert shifted["dmc_eb7e"]==restored["dmc_eb7e"] and not shifted["different"]
    assert baseline["mask"]==[(193,28),(194,11)] and shifted["mask"]==[(193,13),(193,337)]
    assert restored["mask"]==[(193,16),(193,340)]
    path=f"s1-p{lead}-c1"
    now=W/"cpu01"/path
    before=parent.W/"cpu01"/path
    for item in ("events","dma-events"):
        assert (now/item).read_bytes()==(before/item).read_bytes()
    def warnings(folder):
        return re.findall(rb"Uninitialized memory read: \$([a-fA-F0-9]+)",(folder/"mesen.log").read_bytes())
    assert warnings(now)==warnings(before)
    times=old.rows(W/"measured"/f"source1-{lead}.txt")
    assert times==measured(lead)
    result=old.audit(W/"cpu01",lead,cap,old.RTL,old.result(1210)["phases"][str(lead)])
    assert result["intervals"]==68 and result["latest_display_line"]<=246
    assert result["min_ack_to_capture"]>0
    before_ack=old.result(1223)["phases"][str(lead)]["checked_65816"]["final_ack"]
    assert result["final_ack"]==before_ack
    bursts=old.bursts(now)
    margins=[]
    for event,poll,src in zip(old.rows(now/"events"),old.rows(now/"polls.txt"),times[2:],strict=True):
        g=event[0]
        assert src[0]==poll[0]==g and event[6]<event[7]
        _,seal,_,done,_=cap[g]["E"][0]
        ready=max(done,src[5])
        assert poll[1:3]==[ready-seal,src[2]] and poll[5]<ready-seal<=poll[6]
        first=bursts[g][0][0]+seal-event[2]
        assert sum(n for _,n in bursts[g])==src[2] and first>=ready
        margins.append(first-ready)
        if g==970:
            for native in runs.values():
                # Require readiness even if release also gates consumption.
                t=max(seal+native["release"],native["ready"],done)
                assert poll[5]<t-seal<=poll[6] and t<=first
                native.update(poll_margin=seal+poll[6]-t,dma_margin=first-t)
    assert len(margins)==69 and {int(k):v for k,v in result["gap_histogram"].items()}=={1:68}
    return dict(game=runs,intervals=result["intervals"],last_ack=result["final_ack"],
                ack_delta_1223=result["final_ack"]-before_ack,
                max_line=result["latest_display_line"],min_three_row_dma=min(margins),
                trace=result["trace_sha256"],dma=result["dma_sha256"])


def placement():
    # Rebuild the same design and verify that the actual simulation sources
    # are identical to every staged input of the fresh Quartus run.
    def inventory(folder):
        return {p.relative_to(folder).as_posix():old.digest(p) for p in folder.rglob("*") if p.is_file()}
    assert inventory(W/"fit01/inputs")==inventory(parent.W/"fit02/inputs")
    area=old.area(W/"fit01",stage,1223)
    area["changed_inputs"]={}
    return area


def report():
    checks={"guards":["PASS1207 guards","PASS1211 rows","PASS1211 corrupt history, STOP write and two reseeds"],
            "stall":["PASS1211 stall 401 records 4812 bytes"],"late":["PASS1215 late 20 cold 42"]}
    for label,markers in checks.items():
        log=(W/"guards01"/(label+".log")).read_text()
        assert "Errors: 0," in log and "** Fatal:" not in log
        assert all(m in log for m in markers)
    ref=reference()
    cap,collector=old.prior.capture()
    return dict(scope="Measured board RTL with modeled 55 ns SRAM address access and a ready host. "
                "Native game at 970. Separate 69-frame receiver run (3 holes), other timings checked against polling bounds.",
                reference_bus=old.digest(W/"reference01/bus.tsv"),area=placement(),
                collector_1220=collector,guards=checks,
                phases={lead:verify(lead,cap,ref,[("three01",3),("eight01",8),("phase01",8)])
                        for lead in (6,24)})


if __name__=="__main__":
    if sys.argv[1]=="prepare":
        prepare()
    else:
        Path(sys.argv[1]).write_bytes((json.dumps(report(),indent=2)+"\n").encode())

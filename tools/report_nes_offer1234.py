# SPDX-License-Identifier: MIT
"""Compare the checked D0 latch, linked foreground and display against 1233."""
import json,re,sys,tempfile
from pathlib import Path
from report_nes_block1233 import history,profile,corrupt,base,linked
from arm_nes_offer1234 import ROOT,BASE,ELF,bind,unpaced,interrupt,timer_edges,r,v,old,chain

CONTROL=ROOT.parent/"nes-window1233"


def monitor(folder,p,buses):
    log=(folder/f"game-{p}.log").read_text()
    def entries(tag):
        return [tuple(map(int,line.split())) for line in
                re.findall("^# "+tag+"1234 ([0-9 ]+)$",log,re.M)]
    seals=entries("OFFER")
    assert len(seals)==30
    samples=iter(entries("SAMPLE"))
    events={}
    for g,bus in buses.items():
        token=(g-970)*5
        ready=[]
        for start,end,tx,rx in bus:
            if tx[0]!=208:continue
            t,seq,n,valid=next(samples)
            assert start<t<end and int.from_bytes(rx[3:5],"big")==seq
            assert n==int.from_bytes(rx[5:7],"big") and valid==rx[2]&1
            assert v.crc(rx[1:7],8)==rx[7]
            if valid:
                offered,k,size,owner=seals[seq]
                assert (seq,n,g)==(k,size,owner) and offered<t
                ready.append([seq,n,offered,t,t-start])
        assert [a[0] for a in ready]==list(range(token,token+5))
        events[g]=ready
    assert next(samples,None) is None
    return events


def compare(folder,p,mode,out,timer,tick):
    prev=base.old.result(1233)[mode][str(p)]
    assert out["intervals"]==prev["intervals"]==68 and out["latest"]<=246
    assert out["ack"]==prev["ack"] and out["ack_delta"][1230]<0
    out["ack_delta"][1233]=out["ack"]-prev["ack"]
    out["previous_transactions"]=prev["transactions"]
    out["previous_bytes"]=prev["traffic_with_output"]
    assert prev["transactions"]-out["transactions"]==6
    assert prev["traffic_with_output"]-out["traffic_with_output"]==48
    before=CONTROL/folder.name
    with tempfile.TemporaryDirectory() as t:
        now=chain.split(folder,Path(t),p)
        past=chain.split(before,Path(t),p)
    assert now[0]==past[0] and now[4]==past[4]
    buses,retire=r.together(folder,p,now[-1])
    ctrl,retired=r.together(before,p,past[-1])
    assert retire==retired
    states=monitor(folder,p,buses)
    video,_=old.produce(now[1])
    costs=profile(video,buses,timer,tick,mode)
    out["crc_reject_before_d2"]=corrupt(video,buses,timer,tick,mode)
    hist,earlier=history(folder,p),history(before,p)
    bench=base.measurements(folder,p)
    previous=base.measurements(before,p)
    for g,x in out["frames"].items():
        origin=bench[g][1]
        pre=prev["frames"][str(g)]
        assert previous[g][1]==origin
        bus,prior=buses[g],ctrl[g]
        assert len(bus)==25 and len(prior)==26 and bus[:10]==prior[:10]
        # Skip exactly one not-ready status read. It cannot be used to
        # infer size or replace the next affirmative response.
        t,_,tx,rx=prior[10]
        assert tx[0]==208 and not rx[2]&1 and v.crc(rx[1:7],8)==rx[7]
        assert rx[3:5]==bus[10][3][3:5] and bus[10][3][2]&1
        for i,((a,b,tx1,rx1),(u,w,tx0,rx0)) in enumerate(zip(bus[10:],prior[11:],strict=True)):
            assert u-a==w-b==9360 and tx0==tx1
            if i<len(bus)-11:
                assert rx0==rx1
            else:
                assert tx1[0]==208 and rx1[:6]==rx0[:6] and not rx1[2]&1
                assert all(v.crc(z[1:7],8)==z[7] for z in (rx1,rx0))
                x["partial_prefix"]=[rx0[6],rx1[6]]
        shifts=[]
        for (a,data),(b,expected) in zip(now[1][g],past[1][g],strict=True):
            assert data==expected
            shifts.append(a-b)
        assert not any(shifts[5:-1]) and shifts[-1]==now[3][g]-past[3][g]==-9360
        x.update(record_delay=shifts[:5],commit_shift=shifts[-1],cdc=now[3][g]-origin)
        x["history_shifts"]=[]
        for (a,data),(b,expected) in zip(hist[g],earlier[g],strict=True):
            assert data==expected
            if a!=b:x["history_shifts"].append([data,a-b])
        for k in ("release","first_d1","first_d2","receipt","enqueue","credit_end","counts","ready"):
            assert x[k]==pre[k],(p,g,k)
        assert x["release"]<=35102 and x["display_line"]<=246
        assert bus[11][2][0]==209 and bus[11][0]-origin==x["second_d1"]
        token,n,offered,sample,latch=states[g][1]
        assert n==251 and latch==303 and offered<sample
        # Derive the final required source index from the serialized sizes.
        records=now[1][g]
        end=0
        for seq,size,seal,edge,delay in states[g]:
            left=size
            while left>0:
                left-=len(records[end][1])
                end+=1
            assert left==0 and records[end-1][0]<seal<edge
            if seq==token:last=records[end-1][0]
        assert end==len(records)
        x["offer"]=dict(bytes=n,counts=x["counts"],last_record=last-origin,
            seal=offered-origin,old_sample_estimate=t+latch-origin,
            prior_valid_cs=prior[11][0]-origin,valid_cs=bus[10][0]-origin,
            valid_sample=sample-origin,margin=sample-offered,latch=latch,
            produce=last-origin-x["counts"],encode=offered-last,
            check_to_read=bus[11][0]-sample,prior_wait=pre["second_d1"]-pre["counts"],
            wait=x["second_d1"]-x["counts"])
        assert t+latch<offered and x["offer"]["prior_wait"]-x["offer"]["wait"]==9360
        x["blocks"]=[a for a in costs if a["frame"]==g]
        assert len(x["blocks"])==5
        x["previous_tail"]=pre["after_next"]
        assert pre["commit_d2"]-x["commit_d2"]==9360
        if g<975:
            assert 0<x["after_next"]==x["previous_tail"]-9360
            x["confirmed_after_next"]=bus[-1][1]-bench[g+1][1]
        if g==970:
            out["after_e0"]=unpaced(video,bus,prior[10][2:],origin,x["counts"],offered-origin,latch,timer,tick,mode,states[g])
            out["timer_edges"]=timer_edges(video,bus,timer,tick,mode)
            out["stop_during_wait"]=interrupt(video,bus,timer,tick,mode)
    xs=list(out["frames"].values())
    tails=[z for z in xs if z["after_next"] is not None]
    assert len(tails)==5
    shifted=out.pop("shifted_empty_reads")
    out["empty_moves"]={g:sum(h==g for h,_,_ in shifted) for g in base.FRAMES}
    out["summary"]=dict(min_d2_slack=min(z["slack"] for z in costs),
        previous=sum(x["previous_tail"] for x in tails),current=sum(x["after_next"] for x in tails),
        min_tail=min(x["after_next"] for x in tails),max_tail=max(x["after_next"] for x in tails),
        min_confirm=min(x["confirmed_after_next"] for x in tails),
        max_confirm=max(x["confirmed_after_next"] for x in tails),
        min_sample_margin=min(x["offer"]["margin"] for x in xs))


def report():
    bind()
    for i,j,tag in (("01","05","03"),("02","06","04")):
        for p in (6,24):
            for name in ("queue.log","events","polls.txt","dma-events"):
                path=Path(f"s1-p{p}-c1")/name
                assert (ROOT/("cpu"+i)/path).read_bytes()==(CONTROL/("cpu"+i)/path).read_bytes()
        old.validate_cpu(ROOT/("cpu"+j),ROOT/("fault"+tag),ROOT/("stop"+tag))
    timer,ticks=v.irq_profile()
    timer,tick=3*timer+24,3*max(ticks)+24
    out=r.prev.safeguards(ROOT/"guards01",root=ROOT,link="link03",fault="fault04",
                        board_stage=linked.stage,cpu="cpu06")
    assert base.old.digest(BASE)==base.old.result(1233)["arm"]
    assert out["arm"]==base.old.digest(ELF)
    def files(path):
        return {p.relative_to(path):base.old.digest(p) for p in path.rglob("*") if p.is_file()}
    assert files(CONTROL/"fit01/inputs")==files(ROOT/"fit01/inputs")
    out["cpu_rejected"].append("stop_during_final_oam")
    out["driver"]=dict(cpi=3,timer=timer,tick=tick)
    for mode,stage,link in (("retry","chain03","cpu05"),("normal","chain04","cpu06")):
        result=out[mode]=r.run_path(ROOT/stage,ROOT/link,mode,timer,tick)
        for p in (6,24):
            compare(ROOT/stage,p,mode,result[p],timer,tick)
    out["scope"]=(
        "Direct experiment. 907..975 Mesen, live NES RTL 970..975. SPI slots checked "
        "against the linked Cortex-M4 driver. 970 after_e0 removes post-E0 D0 slots "
        "and reuses measured readiness. Its post-D1 sensitivity shifts recorded "
        "refill latencies with D2/D3, without new SRAM arbitration. The late case "
        "injects a held partial reply. Master clock units except ARM margins and cost. "
        "Not physical FPS, full planner WCET, boot or unconstrained IO signoff.")
    return out


if __name__=="__main__":
    Path(sys.argv[1]).write_bytes((json.dumps(report(),indent=2)+"\n").encode())

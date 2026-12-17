# SPDX-License-Identifier: MIT
"""Bound D2 reservations by linked Thumb costs and replay the actual pin traffic."""
import json,sys,tempfile
from pathlib import Path
import check_nes_restore1235 as check
import arm_nes_offer1234 as o
import flight_nes_restore1235 as flight
from report_nes_offer1234 import (ROOT as CONTROL,monitor,history,profile,corrupt,
    base,linked,interrupt,timer_edges,r,v,old,chain)

ROOT=CONTROL.parent/"nes-window1235"
BASE=CONTROL/"link03/candidate/image.elf"
ELF=ROOT/"link02/candidate/image.elf"


def bind():
    o.ROOT=ROOT
    o.BASE,o.ELF=BASE,ELF
    o.bind()


def unpaced(video,bus,partial,origin,counts,offer,latch,timer,tick,mode,states):
    out={}
    delay=1800 if mode=="retry" else 768
    lags=[(e[2]-bus[i][1],e[4]) for e,i in zip(states[2:],(12,15,20),strict=True)]
    for point in ("none","wake","early","entry","cs"):
        def measure(link,late=0):
            c=o.Free(link,video,timer,tick)
            return c.measure(bus,partial,origin,counts,offer,latch,delay,point,lags,late)
        a=measure(BASE)
        b=measure(ELF)
        late=measure(ELF,1024)
        assert len(a["samples"])==len(b["samples"])==len(late["samples"])-1
        assert a["d1"]==b["d1"] and min(b["ready_margin"],late["ready_margin"])>0
        gain=a["sensitivity"]["last_d2"]-b["sensitivity"]["last_d2"]
        assert gain>0
        out[point]=dict(control=a,candidate=b,delayed=late,sensitivity_gain=gain)
    return out


def compare(folder,p,mode,out,timer,tick):
    prev=base.old.result(1234)[mode][str(p)]
    assert out["intervals"]==prev["intervals"]==68 and out["latest"]<=246
    assert out["ack"]<=prev["ack"] and out["ack_delta"][1230]<0
    out["ack_delta"][1234]=out["ack"]-prev["ack"]
    out["previous_transactions"]=prev["transactions"]
    out["previous_bytes"]=prev["traffic_with_output"]
    assert prev["transactions"]==out["transactions"]==150
    assert prev["traffic_with_output"]==out["traffic_with_output"]==5650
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
        assert len(bus)==len(prior)==25 and bus[:12]==prior[:12]
        size=len(bus[14][2])-3
        assert size in (139,161,183)
        gain=1600+1104+7*size
        for i,((a,b,tx1,rx1),(u,w,tx0,rx0)) in enumerate(zip(bus,prior,strict=True)):
            target=0 if i<12 else 1600 if i<15 else gain
            assert abs(u-a-target)<=1 and abs(w-b-target)<=1 and tx0==tx1,(g,i,u-a,w-b,target)
            if i<24:
                assert rx0==rx1
            else:
                assert tx1[0]==208 and rx1[:6]==rx0[:6] and not rx1[2]&1
                assert all(v.crc(z[1:7],8)==z[7] for z in (rx1,rx0))
                x["partial_prefix"]=[rx0[6],rx1[6]]
        shifts=[]
        for (a,data),(b,expected) in zip(now[1][g],past[1][g],strict=True):
            assert data==expected
            shifts.append(a-b)
        assert not any(shifts[5:-1]) and shifts[-1]==now[3][g]-past[3][g]
        assert abs(shifts[-1]+gain)<=1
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
        x["sample_margins"]=[edge-t for _,_,t,edge,_ in states[g]]
        assert min(x["sample_margins"])>0
        x["blocks"]=[a for a in costs if a["frame"]==g]
        for a,b in zip(x["blocks"],pre["blocks"],strict=True):
            assert a["n"]==b["n"] and a["crc_check"]==b["crc_check"]
            a["old_restore"]=b["restore"]
            a["saved"]=b["restore"]-a["restore"]
            if a["n"] in (251,139,161,183):assert a["saved"]>0
        x["previous_tail"]=pre["after_next"]
        x["gain"]=pre["commit_d2"]-x["commit_d2"]
        assert abs(x["gain"]-gain)<=1
        if g<975:
            assert 0<x["after_next"]==x["previous_tail"]-x["gain"]
            x["confirmed_after_next"]=bus[-1][1]-bench[g+1][1]
        if g==970:
            a=CONTROL.parent/"nes-window1233"/folder.name
            with tempfile.TemporaryDirectory() as d:
                partial=r.together(a,p,chain.split(a,Path(d),p)[-1])[0][970][10][2:]
            assert not partial[1][2]&1 and v.crc(partial[1][1:7],8)==partial[1][7]
            out["after_e0"]=unpaced(video,bus,partial,origin,x["counts"],offered-origin,latch,timer,tick,mode,states[g])
            if mode=="retry" and p==6:
                out["difference_tests"]=check.compare(BASE,ELF,video,buses,timer,tick)
                out["costs"]={}
                for label,image in (("control",BASE),("candidate",ELF)):
                    totals=check.costs(image,video,prior,timer,tick)
                    out["costs"][label]=totals
                    for block in (pre if image==BASE else x)["blocks"]:
                        if block["n"] in totals:assert sum(totals[block["n"]].values())==block["restore"]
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
        min_sample_margin=min(min(x["sample_margins"]) for x in xs))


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
    out=r.prev.safeguards(ROOT/"guards01",root=ROOT,link="link02",fault="fault04",
                        board_stage=linked.stage,cpu="cpu06")
    assert base.old.digest(BASE)==base.old.result(1234)["arm"]
    assert out["arm"]==base.old.digest(ELF)
    def files(path):
        return {p.relative_to(path):base.old.digest(p) for p in path.rglob("*") if p.is_file()}
    board=files(ROOT/"fit01/inputs")
    assert board and files(CONTROL/"fit01/inputs")==board
    assert files(ROOT.parent/"nes-window1233/fit01/inputs")==board
    out["matched_board_files"]=len(board)
    out["cpu_rejected"].append("stop_during_final_oam")
    out["driver"]=dict(cpi=3,timer=timer,tick=tick)
    for mode,stage,link in (("retry","chain03","cpu05"),("normal","chain04","cpu06")):
        result=out[mode]=r.run_path(ROOT/stage,ROOT/link,mode,timer,tick)
        for p in (6,24):
            compare(ROOT/stage,p,mode,result[p],timer,tick)
    out["pin_replay"]={}
    for p in (6,24):
        a=flight.validate("free34",BASE,p)
        b=flight.validate("free35",ELF,p)
        assert b["d2"]<a["d2"] and b["confirmed"]<a["confirmed"]
        assert b["commit"]<a["commit"] and min(b["ready_margins"])>0
        out["pin_replay"][p]=dict(control=a,candidate=b,gain=a["d2"]-b["d2"])
    out["scope"]=(
        "Mesen 907..975 and real NES RTL 970..975. Time in master clocks except "
        "ARM costs and slack. D2 reservations checked against M4 at CPI 3. "
        "after_e0 shifts measured ready delays with D2/D3 for 970 only. pin_replay drives those linked CS times back "
        "through RTL for 970 under retry with no extra IRQ. "
        "Not physical FPS, boot, full planner WCET or IO signoff.")
    return out


if __name__=="__main__":
    Path(sys.argv[1]).write_bytes((json.dumps(report(),indent=2)+"\n").encode())

# SPDX-License-Identifier: MIT
"""Verify 970..975 on one ARM clock and price the actual SRAM write journal."""
import json,sys,tempfile
from pathlib import Path
from arm_nes_stream1236 import CONTROL,ELF,ROOT,base,chain,old,monitor,r,v,scenario,bind
from check_nes_stream1236 import mid_stop,replay,sensitivity
from arm_nes_block1233 import Blocks,corrupt
from report_nes_block1233 import history,linked


def budget(bus,origin,offered,next_start):
    # CS busy includes driver setup + wire + finish. Never add payload time
    # again. All later selects share this same SPI port.
    tail=bus[11:-1]
    duration=lambda events:sum(b-a for a,b,_,_ in events)
    assert [tx[0] for _,_,tx,_ in tail]==[208,209,210,208,209,210,208,209,210,208,211,208,209,210]
    busy=duration(tail)
    end=tail[-1][1]
    gap=end-tail[0][0]-busy
    d1=[b for b in tail if b[2][0]==209]
    decode=sum(tail[i+1][0]-b for i,(_,b,tx,_) in enumerate(tail) if tx[0]==209)
    assert 0<decode<gap
    result=dict(cs=busy,d1=duration(d1),other_cs=busy-duration(d1),
                decode_gaps=decode,other_gaps=gap-decode,first_select=tail[0][0]-origin,
                second_offer=offered-origin,d2=end-origin,confirm=bus[-1][1]-origin)
    if next_start is not None:
        # Optimistic lower bound for the SAME transactions and clock.
        # Even without any gaps, D0 cannot sample ready before the offer.
        earliest=offered-303+busy
        result.update(min_tail=earliest-next_start,until_next_capture=next_start-bus[-1][1])
    return result


def compare(folder,p,mode,out,timer,tick):
    ref=base.old.result(1235)[mode][str(p)]
    assert out["intervals"]==ref["intervals"]==68 and out["latest"]<=246
    assert out["ack_delta"][1230]<0
    out["ack_delta"][1235]=out["ack"]-ref["ack"]
    out["previous_transactions"]=ref["transactions"]
    out["previous_bytes"]=ref["traffic_with_output"]
    assert out["transactions"]==ref["transactions"]+6
    assert out["traffic_with_output"]==ref["traffic_with_output"]+48
    prev=CONTROL/folder.name
    with tempfile.TemporaryDirectory() as d:
        now=chain.split(folder,Path(d),p)
        past=chain.split(prev,Path(d),p)
    assert now[0]==past[0] and now[4]==past[4]
    buses,retire=r.together(folder,p,now[-1])
    ctrl,prior=r.together(prev,p,past[-1])
    out["queue_retire_shifts"]={g:retire[g]-prior[g] for g in base.FRAMES}
    states=monitor(folder,p,buses)
    video,_=old.produce(now[1])
    bench=base.measurements(folder,p)
    before=base.measurements(prev,p)
    # CHAIN1225 counts cartridge reads up to retirement, which shifts
    # with the new ACK. Compare CPU + DMA read counters at fixed ticks
    # too, so a shorter sample period cannot mask a lost memory request.
    def samples(path):
        lines=(path/f"game-{p}.log").read_text().splitlines()
        delays={int(x[2]):int(x[3]) for x in map(str.split,lines) if x[1:2]==["COMMIT1225"]}
        return [line for line in lines if line.startswith("# BEAM1222 ")],delays
    beam,delay=samples(folder)
    old_beam,old_delay=samples(prev)
    assert beam==old_beam and len(beam)==74
    out["fixed_samples"]=dict(count=len(beam),last_tick=int(beam[-1].split()[2]),
                              reads=int(beam[-1].split()[-2]),dma=int(beam[-1].split()[-1]))
    for g in base.FRAMES:
        a,b=before[g],bench[g]
        assert a[:4]+a[7:14]+a[16:]==b[:4]+b[7:14]+b[16:]
        edge=b[6]+delay[g]-a[6]-old_delay[g]
        assert min(0,edge)<=b[15]-a[15]<=max(0,edge),(g,edge,b[15]-a[15])
        out["frames"][g].update(retire_delta=edge,prg_delta=b[15]-a[15])
        assert bench[g][14]==out["frames"][g]["conflicts"]
        out["frames"][g]["prior_conflicts"]=before[g][14]
    hist,oldhist=history(folder,p),history(prev,p)
    out["crc_reject_before_d2"]=corrupt(video,buses,timer,tick,mode)
    out["stop_between_blocks"]=mid_stop(video,buses,timer,tick,mode)
    out["held_response"]=sensitivity(video,ctrl,timer,tick,mode,monitor(prev,p,ctrl),before,p)
    c=Blocks(video,timer,tick)
    for g,x in out["frames"].items():
        pre=ref["frames"][str(g)]
        origin=bench[g][1]
        bus,control=buses[g],ctrl[g]
        assert c.frame(g,bus,*scenario(mode))
        assert len(bus)==26 and bus[:8]==control[:8]
        assert len(control)==25 and len(bus[-1][2])==8
        assert [q[2:] for q in bus[11:-1]]==[q[2:] for q in control[10:-1]]
        assert all(tx[0]==208 and not rx[2]&1 for _,_,tx,rx in bus[8:11])
        assert bus[-1][3][:6]==control[-1][3][:6] and not bus[-1][3][2]&1
        x["prefix_bytes"]=[control[-1][3][6],bus[-1][3][6]]
        for k in ("release","first_d1","first_d2","receipt","enqueue","credit_end",
                  "counts","ready","display_line"):
            assert x[k]==pre[k],(g,k)
        assert [w for _,w in now[1][g]]==[w for _,w in past[1][g]]
        shifts=[a-b for (a,_),(b,_) in zip(now[1][g],past[1][g],strict=True)]
        assert not any(shifts[5:-1]) and shifts[-1]==now[3][g]-past[3][g]<0
        x.update(record_delay=shifts[:5],commit_shift=shifts[-1],cdc=now[3][g]-origin)
        x["history_shifts"]=[]
        for (a,data),(b,expected) in zip(hist[g],oldhist[g],strict=True):
            assert data==expected
            if a!=b:x["history_shifts"].append([data,a-b])
        x["ready_margins"]=[edge-t for _,_,t,edge,_ in states[g]]
        assert min(x["ready_margins"])>0 and all(row[4]==303 for row in states[g])
        x["blocks"]=[b for b in c.results if b["frame"]==g]
        assert len(x["blocks"])==5
        assert all(0<=b["slack"]<4 for b in x["blocks"][1:])
        x["previous_tail"]=pre["after_next"]
        x["gain"]=pre["commit_d2"]-x["commit_d2"]
        assert x["gain"]>0
        next_start=bench[g+1][1] if g<975 else None
        x["tail_budget"]=budget(bus,origin,states[g][1][2],next_start)
        if next_start:
            assert 0<x["after_next"]==pre["after_next"]-x["gain"]
            x["confirmed_after_next"]=bus[-1][1]-next_start
            x["to_next_first_block"]=states[g+1][0][2]-bus[-1][1]
            assert 0<x["to_next_first_block"]<buses[g+1][0][0]-bus[-1][1]
            assert x["release"]<=35102
            assert x["confirmed_after_next"]==-x["tail_budget"]["until_next_capture"]
    reads=out.pop("shifted_empty_reads")
    out["empty_moves"]={g:sum(h==g for h,_,_ in reads) for g in base.FRAMES}
    xs=list(out["frames"].values())
    tails=xs[:-1]
    assert len(tails)==5
    out["summary"]=dict(previous=sum(x["previous_tail"] for x in tails),
        current=sum(x["after_next"] for x in tails),min_gain=min(x["gain"] for x in xs),
        max_gain=max(x["gain"] for x in xs),min_tail=min(x["after_next"] for x in tails),
        max_tail=max(x["after_next"] for x in tails),
        min_offer_margin=min(min(x["ready_margins"]) for x in xs),
        min_next=min(x["to_next_first_block"] for x in tails),
        max_next=max(x["to_next_first_block"] for x in tails),
        min_confirm=min(x["confirmed_after_next"] for x in tails),
        max_confirm=max(x["confirmed_after_next"] for x in tails))


def feedback(p,stage,cpu):
    # This pass drives the updated Mesen queue, polling, DMA and final ACK
    # back into the live cartridge. Require a fixed point of the SRAM
    # history and tile journal, not just matching final VRAM.
    run=ROOT/"loop"/stage
    with tempfile.TemporaryDirectory() as d:
        a=chain.split(ROOT/stage,Path(d),p)
        b=chain.split(run,Path(d),p)
    assert a==b, (stage,p,"source/ARM replies changed after feedback")
    # Include E1 and its E0 response, stored separately from D0..D3.
    original_bus,_=r.together(ROOT/stage,p,a[-1])
    feedback_bus,_=r.together(run,p,b[-1])
    assert original_bus==feedback_bus
    replayed=base.groups(run,p)
    for g,records in base.groups(ROOT/stage,p).items():
        if g in base.FRAMES:
            assert [x for x in records if x[0] in ("H","T","D","R")]==[
                x for x in replayed[g] if x[0] in ("H","T","D","R")]
    paths=[root/cpu/f"s1-p{p}-c1" for root in (CONTROL,ROOT)]
    e0,e1=(base.old.rows(path/"events") for path in paths)
    assert e0[:-6]==e1[:-6]
    changes={}
    for a,b in zip(e0[-6:],e1[-6:],strict=True):
        assert a[:3]==b[:3] and a[8]==b[8]<=246
        changes[a[0]]=dict(first_dma=b[4]-a[4],show=b[6]-a[6],ack=b[7]-a[7])
    first=None
    u,vv=(base.old.rows(path/"access") for path in paths)
    for i,(a,b) in enumerate(zip(u,vv)):
        if a==b:continue
        assert a[:4]==b[:4] and a[2]==1
        g,t,_,address,value=a
        status=next(x for x in reversed(u[:i+1]) if x[3]==0x6069)
        start=e0[g-907][2]-305881
        snap=status[1]-start
        crosses=[]
        assert status[0]==g and start<=status[1]<=t
        for (x,idx),(y,j) in zip(history(CONTROL/stage,p)[g],history(run,p)[g],strict=True):
            assert idx==j
            if (x<snap)!=(y<snap):crosses.append([idx,x,y])
        assert crosses
        first=dict(generation=g,offset=t-start,addr=hex(address),old=value,new=b[4],
                   status=snap,crossed=crosses)
        break
    return dict(changes=changes,first_change=first)


def path(mode):
    bind()
    timer,ticks=v.irq_profile()
    timer,tick=3*timer+24,3*max(ticks)+24
    stage,cpu=("chain03","cpu05") if mode=="retry" else ("chain04","cpu06")
    r.ROOT=ROOT/"loop"
    result=r.run_path(r.ROOT/stage,ROOT/cpu,mode,timer,tick,foreground=replay)
    for p in (6,24):
        compare(r.ROOT/stage,p,mode,result[p],timer,tick)
        result[p]["feedback"]=feedback(p,stage,cpu)
    return result


def report():
    bind()
    for i,j,tag in (("01","05","03"),("02","06","04")):
        for p in (6,24):
            for name in ("queue.log","events","polls.txt","dma-events"):
                file=Path(f"s1-p{p}-c1")/name
                assert (ROOT/("cpu"+i)/file).read_bytes()==(CONTROL/("cpu"+i)/file).read_bytes()
        old.validate_cpu(ROOT/("cpu"+j),ROOT/("fault"+tag),ROOT/("stop"+tag))
    out=r.prev.safeguards(ROOT/"guards01",root=CONTROL,link="link02",fault="fault04",
                          board_stage=linked.stage,cpu="cpu06")
    out["cpu_rejected"].append("stop_during_final_oam")
    assert out["arm"]==base.old.digest(ELF)==base.old.result(1235)["arm"]
    def files(path):
        return {p.relative_to(path):base.old.digest(p) for p in path.rglob("*") if p.is_file()}
    board=files(CONTROL/"fit01/inputs")
    assert board and files(ROOT.parent/"nes-window1233/fit01/inputs")==board
    out["reused_fit"]=dict(source=1235,matched_inputs=len(board))
    timer,ticks=v.irq_profile()
    out["driver"]=dict(cpi=3,timer=3*timer+24,tick=3*max(ticks)+24)
    for mode in ("retry","normal"):
        out[mode]=path(mode)
        for phase in out[mode].values():
            assert phase["ack_delta"][1235]<=0
            assert phase["summary"]["current"]<phase["summary"]["previous"]
    out["scope"]=(
        "Unchanged 1235 firmware and FPGA. Mesen 907..975, NES RTL 970..975. "
        "CS through E0 remains reserved. All later writes match linked M4 arrival "
        "to one master tick using actual replies in a second pass. Held responses "
        "are separate ARM sensitivity runs. No new physical FPS or IO signoff.")
    return out


if __name__=="__main__":
    Path(sys.argv[1]).write_bytes((json.dumps(report(),indent=2)+"\n").encode())

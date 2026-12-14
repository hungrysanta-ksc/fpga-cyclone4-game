# SPDX-License-Identifier: MIT
"""Verify shorter post-D1 reservations against link 1232 and live SRAM timestamps."""
import json,sys,tempfile
from pathlib import Path
import report_nes_receipt1232 as r
from report_nes_receipt1232 import base,prev,old,linked,chain,v,ELF
from replay_nes_block1233 import ROOT,CONTROL
from arm_nes_block1233 import profile,corrupt


def budget(j,n):
    if j==1 and n==251:return 8064
    if j==2 and n in (139,161,183):return 4864+20*n
    if j==3 and n in (48,60):return 1344+24*n
    if j==4 and n==12:return 1536
    return 9216


def history(folder,p):
    return {g:[(int(x[1]),int(x[2])) for x in rows if x[0]=="H"]
            for g,rows in base.groups(folder,p).items()}


def compare(folder,p,mode,out,timer,tick):
    ref=base.old.result(1232)[mode][str(p)]
    assert out["intervals"]==ref["intervals"]==68 and out["latest"]<=246
    assert out["traffic_with_output"]==ref["traffic_with_output"]
    assert out["transactions"]==ref["transactions"]
    assert out["ack"]<=ref["ack"]
    assert out["ack_delta"][1230]<0
    out["ack_delta"][1232]=out["ack"]-ref["ack"]
    out["previous_transactions"]=ref["transactions"]
    out["previous_bytes"]=ref["traffic_with_output"]
    before=CONTROL/folder.name
    with tempfile.TemporaryDirectory() as t:
        now=chain.split(folder,Path(t),p)
        then=chain.split(before,Path(t),p)
    assert now[0]==then[0] and now[4]==then[4]
    buses,retire=r.together(folder,p,now[-1])
    ctrl,prior=r.together(before,p,then[-1])
    assert retire==prior
    video,_=old.produce(now[1])
    rows=profile(video,buses,timer,tick,mode)
    cost=profile(video,ctrl,timer,tick,mode)
    assert len(rows)==len(cost)==30
    out["crc_reject_before_d2"]=corrupt(video,buses,timer,tick,mode)
    hist,previous=history(folder,p),history(before,p)
    bench=base.measurements(folder,p)
    old_bench=base.measurements(before,p)
    for g,x in out["frames"].items():
        pre=ref["frames"][str(g)]
        bus=buses[g]
        assert [e[2:] for e in bus[:-1]]==[e[2:] for e in ctrl[g][:-1]]
        # The final status may already count a partial next-generation
        # prefix. Require the same not-ready state and token and validate
        # both CRCs. Never consume the partial count as a ready length.
        assert bus[-1][2]==ctrl[g][-1][2] and bus[-1][2][0]==208
        newer,older=bus[-1][3],ctrl[g][-1][3]
        assert newer[:6]==older[:6] and not newer[2]&1
        for reply in (older,newer):
            assert v.crc(reply[1:-1],8)==reply[-1]
        x["partial_prefix"]=[older[6],newer[6]]
        assert bus[:4]==ctrl[g][:4] and bench[g][1]==old_bench[g][1]
        a,b=now[1][g],then[1][g]
        assert [w for _,w in a]==[w for _,w in b]
        shifts=[t-u for (t,_),(u,_) in zip(a,b,strict=True)]
        assert not any(shifts[5:-1])
        assert now[3][g]-then[3][g]==shifts[-1]<0
        x.update(record_delay=shifts[:5],commit_shift=shifts[-1],
                 cdc=now[3][g]-bench[g][1],previous_tail=pre["after_next"])
        x["history_shifts"]=[]
        for (t,a),(u,b) in zip(hist[g],previous[g],strict=True):
            assert a==b
            if t!=u:x["history_shifts"].append([a,t-u])
        # Count SPI busy time once, including driver setup and teardown.
        # A counts record alone cannot authorize the second D1.
        second=[i for i,e in enumerate(bus) if e[2][0]==209][1]
        assert bus[second-2][2][0]==bus[second-1][2][0]==208
        assert not bus[second-2][3][2]&1 and bus[second-1][3][2]&1
        t0=bench[g][1]
        x["second_status"]=[bus[i][0]-t0 for i in (second-2,second-1)]
        x["commit_breakdown"]=dict(to_second=x["second_d1"]-x["counts"],
            second_to_d3=now[3][g]-t0-x["second_d1"],
            d3_to_last=x["commit_d2"]-x["cdc"])
        busy=sum(u-t for t,u,_,_ in bus[second:-1])
        assert bus[-2][1]-t0==x["commit_d2"]
        x["busy_from_second"]=busy
        x["gaps_from_second"]=x["commit_d2"]-x["second_d1"]-busy
        x["blocks"]=[]
        for a,b in zip(rows,cost,strict=True):
            if a["frame"]!=g:continue
            i=len(x["blocks"])
            for key in ("n","return_to_crc","crc_check","restore","submit","arm","irq","calls","inclusive"):
                assert a[key]==b[key]
            if i:
                assert b["gap"] in (9215,9216)
                assert 0<=budget(i,a["n"])-a["gap"]<=1
            else:assert a["gap"]==b["gap"]
            x["blocks"].append(dict(**a,old_gap=b["gap"],cut=b["gap"]-a["gap"]))
        assert len(x["blocks"])==5
        x["gain"]=pre["commit_d2"]-x["commit_d2"]
        assert x["gain"]>0 and abs(x["gain"]-sum(b["cut"] for b in x["blocks"]))<=6
        if g<975:
            assert 0<x["after_next"]==x["previous_tail"]-x["gain"]
            x["confirmed_after_next"]=bus[-1][1]-bench[g+1][1]
            assert x["confirmed_after_next"]-x["after_next"] in (2567,2568,2569)
        for k in ("release","first_d1","receipt","enqueue","credit_end","ready","first_d2","second_d1"):
            assert x[k]==pre[k],(p,g,k,x[k],pre[k])
        assert x["release"]<=35102 and x["display_line"]<=246


    # Keep the raw read pairs in the Mesen logs. Only report the window
    # in which status reads shifted, after checking each pair in feedback().
    reads=out.pop("shifted_empty_reads")
    out["empty_moves"]={}
    for g in base.FRAMES:
        pairs=[(t,u) for h,t,u in reads if g==h]
        if pairs:
            out["empty_moves"][g]=dict(count=len(pairs),first=min(map(min,pairs))-bench[g][1],
                last=max(map(max,pairs))-bench[g][1],max_shift=max(abs(t-u) for t,u in pairs))
    xs=list(out["frames"].values())
    tails=[z for z in xs if z["after_next"] is not None]
    assert len(tails)==5
    out["summary"]=dict(min_d2_slack=min(b["slack"] for x in xs for b in x["blocks"]),
        previous=sum(x["previous_tail"] for x in tails),current=sum(x["after_next"] for x in tails),
        min_gain=min(x["gain"] for x in tails),max_gain=max(x["gain"] for x in tails),
        min_tail=min(x["after_next"] for x in tails),max_tail=max(x["after_next"] for x in tails),
        min_confirm=min(x["confirmed_after_next"] for x in tails),
        max_confirm=max(x["confirmed_after_next"] for x in tails))


def report():
    # Original pin drive: cpu01/02 are copies of 1232's feedback cpu05/06.
    # Require identical 65816 packets, DMA, beam tests and writes after
    # feeding back the new SRAM times. Only empty status reads may move.
    r.ROOT=ROOT
    assert base.old.digest(ELF)==base.old.result(1232)["arm"]
    for i,j,tag in (("01","05","03"),("02","06","04")):
        for p in (6,24):
            for name in ("queue.log","events","polls.txt","dma-events"):
                path=Path(f"s1-p{p}-c1")/name
                assert (ROOT/("cpu"+i)/path).read_bytes()==(CONTROL/("cpu"+j)/path).read_bytes()
        old.validate_cpu(ROOT/("cpu"+j),ROOT/("fault"+tag),ROOT/("stop"+tag))
    timer,ticks=v.irq_profile()
    timer,tick=3*timer+24,3*max(ticks)+24
    out=prev.safeguards(ROOT/"guards01",root=ROOT,link=CONTROL/"link02",fault="fault04",
                        board_stage=linked.stage,cpu="cpu06")
    baseline=base.old.result(1232)
    assert out["arm"]==baseline["arm"] and out["linked"]==baseline["linked"]
    original=CONTROL/"fit01"/"inputs"
    current=ROOT/"fit01"/"inputs"
    def inputs(path):
        return {p.relative_to(path):base.old.digest(p) for p in path.rglob("*") if p.is_file()}
    assert inputs(original)==inputs(current)
    out["cpu_rejected"].append("stop_during_final_oam")
    out["driver"]=dict(cpi=3,timer=timer,tick=tick)
    for mode,stage,link in (("retry","chain03","cpu05"),("normal","chain04","cpu06")):
        result=out[mode]=r.run_path(ROOT/stage,ROOT/link,mode,timer,tick)
        for p in (6,24):
            compare(ROOT/stage,p,mode,result[p],timer,tick)
    out["scope"]=(
        "D2 reservations in the shared-pin bench. Unchanged linked ARM 1232 checks CRC, "
        "decodes the block and submits D2 directly. ARM timing in CPU clocks, gaps and "
        "timestamps in master clocks. Live shared ROM and SRAM 970..975, continuous "
        "65816 907..975. Next-capture tail excludes 975. Absolute SPI slots, ready DMA "
        "registers, ready cold writers, not boot, arbitrary input WCET or hardware FPS.")
    return out


if __name__=="__main__":
    Path(sys.argv[1]).write_bytes((json.dumps(report(),indent=2)+"\n").encode())

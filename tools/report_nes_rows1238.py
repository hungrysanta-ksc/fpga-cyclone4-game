# SPDX-License-Identifier: MIT
"""Price earlier prefix data with all six captures and two CPU schedules."""
import json,re,sys,tempfile
from pathlib import Path
from arm_nes_rows1238 import ROOT,ELF,bind,source,predict,expanded,base,chain,r,v,old,monitor,Stream,scenario
from build_nes_rows1238 import stage
from check_nes_rows1238 import negatives
from check_nes_stream1236 import mid_stop
from arm_nes_block1233 import Blocks,corrupt
from arm_nes_prefix1237 import Prefix
from report_nes_block1233 import history


def observe(folder,cpu,mode,p,dest):
    bind()
    r.ROOT=folder.parent
    result,words,buses=r.phase(folder,dest,cpu,p,mode,extend=expanded)
    video,result["producer"]=old.produce(words)
    with tempfile.TemporaryDirectory() as d:
        ref=chain.split(source(mode),Path(d),p)
    previous,_=r.together(source(mode),p,ref[-1])
    prior=base.old.result(1236)[mode][str(p)]
    bench=base.measurements(folder,p)
    before=base.measurements(source(mode),p)
    reference=monitor(source(mode),p,previous)
    states=monitor(folder,p,buses)
    times=predict(mode,p)
    timer,ticks=v.irq_profile()
    timer,tick=3*timer+24,3*max(ticks)+24
    actual=Stream(video,timer,tick)
    assert actual.execute(buses,bench,mode)==times
    decode=Blocks(video,timer,tick)
    # Sensitivity only. Omit the reserved CS before and through E0.
    # Blank D0s retain a measured invalid flag and are never permits.
    free=Prefix(video,timer,tick)
    unpaced=base.old.result(1237)[mode][str(p)]["dispatch_control"]["frames"]
    h,h0=history(folder,p),history(source(mode),p)
    def beams(run):
        return [line for line in (run/f"game-{p}.log").read_text().splitlines()
                if line.startswith("# BEAM1222 ")]
    assert beams(folder)==beams(source(mode)) and len(beams(folder))==74
    result["cpu_dma_samples"]=74
    for g,x in result["frames"].items():
        s=words[g]
        bus=buses[g]
        pre=prior["frames"][str(g)]
        origin=bench[g][1]
        assert origin==before[g][1]
        assert decode.frame(g,bus,*scenario(mode))
        assert len(bus)==len(previous[g])==26
        assert [q[2] for q in bus]==[q[2] for q in previous[g]]
        assert all(t[:2]==u[:2] for t,u in zip(bus[:8],previous[g][:8],strict=True))
        assert all(q[3]==previous[g][i][3] for i,q in enumerate(bus) if q[2][0]==209 and i!=12)
        assert all(0<n<=84 and n%12==0 for n in [q[3][6] for q in bus[8:11]])
        assert [a[1] for a in states[g]]==[a[1] for a in reference[g]]
        assert all(a[4]==303 for a in states[g])
        assert [w for _,w in s]==expanded([w for _,w in ref[1][g]])
        assert s[27][0]-origin<305881<s[28][0]-origin
        assert all(t-origin>=1364*8*i for i,(t,_) in enumerate(s[1:28],1))
        raw=free.issue(g,bus,mode,origin,states[g])
        second=next(i for i,(op,t) in enumerate(raw) if op==209 and i>1)
        assert raw[second-1][0]==208 and raw[-2][0]==210
        x["no_reservation_model"]=dict(transactions=len(raw),second=raw[second][1],
            d2=raw[-2][1]+1288,prior_unreserved=unpaced[str(g)]["control"]["d2"])
        x["row216"]=s[27][0]-origin
        x["offer"]=states[g][1][2]-origin
        x["old_offer"]=reference[g][1][2]-origin
        x["ready_margins"]=[a[3]-a[2] for a in states[g]]
        x["offer_delta"]=x["offer"]-x["old_offer"]
        # Same timestamps, but keep one half of the change at a time.
        # Negative means that D0 would have sampled an incomplete block.
        x["wake_only_margin"]=states[g][1][3]-reference[g][1][2]
        x["production_only_margin"]=reference[g][1][3]-states[g][1][2]
        assert x["wake_only_margin"]<0<x["production_only_margin"]
        x["blocks"]=[b for b in decode.results if b["frame"]==g]
        assert len(x["blocks"])==5 and all(0<=b["slack"]<4 for b in x["blocks"][1:])
        x["delta"]={k:x[k]-pre[k] for k in ("first_d1","first_d2","receipt","enqueue","credit_end",
                                         "second_d1","commit_d2","counts","release","empty")}
        assert all(x["delta"][k]==0 for k in ("first_d1","first_d2","receipt","enqueue","credit_end","empty"))
        assert x["offer_delta"]<0 and x["delta"]["commit_d2"]<0
        assert 0<x["release"]<=35102 and x["after_ack"]>0
        x["history_shifts"]=[]
        for (a,i),(b,j) in zip(h[g],h0[g],strict=True):
            assert i==j
            if a!=b:x["history_shifts"].append([i,a-b])
        if g<975:
            x["next_offer_margin"]=states[g+1][0][2]-bus[-1][1]
            assert x["next_offer_margin"]>0
    assert result["traffic_with_output"]==prior["traffic_with_output"]
    result.update(previous_bytes=prior["traffic_with_output"],previous_transactions=prior["transactions"])
    result["crc_rejected"]=corrupt(video,buses,timer,tick,mode)
    result["stop_between_blocks"]=mid_stop(video,buses,timer,tick,mode,image=ELF)
    if mode=="retry":result["recovery"]=r.faults(video,buses[970],timer,tick)
    return result

def display(cpu,p,mode,z,native,*,new_receiver=False):
    ref=base.old.result(1236)[mode][str(p)]
    for key in ("intervals","latest","ack","trace"):
        z[key]=native[key]
    events,_=r.view(cpu,p)
    prev,_=r.view(ROOT/("cpu02" if mode=="normal" else "cpu01"),p)
    if new_receiver:
        assert [e[:3] for e in events]==[e[:3] for e in prev]
    else:
        assert events[:-6]==prev[:-6]
    z["queue"]=r.prev.queue(cpu,p)
    z["pairs"]=r.pairs(cpu/f"s1-p{p}-c1",events)
    assert z["queue"]["last_ack"]==z["ack"]==events[-1][7]
    z["ack_delta"]={1236:z["ack"]-ref["ack"],1230:z["ack"]-base.old.result(1230)["phases"][str(p)]["ack"]}
    for g,x in z["frames"].items():
        y=native["frames"][g]
        assert y["ack_shift"]==0 and y["dma_margin"]>y["new_poll_margin"]>0
        for k in ("ready","dma_margin","new_poll_margin","conflicts","prg","apu","hits","misses",
                  "bg_mismatch","obj_mismatch","display_line","commit_delay"):
            x[k]=y[k]
        for k in ("bg_mismatch","obj_mismatch","hits","misses"):
            assert json.loads(json.dumps(x[k]))==ref["frames"][str(g)][k]
        a,b=prev[g-907],events[g-907]
        assert a[:3]==b[:3]
        block=ref["frames"][str(g)]["blocks"][1]
        assert block["n"]==x["blocks"][1]["n"]==251
        x["block2_delta"]={k:x["blocks"][1][k]-block[k] for k in ("crc_check","restore","arm","gap")}
        x["delta"].update(first_dma=b[4]-a[4],show=b[6]-a[6],ack=b[7]-a[7],
                          tile=x["ready"]-ref["frames"][str(g)]["ready"])
    xs=list(z["frames"].values())
    z["summary"]=dict(previous=ref["summary"]["current"],current=sum(x["after_next"] for x in xs[:-1]),
        read=min(x["read_after_cs"] for x in xs),next_offer=min(x["next_offer_margin"] for x in xs[:-1]),
        release=max(x["release"] for x in xs),poll=min(x["new_poll_margin"] for x in xs),
        second=min(x["ready_margins"][1] for x in xs),dma=min(x["dma_margin"] for x in xs),
        conflicts=sum(x["conflicts"] for x in xs),
        previous_conflicts=sum(x["conflicts"] for x in ref["frames"].values()))


def path(mode,folder,cpu,*,new_receiver=False):
    with tempfile.TemporaryDirectory() as d:
        dest=Path(d)
        out={p:observe(folder,cpu,mode,p,dest) for p in (6,24)}
        log=(folder/"game-6.log").read_text()
        delay=int(re.search(r"^# COMMIT1225 +973 +(\d+)",log,re.M)[1])
        edge=base.measurements(folder,6)[973][6]+delay
        result=base.report(dest,cpu,retire973=edge)
        for p,z in out.items():
            display(cpu,p,mode,z,result["phases"][p],new_receiver=new_receiver)
    return out


def first_change(mode,p,cpu,initial):
    # The scroll CS and capture edges are fixed. Compare only reads
    # before the two CPU executions can diverge in time.
    path=f"s1-p{p}-c1"
    a,b=[base.old.rows(k/path/"access") for k in (initial,cpu)]
    before,after=[history(k,p) for k in (source(mode),ROOT/source(mode).name)]
    for i,(x,y) in enumerate(zip(a,b)):
        if x==y:continue
        assert x[:4]==y[:4] and x[2]==1 and x[0]==971
        g=x[0]
        snap=next(row for row in reversed(a[:i+1]) if row[3]==0x6069)
        assert snap[0]==g
        t=snap[1]-r.view(cpu,p)[0][g-907][2]+305881
        crossed=[]
        for (u,j),(v,k) in zip(before[g],after[g],strict=True):
            assert j==k
            if (u<t)!=(v<t):crossed.append([j,u,v])
        assert crossed
        return dict(frame=g,addr=hex(x[3]),previous=x[4],value=y[4],
                    snapshot=t,crossed=crossed)
    assert a==b
    return None


def feedback(run,cpu,initial,p):
    a,b=ROOT/run,ROOT/"loop"/run
    with tempfile.TemporaryDirectory() as d:
        first,second=[chain.split(folder,Path(d),p) for folder in (a,b)]
    assert first==second
    bus,retire=r.together(a,p,first[-1])
    again,final=r.together(b,p,second[-1])
    assert bus==again
    before,after=base.groups(a,p),base.groups(b,p)
    def journal(records):
        return [x for x in records if x[0] in ("H","T","D","R")]
    result={}
    path=f"s1-p{p}-c1"
    for g in base.FRAMES:
        assert journal(before[g])==journal(after[g])
        result[g]=dict(retire=final[g]-retire[g])
    for kind in ("queue.log","access","polls.txt","events","dma-events"):
        old_rows,new_rows=[(k/path/kind).read_bytes().splitlines() for k in (initial,cpu)]
        changed=sum(x!=y for x,y in zip(old_rows,new_rows))
        result[kind]=dict(changes=changed,length_delta=len(new_rows)-len(old_rows))
    return result


def report():
    bind()
    out=r.prev.safeguards(ROOT/"guards01",root=ROOT,link="link01",fault="fault04",
        board_stage=stage,cpu="cpu06",prefix=216,check_prefix=negatives)
    out["cpu_rejected"].append("stop_during_final_oam")
    assert out["arm"]==base.old.digest(ELF)
    def inputs(path):
        return {str(k.relative_to(path)):base.old.digest(k) for k in path.rglob("*") if k.is_file()}
    a,b=[inputs(ROOT.parent/f"nes-window{i}/fit01/inputs") for i in (1233,1238)]
    assert a.keys()==b.keys() and [k for k in a if a[k]!=b[k]]==["nes_native_export203.sv"]
    out["board_delta"]=dict(inputs=len(b),changed="nes_native_export203.sv")
    out["ack_preserved"]=True
    for mode,run,initial,cpu,tag in (("normal","chain04","cpu02","cpu06","04"),
                                     ("retry","chain03","cpu01","cpu05","03")):
        old.validate_cpu(ROOT/cpu,ROOT/("fault"+tag),ROOT/("stop"+tag))
        out[mode]=path(mode,ROOT/"loop"/run,ROOT/cpu)
        for p,z in out[mode].items():
            z["feedback"]=feedback(run,ROOT/cpu,ROOT/initial,p)
            z["first_change"]=first_change(mode,p,ROOT/cpu,ROOT/initial)
            assert z["summary"]["read"]>=3 and z["summary"]["current"]<z["summary"]["previous"]
            out["ack_preserved"] &= z["ack_delta"][1236]<=0
    out["selected"]=out["ack_preserved"] and all(
        z["ack_delta"][1230]<0 for mode in ("normal","retry") for z in out[mode].values())
    out["scope"]=("1236 reservation through E0. Live NES and shared pins 970..975, linked ARM "
                  "CPI3, 65816 Mesen 907..975. No-reservation data is an ARM sensitivity "
                  "only. Not physical FPS or pixel equivalence.")
    return out


if __name__=="__main__":
    Path(sys.argv[1]).write_bytes((json.dumps(report(),indent=2)+"\n").encode())

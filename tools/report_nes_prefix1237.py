# SPDX-License-Identifier: MIT
"""Price the entire linked burst against the pinned 1236 transport."""
import json,re,sys,tempfile
from pathlib import Path
from arm_nes_prefix1237 import ROOT,PRIOR,ELF,bind,predict,base,old,chain,r
from check_nes_prefix1237 import audit_arm,compare_arm
from report_nes_block1233 import linked,history


def first_miss(mode,p,arm):
    # Hold 1236 map history fixed while shifting the scroll in Mesen.
    # Only this stress control uses an injected first D0.
    cpu=ROOT/("miss01" if mode=="retry" else "miss02")
    path=cpu/f"s1-p{p}-c1"
    events,polls=r.view(cpu,p)
    assert [e[0] for e in events]==list(range(907,976))
    assert all(b[2]-a[2]==357368 for a,b in zip(events,events[1:]))
    queue=base.old.rows(path/"queue.log")
    frames={}
    src=PRIOR/"loop"/("chain03" if mode=="retry" else "chain04")
    bench=base.measurements(src,p)
    offset=events[-6][2]-305881-bench[970][1]
    for e in events[-6:]:
        g=e[0]
        origin=offset+bench[g][1]
        row=arm["frames"][g]
        first=next(t-origin for k,t,op,a,v in queue if k==g and op==1 and a==0x6000 and v)
        ack,=[t-origin for k,t,op,a,v in queue if k==g and op==2 and a==0x601c and v==165]
        t=row["first_miss"]
        assert t["e1"]+3399<first<ack<t["e0"]<e[4]-origin
        frames[g]=dict(extra=t["e1"]-row["candidate"]["e1"],first_read=first,
                       return_to_e0=t["e0"]-ack,first_dma=e[4]-origin,line=e[8])
    assert max(e[8] for e in events)<=246
    return dict(frames=frames,queue=r.prev.queue(cpu,p),pairs=r.pairs(path,events),
                intervals=len(events)-1,latest=max(e[8] for e in events))


def observe(folder,cpu,mode,p,dest):
    bind()
    pins=predict(mode,p)
    r.ROOT=folder.parent
    z,_,_=r.phase(folder,dest,cpu,p,mode,journal=pins)
    audit_arm(folder,mode,p,z)
    z["dispatch_control"]=compare_arm(mode,p)
    z["miss_control"]=first_miss(mode,p,z["dispatch_control"])
    return z


def display(z,mode,p,cpu,native):
    prev=base.old.result(1236)[mode][str(p)]
    for k in ("trace","intervals","latest","ack"):
        z[k]=native[k]
    events,_=r.view(cpu,p)
    z["queue"]=r.prev.queue(cpu,p)
    z["pairs"]=r.pairs(cpu/f"s1-p{p}-c1",events)
    assert z["queue"]["last_ack"]==z["ack"]==events[-1][7]
    old_events,_=r.view(PRIOR/("cpu05" if mode=="retry" else "cpu06"),p)
    assert events[:-6]==old_events[:-6]
    z["ack_delta"]={1236:z["ack"]-prev["ack"],1230:z["ack"]-base.old.result(1230)["phases"][str(p)]["ack"]}
    z.update(previous_bytes=prev["traffic_with_output"],previous_transactions=prev["transactions"])
    assert z["traffic_with_output"]==prev["traffic_with_output"]+48 and z["transactions"]==162
    for g,x in z["frames"].items():
        y=native["frames"][g]
        assert y["ack_shift"]==0 and y["dma_margin"]>y["new_poll_margin"]>0
        assert x["release"]<=35102 and x["after_ack"]>0
        for k in ("ready","dma_margin","new_poll_margin","conflicts","prg","apu","hits","misses",
                  "bg_mismatch","obj_mismatch","display_line","commit_delay"):
            x[k]=y[k]
        for k in ("ready","release","bg_mismatch","obj_mismatch"):
            assert json.loads(json.dumps(x[k]))==prev["frames"][str(g)][k]
        a,b=old_events[g-907],events[g-907]
        assert a[:3]==b[:3]
        x["delta"].update(first_dma=b[4]-a[4],show=b[6]-a[6],ack=b[7]-a[7])
    xs=list(z["frames"].values())
    z["summary"]=dict(previous=prev["summary"]["current"],current=sum(x["after_next"] for x in xs[:-1]),
        read=min(x["read_after_cs"] for x in xs),return_to_e0=min(x["e0_after_return"] for x in xs),
        next_offer=min(x["until_next_offer"] for x in xs[:-1]),
        release=max(x["release"] for x in xs),poll=min(x["new_poll_margin"] for x in xs),
        second=min(x["ready_margins"][1] for x in xs),dma=min(x["dma_margin"] for x in xs))
    z["reserve_3_met"]=z["summary"]["read"]>=3
    z["ack_no_later"]=z["ack_delta"][1236]<=0


def path(mode,folder,cpu):
    with tempfile.TemporaryDirectory() as d:
        dest=Path(d)
        out={p:observe(folder,cpu,mode,p,dest) for p in (6,24)}
        log=(folder/"game-6.log").read_text()
        delay=int(re.search(r"^# COMMIT1225 +973 +(\d+)",log,re.M)[1])
        edge=base.measurements(folder,6)[973][6]+delay
        result=base.report(dest,cpu,retire973=edge)
        out[6]["retire973"]=edge
        for p,z in out.items():
            display(z,mode,p,cpu,result["phases"][p])
    return out



def first_change(stage,cpu,initial,p):
    # The E1 schedule is identical in these two Mesen passes. Only the
    # timestamps of completed SRAM writes differ. Identify the first
    # read whose value changes before any console timing can diverge.
    name=f"s1-p{p}-c1"
    a,b=[base.old.rows(k/name/"access") for k in (initial,cpu)]
    before,after=[history(k/stage,p) for k in (PRIOR/"loop",ROOT)]
    u,v=next((u,v) for u,v in zip(a,b) if u!=v)
    assert u[:4]==v[:4] and u[0]==971 and u[2:4]==[1,0x6069]
    assert {u[4],v[4]}=={0,1}
    g=u[0]
    t=u[1]-(r.view(cpu,p)[0][g-907][2]-305881)
    crossed=[]
    for (x,i),(y,j) in zip(before[g],after[g],strict=True):
        assert i==j
        if (x<t)!=(y<t):
            crossed.append(dict(index=i,previous=x,current=y))
    assert crossed
    return dict(frame=g,address=hex(u[3]),read=t,previous=u[4],current=v[4],crossed=crossed)


def feedback(stage,cpu,initial,p):
    # The initial Mesen pass used the old map journal. Require the new
    # CPU replay, including shifted DMA events, to be a fixed point.
    a,b=ROOT/stage,ROOT/"loop"/stage
    with tempfile.TemporaryDirectory() as t:
        i,j=[chain.split(folder,Path(t),p) for folder in (a,b)]
    assert i==j
    bus,ret=r.together(a,p,i[-1])
    again,second=r.together(b,p,j[-1])
    assert bus==again
    groups0,groups1=base.groups(a,p),base.groups(b,p)
    for g in base.FRAMES:
        def journal(groups):
            return [x for x in groups[g] if x[0] in ("H","T","D","R")]
        assert journal(groups0)==journal(groups1)
    before,after=[r.view(folder,p)[0] for folder in (initial,cpu)]
    assert before[:-6]==after[:-6]
    return {g:dict(first_dma=y[4]-x[4],show=y[6]-x[6],ack=y[7]-x[7],credit=second[g]-ret[g])
            for g,x,y in zip(base.FRAMES,before[-6:],after[-6:],strict=True)}


def visibility():
    # +4 was a replay assumption. Keep the contradicted trace as a
    # negative control and require the corrected sampled value on the
    # initial trace. Recheck the reserve on the final feedback pass.
    path=ROOT/"late-visible-chain03"/"game-6.log"
    line=next(s for s in path.read_text().splitlines() if "** Fatal: bus" in s)
    p,g,t,address,want,got,oe,direction=line.split()[-8:]
    assert (int(p),int(g),int(address,16),int(want),int(got),int(oe),int(direction))==(6,972,0x6000,0,1,0,1)
    row=next(x for x in (path.parent/"game-6.txt").read_text().splitlines()
             if x.startswith("SIDE28 972 ") and x.split()[4]=="40")
    edge=int(row.split()[-1])
    assert int(t)-edge==2
    e,_=r.view(ROOT/"cpu01",6)
    org=e[-6][2]-305881-base.measurements(ROOT/"chain03",6)[970][1]
    samples=base.old.rows(ROOT/"cpu01/s1-p6-c1/queue.log")
    assert [972,int(t)+org,1,0x6000,1] in samples
    return dict(frame=972,phase=6,cs_end=edge,read=int(t),predicted=0,observed=1)

def report():
    bind()
    out=r.prev.safeguards(ROOT/"guards01",root=ROOT,link="link02",fault="fault06",
                          board_stage=linked.stage,cpu="fast06")
    out["cpu_rejected"].append("stop_during_final_oam")
    assert out["arm"]==base.old.digest(ELF)
    def inputs(p):
        return {f.relative_to(p):base.old.digest(f) for f in p.rglob("*") if f.is_file()}
    sources=inputs(ROOT/"fit01/inputs")
    assert sources and sources==inputs(ROOT.parent/"nes-window1233/fit01/inputs")
    out["matching_rtl_inputs"]=len(sources)
    out["late_visible_control"]=visibility()
    out["selected"]=True
    for mode,run,initial,cpu,tag in (("normal","chain04","cpu02","fast06","06"),("retry","chain03","cpu01","cpu05","03")):
        old.validate_cpu(ROOT/cpu,ROOT/("fault"+tag),ROOT/("stop"+tag))
        out[mode]=path(mode,ROOT/"loop"/run,ROOT/cpu)
        for p,z in out[mode].items():
            z["feedback"]=feedback(run,ROOT/cpu,ROOT/initial,p)
            z["first_changed_read"]=first_change(run,ROOT/cpu,ROOT/initial,p)
            out["selected"] &= (z["reserve_3_met"] and z["ack_no_later"]
                                and z["summary"]["current"]<=z["summary"]["previous"])
    out["minimum_read_reserve"]=min(z["summary"]["read"] for mode in ("retry","normal")
                                   for z in out[mode].values())
    out["scope"]=("The first CS per capture remains anchored. Linked M4 through E0 and COMMIT, "
                  "live NES 970..975. Mesen 907..975. First miss and IRQ sweeps are separate "
                  "sensitivity tests. Not a physical FPS or pixel-equivalence measurement.")
    return out


if __name__=="__main__":
    Path(sys.argv[1]).write_bytes((json.dumps(report(),indent=2)+"\n").encode())

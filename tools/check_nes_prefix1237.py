# SPDX-License-Identifier: MIT
"""Unpadded linked execution, first-offer sensitivity and recovery."""
from arm_nes_prefix1237 import Prefix,ELF,CONTROL,ROOT,bind,irq,load,predict,r,base,source,scenario
from edge_nes_prefix1237 import missed
from check_nes_stream1236 import mid_stop
from arm_nes_block1233 import corrupt,Blocks


def audit_arm(folder,mode,p,z):
    bind()
    video,buses,retired,bench,states=load(folder,p)
    timer,tick=irq()
    receiver=Prefix(video,timer,tick)
    decode=Blocks(video,timer,tick)
    ctrl=base.old.result(1236)[mode][str(p)]
    prior=load(source(mode,p),p)[1]
    dispatch=[]
    for g,bus in buses.items():
        start=bench[g][1]
        row=z["frames"][g]
        assert len(bus)==27 and len(prior[g])==26
        # A partial status is not a permit. Only its length and CRC may vary.
        for a,b in zip(bus[:11]+bus[12:],prior[g],strict=True):
            assert a[2]==b[2]
            if a[2][0]==208 and not b[3][2]&1:
                assert a[3][:5]==b[3][:5]
            else:
                assert a[3]==b[3]
        assert all(tx[0]==208 and not rx[2]&1 for _,_,tx,rx in bus[8:12])
        pins=receiver.issue(g,bus,mode,start)
        assert decode.frame(g,bus,*scenario(mode))
        # Use the same second offer time in both runs. Break the delay
        # into the wait through the next valid poll and the D1 setup.
        def timeline(trace):
            credit=trace[7][1]
            ready=next(a for a,_,tx,rx in trace[8:] if tx[0]==208 and rx[2]&1)
            d1=next(a for a,_,tx,_ in trace[8:] if tx[0]==209)
            return dict(credit=credit-start,wait=ready-credit,driver=d1-ready)
        row["poll_budget"]={"current":timeline(bus),"previous":timeline(prior[g])}
        row["blocks"]=[x for x in decode.results if x["frame"]==g]
        assert len(row["blocks"])==5 and all(0<=x["slack"]<4 for x in row["blocks"])
        dispatch.append(len(pins)-1)
        row["e0_after_return"]=bus[7][0]-retired[g]
        row["ready_margins"]=[edge-t for _,_,t,edge,_ in states[g]]
        assert all(x[4]==303 for x in states[g])
        row["delta"]={key:row[key]-ctrl["frames"][str(g)][key] for key in
            ("first_d1","first_d2","receipt","enqueue","retired","credit_end","second_d1","commit_d2")}
        assert row["e0_after_return"]>0 and row["delta"]["enqueue"]<0
        budget=row["poll_budget"]
        assert sum(budget["current"].values())==row["second_d1"]
        assert sum(budget["previous"].values())==row["second_d1"]-row["delta"]["second_d1"]
        if g<975:
            row["until_next_offer"]=states[g+1][0][2]-bus[-1][1]
            assert row["until_next_offer"]>0
    assert len(receiver.transactions)==162 and all(a==942 and b==2031 for _,a,b,_ in receiver.transactions)
    z["arm_dispatch"]=dict(exact=sum(dispatch),anchors=len(dispatch),waits=receiver.waits,
        max_wait=max(receiver.waits),cpi=3,timer_irq=timer,tick_irq=tick)
    z["crc_rejected"]=corrupt(video,buses,timer,tick,mode)
    z["stop_after_prefix"]=mid_stop(video,buses,timer,tick,mode,image=ELF,expected=12)
    if mode=="retry":z["recovery"]=r.faults(video,buses[970],timer,tick)


def compare_arm(mode,p):
    # Hold the same wire-length assumptions and remove inter-CS padding
    # from BOTH links. These timing predictions are not an RTL execution.
    after=predict(mode,p)
    before=predict(mode,p,CONTROL)
    early=missed(mode,p)
    bind()
    video,buses,_,bench,states=load(source(mode,p),p)
    def measure(pins,offset):
        first,second=[t for op,t in pins if op==209][:2]
        assert pins[4+offset][0]==225 and pins[7+offset][0]==224
        return dict(first=first,second=second,e1=pins[4+offset][1],e0=pins[7+offset][1],
                    d2=pins[-2][1]+1288,transactions=len(pins))
    rows={}
    for g in buses:
        a=measure(before[g],0)
        b=measure(after[g],0)
        m=measure(early[g],1)
        assert (a["transactions"],b["transactions"],m["transactions"])==(28,27,28)
        assert b["d2"]<a["d2"] and a["e1"]==b["e1"]
        rows[g]=dict(control=a,candidate=b,first_miss=m)
    sweep={}
    for point in ("none","wake","entry","early","cs"):
        c=Prefix(video,*irq())
        values=[]
        for g,bus in buses.items():
            row=c.issue(g,bus,mode,bench[g][1],states[g],point)
            assert len(row)==27
            edge=row[12][1]+303+bench[g][1]
            assert edge>states[g][1][2]
            values.append(dict(g=g,e1=row[4][1],e0=row[7][1],offer_margin=edge-states[g][1][2]))
        sweep[point]=values
    return dict(frames=rows,irq=sweep)

# SPDX-License-Identifier: MIT
"""Compare all idle reads, first payload latency and publication independently."""
import hashlib,json,sys
from pathlib import Path
from report_nes_verify1253 import board,measure,read,warm,pressure,ROOT
from build_nes_verify1253 import optimize as previous
from build_nes_pace1254 import optimize,verifier,idle

BASE=ROOT.parent/"nes-window1253"
MODES=("ref","fast","fault","match","body")

def case(cpu,mode,lead,arm,sha):
    d=cpu/f"{mode}-{lead}"
    metrics=measure(d,mode,arm,old_decoder=False)
    if mode=="ref":
        for g in ("970","972"):
            assert (d/g/"window.csv").read_bytes()==(BASE/f"cpu01/fast-{lead}"/g/"window.csv").read_bytes()
    else:
        assert hashlib.sha256((d/"test.sfc").read_bytes()).hexdigest()==sha
    rows=[l.split() for l in (d/"init.log").read_text().splitlines()]
    if mode in ("fault","match","body"):
        injected=[int(v) for _,_,k,v in rows if k=="damage"]
        assert injected=={"fault":[0x2000,0x3ab3],"match":[0x3aab,0x36dc],
                          "body":[0x35cc,0x3a1e]}[mode]
        metrics["corrupt_wram"]=list(map(hex,injected))
        for epoch in ("1","2"):
            route=[k for i,_,k,_ in rows if i==epoch]
            slow=route.index("tail")<route.index("8000")
            assert slow==((mode,epoch) in (("fault","2"),("match","1")))
    if mode in ("ref","fast"):
        for i,g in enumerate(("970","972"),1):
            def times(tag):return [int(t) for epoch,t,k,_ in rows if int(epoch)==i and k==tag]
            m=metrics[g]
            polls=times("poll")
            assert len(polls)==m["polls"]==len(times("permit"))
            assert all(t<times("9b00")[0]+m["ready"] for t in polls[:-1])
            m.update(empty=len(polls)-1,status=len(times("status")),permit=len(times("permit")),
                     port_reads=sum(len(times(k)) for k in ("poll","status","permit")),
                     max_poll_gap=max([b-a for a,b in zip(polls,polls[1:])] or [0]))
            if mode=="fast":
                assert times("9b00")[0]<times("tail")[0]<times("9b60")[0]
    return metrics

def compare(root,lead,sha):
    cpu=root/"cpu01"
    cases={m:case(cpu,m,lead,root/"arm01",sha) for m in MODES}
    old,new=cases["ref"],cases["fast"]
    for g in ("970","972"):
        assert old[g]["ready"]==new[g]["ready"] and new[g]["ack"]<=old[g]["ack"]
    assert new["970"]["empty"]<old["970"]["empty"] and new["970"]["port_reads"]<old["970"]["port_reads"]
    assert new["970"]["first_byte"]-new["970"]["ready"]<4096
    assert new["972"]["clocks"]["verify_remaining"]<old["972"]["clocks"]["verify_remaining"]
    assert new["972"]["wait_ms"]<old["972"]["wait_ms"] and new["resume_ms"]<old["resume_ms"]
    direct=warm(lead,cpu)
    path=f"keys01/s1-p{lead}-c1/events"
    def events(d):
        return [list(map(int,s.split())) for s in (d/path).read_text().splitlines()]
    ref,cur=events(BASE/"cpu01"),events(cpu)
    assert len(cur)==len(ref)==69 and cur[-1][7]==ref[-1][7]
    assert all(a[:3]==b[:3] and a[8]<=246 and abs(a[5]-b[5])<1364 for a,b in zip(cur,ref))
    direct.update(ack_changed=sum(a[7]!=b[7] for a,b in zip(cur,ref)),
                  max_abs_ack_delta=max(abs(a[7]-b[7]) for a,b in zip(cur,ref)))
    print(lead,new["970"],new["972"]["ms"],new["resume_ms"],direct)
    return dict(input1252=pressure(lead,ROOT),direct=direct,**cases)

def report(root):
    arm=root/"arm01"
    io=read(arm/"run.json")
    assert io["receipts"]==198 and io["mail"]==["7a00ff","7a07f801fe"] and io["menu_crc32"]=="0xc014b571"
    assert io["sector_calls"]["100"]==32 and io["sector_calls"]["0"]==778 and not io["warning"]
    expiry=read(arm/"negative.json")
    assert len(expiry)==5 and all(x["new_packets"]==0 for x in expiry.values())
    build=board(root/"fit01",lambda image:optimize(previous(image)),verifier)
    build["idle_bytes"]=len(idle())
    stops=read(root/"idle-stop.json")
    assert set(stops)=={"6","24"}
    assert all(len(r)==2 and all(0<t["latched"]<t["halted"]<4096 for t in r) for r in stops.values())
    phases={lead:compare(root,lead,build["sha256"]) for lead in (6,24)}
    result=dict(scope="Separate Mesen and ARM/FatFs runs. Same 1252 input RTL traces rechecked. No physical SD or BASE/menu scanout.",
                board=build,arm=io,expiry=expiry,stop=read(arm/"stop.json"),idle_stop=stops,phases=phases)
    Path("analysis/nes-window1254.json").write_bytes((json.dumps(result,indent=2)+"\n").encode())

if __name__=="__main__":report(Path(sys.argv[1]))

# SPDX-License-Identifier: MIT
"""Bind 1210 replay to 1209 only when issue times and complete input streams match."""
import argparse
import json
import re
import tempfile
from pathlib import Path
from build_nes_window1207 import stage, compact, share_objects, pack_slots
from prepare_nes_obj1209 import prepare
from report_nes_window1207 import ROOT, P, placement, block_cost, digest, screen, load, rows, BLANK


def area(board, prior):
    with tempfile.TemporaryDirectory() as temp:
        candidate=Path(temp)/"board"
        for step in (stage,compact,share_objects,pack_slots):
            step(candidate)
        for item in candidate.iterdir():
            if item.is_file():
                assert digest(item)==digest(board/"inputs"/item.name),item.name
    new=placement(board)
    before=prior["area"]["shared_obj"]
    assert sum(block_cost(board).values())==new["m9k"]
    assert new["cart_memories"]["storage_rtl_0"]["blocks"]==1
    assert new["cart_memories"]["packed_lookup.entries_rtl_0"]["blocks"]==2
    assert "Found combinational loop" not in (board/"compile.log").read_text(errors="replace")
    unit="nes_stream1206:slots"
    return dict(board=new,slots_1209=before["inclusive_entities"][unit],
                slot_change={k:new["inclusive_entities"][unit][k]-before["inclusive_entities"][unit][k]
                             for k in ("comb","ff")},
                change_vs_1209={k:new[k]-before[k] for k in
                                ("logic_elements","comb","registers","m9k","memory_bits")},
                excess={k:max(0,new[k]-limit) for k,limit in
                        dict(m9k=56,comb=15408,logic_elements=15408).items()})


def replay(lead,prior,capture,log,old):
    cpu=old/"cpu02"
    trace=cpu/f"trace{lead}.txt"
    local=cpu/f"s1-p{lead}-c1"
    stats=screen(local,1,0,True)
    stats.update(trace_sha256=digest(trace),tile_log_sha256=digest(old/"rtl01"/f"tiles{lead}-1.txt"))
    assert stats["frames"]==69 and stats["gap_histogram"]=={1:68}
    assert stats["latest_display_line"]<=246
    events=rows(local/"events")
    assert [e[0] for e in events]==list(range(907,976))
    assert all(b[2]-a[2]==BLANK for a,b in zip(events,events[1:]))
    origin=events[0][2]-capture[907]["E"][0][1]
    acks=[]
    with trace.open() as fp:
        for n,line in enumerate(fp,1):
            at,op,a,v,g=map(int,line.split())
            assert not (0x410800<=a<0x410c00)
            if a==0x6062:
                assert (op,v)==(2,1)
                acks.append((g,at+origin))
    assert acks==[(e[0],e[7]) for e in events]
    assert f"BUS1207 {lead} {n}\n" in log
    stats["min_ack_to_next_capture"]=min(b[2]-capture[b[0]]["E"][0][1]-a[7]
                                          for a,b in zip(events,events[1:]))
    assert stats["min_ack_to_next_capture"]>0
    ref=prior["exporter"]["phases"][str(lead)]
    for k in ("trace_sha256","events_sha256","dma_sha256","tile_log_sha256","intervals",
              "latest_display_line","min_ack_to_next_capture","final_ack"):
        assert stats[k]==ref[k],k
    stats.update(checked_accesses=n,ack_change_vs_1209=stats["final_ack"]-ref["final_ack"])
    return stats


def verify(board,bus,guards):
    old=P/"nes-window1209"
    prior=json.loads((ROOT/"analysis/nes-window1209.json").read_text())
    for unit,marker in (("mask1208_tb","PASS1208 masks 2105344"),("stream1206_guard_tb","PASS1206 stop"),
                        ("obj1209_tb","PASS1209 arbitration 1024"),("slots1210_tb","PASS1210 choices=640 bytes=1024"),
                        ("guards","PASS1207 guards"),("guards","PASS1208 queue and row guards")):
        assert marker in " ".join((guards/(unit+".log")).read_text().split()),marker
    log=(bus/"capture.log").read_text()
    assert "PASS1207 bus" in log and "PASS1208 banks peak_rows=1" in log
    with tempfile.TemporaryDirectory() as temp:
        out=Path(temp)/"verify"
        prepare(bus,out)
        for name in ("stream.txt","observed.json"):
            assert digest(out/name)==digest(old/"timed01"/name),name
        obs=json.loads((out/"observed.json").read_text())
    assert obs["collected_sha256"]==prior["exporter"]["collected_sha256"]
    capture=load(bus/"collected.txt")
    counts=[list(map(int,x)) for x in re.findall(r"SIDE1210 (\d+) (\d+) (\d+) (\d+) (\d+)",log)]
    assert [c[0] for c in counts]==list(range(905,976))
    for g,plans,objs,dual,wipes in counts:
        x=capture[g]
        assert plans==sum(v[4] for v in x["M"]+x["O"])<=128 and objs==len(x["O"])<=128
        assert dual==sum(v[4] for v in x["O"]) and wipes==383
        assert len(x["M"])==957
        if g>=907:
            assert all(a==b and v==w and t<x["E"][0][-1] for t,a,v,b,w in x["W"])
    peak=max(obs["timing"],key=lambda x:x[-1])
    assert peak[-1]<=35102
    obs.pop("timing")
    obs.pop("columns")
    obs.update(worst_generation=peak[0],margin=35102-peak[-1])
    return dict(scope="71 PPU captures, shared exporter, 69 warm 1209 CPU bus replays. Side RAM checked separately; no live game, ARM backpressure or HDMA.",
                generation=[905,975],warm=[907,975],exporter=obs,
                side=dict(requests=sum(c[1] for c in counts),objects=sum(c[2] for c in counts),
                          deferred=sum(c[3] for c in counts),peak_requests=max(c[1] for c in counts),
                          wipe_before_first_cell=383,word_checks=2*sum(c[1]+c[2] for c in counts)),
                changes=sum(len(x["W"]) for x in capture.values()),bank_word_checks=71*2*4096,
                guards=["640 matched slot choices","1024 port bytes","STOP during wipe and deferred write",
                        "1024 arbitration retries","2105344 masks","corruption, partial transfer and two full reseeds"],
                phases={lead:replay(lead,prior,capture,log,old) for lead in (6,24)},
                area=area(board,prior),
                source_sha256={f.name:digest(f) for f in sorted((board/"inputs").glob("nes_*.sv"))
                               if f.stem in ("nes_port1207","nes_stream1206","nes_side1210","nes_native_frame201")})


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for arg in ("board","bus","guards","out"):
        parser.add_argument(arg,type=Path)
    args=parser.parse_args()
    result=verify(args.board,args.bus,args.guards)
    args.out.write_bytes((json.dumps(result,indent=2)+"\n").encode())
    print(result["side"],result["area"]["change_vs_1209"])

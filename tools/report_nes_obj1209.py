# SPDX-License-Identifier: MIT
"""Additional acceptance checks for the single-port OBJ reader."""
import json
import re
from build_nes_window1207 import ROOT
from report_nes_lease1185 import digest


def check_shared(result,source,board,bus,collected,trace):
    prior=json.loads((ROOT/"analysis/nes-window1208.json").read_text())
    assert digest(source/"collected.txt")==prior["collected_sha256"]
    assert re.search(r"PASS1209 arbitration\s+1024\b",(bus/"obj1209_tb.log").read_text())
    assert result["phases"].keys()=={6,24}
    for lead,stats in result["phases"].items():
        ref=prior["phases"][str(lead)]
        for field in ("final_ack","intervals","latest_display_line","checked_accesses","trace_sha256"):
            assert stats[field]==ref[field]
        assert stats["latest_display_line"]<=246
    records=re.findall(r"OBJ1209 (\d+) (\d+) (-?\d+) (\d+)",trace)
    assert [int(g) for g,*_ in records]==list(range(905,976))
    reads=0
    releases=[]
    for line in records:
        g,n,last,ret=map(int,line)
        row=collected[g]
        (_,seal,free,done,_),=row["E"]
        assert ret==free and n==len(row["O"])*8
        if n:
            assert seal<last<done and ret==last+2
        else:
            assert last==-1 and ret==seal+1
        reads+=n
        releases.append([g,n,last-seal if n else None,ret-seal])
    assert f"PASS1209 shared {reads}" in trace
    peak=max(releases,key=lambda r:r[3])
    assert peak[3]==result["max_source_release"]<=35102
    result["scope"]="PPU replay with concurrent same-index query 2 and early release pulse; 1207 65816 traces, 1206 side staging; no full game or live exporter timing"
    result["guards"]+=["1024 different-index stalls and retries","STOP while waiting for OBJ","empty OBJ"]
    result["objects"]=dict(shared_reads=reads,collision_test_retries=1024,
                          worst_generation=peak[0],return_margin=35102-peak[3],
                          columns=["generation","reads","last_address_after_seal","release_after_seal"],
                          per_generation=releases)
    area=result["area"]
    prev=prior["area"]["row_buffer"]
    current=area.pop("row_buffer")
    area["1208"]=prev
    area["shared_obj"]=current
    area["change_vs_1208"]={k:current[k]-prev[k] for k in area["change_vs_1207"]}
    assert "sprites_rtl_0" not in current["cart_memories"]
    compile_log=(board/"compile.log").read_text(errors="replace")
    assert "Found combinational loop" not in compile_log
    area["combinational_loop_warning"]=False
    result["source_sha256"]={f:digest(board/"inputs"/f) for f in (
        "nes_native_frame201.sv","nes_native_capture201.sv","nes_native_compact181.sv",
        "nes_obj1209.sv","nes_stream1206.sv","nes_port1207.sv")}


def append_export(path,folder,timed,rtl,cpu):
    from replay_nes_residency1205 import supply
    from report_nes_residency1205 import screen, rows, BLANK
    from replay_nes_window1207 import load
    data=json.loads(path.read_text())
    exporter=json.loads((timed/"observed.json").read_text())
    assert exporter["collected_sha256"]==digest(folder/"collected.txt")
    capture=load(folder/"collected.txt")
    exporter["phases"]={}
    for lead in (6,24):
        local=cpu/f"s1-p{lead}-c1"
        results=screen(local,1,0,True)
        before,old=supply(ROOT.parent/f"probes/nes-stream1206/rtl01/tiles{lead}-1.txt",1)
        after,new=supply(rtl/f"tiles{lead}-1.txt",1)
        assert before==after and list(new)==list(old)==list(range(905,976))
        delta=[(new[g][1]-old[g][1],g) for g in new if g>=907]
        results["tile_ready_delta_range"]=[min(delta),max(delta)]
        results["tile_log_sha256"]=digest(rtl/f"tiles{lead}-1.txt")
        events=rows(local/"events")
        assert [e[0] for e in events]==list(range(907,976))
        assert all(b[2]-a[2]==BLANK for a,b in zip(events,events[1:]))
        prev=data["phases"][str(lead)]
        results["ack_change_vs_1208"]=results["final_ack"]-prev["final_ack"]
        results["trace_sha256"]=digest(cpu/f"trace{lead}.txt")
        results["same_trace_as_multicast"]=results["trace_sha256"]==prev["trace_sha256"]
        results["min_ack_to_next_capture"]=min(b[2]-capture[b[0]]["E"][0][1]-a[7]
                                                for a,b in zip(events,events[1:]))
        # W times were checked by prepare(). A later final flag can only
        # affect the descriptor locked on a status read, not a live poll.
        moved=0
        stalls={g:n for g,_,_,n,*_ in exporter["timing"]}
        with (cpu/f"trace{lead}.txt").open() as fp:
            for line in fp:
                t,op,addr,v,g=map(int,line.split())
                assert addr!=0x41040c and not (0x410800<=addr<0x410c00)
                ready=capture[g]["E"][0][-1]
                if ready-stalls[g]<=t-(g-907)*BLANK<ready:
                    assert (op,addr,v)==(1,0x6060,1)
                    moved+=1
        results["live_polls_in_shifted_ready_window"]=moved
        results["same_events_as_multicast"]=results["events_sha256"]==prev["events_sha256"]
        results["same_dma_as_multicast"]=results["dma_sha256"]==prev["dma_sha256"]
        exporter["phases"][str(lead)]=results
    data["exporter"]=exporter
    path.write_bytes((json.dumps(data,indent=2)+"\n").encode())


if __name__=="__main__":
    import argparse
    from pathlib import Path
    parser=argparse.ArgumentParser(description=__doc__)
    for key in ("path","folder","timed","rtl","cpu"):
        parser.add_argument(key,type=Path)
    args=parser.parse_args()
    append_export(args.path,args.folder,args.timed,args.rtl,args.cpu)

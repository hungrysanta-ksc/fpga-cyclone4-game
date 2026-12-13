# SPDX-License-Identifier: MIT
"""Same-origin input, independent receiver, DMA A-bus and display timing."""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path

from report_nes_lease1185 import BLANK, CLOCK, digest, measures, rows


def read_dma(path):
    frames=defaultdict(list)
    permits={}
    for record in path.read_text().splitlines():
        gen,tag,clk,line,*fields=record.split()
        gen,clk,line=int(gen),int(clk),int(line)
        if tag=="begin":
            chan,mode,port,size=map(int,fields)
            kind={0:"map",2:"verify VRAM" if port==57 else "verify WRAM",3:"restore",5:"restore packet",4:{24:"tile",4:"OAM",34:"palette"}.get(port)}[chan]
            assert kind and size>0
            frames[gen].append(dict(kind=kind,bytes=size,start=clk,line=line,channel=chan))
        elif tag=="end":
            d=frames[gen][-1]
            assert d["channel"]==int(fields[0]) and d["start"]<clk
            d.update(last_bus=clk,last_line=line)
        elif tag=="permit":
            permits[gen]=(clk,line)
        elif tag=="show":
            assert all("last_bus" in d for d in frames[gen])
    return frames,permits


def analyze(path,series):
    events=rows(path/"events")
    met=measures(events)
    ack={r[0]:r[3] for r in rows(path/"packets") if r[1]==2}
    side={r[0]:r[1] for r in rows(path/"sides.txt")}
    dma,permits=read_dma(path/"dma-events")
    board={r[0]:r for r in rows(series/"input-timing")}
    front={r[0]:r[1]+r[-1] for r in rows(series/"returns0.txt")}
    counts=Counter()
    detail={}
    for gen,start,show,end,line,gate,scan,size,full,e0,reads in events:
        assert show<e0<end and 225<=line<=246
        if full:continue
        frame=dma[gen]
        commit=board[gen][-2]
        assert commit<front[gen]<=scan<=gate and len(frame)>0
        assert start+gate<=ack[gen]<=frame[0]["start"]
        # $2107 gives the scanline, not the horizontal dot. Give the
        # previous VBlank's line-246-end as an interval of one scanline;
        # include NTSC's four-clock short line in either direction.
        lo=show-BLANK+(246-line)*1364-4
        hi=lo+1364+8
        gates=[("COMMIT enqueue",start+commit),("input complete",start+front[gen]),
               ("FPGA row checker",start+scan),("map descriptor ACK",ack[gen])]
        waiting_tile=False
        for d in frame:
            if d["channel"]==4 and not waiting_tile:
                if start+side[gen]>gates[-1][1]:
                    gates.append(("tile supply",start+side[gen]))
                waiting_tile=True
            gates.extend([(d["kind"]+" DMA begin",d["start"]),(d["kind"]+" last bus",d["last_bus"])])
        gates.append(("publication",show))
        late=next(k for k,t in gates if t>hi)
        bracket=next((k for k,t in gates if lo<=t<=hi),None)
        counts["within one scanline" if bracket else late]+=1
        detail[gen]=dict(commit=commit,input_done=front[gen],row_ready=scan,
            map_ack=ack[gen]-start,tile_supply=side[gen],first_dma=frame[0]["start"]-start,
            last_bus=frame[-1]["last_bus"]-start,publish=show-start,ack=end-start,
            prior_line246_end_bounds=[lo-start,hi-start],first_observed_late=late,unresolved_gate=bracket)
        if gen in (958,963):
            detail[gen]["transfers"]=[dict(d,start=d["start"]-start,last_bus=d["last_bus"]-start) for d in frame]
    return dict(summary=met,max_line=max(e[4] for e in events),recoveries=[e[0] for e in events if e[8]],
                admitted=len(permits),misses=dict(counts),frames=detail,events_sha256=digest(path/"events"),dma_sha256=digest(path/"dma-events"))


def report(work,source,shared):
    from replay_nes_board1183 import payload, routine, transfers
    from measure_nes_aperture1164 import ROOT
    probe=ROOT.parent/"probes"
    maps=probe/"nes-delta231/test07"
    tiles=payload(probe/"nes-board1183/tiles02/tiles.txt")
    sizes=[]
    for gen in range(907,976):
        before=(maps/f"frame{gen-1}.metadata").read_bytes()
        after=(maps/f"frame{gen}.metadata").read_bytes()
        runs=transfers(gen,tiles.get(gen,[]),before,after,False)
        sizes.append((len(routine(runs)),len(routine(runs,True,True))))
    result={"wram_code_bytes_across_69":{"old":sum(v[0] for v in sizes),"selected":sum(v[1] for v in sizes),
             "delta_range":[min(b-a for a,b in sizes),max(b-a for a,b in sizes)]},
            "scope":"Generated 65816 WRAM payloads in the continuous Mesen replay; same 64-byte cart list helper. Construction/installation of per-frame code on production ARM not timed.",
            "units":"Master clocks from capture-complete; end of a DMA means last sampled A-bus data byte. After independent PPU/WRAM/VRAM checks the observed $2107 store bounds completion. First late observation may be a VBlank wait; it is not itself evidence of causation.","phases":{}}
    for i in (1,2):
        phase=f"phase{i}";out=result["phases"][phase]={}
        for name,folder,scan in (("1190","base3",source),("shared","shared2",shared),
                                 ("shared_group","fast2",shared),("stop","fast-stop2",shared)):
            d=analyze(work/folder/phase,scan)
            assert d["recoveries"]==([916,917] if name=="stop" else [])
            if name=="stop":d.pop("frames")
            if name=="shared":d["frames"]={g:d["frames"][g] for g in (958,963)}
            out[name]=d
        r=out["shared_group"];p=out["1190"]
        assert r["admitted"]>0
        out["ack_gain_clocks"]=p["summary"]["until_ack"]-r["summary"]["until_ack"]
        out["vblank_gain"]=p["summary"]["vblanks"]-r["summary"]["vblanks"]
        out["ack_gain_ms"]=1000*out["ack_gain_clocks"]/CLOCK
    return result


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for name in ("work","source","shared","out"):p.add_argument(name,type=Path)
    args=p.parse_args()
    result=report(args.work,args.source,args.shared)
    args.out.write_bytes((json.dumps(result,indent=2)+"\n").encode())

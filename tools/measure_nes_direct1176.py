# SPDX-License-Identifier: MIT
"""Compare the 1175 gate with FPGA map production from frozen page pairs."""
import argparse
import json
from pathlib import Path
import shutil
import struct

import measure_nes_link1171 as link
from measure_nes_link1171 import FRAME, ROOT, TB, live, sha

RTL=ROOT/"src/nes/rtl/nes_direct1176.sv"
DRIVER=TB/"direct1176.svh"
BASE=ROOT/"analysis/nes-stream1175.json"


def adapter(work,names,frames):
    # Keep the 1171 PSRAM, tile/lease, CPU bus and final retire monitors.
    # Replace only the SPI ingestion and its two cancellation points.
    for f in frames:
        for k in ("old","new"):
            words=struct.unpack("<768H",getattr(f,k))
            (work/f"{k}{f.g}.hex").write_text("".join(f"{w:04x}\n" for w in words))
    inc,driver=DRIVER.read_text().split("// DRIVER\n")
    abort,launch=driver.split("// START\n")
    (work/"link1171.svh").write_text(inc)
    p=work/live.BENCH.name
    text=p.read_text()
    text=text[:text.index("initial if(STOP_CASE!=0)begin")]+abort+text[text.index("initial begin:drive"):]
    text=text[:text.index("  total=step?")]+'''  reads=0;
  $readmemh($sformatf("old%0d.hex",GEN),previous);
  $readmemh($sformatf("new%0d.hex",GEN),current);
'''+text[text.index("  base_reads=core_reads;"):]
    text=text[:text.index("    while(host_cycle<origin+first)")]+launch+text[text.index("   end\n  join\n  while(host_cycle<origin+show_at)"):]
    p.write_text(text.replace("approved=0;polled=0;","polled=0;"))
    # Hold the first OBJ boundary until both scans finish. Without this
    # interlock the end marker can retire before the map claims its slot.
    bulk=work/"nes_tile_bulk206.sv"
    gate="map_begin && word_valid && wend"
    b=bulk.read_text()
    assert b.count(gate)==1
    bulk.write_text(b.replace("input wire map_begin,", "input wire scan_busy,map_begin,")
                     .replace(gate,"(map_begin || scan_busy) && word_valid && wend"))
    p.write_text(p.read_text().replace(".map_begin(map_begin),", ".scan_busy(scanning),.map_begin(map_begin),"))
    shutil.copyfile(RTL,work/RTL.name)
    return [RTL.name if x==live.RTL.name else x for x in names]


def run(a):
    _,frames=link.inputs(a)
    ref=json.loads(BASE.read_bytes())
    cases={}
    for lead in (6,24):
        base=ref["phases"][str(lead)]
        for mode in ("early","sealed"):
            key=f"{mode}{lead}"
            ts=[dict(start=i*FRAME,side=t["side"] if mode=="early" else i*FRAME,spi=[])
                for i,t in enumerate(base["timing"])]
            cpu=link.run_cpu(a,frames,lead,ts,True,a.out/key)
            case=cases[key]=dict(cpu=cpu,timing=ts,lead=lead,guards={})
            for fault in ("side","data","reference","stop"):
                bad=link.run_cpu(a,frames,lead,ts,True,a.out/(key+"-"+fault),fault)
                assert bad[0]==cpu[0] and bad[1]["show"]==-1 and bad[1]["opened"]==int(fault=="stop")
                case["guards"][fault]=bad[1]["opened"]
            case["gap"]=FRAME+cpu[1]["show"]-cpu[0]["show"]
            case["ack_delta"]=[x["ack"]-b["ack"] for x,b in zip(cpu,base["cpu"])]
            case["gap_delta"]=case["gap"]-base["gap"]
            print(key,case["gap_delta"],case["ack_delta"],flush=True)
    if a.cpu_only:return
    link.rtl(a,frames,cases,origin=-80000,adapter=adapter)
    for k,c in cases.items():
        for i,(r,t) in enumerate(zip(c["rtl"],c["cpu"])):
            assert r["rom"]==[128,144][i] and r["core"]>0 and r["side"]==137
            assert r["map"]==[80,264][i] and r["tile"]==[320,352][i]
            assert t["map_return"]<=r["release"]<t["show"]<t["ack"]
            assert t["line"]<=246 and t["checked"]<t["oam_dma"]
        assert c["cancel_map_bytes"]==[0,16]
    result=dict(baseline=sha(BASE),frame=FRAME,scope="Frozen target pages, plans and side bytes. No ARM in timed path. Mesen accesses replayed on RTL; not whole-board FPS.",
                hashes={f.name:sha(f) for f in (RTL,DRIVER,Path(__file__),Path(link.__file__))},cases=cases)
    (a.out/"direct1176.json").write_text(json.dumps(result,indent=2)+"\n")


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("out","pair","inputs","rom","board","bin","mesen","legacy-packets"):
        p.add_argument("--"+k,type=Path,required=True)
    p.add_argument("--cpu-only",action="store_true")
    run(p.parse_args())

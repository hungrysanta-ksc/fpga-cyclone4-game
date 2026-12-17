# SPDX-License-Identifier: MIT
"""Attribute 975's ready-to-descriptor interval without changing receiver instructions."""
import argparse
import json
import shutil
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace

from build_nes_cart1186 import list_routine
from measure_nes_cutoff1195 import frozen
from replay_nes_lease1185 import run
from report_nes_lease1185 import digest


@contextmanager
def trace(wd, dst, args):
    ctx=frozen(wd,dst,args)
    p=wd/"test.lua"
    source=p.read_text(encoding="utf-8")
    def edit(old,new):
        nonlocal source
        assert source.count(old)==1,old
        source=source.replace(old,new)
    edit("local final_packet","""
local map_marks=assert(io.open(BASE.."map-marks","w"))
local function mark(label)
 if g==975 then
  map_marks:write(label," ",clock(),"\\n")
  map_marks:flush()
 end
end
local final_packet""")
    edit("if t>=scan_end then","if t>=scan_end then mark('ready')")
    edit("local step=aperture_reads%7+1","local step=aperture_reads%7+1\n if step==1 then mark('first') elseif step==7 then mark('last') end")
    edit("assert(v==165 and head and clock()>=credit)","assert(v==165 and head and clock()>=credit)\n if head:byte(1)==2 then mark('receipt') end")
    program=list_routine(compact=getattr(args,"compact_list",False))
    ret=0x418000+program.index(b'\x18\x6b')+1  # carry-clear good return
    source+=f"\nbind(cb.exec,0x418000,0x418000,function() mark('list') end)\nbind(cb.exec,{ret},{ret},function() mark('return') end)\n"
    p.write_text(source,encoding="utf-8")
    with ctx:
        yield
    shutil.copyfile(wd/"map-marks",dst/"map-marks")


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--compact-list",action="store_true")
    for name in ("work","reference","series","mesen","output"):
        ap.add_argument(name,type=Path)
    a=ap.parse_args()
    a.reference=a.reference.resolve();a.series=a.series.resolve()
    run(SimpleNamespace(out=a.work.resolve(), reference=a.reference, scan=a.series, mesen=a.mesen.resolve(),
            advance=(0,0),dispatch=trace,arm_input=True,overlap=True,admission="banked",
            input_returns=a.series/"returns0.txt",capture_profile=a.series/"capture-ready0.txt",
            fixed_captures=a.reference,pair_dir=None,reentry_clocks=1080,direct=True,scatter=True,
            dma_trace=True,row_ticks=True,reuse_channel=True,group_blank=True,cart_ticks=1,
            mode="ok",boot_lead_only=True,poll_trace=True,visible_budget=True,palette=False,
            compact_list=a.compact_list))
    result={}
    for phase in ("phase1","phase2"):
        dest=a.work/phase;ref=a.reference/phase
        for name in ("events","dma-events","packets","ready-events"):
            assert (dest/name).read_bytes()==(ref/name).read_bytes(), name
        marks=[line.split() for line in (dest/"map-marks").read_text().splitlines()]
        labels=[key for key,value in marks]
        assert labels==["ready"]+["first","last","list","return"]*16+["receipt"]
        times=[int(value) for key,value in marks]
        # Boundaries are observable bus read cycles and execution at the good RTL opcode.
        buckets={"ready_to_first_record":times[1]-times[0],"first_to_last_lane_read":0,
                 "last_lane_to_list_entry":0,"list_entry_to_good_return_opcode":0,
                 "inter_record_loop":0,"last_return_to_descriptor_ACK":times[-1]-times[-2]}
        for i in range(16):
            start=1+4*i
            first,last,entry,ret=times[start:start+4]
            buckets["first_to_last_lane_read"]+=last-first
            buckets["last_lane_to_list_entry"]+=entry-last
            buckets["list_entry_to_good_return_opcode"]+=ret-entry
            if i<15:buckets["inter_record_loop"]+=times[start+4]-ret
        assert sum(buckets.values())==times[-1]-times[0]
        result[phase]=dict(generation=975, changed_bytes=16,reads=112,master_clocks=buckets,
                           total=times[-1]-times[0],trace_sha256=digest(dest/"map-marks"),
                           events_sha256=digest(dest/"events"))
    a.output.write_bytes((json.dumps(result,indent=2)+"\n").encode())


if __name__=="__main__":
    main()

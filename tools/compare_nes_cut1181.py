# SPDX-License-Identifier: MIT
"""Linked 956/957 controls. All timings include real 65816 DMA programming."""
import argparse
import json
from pathlib import Path
import measure_nes_link1171 as link

def run(a):
    out=a.out
    out.mkdir()
    a.out=out/"trace"
    _,frames=link.inputs(a)
    a.out=out
    a.gate1178=True
    ref=json.loads((link.ROOT/"analysis/nes-span1180.json").read_bytes())
    result={}
    for cut in (2,3,4,5,39):
        a.dma_cut=cut
        for lead in (6,24):
            base=ref["cases"][f"early{lead}"]
            name=f"cut{cut}_{lead}"
            rows=link.run_cpu(a,frames,lead,base["timing"],True,out/name)
            result[name]=dict(cpu=rows,gap=link.FRAME+rows[1]["show"]-rows[0]["show"],
                              delta_ack=rows[1]["ack"]-base["cpu"][1]["ack"])
            print(name,result[name]["gap"]-base["gap"],result[name]["delta_ack"],flush=True)
    (out/"cuts.json").write_text(json.dumps(result,indent=2)+"\n")

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("out","pair","inputs","rom","mesen","legacy-packets"):
        p.add_argument("--"+k,type=Path,required=True)
    run(p.parse_args())

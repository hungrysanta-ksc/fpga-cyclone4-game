# SPDX-License-Identifier: MIT
"""Generate the side window from collector records and one acknowledged OBJ seed."""
import argparse
import json
import struct
import tempfile
import shutil
from pathlib import Path

import measure_nes_pair1170 as pair
import measure_nes_direct1176 as direct
from measure_nes_link1171 import FRAME, ROOT, TB, live, sha, master, HOST_HZ, MASTER_HZ

RTL=ROOT/"src/nes/rtl/nes_side1177.sv"
BENCH=TB/"side1177.sv"


def prepare(a):
    a.out.mkdir()
    arm=pair.init(a,a.out/"seed")
    base=arm.symbols["resident285"]
    seed=bytes(arm.uc.mem_read(base,3200))
    resident=seed[2560:2848]
    obj=struct.unpack_from("<128I",seed,2048)
    bg=struct.unpack_from("<1024H",seed)
    serial=struct.unpack_from("<I",seed,3164)[0]
    print("state",seed[3160:3192].hex(),serial,flush=True)
    n=next(i for i,v in enumerate(obj) if v==0xffffffff)
    assert not any(v>=1<<21 for v in obj[:n]) and all(v==0xffffffff for v in obj[n:])
    assert serial==51 and seed[3182]==0 and seed[3184]==1
    def entry(i,v):
        return v|sum(((resident[144*b+128+i//8]>>(i%8))&1)<<(21+b) for b in range(2))
    with (a.out/"seed.txt").open("w") as out:
        print(n,serial,file=out)
        for i,v in enumerate(obj[:n]):print(f"{entry(i,v):x}",file=out)
    print("seed",n,len([w for w in bg if w!=65535]),flush=True)
    stats={}
    for g,cap in [(956,a.capture),(957,a.second)]:
        rows,seal=pair.rows.capture(cap/"rows1167.txt")
        src=(a.stimulus/f"frame{g}.hex").read_text().splitlines()
        prior=(a.inputs/f"frame{g-1}.metadata").read_bytes()[5152:5173]
        assert len(rows)==224
        stats[g]=dict(at=rows[169]["t"]-seal,objects=len(rows[169]["objects"]),prefix=len(rows[137]["objects"]))
        with (a.out/f"capture{g}.txt").open("w") as out:
            print(prior.hex(" "),file=out)
            for r in rows:
                y=r["y"]
                if r["changed"]:col=r["column"]
                fine=(int(src[(8+y)*341+1],16)>>86)&7
                print(r["t"]-seal,y,r["patch"],int(bool(r["errors"] or r["bank"])),r["group"],r["changed"],
                      r["fine"],col,fine,len(r["objects"]),file=out)
                for v in r["objects"]:print(f"{v:x}",file=out)
        # Count exact comparisons for a serial, uncached BG dictionary.
        # Include the retained suffix once. No speculative cache hits assumed.
        live_bg=list(bg)
        first_empty=live_bg.index(65535)
        assert all(w==65535 for w in live_bg[first_empty:])
        tags=live_bg[:first_empty]
        checks=0
        peak=0
        for r in rows:
            cost=0
            for cell in r["cells"]:
                tag=cell&8191
                if tag not in tags:tags.append(tag)
                cost+=tags.index(tag)+1
            peak=max(peak,cost)
            checks+=cost
        print("BG",g,first_empty,len(tags),checks,peak,stats[g],flush=True)
        stats[g].update(bg_before=first_empty,bg_after=len(tags),bg_reads=checks,bg_peak=peak)
        bg=tags+[65535]*(1024-len(tags))
    (a.out/"counts.json").write_text(json.dumps(stats))
    return seed


def args():
    p=argparse.ArgumentParser()
    for k in ("out","pair","capture","second","stimulus","inputs","wire","rom","board","bin","mesen","legacy-packets"):
        p.add_argument("--"+k,type=Path,required=True)
    return p.parse_args()


if __name__=="__main__":
    prepare(args())

# SPDX-License-Identifier: MIT
"""Bound a serial BG key search and compare both resulting map pages to the warm pair."""
import json
import struct
from pathlib import Path
import measure_nes_side1177 as side
from measure_nes_side1177 import pair,HOST_HZ,MASTER_HZ,sha


def run(a):
    a.out.mkdir()
    arm=pair.init(a,a.out/"arm")
    seed=bytes(arm.uc.mem_read(arm.symbols["resident285"],3200))
    slots=list(struct.unpack_from("<1024H",seed))
    n=slots.index(65535)
    assert n==132 and slots[0]==65534 and all(x==65535 for x in slots[n:])
    slots=slots[:n]
    resident=[int.from_bytes(seed[k:k+128],"little") for k in (2560,2704)]
    target=1-seed[3182]
    result={}
    for g,path in ((956,a.capture),(957,a.second)):
        rows,seal=pair.rows.capture(path/"rows1167.txt")
        events=[r for r in rows if r["cells"]]
        assert len(events)==29
        page=bytearray((a.inputs/f"frame{g-1}.metadata").read_bytes()[:4096])
        dirty=set()
        costs=[]
        for k,r in enumerate(events):
            assert r["group"]==k and len(r["cells"])==33
            # Use the captured column for all rows, including the tail.
            col=r["column"]
            comparisons=0
            for i,cell in enumerate(r["cells"]):
                assert cell<32768
                tag=cell&8191
                if tag in slots:
                    slot=slots.index(tag)
                    comparisons+=slot
                else:
                    slot=len(slots)
                    assert slot<1024
                    slots.append(tag)
                    comparisons+=slot
                if not resident[target]>>slot&1:dirty.add(slot)
                x=(col+i)&63
                offset=2*((x>>5)*1024+32*k+(x&31))
                struct.pack_into("<H",page,offset,0x2000|((cell>>13)<<10)|slot)
            gap=(events[k+1]["t"] if k+1<len(events) else seal)-r["t"]
            available=gap*HOST_HZ//MASTER_HZ
            # Two cycles per dictionary candidate and four per cell for
            # source read, target check, map write and address advance.
            ticks=comparisons*2+33*4
            costs.append((k,comparisons,ticks,available-ticks))
        expected=(a.inputs/f"frame{g}.metadata").read_bytes()[:4096]
        diff=[k for k in range(len(page)) if page[k]!=expected[k]]
        assert not diff,(g,len(diff),diff[:12])
        plans=[f"0,{i},{slots[i]},255" for i in sorted(dirty)]
        assert plans==["0,132,6159,255","0,133,6175,255","0,134,6191,255"],plans
        for i in dirty:resident[target]|=1<<i
        target^=1
        result[g]=dict(words=len(page)//2,plan_count=len(dirty),checks=sum(r[1] for r in costs),
                       ticks=sum(r[2] for r in costs),peak=max(r[2] for r in costs),
                       worst=min(costs,key=lambda r:r[3]),seal_margin=costs[-1][3])
    report=dict(scope="BG dictionary and map reconstruction model only; independent RAM ports, two cycles per probe plus four per cell. Worst = [group, reads, ticks, slack].",
                hash=sha(Path(__file__)),frames=result)
    print(report)
    (a.out/"bg.json").write_text(json.dumps(report,indent=2)+"\n")


if __name__=="__main__":
    run(side.args())

# SPDX-License-Identifier: MIT
"""Check paired 69-frame timings and all fail-closed routes before reporting."""
import argparse
import hashlib
import json
from pathlib import Path
import re

import measure_nes_port1165 as snes


def read(path):
    return json.loads(path.read_bytes())


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check(a):
    data=read(a.final/"series.json")
    assert data==read(a.seed/"series.json")
    eligible={s["g"]:s for s in data["shapes"] if s["route"]=="empty"}
    assert len(eligible)==8
    result=dict(eligible=sorted(eligible),phase={},guards={},compatibility={},hashes={})
    source=a.link/"early6"
    matcher=re.search(r'^local SIDE=\{"([a-f0-9]+)","([a-f0-9]+)"\}',(source/"test.lua").read_text(),re.M)
    archived=(source/"pilot.sfc").read_bytes()
    for i,side in enumerate(matcher.groups()):
        rom,n,_=snes.rom(True,True,prior=i==0,linked=True,side=bytes.fromhex(side),gate_seal=True,span1180=True)
        assert rom[:n]==archived[4096*i:4096*i+n]
        result["compatibility"][956+i]=dict(bytes=n,sha256=hashlib.sha256(rom[:n]).hexdigest())
    for lead in (6,24):
        before=data["rows"][f"control-ok-{lead}"]
        after=data["rows"][f"empty-ok-{lead}"]
        assert [r[0] for r in before]==[r[0] for r in after]==list(range(907,976))
        assert {r[0] for b,r in zip(before,after) if b[6]!=r[6]}==set(eligible)
        assert [sum(r[6] for r in rows) for rows in (before,after)]==[30,22]
        traffic=[list(map(int,line.split())) for line in
                 (a.final/f"empty-ok-{lead}"/"traffic.txt").read_text().splitlines()]
        assert {r[0] for r in traffic}==set(eligible) and len(traffic)==8
        for g,n,w,ticks,slack in traffic:
            assert n==1536 and w==2*sum(map(sum,eligible[g]["lengths"]))
            assert ticks>=8*(1536-1) and slack*84000000>=2*21477272
        phases=[]
        for rows in (before,after):
            gaps=[y[2]-x[2] for x,y in zip(rows,rows[1:])]
            phases.append(dict(intervals=len(gaps),gap_clocks=sum(gaps),
                               gap_vblanks=sum(round(g/357368) for g in gaps),
                               final_ack=rows[-1][3],full=sum(r[6] for r in rows),
                               last_line=max(r[4] for r in rows),
                               min_return_slack=snes.RELEASE_CLOCKS-max(r[7] for r in rows)))
        assert phases[1]["gap_clocks"]<phases[0]["gap_clocks"] and phases[1]["final_ack"]<phases[0]["final_ack"]
        result["phase"][lead]=dict(control=phases[0],candidate=phases[1],
            empty_cases=[dict(g=r[0],line=r[4],receipt=r[7],traffic=t[1:]) for r,t in
                         zip((r for r in after if r[0] in eligible),traffic,strict=True)])
        for mode,extra in (("vram",1),("stop",1),("stale",1),("packet",2)):
            rows=data["rows"][f"empty-{mode}-{lead}"]
            assert sum(r[6] for r in rows)==22+extra and len(rows)==69
            assert all(r[4]<=246 and r[7]<snes.RELEASE_CLOCKS for r in rows+after)
            result["guards"][f"{mode}-{lead}"]=[r[0] for r,b in zip(rows,after) if r[6]!=b[6]]
    result["clock_hz"]=snes.MASTER_HZ
    result["timing_scope"]="Warm 905/906 to 975; map-only with measured page and tail scans, two checked WRAM copies, actual SNES VRAM bus reads/writes, final ACK and FPGA status feedback. No whole-game replay, physical cartridge or FIT."
    log=(a.checker/"vsim.log").read_text()
    result["rtl_cases"]=int(re.search(r"PASS readbacks=(\d+)",log)[1])
    for path in [a.final/"series.json",a.checker/"feedback.json",a.scanner/"pages.json"]:
        result["hashes"][path.name]=digest(path)
    a.out.write_bytes((json.dumps(result,indent=2)+"\n").encode())


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("seed","final","link","checker","scanner","out"):
        p.add_argument("--"+k,type=Path,required=True)
    check(p.parse_args())

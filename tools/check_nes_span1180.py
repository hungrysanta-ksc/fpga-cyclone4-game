# SPDX-License-Identifier: MIT
"""Partition 65816 span costs on unchanged linked binaries, including refresh stalls."""
import argparse
import json
import shutil
from pathlib import Path

import check_nes_feed1179 as ppu
import measure_nes_port1165 as snes


def inspect(src,mesen,fast):
    # Labels depend only on the code shape. Verify the hook opcodes against
    # the executed binary, whose independent side expectations are data.
    hooks=[]
    sizes=[]
    image=(src/"pilot.sfc").read_bytes()
    for prior in (True,False):
        opts={"span1180":True} if fast else {}
        rom,n,lab=snes.rom(True,True,prior=prior,linked=True,side=bytes(137),gate_seal=True,**opts)
        sizes.append(n)
        off=0 if prior else 4096
        first=lab["upload"]-0x8000-off
        assert image[off+first:off+n]==rom[first:n]
        for name,pc in lab.items():
            kind=name.split("_at_")[0]
            if kind in ("span","span_live","length_test","third","two","one","advance","span_end","wide","single","skip"):
                hooks.append(f'bind(exec,{pc},{pc},function() mark("{kind}") end)\n')
    series=ppu.check(src,mesen,"".join(hooks))
    results=[]
    for i,(f,runs,words) in enumerate(zip(series,(8,24),(8,38))):
        writes=sorted(f.get("third",[])+f.get("two",[])+f.get("one",[]))
        assert len(writes)==words and len(f["span"])==len(f["advance"])==runs
        assert len(f["address"])==runs+(7 if i==0 else 3)
        starts=f["span"]
        first=[next(t for t in writes if t>s) for s in starts]
        tile=next(t for t in f["dma1"] if t>f["address"][0])
        assert len([t for t in f["vram"] if t<tile])==words
        def total(left,right):
            assert all(a<=b for a,b in zip(left,right,strict=True))
            return sum(b-a for a,b in zip(left,right))
        parts=dict(stop=total(starts,f["span_live"]),address=total(f["span_live"],f["length_test"]),
                   length=total(f["length_test"],first),write=total(first,f["advance"]),
                   advance=total(f["advance"],starts[1:]+f["span_end"]))
        if fast:
            addr_steps=sorted(f.get("wide",[])+f.get("single",[]))
            assert len(addr_steps)==runs
            # Count the wide-path branch around single-word address setup
            # as dispatch, not as a payload write.
            skip=sum(next(t for t in f["one"] if t>s)-s for s in f.get("skip",[]))
            parts["address"]+=total(addr_steps,first)
            parts["length"]=total(f["length_test"],addr_steps)+skip
            parts["write"]-=skip
        loop=f["span_end"][0]-starts[0]
        prefix=f["address"][0]-starts[0]
        tail=tile-f["span_end"][0]
        assert sum(parts.values())==loop and loop-prefix+tail==tile-f["address"][0]
        results.append(dict(rom_bytes=sizes[i],runs=runs,words=words,parts=parts,loop=loop,
                            before_address=prefix,tile_setup=tail,address_to_tile=tile-f["address"][0],
                            first_address=f["address"][0],first_tile=tile,last_vram=f["vram"][-1],
                            last_oam=f["oam"][-1],seal_read=f["seal"][-1]))
    return results


def run(a):
    a.out.mkdir()
    result={}
    for lead in (6,24):
        key="early"+str(lead)
        wd=a.out/key
        wd.mkdir()
        for name in ("pilot.sfc","timing.txt","access.txt","test.lua"):
            shutil.copyfile(a.source/key/name,wd/name)
        result[key]=inspect(wd,a.mesen,a.fast)
        print(key,result[key],flush=True)
    (a.out/"parts.json").write_text(json.dumps(result,indent=2)+"\n")


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for key in ("source","out","mesen"):
        p.add_argument(key,type=Path)
    p.add_argument("--fast",action="store_true")
    run(p.parse_args())

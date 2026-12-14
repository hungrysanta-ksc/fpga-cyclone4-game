# SPDX-License-Identifier: MIT
"""Compare both 65816 read streams to the hardware list, independent of live timings."""
import sys
import shutil
import tempfile
from itertools import islice
from pathlib import Path

from replay_nes_window1207 import load
from replay_nes_residency1205 import supply
from report_nes_residency1205 import load_pages, scene
from test_nes_sram1211 import TB, P, run_process
from test_nes_rows1227 import guards


def stream(cpu, phase):
    keys = {g: [] for g in range(906, 976)}
    for row in (cpu/f"s1-p{phase}-c1/list.log").read_text().splitlines():
        if row.split()[1] == "K":
            g, _, _, address, value = row.split()
            keys[int(g)].append((int(address), int(value)))
    return keys


def stimulus(cpu, path):
    c = load(P/"nes-window1220/cap01/collected.txt")
    tiles, _ = supply(P/"nes-window1215/rtl01/tiles6-1.txt", 1)
    keys = stream(cpu, 6)
    assert keys == stream(cpu, 24)
    pages, oracle, hashes = load_pages(P)
    assert pages == oracle
    _, _, side = scene(P,oracle,hashes)
    ports = []
    for phase in (6,24):
        port = (cpu/f"s1-p{phase}-c1/oam-port").read_text().splitlines()
        ports.append({int(line.split()[0]):int(line.split()[1]) for line in port})
    assert ports[0]==ports[1] and len(ports[0])==69
    with path.open("w") as f:
        for g in range(906, 976):
            with (P/f"nes-geometry230/rtl02/frame{g}.hex").open() as trace:
                a, b = (int(t, 16) for t in islice(trace, 8*341+1, 10*341, 341))
            def x(v):
                return ((v>>56)&31)*8 + ((v>>86)&7) + ((v>>66)&1)*256
            # 906 initializes the previously displayed OAM count only.
            keep = {(int(k==1), s) for k,s,_ in tiles[g] if k!=2 and g!=906}
            cmds = []
            for obj, op in enumerate("MO"):
                for _,addr,value,tag,issue,*extra in c[g][op]:
                    slot = (value>>16)&255 if obj else value&255
                    need = int(issue and (obj,slot) in keep)
                    if need:
                        keep.remove((obj,slot))
                    if need or obj:
                        desc = (obj<<29)|(slot<<21)|(tag<<8)|(extra[0] if obj else 255)
                        cmds.append((need,obj,addr if obj else 0,f"{desc:x}",f"{value:x}"))
            assert not keep and (g==906 or keys[g]), (g,keep)
            print(g,len(c[g]["O"]),x(a),x(b),len(cmds),len(keys[g]),file=f)
            for cmd in cmds + keys[g]:
                print(*cmd,file=f)
            if g!=906:
                size = ports[0][g]
                assert size==4*max(len(c[j]["O"]) for j in (g-1,g))
                for offset in range(0,size,4):
                    print(side[g][1][offset:offset+4][::-1].hex(),file=f)
    return sum(map(len,keys.values()))


def check(out, questa, board):
    out.mkdir(parents=True)
    with tempfile.TemporaryDirectory() as t:
        wd = Path(t)
        count = stimulus(out.parent/"cpu02",wd/"slots.txt")
        src = Path(__file__).resolve().parents[1]/"src/nes/rtl/nes_list1241.svh"
        assert src.read_text() in (board/"nes_port1207.sv").read_text()
        for path in (board/"nes_side1210.sv", TB/"list1241_tb.sv", src):
            shutil.copy(path,wd)
        def sim(name,args):
            return run_process(questa/(name+".exe"),args,wd,out/(name+".log"),300)
        sim("vlib",["work"])
        sim("vlog",["-sv","nes_side1210.sv","list1241_tb.sv"])
        log = sim("vsim",["-c","list1241_tb","-do","run -all; quit -f"])
        assert f"PASS1241 screens=69 reads={count}" in log and "** Fatal:" not in log
    guards(out/"guards",questa,board,prefix=216)


if __name__=="__main__":
    check(*map(Path,sys.argv[1:4]))

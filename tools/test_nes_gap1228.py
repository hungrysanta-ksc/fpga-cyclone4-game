# SPDX-License-Identifier: MIT
"""Interleave a checked ordinary packet with the two-phase live receiver."""
from pathlib import Path
import sys,shutil
from replay_nes_gap1228 import ROOT,PRIOR,base,P
import test_nes_service1217 as sender
import test_nes_rows1227 as rows
from test_nes_rows1227 import game,chain,sim,patch
from test_nes_sram1211 import TB

ELF=ROOT/"link01/candidate/image.elf"


def inputs(wd,b):
    rows.inputs(wd,b)
    shutil.copy(b/"sink-program.hex",wd)
    sender.ELF=ELF
    out=wd/"output28.txt"
    assert set(sender.packets(out))=={(399,17,98,449)}
    assert out.read_bytes()==(P/"nes-window1218/output.txt").read_bytes()
    out.write_text("\n".join(out.read_text().splitlines()[-6:])+"\n")
    for lead in (6,24):
        cpu=CPU/f"s1-p{lead}-c1"
        events=base.old.rows(cpu/"events")
        assert events[-6][0]==970
        origin=events[-6][2]-305881-base.measurements(PRIOR/"chain01",lead)[970][1]
        with (wd/f"cpu{lead}.txt").open("w") as f:
            for g,t,op,a,v in base.old.rows(cpu/"queue.log"):
                if g>=970:print(g,t-origin,op,a,v,file=f)
    s=(TB/"service1218.sv").read_text().replace("907+retired","970+retired")
    (wd/"service1228.sv").write_text(s)
    p=wd/"sram1211_input.svh"
    s=p.read_text()
    p.write_text(patch(s,(" integer count26", (TB/"gap1228.svh").read_text()+"\n integer count26"),
        ("           #(retry26*35712);","""           if(j14==1 && (tries26==2 || tries26==4))begin
             fork
               begin #(retry26*35712);end
               service28(tries26-1);
             join
           end else #(retry26*35712);"""),
        ("   host_done=1;",'   if(retired28!=6 || out_fault)$fatal(1,"retirement");\n   host_done=1;')))


def bench(board):
    # The service module is a separate compilation unit.
    return sim.bench(board)+'\n`include "service1228.sv"\n'


def run():
    global CPU
    if "--guards" in sys.argv:
        rows.guards(*map(Path,sys.argv[1:4]))
        sys.exit(0)
    CPU=ROOT/sys.argv[5]
    sim.feedback=P/"nes-window1226/check1.json"
    sim.exact=True
    rows.prefix=True
    before=list(rows.schedule())
    rows.ELF=ELF
    assert before==list(rows.schedule())
    original=chain.inputs
    chain.inputs=lambda wd,b,unused:original(wd,b,CPU)
    chain.split.align=True
    game.bootstrap=chain.split.shifted
    game.SV+=["nes_native_mailbox165.sv","nes_native_export203.sv","nes_native_queue1191.sv",
              "nes_sram1211.sv","nes_native_spi165.sv","nes_input_times1035.sv",
              "nes_sink_bus165.sv","nes_sink_spi165.sv","nes_e0_store1194.sv"]
    game.physical=inputs
    game.bench=bench
    game.run(*map(Path,sys.argv[1:5]))


if __name__=="__main__":
    run()

# SPDX-License-Identifier: MIT
"""Feed Mesen's timed list reads into the same NES/ROM/SPI/SRAM run."""
from pathlib import Path
import sys
import shutil
import test_nes_stream1236 as prior
from arm_nes_rows1238 import ROOT,predict

tb=prior.tb
normal=tb.bench


def inputs(wd,b):
    prior.inputs(wd,b)
    for p in (6,24):
        folder=tb.CPU/f"s1-p{p}-c1"
        events=tb.base.old.rows(folder/"events")
        log=(folder/"list.log").read_text().splitlines()
        with (wd/f"keys{p}.txt").open("w") as f:
            for g,_,start,*rest in events[-6:]:
                assert g>=970
                keys=[tuple(map(int,s.split()[2:])) for s in log if s.startswith(f"{g} K ")]
                assert keys and all(0x428000<=a<=0x4280ff for t,a,v in keys)
                print(g,len(keys),file=f)
                for t,a,v in keys:
                    if a%128==0:
                        # The six-screen reset fixture renumbers the same
                        # captures, just like the existing map echo.
                        assert v==g-904
                        v=g-969
                    print(t-start+305881,a,v,file=f)


def bench(b):
    return tb.patch(normal(b),
       ("frame.cart.journal.check_map.active=1;", """frame.cart.old_objects=22; // acknowledged 969 OAM
   frame.cart.journal.check_map.active=1;"""),
       ("task automatic run_chain;", """integer kd,nk,kg,ka,kv,kt,kk;
 task automatic run_chain;
   kd=$fopen(PHASE_PS?"keys6.txt":"keys24.txt","r");"""),
       ("     len=dut.cursor;i=0;", """     if($fscanf(kd,"%d %d",kg,nk)!=2 || kg!=g)$fatal(1,"key header");
     for(kk=0;kk<nk;kk++)begin
       if($fscanf(kd,"%d %d %d",kt,ka,kv)!=3 || tick>kt)$fatal(1,"key time");
       while(tick<kt)step();
       fetch(ka,v1);
       if(v1!==kv[7:0])$fatal(1,"key %d %h %h expected %h",g,ka,v1,kv);
     end
     $display("LIST1241 %d %d %d %d",g,nk,tick,first_at);
     len=dut.cursor;i=0;"""))


def prepare(board, out):
    # Questa requires line_fine to be declared before the output assignment.
    shutil.copytree(board,out)
    path=out/"nes_native_raster181.sv"
    line=" assign fine1241=line_fine;\n"
    text=path.read_text()
    assert text.count(line)==text.count(" wire line_start=")==1
    path.write_text(text.replace(line,"").replace(" wire line_start=",line+" wire line_start="))


if __name__=="__main__":
    if sys.argv[1]=="--prepare":
        prepare(*map(Path,sys.argv[2:4]))
        sys.exit(0)
    tb.ROOT=ROOT
    tb.ELF=prior.prior.prior.block.prior.parent.ELF
    prior.issue=predict
    tb.inputs=inputs
    tb.bench=bench
    tb.run()

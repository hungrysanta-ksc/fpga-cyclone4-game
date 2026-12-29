# SPDX-License-Identifier: MIT
"""Replay independent CHR writes against the single SRAM slot per CPU cycle."""
from pathlib import Path
from prepare_fps1442 import OUT, SOURCES
from loader_cart1102 import run

def verify():
    tb=Path(__file__).with_name('guard_fps1441.sv').read_text()
    tb=tb[:tb.index(' initial begin')]+"""
 int hit=0;
 initial begin
   reset=1;tick();reset=0;refresh();
   for(int f=0;f<16;f++)begin
     // $0600..06ff, 64 sequential bytes at 21 CPU clocks per byte.
     for(int i=0;i<64;i++)begin
       automatic int addr=1536+64*(f%4)+i;
       repeat(251)begin slot=($time/10)%12==2;tick();end
       slot=($time/10)%12==2;modify(addr,f+i+1);
     end
     // Last $2007 on line 260 dot 272, then pre-render and 0..7:257.
     repeat((341*9+257-272)*4)begin slot=($time/10)%12==2;tick();end
     if(can_start)begin
       hit++;
       for(int i=0;i<8192;i++)if(shadow[i]!==live[i])$fatal(1,"stale");
       start=1;tick();start=0;generation=11;retire=1;tick();retire=0;
     end
     refresh();
   end
   $display("PASS scroll ready=%0d/16",hit);$finish;
 end
endmodule
"""
    for key,path in [('old',SOURCES['m5f']),('new',OUT/'m5f/m5f')]:
        log=run('scroll-'+key,path,'checks',tb,'nes_chr_snapshot',OUT=OUT)
        print(next(l for l in log.splitlines() if '# PASS' in l),flush=True)
        if key=='new':assert 'ready=16/16' in log
    for tree in ('n19r','n163'):
        log=run('sound-'+tree,OUT/tree/tree,'checks',Path(__file__).with_name('audio_fps1442.sv').read_text(),'cart_nrom',OUT=OUT)
        print(next(l for l in log.splitlines() if '# PASS' in l),flush=True)

if __name__=='__main__':verify()

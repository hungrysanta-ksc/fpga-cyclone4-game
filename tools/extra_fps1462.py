# SPDX-License-Identifier: MIT
"""Check the three fitting substitutions against the original contracts."""
from pathlib import Path
from prepare_fps1462 import OUT,ARM
import rtl_cart1459 as loader
from rtl_fps1462 import simulate,bench,PARTS
from shutil import copyfile
import compact1458_test as pins

def run():
    b=OUT/'chrram-debug/guard'
    text=(b/'nes_diag_startup_guard.sv').read_text()
    assert text==(OUT/'sh2u/guard/nes_diag_startup_guard.sv').read_text()
    assert text==(OUT/'m5j/guard/nes_diag_startup_guard.sv').read_text()
    prior=(OUT/'sh2u/board/nes_diag_startup_guard.sv').read_text()
    assert prior==(OUT/'chrram-debug/board/nes_diag_startup_guard.sv').read_text()
    tb=prior.replace('nes_diag_startup_guard','old_guard')+text+"""
module guard_tb;
 bit clk=0,reset=1;
 always #5 clk=!clk;
 wire a,b;
 old_guard #(33603) x(clk,reset,a);
 nes_diag_startup_guard #(33603) y(clk,reset,b);
 always @(negedge clk)if(a!==b)$fatal(1,"edge");
 initial begin
  repeat(2)@(negedge clk);
  repeat(2)begin
   #1;reset=0;
   repeat(33603)@(negedge clk);
   if(b!==0)$fatal(1,"short");
   repeat(3)@(negedge clk);
   if(b!==1)$fatal(1,"long");
   #2;reset=1;#1;if(b!==0)$fatal(1,"reset");
   repeat(2)@(negedge clk);
  end
  $display("PASS startup");$finish;
 end
endmodule
"""
    simulate('startup',b,'guard_tb',tb,'',OUT=OUT)
    print('PASS startup',flush=True)
    simulate('ledger',b,'ledger_tb',Path(__file__).with_name('ledger_fps1462.sv').read_text(),
             'nes_chr_snapshot',OUT=OUT)
    print('PASS ledger',flush=True)
    k='chrram-debug'
    result=simulate('guard-lease',b,'snapshot1372_tb',bench(k,b),PARTS,OUT=OUT,timeout=300)
    assert result.count('# PASS ')==2
    print('PASS lease',flush=True)
    loader.mother=OUT/'191/check'
    loader.OUT=OUT
    loader.ARM=ARM
    loader.spi('mother')
    print('PASS mother',flush=True)
    pins.OUT=OUT/'miter'
    for key in [k,'fk']:
        path=OUT/'images'/key/'board'
        path.mkdir(exist_ok=True,parents=True)
        copyfile(OUT/key/'board'/pins.RTL,path/pins.RTL)
        d=pins.stage(key)
        assert (d/pins.RTL).read_bytes()==(OUT/key/'compact'/pins.RTL).read_bytes()
        print('PASS', key,pins.run(d),flush=True)

if __name__=='__main__':run()

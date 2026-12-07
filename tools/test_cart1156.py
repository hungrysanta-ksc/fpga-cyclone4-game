"""Test the actual revised board and the final epoch counter boundary."""
from prepare_cart1156 import *
from test_cart1154 import spi,boot,registers,trial,checkpoint,admission,SAVE
import sys
def epoch():
    tb="""module epoch_tb;
 bit clk,reset=1,load;
 wire ready;
 nes_source_epoch207 dut(.mem_clk(clk),.nes_clk(clk),.reset(reset),.local_reset(reset),
 .load_begin(load),.load_valid(1'b0),.short_prg(1'b0),.loaded(1'b1),.run_enable(1'b1),
 .loader_fault(1'b0),.loaded_bytes(22'h100000),.source_ready(ready));
 task tick;#4;clk=1;#4;clk=0;endtask
 initial begin
  tick();tick();reset=0;tick();
  dut.serial=32'hfffffffd;
  load=1;tick();if(dut.at_limit || dut.serial!==32'hfffffffe)$fatal;
  tick();if(!dut.at_limit || dut.exhausted || dut.serial!==32'hffffffff)$fatal;
  load=0;repeat(20)tick();if(ready!==1)$fatal;
  load=1;tick();load=0;repeat(20)tick();
  if(!dut.exhausted || dut.serial!==32'hffffffff || ready!==0)$fatal;
  reset=1;tick();if(dut.exhausted || dut.at_limit || dut.serial!==0)$fatal;
  $display("PASS epoch boundary and reset");$finish;
 end
endmodule"""
    spi.run('limit',BOARD,'epoch_tb',tb,'nes_domain_reset124 nes_source_epoch207',OUT=OUT)

if __name__=='__main__':
    for task in sys.argv[1:] or ['boot','loader','registers','epoch','play','admit','spi']:
        if task=='boot':boot(OUT=OUT,edition=1156)
        elif task=='loader':spi.loader('m5z',OUT=OUT,CARTS=CARTS)
        elif task=='registers':registers(OUT=OUT,BOARD=BOARD)
        elif task=='epoch':epoch()
        elif task=='play':trial(SAVE,OUT=OUT,edition=1156)
        elif task=='admit':admission(OUT=OUT,edition=1156)
        elif task=='spi':checkpoint(OUT=OUT,BOARD=BOARD)
        else:raise ValueError(task)

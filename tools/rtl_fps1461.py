# SPDX-License-Identifier: MIT
"""Check MS END/drain/EA and the first warm SPI offer on two clock phases."""
from prepare_fps1461 import OLD,OUT
from lease_fps1414 import simulate,bench,steady,PARTS
from spi_fps1414 import run

BLOCK=' nes_native_mailbox165 nes_native_spi165 nes_geometry_sender653 nes_input_times1035'
SNOOP="""
 // Exercise the actual mailbox, compressor and ingress until the first
 // header block of generation zero is available. The old fixture supplies
 // sink credit for everything after this point, including later frames.
 wire [95:0] word96;
 wire mb_valid,mb_ready,export_ready,spi_error;
 bit warm,observed;
 integer cycles,launch;
 wire route=warm && !observed;
 nes_native_mailbox165 records(.src_clk(clk),.dst_clk(h),.reset(reset),
   .src_valid(route && tx_valid),.src_ready(export_ready),.src_data(tx),
   .dst_valid(mb_valid),.dst_ready(mb_ready),.dst_data(word96));
 nes_native_spi165 spi(.clk(h),.reset(reset),.phase(1'b0),
   .source_release(release_in),.source_start(start),.SPI_SS(1'b1),.SPI_SCK(1'b0),
   .SPI_MOSI(1'b0),.record_valid(mb_valid),.record_ready(mb_ready),.record_data(word96),
   .ack_ready(1'b1),.fault(spi_error));
 always @(posedge clk)begin
   cycles<=cycles+1;
   if(reset)begin warm<=0;observed<=0;cycles<=0;end
   else begin
     if(start && gen==16'hffff)begin warm<=1;launch<=cycles;end
     if(spi_error)$fatal(1,"ingress fault");
     if(route && spi.available)begin
       if(!spi.has_header || !spi.public_size || gen!=0 || export_ok==@EARLY@ ||
          lease204!=@EARLY@ || !snap.held || !owned)$fatal(1,"first block ownership");
       $display("FIRST clocks=%0d bytes=%0d before_EA=%0d",cycles-launch,spi.public_size,lease204);
       observed<=1;
     end
   end
 end
"""

if __name__=='__main__':
    run('fit',family='inputs',base=OUT)
    for phase in (1,2):
        for b,early in ((OLD,0),(OUT/'fit/inputs',1)):
            for changing in (1,0):
                tb=bench(b,phase,early,0) if changing else steady(b,phase,early)
                tb=tb.replace('axd1414','ms1461').replace('steady1414','stable1461')
                tb=tb.replace(' bit accept;', ' bit accept;'+SNOOP.replace('@EARLY@',str(early)))
                tb=tb.replace(".tx_ready(1'b1)",'.tx_ready(!route || export_ready)')
                tag=f'ms-{phase}-{early}-{changing}'
                log=simulate(tag,b,'snapshot1372_tb',tb,PARTS+BLOCK,OUT=OUT)
                first,=[l for l in log.splitlines() if l.startswith('# FIRST ')]
                print(tag,first,next(l for l in log.splitlines() if l.startswith('# PASS ')),flush=True)

# SPDX-License-Identifier: MIT
"""Exercise the CS1 status pins for both the one-shot marker and fallback."""
from pathlib import Path
from tempfile import TemporaryDirectory
import json
from loader_cart1102 import run
from spi_fps1414 import run as transfers
from prepare_fps1428 import TREE, RTL, OUT
from package_boards1311 import sha

TB = """`timescale 1ps/1ps
module test1428;
 reg clk=0,reset=1,wr=1,ss=1,sck=0,mosi=0;
 reg [23:0] addr; reg [7:0] value;
 wire miso,selected,receive;
 always #5952 clk=~clk;
 nes_screen_status151 dut(.clk(clk),.reset(reset),.active(1'b1),.trace_cancel(1'b0),
    .tr_head(1'b0),.tr_retired(1'b0),.pawr_n(1'b1),.romsel_n(1'b1),
    .read_n(1'b1),.write_n(wr),.address(addr),.data_in(value),
    .drive_reset(1'b1),.bus_drive(1'b0),.SPI_SS(ss),.SPI_SCK(sck),
    .SPI_MOSI(mosi),.miso(miso),.selected(selected),.receive_write(receive));
 task automatic write(input [23:0] target,input [7:0] v);
  begin
   addr=target; value=~v; #55000; wr=0; #38000; value=v; #119000;
   if(receive!==(target==24'h7000))$fatal(1,"write decode");
   wr=1; #18000; addr=0; value=0; #120000;
  end
 endtask
 task automatic expect_stage(input [7:0] wanted);
  integer i; reg [63:0] tx,rx;
  begin
   tx=64'h7300000000000000; ss=0; #250000;
   for(i=63;i>=0;i=i-1)begin
    mosi=tx[i]; #190476; sck=1; rx[i]=miso;
    if(i<56 && selected!==1'b1)$fatal(1,"selected");
    #190476; sck=0;
   end
   #250000; ss=1; #250000;
   if(rx[55:32]!=={8'he6,wanted,8'h00} || rx[7:0]!==3)
    $fatal(1,"stage %h received %h",wanted,rx);
  end
 endtask
 integer i;
 initial begin
  addr=0; value=0;
  for(i=0;i<16;i=i+1)begin
   reset=1; repeat(16)@(negedge clk); #(i*741); reset=0; #178000;
   write('h7000,1); expect_stage(1);
   write('h7003,'h41); expect_stage(1);
   write('h7000,'h41); expect_stage('h41); expect_stage('h41);
   write('h7000,2); expect_stage(2); write('h7000,3); expect_stage(3);
   write('h7000,'he1); expect_stage('he1);
  end
  $display("PASS marker 16 phases"); $finish;
 end
endmodule
"""


def status():
    parts='nes_display1010 nes_menu_reply nes_screen_status151'
    sources={}
    with TemporaryDirectory(prefix='marker-') as tmp:
        for part in parts.split():
            name=part+'.sv'
            data=(RTL/TREE/name).read_bytes()
            (Path(tmp)/name).write_bytes(data)
            sources[name]=sha(data)
        log=run('marker',Path(tmp),'test1428',TB,parts,OUT=RTL)
    assert '# PASS marker 16 phases' in log and '# Errors: 0,' in log
    (RTL/'marker.json').write_text(json.dumps(dict(phases=16,sources=sources),indent=2))
    transfers('center',family=TREE,base=OUT)


if __name__=='__main__':
    status()

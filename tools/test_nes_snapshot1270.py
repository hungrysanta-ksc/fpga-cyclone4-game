# SPDX-License-Identifier: MIT
"""Questa FLOAT. Observe physical bus reads at multiple offsets and the SPI73 reply."""
from pathlib import Path
import sys,subprocess,tempfile,shutil
SV="""`timescale 1ps/1ps
module test1270;
 reg host=0,reset=1,rd=1,ss=1,sck=0,mosi=0;
 reg [3:0] evidence=0;
 reg [23:0] a=0;
 wire so,sel;
 always #5952 host=~host;
 nes_screen_status151 dut(.clk(host),.reset(reset),.active(1'b1),.address(a),
   .evidence(evidence),.read_n(rd),.write_n(1'b1),.romsel_n(1'b0),.data_in(8'd0),
   .bus_drive(1'b1),.idle_bus_drive(1'b0),.pawr_n(1'b1),.SPI_SS(ss),.SPI_SCK(sck),.SPI_MOSI(mosi),.miso(so),.selected(sel));
 task fetch(input [23:0] addr);
 begin a=addr;#20500;rd=0;#145000;rd=1;#91820;end endtask
 reg [55:0] ans;
 task spi;
 integer i,j;
 reg [7:0] t;
 begin
   ans=0;ss=0;repeat(8)@(negedge host);
   for(i=0;i<8;i=i+1)begin
     t=i==0 ? 8'h73 : 8'd0;
     for(j=7;j>=0;j=j-1)begin
       mosi=t[j];repeat(16)@(negedge host);sck=1;
       if(i>0)begin if(!sel)$fatal(1,"no SPI73");ans={ans[54:0],so};end
       repeat(16)@(negedge host);sck=0;
     end
   end
   repeat(16)@(negedge host);ss=1;repeat(12)@(negedge host);
 end endtask
 integer n;
 initial begin
   for(n=0;n<6;n=n+1)begin
     reset=1;evidence=0;repeat(6)@(negedge host);reset=0;
     repeat(5)@(negedge host);#(n*2000);
     fetch(24'h00a000);
     fetch(24'h00a3c9);fetch(24'h00a3ca);fetch(24'h00a3cb);
     if(n<4)fetch(24'h00a413);
     evidence=n<4 ? (1<<n) : n==4 ? 4'h6 : 0;
     repeat(6)@(negedge host);evidence=0;
     fetch(24'h00a418);fetch(24'h00606b);
     spi();
     if($isunknown(ans) || ans[55:48]!==8'he6 || ans[7:0]!==3)$fatal(1,"snapshot");
     if(n<4 && ans[23:8]!==((16'h83cb)|(16'h0800<<n)))$fatal(1,"abort %h",ans);
     if(n==4 && ans[23:8]!==16'h33cb)$fatal(1,"fault %h",ans);
     if(n==5 && ans[23:8]!==0)$fatal(1,"normal %h",ans);
     $display("TRACE1270 %d %h",n,ans);
   end
   $display("PASS1270");$finish;
 end
endmodule
"""
def run(root,tools,out,fit):
    out.mkdir()
    files=["nes_display1010","nes_menu_reply","nes_screen_status151"]
    with tempfile.TemporaryDirectory() as tmp:
        wd=Path(tmp)
        def cmd(tool,*args):
            with (out/"run.log").open("ab") as f:
                subprocess.run([tools/(tool+".exe"),*args],cwd=wd,stdout=f,stderr=subprocess.STDOUT,timeout=90,check=True)
        (wd/"test.sv").write_text(SV)
        for k in files:shutil.copyfile(root/fit/"inputs"/(k+".sv"),wd/(k+".sv"))
        cmd("vlib","work")
        cmd("vlog","-sv",*[x+".sv" for x in files],"test.sv")
        cmd("vsim","-c","work.test1270","-do","run -all; quit -f")
        log=(out/"run.log").read_text(errors="replace")
        assert "Fatal:" not in log and "PASS1270" in log
if __name__=="__main__":run(*map(Path,sys.argv[1:4]),sys.argv[4])

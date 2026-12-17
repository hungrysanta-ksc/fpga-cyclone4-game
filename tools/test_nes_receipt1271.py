# SPDX-License-Identifier: MIT
"""Recreate the 1270 bus boundary with a synthetic title tail under Questa FLOAT."""
from test_nes_empty1269 import SV as BASE,records
from pathlib import Path
import sys,subprocess,tempfile,shutil

SV=BASE[:BASE.index(" task write_byte")].replace("after the map fence","before the map fence").replace(
    "module test1269;","module test1271;\n reg injected=0;").replace(
    ".raw_reset(reset||nfault",".raw_reset(reset||injected||nfault")
SV+="""
 integer n,seen=0,mode,late;
 always @(posedge clk)if(ack)seen<=seen+1;
 task read_byte(input [23:0] addr);
 begin
   @(negedge clk);a=addr;rd=0;repeat(4)@(negedge clk);rd=1;
   repeat(2)@(negedge clk);
 end endtask
 task put(input [23:0] addr,input [7:0] v);
 begin
   @(negedge clk);a=addr;val=addr[15:8];wr=0;
   repeat(late)@(negedge clk);
   val=v;
   repeat(4-late)@(negedge clk);
   if(mode==6)injected=1;
   wr=1;a=24'ha1bf;val=8'hc2;repeat(6)@(negedge clk);
 end endtask
"""
SV+=BASE[BASE.index(" reg [151:0] ans;"):BASE.index(" integer n,seen")].replace(
    "t=i==0?cmd:", "t=cmd==8'hd2 ? (64'hd200002100ff8da5 >> ((7-i)*8)) : i==0?cmd:")
SV+="""
 initial begin
   $readmemh("tail.hex",mem);
   if(!$value$plusargs("mode=%d",mode) || !$value$plusargs("late=%d",late))$fatal(1,"args");
"""
SV+=BASE[BASE.index("   repeat(6)@(negedge clk);reset"):BASE.index("   // Model the journal")]+"""
   // Token 33 is preceded by two pops in this generation.
   native_rx.capture_times.extra=2;
   spi(8'hd1,206);
   if(!native_rx.read_seen || nfault || ans[15:0]!==native_rx.block_crc)$fatal(1,"D1");
   @(negedge clk);
   dut.journal.running=1;dut.journal.staged=1;dut.journal.receipt=0;
   dut.journal.gen=3;dut.journal.rows_ready=29;dut.journal.x=0;
   dut.journal.check_map.state=4;dut.journal.check_map.owner=3;
   dut.journal.check_map.active=1;dut.journal.check_map.cold=0;
   dut.slots.done=1;dut.frozen=29;dut.now_objects=0;dut.issued_objects=0;
   dut.journal.tail=(mode==2 || mode==3 || mode==7);
   repeat(5)@(negedge clk);
   if(bad || nfault || !dut.ref_live)$fatal(1,"fixture");
   read_byte(24'h6069);
   if(!dut.journal.locked || !dut.journal.final_batch)$fatal(1,"no lock");
   if(mode==2 || mode==7)read_byte(24'h410000);
   if(mode==7)begin
     read_byte(24'h410001);read_byte(24'h410100);read_byte(24'h410101);
     read_byte(24'h410200);read_byte(24'h410300);read_byte(24'h410300);
   end
   if(mode==1)begin
     @(negedge clk);a=24'h606a;wr=0;val=1;repeat(2)@(negedge clk);
     val=0;repeat(2)@(negedge clk);wr=1;repeat(6)@(negedge clk);
   end else put(24'h606a,1);
   if(mode==6)begin
     if(!stop || dut.journal.receipt || dut.journal.usable!==0 || seen)$fatal(1,"STOP");
     injected=0;
   end else if(mode==0 || mode==1 || mode==2 || mode==3)begin
     if(nfault!==1 || seen)$fatal(1,"missing error");
     put(24'h606b,1);
     repeat(20)@(negedge clk);
     spi(8'hd2,8);$display("D2 %h",ans[55:0]);
     if(ans[55:0]!==56'hd6830021fecb56)$fatal(1,"D2");
     spi(8'hd0,8);$display("D0 %h",ans[55:0]);
     if(ans[55:0]!==56'hd6820022000034)$fatal(1,"D0");
     spi(8'he0,20);$display("E0 %h",ans);
     if(ans!==152'hf710000000000000000000000000000000001e)$fatal(1,"E0");
   end else begin
     if(dut.journal.receipt!==1 || nfault || seen)$fatal(1,"no receipt");
     put(24'h6070,mode==4 ? 2:3);put(24'h6071,0);put(24'h6072,0);put(24'h6073,0);
     put(24'h6062,mode==5 ? 0:1);
     repeat(12)@(negedge clk);
     if(mode==4 || mode==5)begin
       if(nfault!==1 || seen)$fatal(1,"bad echo/ACK");
     end else begin
       if(seen!=1 || nfault || sfault || sink.restart!=0)$fatal(1,"retire %d",seen);
       spi(8'hd2,8);$display("D2 %h",ans[55:0]);
       if(ans[55:0]!==56'hd6030021fecbc1)$fatal(1,"D2");
       spi(8'hd0,8);$display("D0 %h",ans[55:0]);
       if(ans[55:0]!==56'hd60200220000a3)$fatal(1,"D0");
     end
   end
   reset=1;repeat(4)@(negedge clk);reset=0;repeat(15)@(negedge clk);
   if(nfault || bad || dut.journal.usable!==0 || dut.seeded || native_rx.token!==0)$fatal(1,"reset");
   $display("PASS1271 mode=%0d late=%0d retired=%0d",mode,late,seen);$finish;
 end
 initial #2000000000 $fatal(1,"timeout");
endmodule"""
def run(root,tools,out,fit):
    out.mkdir()
    prev=root.parent/"nes-window1266"
    files="nes_domain_reset124 nes_native_spi165 nes_input_times1035 nes_sink_bus165 nes_sink_spi165 nes_e0_store1194 nes_port1207 nes_stream1206 nes_side1210 nes_window1207 nes_split1204 nes_history1211".split()
    with tempfile.TemporaryDirectory() as tmp:
        wd=Path(tmp)
        def cmd(tool,*args):
            with (out/"run.log").open("ab") as f:
                subprocess.run([tools/(tool+".exe"),*args],cwd=wd,stdout=f,stderr=subprocess.STDOUT,timeout=90,check=True)
        (wd/"test.sv").write_text(SV)
        (wd/"tail.hex").write_text("\n".join(records(prev/"power05/game-6.txt"))+"\n")
        total=0
        for label,b in (("old",root.parent/"nes-window1270/fit01/inputs"),("new",root/fit/"inputs")):
            for k in files+["sink-program"]:
                name=k+(".hex" if k=="sink-program" else ".sv")
                shutil.copyfile(b/name,wd/name)
            cmd("vlib",label)
            cmd("vlog","-work",label,"-sv",*[x+".sv" for x in files],"test.sv")
            for mode,late in ([(8,0),(0,1)] if label=="old" else
                              [(8,i) for i in range(4)]+[(i,2) for i in range(1,8)]):
                cmd("vsim","-c","-voptargs=+acc",label+".test1271",f"+mode={mode}",f"+late={late}","-do","run -all; quit -f")
                text=(out/"run.log").read_text(errors="replace")
                total+=1
                assert "Fatal:" not in text and text.count("PASS1271")==total
if __name__=="__main__":run(*map(Path,sys.argv[1:4]),sys.argv[4])

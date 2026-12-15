# SPDX-License-Identifier: MIT
"""Full ARM cold SPI trace through the bridge and journal in two clock domains.
Capture rows, CPU reads/ACKs and SRAM latency are explicit stimuli."""
from pathlib import Path
import sys,shutil,tempfile
from test_nes_sram1211 import run_process
from test_nes_resident1245 import prepare,once

TB=Path("tests/nes-functional")

def bench(board,wd,count):
    tb=wd/"restart1244_tb.sv"
    shutil.copy(TB/tb.name,tb)
    prepare(tb,board)
    s=tb.read_text().replace("count<=112","count<="+str(count)).replace("packets=112","packets="+str(count))
    s=once(s,"repeat(4)begin","repeat(5)begin")
    s=once(s,"  fetch('h6001,128);\n  command();if(!hold",
             "  command();if(rx[2]!==16)$fatal(1);\n  fetch('h6001,128);\n  command();if(!hold")
    s=once(s,' nes_sink_bridge165 dut(',''' wire proof_send,joined;
 wire [19:0] proof_word;
 nes_sink_bridge165 dut(.proof_send(proof_send),.proof_word(proof_word),.joined(joined),''')
    lease=(TB/"lease1246.svh").read_text()
    lease=lease[:lease.index(" // Optimistic")]+lease[lease.index(" task automatic submit_frame;"):lease.index(" task automatic check_release;")]
    lease=once(lease,"handoff(.host_reset","handoff(.joined(joined),.overrun(proof_send && !proof_ready),.host_reset")
    live=(board/"nes_live_joint.sv").read_text()
    (wd/"nes_cold1246.sv").write_text(live[live.index("module nes_cold1246("):])
    cdc=live[live.index(" wire proof_valid,proof_take"):live.index(" nes_native_capture201 native_frame(")]
    cdc=cdc.replace("src_clk(host_clk)","src_clk(clk)").replace("dst_clk(clk)","dst_clk(sys)").replace("reset||cart_stop","reset||stop||hold").replace("cold1246","cold")
    s=once(s," task automatic wait_c",lease.replace(" bit test_bad"," wire proof_ready;\n bit test_bad")+cdc.replace("proof_take,proof_ready","proof_take")+"""
 wire permit;
 histories maps(.clk(sys),.reset(reset),.stop(stop||hold),.rebuilding(cold),
   .proof_valid(proof_valid),.proof_offset(held_proof[19:8]),.proof_byte(held_proof[7:0]),
   .proof_take(proof_take),.permit(permit),.cold_commit(commit),.cold_owner(owner),
   .joined(joined),.address(address),.read_n(rd),.write_n(wr));
 task automatic wait_c""")
    s=once(s,'$fatal(1,"not empty");',
           '$fatal(1,"not empty");\n  submit_frame();maps.feed(1);')
    s=once(s,"if(rx[7]==1)retired++;","""if(rx[7]==1)begin
     retired++;repeat(12)@(negedge sys);
     if(failed || overflow || waiting || released!=retired || joined)$fatal(1,"bad lease");
     if(retired==1)begin
       if(permit)$fatal(1,"one bank");
       submit_frame();maps.feed(2);
     end else begin
       if(!permit || maps.dut.check_map.usable!==3)$fatal(1,"bad pair");
       romsel=0;fetch('ha000,rom['h2000]);romsel=1;
       if(joined)$fatal(1,"unarmed");
       address='h41040d;rd=0;wait_c(10);rd=1;wait_c(8);
       if(joined)$fatal(1,"grant without entry");
       romsel=0;fetch('ha000,rom['h2000]);romsel=1;
       wait_c(16);
       if(!joined || cold)$fatal(1,"not joined");
       command();
       if(rx[2]!==10 || rx[6]!==97)$fatal(1,"missing E0");
     end
   end""")
    s=once(s,"retired!=3","retired!=2").replace("ack=3","ack=2")
    s=once(s,"  // Actual menu","""  maps.feed(3);maps.consume_all(907);
  if(maps.busy||maps.fault||!maps.active||maps.bad||maps.dut.prior[1]!==3||maps.dut.check_map.usable!==3)
    $fatal(1,"direct");
  $display("PASS1248 proof=8192 direct=907 records=%0d",maps.dut.tail);
  // Actual menu""")
    s=once(s,"stop=1;wait_c(10);fetch","stop=1;wait_c(10);if(joined||permit||maps.dut.check_map.usable)$fatal(1,\"stale\");fetch")
    tb.write_text(s)
    port=(board/"nes_port1207.sv").read_text()
    gate=port[port.index(" reg armed,entered_direct;"):port.index(" nes_window1207 #")]
    fixture=(TB/"resume1247_tb.sv").read_text()
    fixture="""`timescale 1ps/1ps
module histories(input wire clk,reset,stop,rebuilding,cold_commit,proof_valid,
 input wire [15:0] cold_owner,input wire [11:0] proof_offset,input wire [7:0] proof_byte,
 input wire [23:0] address,input wire read_n,write_n,output wire proof_take,permit,joined);
 wire seeded;
 reg start=0,seal=0,finished=0,map_put=0;
 reg [15:0] generation=1;
"""+gate+fixture[fixture.index(" reg [10:0] word_at;"):fixture.index(" task automatic restart;")]+fixture[fixture.index(" task automatic feed("):fixture.index(" task automatic confirm(")]+"""
 initial begin $readmemh("pages.hex",pages);$readmemh("words.hex",words);end
endmodule
"""
    (wd/"histories.sv").write_text(fixture.replace("hwe,permit,bad","hwe,bad").replace("ticks>1200000","ticks>3000000"))
    return tb

def test(out,q,board,arm,vectors,*,build=bench,packets=98,extra=6):
    out.mkdir()
    count=len((arm/"expected.txt").read_text().splitlines())
    assert count==packets
    with tempfile.TemporaryDirectory() as t:
        wd=Path(t)
        units=("nes_domain_reset124 nes_e0_store1194 nes_sink_spi165 nes_sink_bus165 "
               "nes_sink_bridge165 nes_menu_reply nes_display1010 nes_screen_status151 nes_direct206 "
               "nes_capture_lease201 nes_native_mailbox165 nes_window1207 nes_history1211 nes_split1204").split()
        files=[n+".sv" for n in units]
        for n in files+["sink-program.hex"]:shutil.copy(board/n,wd)
        for n in ["expected.txt","wire.txt"]:shutil.copy(arm/n,wd)
        for n in ["words.hex","pages.hex"]:shutil.copy(vectors/n,wd)
        shutil.copy(TB/"window1207_bus.svh",wd)
        tb=build(board,wd,count)
        for name,args in [("vlib",["work"]),("vlog",["-sv",*files,"nes_cold1246.sv","histories.sv",tb.name]),
                          ("vsim",["-c","restart1244_tb","-do","run -all; quit -f"])]:
            log=run_process(q/(name+".exe"),args,wd,out/(name+".log"),300)
        for f in ["busy.txt","feedback.txt","egress.tsv"]:shutil.copy(wd/f,out)
        assert "PASS1248" in log and "PASS1244 packets=98 " in log and "** Fatal:" not in log
        assert (out/"egress.tsv").read_text()==(arm/"arrivals.tsv").read_text()
        assert len((out/"feedback.txt").read_text().splitlines())==count+extra
        print("FPGA",count,"packets")

if __name__=="__main__":test(*map(Path,sys.argv[1:]))

# SPDX-License-Identifier: MIT
"""Replay a released input with a late display ACK. Use the authorized FLOAT runner."""
from test_nes_empty1269 import SV as BASE
from pathlib import Path
import re,sys,shutil,subprocess,tempfile

def bench(src):
    # Extract the admission expression from the actual board, not a separate policy.
    joint=(src/"nes_live_joint.sv").read_text()
    gate=re.search(r"\.ppu_ce\((tap_ce && .*?)\),\.rom_fault",joint)[1]
    start=re.search(r"wire start=(.*?);",(src/"nes_native_frame201.sv").read_text())[1]
    if "waiting1273" in gate:assert ".waiting_display(waiting1273)" in joint
    sv=BASE[:BASE.index(" integer n,seen")].replace("module test1269;","module test1273;")
    sv=sv.replace(" nes_port1207 #","""
 wire initialized=1,active=0,fetch_owned=0,hold_core=0,cold1246=0;
 wire [7:0] native_display_mask=8'h1e;
 reg tap_ce=0,owned=0,exp=0,ready_to_retire=0;
 wire early_read,waiting1273,pending_export1192,release_frame,lost;
 wire retire,retire_permitted,covered,batch_fault;
 wire [15:0] captured;
 nes_local1220 tiles(.clk(clk),.reset(reset),.stop(stop),.allow(early_read||waiting1273),
  .ref_live(dut.ref_live),.ref_gen(dut.ref_gen),.gen(captured),
  .display_ack(ack),.retire_permitted(retire_permitted),.retire(retire),
  .address(a),.read_n(rd),.write_n(wr),.covered(covered),.fault(batch_fault),
  .tv(1'b0),.patch(1'b0),.plan_ready(1'b0));
 reg [8:0] scanline=7,cycle=257;
 wire [8:0] dot=cycle;
 reg [15:0] generation=2;
 wire ppu_ce=GATE;
 wire start=START_EDGE;
 wire capture=start && !reset && !release_frame;
 nes_capture_lease201 ownership(.clk(clk),.reset(reset),.stop(stop),.capture_begin(capture),
  .frame_owned(owned),.geometry_valid(1'b1),.frame_generation(generation),
  .export_release(exp),.export_error(4'd0),.source_ready(1'b1),.source_is_rom(1'b1),
  .source_writing(1'b0),.live_epoch(32'd1),.reader_drained(ready_to_retire),
  .retire_permitted(retire_permitted),.captured_generation(captured),
  .retire_commit(retire),.retire_generation(16'd3),.release_frame(release_frame),
  .early_read(early_read),.pending_export(pending_export1192),.waiting_display(waiting1273),.fault(lost));
 nes_port1207 #""".replace("GATE",gate).replace("START_EDGE",start))
    sv=sv.replace(".start(1'b0),.seal", ".generation(generation+16'd1),.start(capture),.seal")
    sv=sv.replace(".tile_covered(1'b1)",".tile_covered(covered)")
    sv+=r"""
 integer n,mode,seen=0,starts=0,old;
 always @(posedge clk)begin
   if(ack)seen<=seen+1;
   if(capture)starts<=starts+1;
 end
 task pulse;
 begin
   tap_ce=1;@(negedge clk);tap_ce=0;
 end endtask
 initial begin
   if(!$value$plusargs("mode=%d",mode))$fatal(1,"args");
   old=$test$plusargs("baseline");
   repeat(6)@(negedge clk);reset=0;repeat(2060)@(negedge clk);
   pulse();generation=3;
   if(starts!=1 || !dut.journal.running)$fatal(1,"first");
   // Restore the tested title fixture at the map fence. Source already sampled.
   native_rx.token=36;

   dut.journal.staged=1;dut.journal.receipt=1;
   dut.journal.rows_ready=29;dut.journal.x=0;
   dut.journal.check_map.state=5;dut.journal.check_map.owner=3;
   dut.journal.check_map.active=1;dut.journal.check_map.cold=0;
   dut.slots.done=1;dut.frozen=29;dut.now_objects=0;dut.issued_objects=0;
   owned=1;repeat(3)@(negedge clk);
   tiles.state=5;tiles.owner=3;tiles.written=16;tiles.taken=0;
   exp=1;@(negedge clk);exp=0;owned=0;
   repeat(5)@(negedge clk);
   if(!waiting1273 || lost || !dut.journal.publish || bad || nfault)$fatal(1,"fixture");
   for(n=0;n<16;n=n+1)begin
     a=24'h42a000+n;rd=0;repeat(4)@(negedge clk);rd=1;repeat(4)@(negedge clk);
   end
   if(covered!==1 || batch_fault!==0 || dut.bad_oam!==0)$fatal(1,"coverage %d state=%d fault=%b oam=%b gen=%d ref=%d",tiles.taken,tiles.state,batch_fault,dut.bad_oam,captured,dut.ref_gen);
   a=24'ha39e;rd=0;
   if(mode!=0 && mode!=6)begin
     repeat(mode==2?3:1)pulse();
     repeat(18)@(negedge clk);
     if(old)begin
       if(!nfault || seen || starts!=2)$fatal(1,"overlap");
       repeat(2)begin
         spi(8'hd0,8);$display("D0 %h",ans[55:0]);
         if(ans[55:0]!==56'hd6820024000049)$fatal(1,"D0 mismatch");
       end
     end else if(starts!=1 || bad || nfault || !dut.journal.receipt || !waiting1273 || lost)
       $fatal(1,"corruption");
   end
   rd=1;repeat(3)@(negedge clk);
   if(mode==3)begin
     injected=1;repeat(5)@(negedge clk);
     if(!stop || dut.journal.running || waiting1273 || dut.journal.usable!==0 || seen)$fatal(1,"STOP");
   end else if(mode==4)begin
     write_byte(24'h6070,2);repeat(18)@(negedge clk);
     if(!nfault || seen)$fatal(1,"wrong echo");
   end else if(!old || mode==0)begin
     write_byte(24'h6070,3);write_byte(24'h6071,0);write_byte(24'h6072,0);write_byte(24'h6073,0);
     write_byte(24'h6062,1);
     if(seen!=1 || starts!=1 || bad || nfault || lost)$fatal(1,"ACK");
     if(mode==5)pulse();
     ready_to_retire=1;
     if(mode==6)pulse();
     else @(negedge clk);
     ready_to_retire=0;
     if(waiting1273 || starts!=1 || lost || batch_fault)$fatal(1,"retire");
     pulse();
     if(starts!=2 || dut.journal.gen!=4 || bad || nfault || lost)$fatal(1,"next");
   end
   reset=1;repeat(4)@(negedge clk);reset=0;repeat(2060)@(negedge clk);
   if(nfault || bad || dut.journal.usable!==0 || dut.seeded || native_rx.token!==0)$fatal(1,"reset");
   $display("PASS1273 old=%0d mode=%0d ack=%0d starts=%0d",old,mode,seen,starts);$finish;
 end
 initial #2000000000 $fatal(1,"timeout");
endmodule"""
    return sv.replace("reg clk=0","reg injected=0;reg clk=0").replace(".raw_reset(reset||nfault",".raw_reset(reset||injected||nfault")

def run(root,tools,out):
    out.mkdir()
    files="nes_domain_reset124 nes_native_spi165 nes_input_times1035 nes_sink_bus165 nes_sink_spi165 nes_e0_store1194 nes_port1207 nes_stream1206 nes_side1210 nes_window1207 nes_split1204 nes_history1211 nes_capture_lease201 nes_direct206".split()
    with tempfile.TemporaryDirectory() as tmp:
        wd=Path(tmp)
        def cmd(tool,*args):
            with (out/"run.log").open("ab") as f:
                subprocess.run([tools/(tool+".exe"),*args],cwd=wd,stdout=f,stderr=subprocess.STDOUT,timeout=90,check=True)
        total=0
        for label,b in (("old",root.parent/"nes-window1271/fit01/inputs"),("new",root/"fit01/inputs")):
            sv=bench(b)
            (wd/"test.sv").write_text(sv)
            (out/(label+".sv")).write_text(sv)
            for k in files+["sink-program"]:
                name=k+(".hex" if k=="sink-program" else ".sv")
                shutil.copyfile(b/name,wd/name)
            cmd("vlib",label)
            cmd("vlog","-work",label,"-sv",*[x+".sv" for x in files],"test.sv")
            for mode in range(2 if label=="old" else 7):
                cmd("vsim","-c","-voptargs=+acc",label+".test1273",f"+mode={mode}",
                    "+baseline" if label=="old" else "+fixed","-do","run -all; quit -f")
                text=(out/"run.log").read_text(errors="replace")
                total+=1
                assert "Fatal:" not in text and text.count("PASS1273")==total
if __name__=="__main__":run(*map(Path,sys.argv[1:4]))

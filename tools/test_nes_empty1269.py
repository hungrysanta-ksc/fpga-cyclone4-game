# SPDX-License-Identifier: MIT
"""Run only under the authorized Questa FLOAT wrapper. Use the actual title data as a fixture."""
from pathlib import Path
import sys,subprocess,tempfile,shutil
SV="""// SPDX-License-Identifier: MIT
// Start at generation 3, after the map fence. No ARM or NES behavioral
// model here. Drive the actual SPI endpoints and receiver's cartridge strobes.
`timescale 1ps/1ps
module test1269;
 reg clk=0,host=0,reset=1,ss=1,sck=0,mosi=0;
 always #23280 clk=~clk;
 always #5952 host=~host;
 reg [23:0] a=0;reg [7:0] val=0;
 reg rd=1,wr=1;
 wire stop,abandon,hold,sread,empty,bad,nfault,sfault,ns,sm,nm,sel,ack;
 wire [7:0] data;
 wire [31:0] sampled;
 reg [31:0] s1,s2;
 always @(posedge host)begin s1<={a,val};s2<=s1;end
 assign sampled=s2;
 nes_domain_reset124 reset_cart(.clk(clk),.raw_reset(reset||nfault||sfault||hold),.reset(stop));
 nes_sink_bus165 bus(.clk(host),.reset(reset),.active(1'b1),.stop(nfault),.fault(sfault),.sampled_bus(sampled),
   .address(a),.read_n(rd),.write_n(wr),.data_in(val),.romsel_n(1'b1),
   .packet_ready(1'b0),.empty_read(empty),.abandon(abandon),.stop_read(sread));
 nes_sink_spi165 sink(.clk(host),.reset(reset),.enable(1'b1),.stop(nfault),.fault(sfault),.joined(1'b1),
   .abandon(abandon),.abandon_hold(hold),.stop_read(sread),.empty_read(empty),.ack_write(1'b0),.ack_publish(1'b0),
   .map_progress(1'b0),.SPI_SS(ss),.SPI_SCK(sck),.SPI_MOSI(mosi),.miso(sm),.selected(sel));
 reg [1:0] storage;
 always @(posedge host) if(reset)storage<=0;else storage<={storage[0],bad};
 reg [95:0] mem[0:16],record;reg valid=0;
 wire ready;
 nes_native_spi165 native_rx(.clk(host),.reset(reset),.SPI_SS(ss),.SPI_SCK(sck),.SPI_MOSI(mosi),
   .storage_fault(storage[1]),.record_valid(valid),.record_data(record),.record_ready(ready),.ack_ready(1'b1),
   .fault(nfault),.selected(ns),.miso(nm),.phase(1'b0),.source_start(1'b0),.source_release(1'b0));
 nes_port1207 #(.SHARED_OBJ(1),.PACKED_SLOTS(1)) dut(.clk(clk),.reset(reset),.stop(stop),
   .rebuilding(1'b0),.proof_valid(1'b0),.cold_commit(1'b0),.proof_bad(bad),.tile_covered(1'b1),
   .start(1'b0),.seal(1'b0),.line(1'b0),.ref_req(1'b0),.unsupported(1'b0),.copying(1'b0),
   .sprite(1'b0),.count(8'd0),.valid_geometry(1'b1),.groups(6'd29),.hdone(1'b0),
   .address(a),.read_n(rd),.write_n(wr),.din(val),.dout(data),.retired(ack));
 task write_byte(input [23:0] addr,input [7:0] v);
 begin @(negedge clk);a=addr;val=v;wr=0;repeat(4)@(negedge clk);wr=1;repeat(4)@(negedge clk);end endtask
 reg [151:0] ans;
 task spi(input [7:0] cmd,input integer len);
 integer i,j;reg [7:0] t;
 begin
   ans=0;ss=0;repeat(8)@(negedge host);
   for(i=0;i<len;i=i+1)begin
     t=i==0?cmd:(cmd==8'hd0 ?(i==5?8'hff:i==6?8'hf7:i==7?8'ha5:8'd0):0);
     for(j=7;j>=0;j=j-1)begin
       mosi=t[j];repeat(16)@(negedge host);sck=1;
       if(i>0)ans={ans[150:0],ns?nm:sm};
       repeat(16)@(negedge host);sck=0;
     end
   end
   repeat(16)@(negedge host);ss=1;repeat(12)@(negedge host);
 end endtask
 integer n,seen=0,old,extra,held,repeat_write;
 always @(posedge clk)begin
   if(ack)seen<=1;
   if(!wr || ack)$display("OBS %h %h stop=%b invalid=%b reject=%b target=%b echo=%h pub=%b ack=%b retired=%b fail=%b done=%b",a,val,stop,dut.journal.invalid,dut.journal.rejected,dut.journal.target,dut.journal.echoed,dut.journal.publish,dut.journal.ack,ack,bad,dut.oam_done);
 end
 initial begin
   $readmemh("tail.hex",mem);
   old=$test$plusargs("old");extra=$test$plusargs("extra");held=$test$plusargs("held");repeat_write=$test$plusargs("repeat_write");
   repeat(6)@(negedge clk);reset=0;
   repeat(2060)@(negedge clk);
   // Load the checked prefix's token. The 203 bytes are packed by RTL.
   @(negedge host);native_rx.token=33;
   for(n=0;n<17;n=n+1)begin
     record=mem[n];valid=1;
     do @(negedge host);while(!ready);
     @(negedge host);valid=0;
   end
   repeat(8)@(negedge clk);
   if(native_rx.used!==203 || !native_rx.sealed || nfault || bad)$fatal(1,"bad prefix %d %d %d",native_rx.used,nfault,bad);
   // Model the journal immediately after compare/consume. OAM, $606b
   // cancellation, CRC, restart, echo and retirement logic remain active.
   dut.journal.running=1;dut.journal.staged=1;dut.journal.receipt=1;
   dut.journal.gen=3;dut.journal.rows_ready=29;dut.journal.x=0;
   dut.journal.check_map.state=5;dut.journal.check_map.owner=3;
   dut.journal.check_map.active=1;dut.journal.check_map.cold=0;
   dut.slots.done=1;dut.frozen=29;dut.now_objects=0;dut.issued_objects=0;
   repeat(5)@(negedge clk);
   if(bad || nfault || !dut.ref_live)$fatal(1,"fixture");
   if(extra)begin
      a=24'h42a000;rd=0;repeat(4)@(negedge clk);rd=1;
      repeat(20)@(negedge clk);if(!nfault || seen)$fatal(1,"stray read");
   end else if(old)begin
      if(dut.oam_done!==0)$fatal(1,"old status");
      write_byte(24'h606b,1);
      repeat(10)@(negedge clk);
      if(!nfault || seen || sink.restart!=1)$fatal(1,"abort fault=%b restart=%d",nfault,sink.restart);
   end else begin
      a=24'h606c;rd=0;repeat(4)@(negedge clk);
      if(data!==1)$fatal(1,"empty not checked");rd=1;
      write_byte(24'h6070,3);write_byte(24'h6071,0);write_byte(24'h6072,0);write_byte(24'h6073,0);
      write_byte(24'h6062,1);
      if(repeat_write)write_byte(24'h6062,1);
      repeat(12)@(negedge clk);
      if(held || repeat_write)begin
         if(!nfault || !seen)$fatal(1,"missed repeated-write fault");
      end else if(nfault || !seen || sink.restart!=0)$fatal(1,"no retire fault=%b seen=%b restart=%b",nfault,seen,sink.restart);
   end
   for(n=0;n<2;n=n+1)begin
      spi(8'hd0,8);$display("D0 %h",ans[55:0]);
      if(ans[55:8]!=={8'hd6,(old||extra||held||repeat_write)?8'h83:8'h03,16'h21,16'd203})$fatal(1,"D0");
      if(old && ans[7:0]!==8'h94)$fatal(1,"crc");
   end
   spi(8'he0,20);$display("E0 %h",ans);
   if(old && ans!==152'hf710000000000000000000000000000000001e)$fatal(1,"E0");
   if(!old && !extra && !held && !repeat_write && (ans[151:136]!==16'hf700 || nfault || sfault))$fatal(1,"new status");
   reset=1;repeat(4)@(negedge clk);reset=0;repeat(15)@(negedge clk);
   if(nfault || bad || dut.journal.usable!==0 || dut.seeded || native_rx.token!==0)$fatal(1,"reset");
   $display("PASS1269 old=%d extra=%d ack=%d",old,extra,seen);$finish;
 end
 initial #500000000 $fatal(1,"timeout");
endmodule"""

def records(path):
    trace=[int(l.split()[-1],16) for l in path.read_text().splitlines() if l.startswith("R ")]
    # Form a warm-map candidate from the initial title. It is not a dump
    # of generation 3. Drop the first 160 row bytes and omit the map.
    cols=[r for r in trace if r>>64&8191==0x1907 and r>>93==7]
    assert len(cols)==28
    tail=cols[20:27]+[next(r for r in trace if r>>64&8191==5 and r>>93==7)]+cols[27:]+trace[-11:-3]
    assert len(tail)==17
    for i,r in enumerate(tail):
        r+=2<<77
        if i<7:r=(r&~(8191<<64))|((256+168+i*8)<<64)
        if i==7:r+=4<<48
        if i==16:r-=957<<16
        yield f"{r:024x}"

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
        for label,b in (("old",prev/"fit03/inputs"),("held",root/"fit03/inputs"),("new",root/fit/"inputs")):
            for k in files+["sink-program"]:
                name=k+(".hex" if k=="sink-program" else ".sv")
                shutil.copyfile(b/name,wd/name)
            cmd("vlib",label)
            cmd("vlog","-work",label,"-sv",*[x+".sv" for x in files],"test.sv")
            for case in ([label] if label!="new" else ["new","extra","repeat_write"]):
                cmd("vsim","-c","-voptargs=+acc",label+".test1269","+"+case,"-do","run -all; quit -f")
                text=(out/"run.log").read_text(errors="replace")
                assert "Fatal:" not in text and text.count("PASS1269")==("old","held","new","extra","repeat_write").index(case)+1
if __name__=="__main__":run(*map(Path,sys.argv[1:4]),sys.argv[4])

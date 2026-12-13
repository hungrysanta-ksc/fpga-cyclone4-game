// SPDX-License-Identifier: MIT
`timescale 1ps/1ps
module local1220_tb;
 parameter integer PHASE_PS=0, BOARD=0;
 bit clk,mem_clk,reset=1,stop;
 always #23280 clk=~clk;
 initial begin #(PHASE_PS);forever #2976 mem_clk=~mem_clk;end
 integer cycles=0,base=0,skip=0,seal=0;
 wire signed [31:0] tick=cycles-base+skip;
 localparam FIRST=(242*341-7*341-257)*4,LAST=FIRST+18*341*4;
 reg [7:0] chr[0:131071],gold[0:2047];
 reg [15:0] gen;
 bit live,ack,permit;
 reg [23:0] address=0;
 bit rd=1;
 wire [7:0] data;
 wire oe_n,ready,covered,retire,req,bad,host_bad,drained;
 wire [6:0] idx;
 reg [29:0] words[0:127],q;
 integer times[0:127],count,g;
 wire avail=idx<count && times[idx]<tick;
 wire hold=tick%23==7;
 always @(posedge clk)if(req && !hold)begin
   if(!avail)$fatal(1,"over-read");
   q<=words[idx];
 end
 wire mem_request,mem_ready,mem_response,mem_error,core_ready,core_response,core_error;
 wire [21:0] mem_address,mem_response_address,core_response_address;
 wire [7:0] core_data,rom_data,bg_word;
 wire core_request=core_ready && cycles%17==3;
 wire [21:0] core_address=22'h002000+22'(cycles%101);
 // BOARD is optimistic: every eligible CPU cycle is a cache hit unless
 // the competing reader owns it. Actual CPU/PPU activity may remove more.
 // Mode 2 drops alternate eligible slots before CPU contention.
 wire eligible=BOARD!=0 ? (tick>=FIRST && tick<LAST && tick%12==3 &&
                           (BOARD==1 || tick%24==3)) : (cycles%13<8);
 nes_direct206 dut(.nes_clk(clk),.host_clk(mem_clk),.reset(reset),.tile_abort(stop),
  .tile_ack(ack),.tile_covered(covered),.early_read(live),.ref_req(req),.ref_idx(idx),
  .ref_wait(hold),.ref_live(live && !ack),.ref_gen(gen),.ref_word({tick>=seal,avail,q}),
  .cap_start(1'b0),.cap_seal(1'b0),.cap_sample(1'b0),.cap_generation(gen),.cap_address(18'd0),.cap_data(8'd0),
  .transport_fault(1'b0),.input_error(1'b0),.sink_error(1'b0),.lease_valid(permit),.lease_fault(1'b0),
  .retire_permitted(permit && drained),.captured_generation(gen),.captured_epoch(32'd37),.live_epoch(32'd37),
  .source_ready(1'b1),.source_is_rom(1'b1),.source_writing(1'b0),.reader_drained(drained),
  .retire_commit(retire),.plan_closed(ready),.core_fault(1'b0),.qualified_slot(eligible),.core_safe(1'b1),
  .core_request(core_request),.core_address(core_address),.core_ready(core_ready),.core_response(core_response),
  .core_error(core_error),.core_response_address(core_response_address),.core_data(core_data),
  .mem_ready(mem_ready),.mem_response(mem_response),.mem_error(mem_error),.mem_response_address(mem_response_address),
  .bg_word(bg_word),.mem_data(rom_data),.mem_request(mem_request),.mem_address(mem_address),
  .SPI_SS(1'b1),.SPI_SCK(1'b0),.SPI_MOSI(1'b0),.address(address),.read_n(rd),.write_n(1'b1),.data_in(8'd0),
  .data_out(data),.oe_n(oe_n),.host_fault(host_bad),.nes_fault(bad));
 `include "physical.svh"
 integer issued=0,paid=0,prior=0,first=-1,last=-1,cores=0;
 always @(posedge clk)begin
   cycles<=cycles+1;
   if(!stop && !reset && (bad || host_bad || mem_error || core_error))$fatal(1,"reader g=%0d t=%0d",g,tick);
   if(dut.pv && dut.tile_plan_ready)begin
     if(issued && {dut.pk[0],dut.slot[7:0],dut.tag[12:0],dut.mask}!==words[issued-1])$fatal(1,"order");
     issued<=issued+1;
   end
   if(mem_request && mem_ready && mem_address[21])begin
     if(first==-1)first<=tick;
     paid<=paid+1;
   end
   if(core_response)cores<=cores+1;
   if(dut.td)begin
     last<=tick;
     $display("DONE1220 %0d %0d %0d %0d",g,issued,dut.local_plan.written,tick);
   end
 end
 task automatic step;@(negedge clk);endtask
 integer fd,logf,i,len,x,delta,next_time;
 initial begin
   $readmemh("chr.hex",chr);
   fd=$fopen("local.txt","r");logf=$fopen("supply.txt","w");
   repeat(12)step();reset=0;repeat(12)step();
   while($fscanf(fd,"%d %d %d %d",g,count,seal,len)==4)begin
     for(i=0;i<count;i++)if($fscanf(fd,"%d %h",times[i],words[i])!=2)$fatal(1,"descriptor");
     for(i=0;i<len;i++)begin if($fscanf(fd,"%d",x)!=1)$fatal(1,"bytes");gold[i]=x;end
     gen=g;issued=0;first=-1;last=-1;paid=0;cores=0;skip=0;base=cycles;live=1;#1;
     while(!ready)begin
       // Skip only periods without any possible CHR grant. Preserve the
       // competition phase and run at least 442 live cycles before activity.
       next_time=idx<count ? times[idx] : seal;
       delta=0;
       if(dut.local_plan.state==1 && !avail)delta=next_time-tick;
       if(BOARD && tick<FIRST && dut.source.shared_req)delta=FIRST-tick;
       if(delta>663)skip=skip+221*((delta-442)/221);
       if(tick>LAST+1024)$fatal(1,"no progress g=%0d idx=%0d",g,idx);
       step();
     end
     if(issued!=1+count || dut.local_plan.written!==len || covered)$fatal(1,"count");
     $fdisplay(logf,"%d %d %d %d %d %d %d %d",g,issued,len,first,last,tick,paid,cores);
     address=24'h00606e;rd=0;step();if(oe_n || data!==1)$fatal(1,"status");
     rd=1;step();
     for(i=0;i<len;i++)begin
       address=24'h42a000+i;rd=0;repeat(3)step();
       if(oe_n || data!==gold[i])$fatal(1,"aperture g=%0d i=%0d got=%h want=%h",g,i,data,gold[i]);
       rd=1;step();
       if(covered!==(i+1==len))$fatal(1,"early coverage");
     end
     ack=1;step();ack=0;live=0;
     repeat(12)begin if(retire)$fatal(1,"precommit");step();end
     permit=1;#1;repeat(30)begin
       if(retire)break;
       step();
     end
     if(!retire)$fatal(1,"missing retirement g=%0d",g);
     @(posedge clk);step();permit=0;step();
   end
   if(g!=975)$fatal(1,"short replay");
   $fclose(logf);
   // Abort with a physical request outstanding. Require draining before
   // starting a new ticket, no staged byte or retirement after STOP.
   count=1;times[0]=1;words[0]={1'b0,8'd2,13'd519,8'hff};
   live=1;issued=0;base=cycles;skip=BOARD ? FIRST-500 : 0;
   repeat(2000)begin
     if(dut.source.shared_req && dut.source.shared_ready)break;
     step();
   end
   if(!(dut.source.shared_req && dut.source.shared_ready))$fatal(1,"no contested STOP");
   @(posedge clk);step();
   stop=1;repeat(12)begin if(ready || !oe_n || retire || req)$fatal(1,"stop");step();end
   live=0;stop=0;repeat(20)step();
   if(dut.local_plan.written || dut.local_plan.index || ready || covered)$fatal(1,"stale");
   // Cold source after abort. An incomplete or reordered read must never
   // permit a display receipt. Keep ROM/arbiter reset distinct from STOP.
   count=0;seal=0;live=1;issued=0;
   repeat(200)begin
     if(ready)break;
     step();
   end
   if(!ready || covered || dut.local_plan.written!=16)$fatal(1,"cold");
   address=24'h42a001;rd=0;step();
   if(!dut.batch_fault || !oe || retire || covered)$fatal(1,"wrong address accepted");
   $display("PASS1220 board=%0d phase=%0d",BOARD,PHASE_PS);$finish;
 end
 initial begin repeat(140) #1000000000;$fatal(1,"timeout");end
endmodule

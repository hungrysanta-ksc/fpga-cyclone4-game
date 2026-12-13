// SPDX-License-Identifier: MIT
// Synthetic two-row source. Real SRAM pins, FIFO, D3 mailbox, export,
// SPI command retirement and journal. Pause before or after $6062.
`timescale 1ns/1ps
module late1215_tb;
 bit clk,dst_clk,reset=1,hard=1,halt,start,seal,map_put,finished;
 always #5 clk=~clk;
 always #1.2784 dst_clk=~dst_clk;
 wire stop,cart_stop,cart_hit,source_free,busy,fault,cold,active,retired,writing,drained;
 reg [15:0] generation=0,value;
 reg [10:0] word_at;
 reg [23:0] cart_addr;
 reg cart_rd=1,cart_wr=1;
 reg [7:0] cart_in,pages[0:4095];
 wire [7:0] cart_out;
 wire [3:0] error;
 wire qmem_req,qmem_we,src_valid,src_ready,host_valid,qmem_fault;
 wire [12:0] qmem_addr;
 wire [7:0] qmem_wdata;
 wire [95:0] src_data,host_data;
 integer mode,ack_at,before_abort,before_commit;
 bit testing,old;
 reg [15:0] last_tag;
 integer ticks=0;
 always @(posedge clk)ticks++;
 wire stop1211=cart_stop;
 `include "sram1211_model.svh"
 reg [1:0] storage_fault;
 always @(posedge dst_clk)
   if(hard)storage_fault<=0;else storage_fault<={storage_fault[0],qmem_fault};
 `include "spi1215.svh"
`ifdef PACED1216
 localparam CASES=20;
 reg [95:0] lease_word;
 always @(posedge dst_clk)if(!hard && !cart_stop)begin
   if(spi.begin_record && host_valid)lease_word<=host_data;
   if(spi.encoding && (!host_valid || host_data!==lease_word))
     $fatal(1,"queue lease changed while encoding");
   if(host_ready!==(spi.encoding && spi.position==11))
     $fatal(1,"early queue ACK");
 end
`else
 localparam CASES=8;
`endif
 nes_native_queue1191 fifo(.src_clk(clk),.reset(hard||cart_stop),.*);
 nes_domain_reset124 sync(.clk(clk),.raw_reset(hard||halt||receiver_fault),.reset(cart_stop));
 nes_late1215 quarantine(.clk(clk),.reset(reset),.stop(cart_stop),.error(error),.invalidate(stop));
 nes_window1207 #(.ROW_BUFFER(1)) dut(
   .valid_geometry(1'b1),.failed(1'b0),.groups(6'd2),
   .address(cart_addr),.read_n(cart_rd),.write_n(cart_wr),.din(cart_in),
   .dout(cart_out),.selected(cart_hit),.*);
 bit early,owned,response;
 wire query,freed;
 wire [2:0] kind;
 wire [12:0] index;
 wire warm_map=busy && !cold && !fault && !stop;
 nes_native_export203 exporter(.clk(clk),.reset(hard),.cancel(1'b0),.early_capture(early),
    .warm_map(warm_map),.enable(1'b1),.start_permitted(1'b1),.discard_permitted(1'b1),
    .frame_owned(owned),.geometry_valid(1'b1),.frame_generation(generation),
    .row_count(8'd224),.object_count(8'd0),.exception_count(8'd0),
    .group_count(6'd2),.palette_count(6'd1),.patch_count(3'd0),
    .query(query),.query_kind(kind),.query_index(index),.response(response),.hit(response),
    .data(64'd0),.tx_valid(src_valid),.tx_ready(src_ready),.tx_data(src_data),
    .release_frame(freed),.error(error),.ack_valid(ack_in),.ack_accept(source_yes),
    .ack_generation(source_g),.busy(),.ack_ready(),.observe_state177(),.query_generation(),.detached());
 integer sent=0,aborts=0,commits=0,full=0,shorts=0;
 always @(posedge clk)begin
   response<=query;
   if(src_valid && src_ready)begin
     if(src_data[95:93]==0)sent++;
     if(src_data[95:93]==7 && src_data[76:64]==2)aborts++;
     if(src_data[95:93]==7 && src_data[76:64]==3)commits++;
   end
 end
 `include "late_bus.svh"
 task automatic page(input bit expect_cold);
   integer i,p;
   begin
     wait(!busy);cycle();
     generation++;start=1;cycle();start=0;
     if(cold!==expect_cold)$fatal(1,"cold %d %d",generation,cold);
     sent=0;
     early=1;repeat(3)cycle();early=0;
     for(i=0;i<4096;i++)pages[i]=0;
     for(i=0;i<66;i++)begin
       map_put=1;p=(i/33)*32+(i%33==32?1024:i%33);
       word_at=p;value=16'h2000+generation;
       {pages[p*2+1],pages[p*2]}=value;cycle();
     end
     map_put=0;finished=1;seal=1;owned=1;cycle();seal=0;
     fork
       begin wait(freed);cycle();owned=0;end
       begin consume_all(generation+904);end
     join
     finished=0;
     if(sent!=(expect_cold?17:0))$fatal(1,"map words %d",sent);
     if(expect_cold)full++;else shorts++;
   end
 endtask
 task automatic pop(input bit corrupt);
   integer size,j;
   reg [15:0] crc;
   begin
     wait(spi.available);
     xfer14(208,8,0);
     if(!reply14[2][0] || {reply14[3],reply14[4]}!==blocks14[15:0])$fatal(1,"token");
     size={reply14[5][0],reply14[6]};
     xfer14(209,size+3,0);
     crc=65535;
     for(j=1;j<=size;j++)crc=spi.crc16(crc,reply14[j]);
     if(crc!=={reply14[size+1],reply14[size+2]})$fatal(1,"payload");
     last_tag={reply14[1],reply14[2]};
     xfer14(210,8,blocks14+corrupt);blocks14++;
   end
 endtask
 task automatic prepare_host;
   begin
     while(!spi.prepared)pop(0);
   end
 endtask
 task automatic reseed;
   begin
     testing=0;
     page(1);prepare_host();xfer14(211,8,generation);pop(0);
     if(fault || busy || !dut.check_map.usable[active])$fatal(1,"failed reseed");
     repeat(8)cycle();
   end
 endtask
 initial begin
   repeat(4)cycle();reset=0;hard=0;
   reseed();reseed();
   for(mode=0;mode<CASES;mode++)begin
     if(dut.check_map.usable!=3)$fatal(1,"not warm");
     testing=1;old=active;before_commit=commits;before_abort=aborts;
     page(0);
     if(mode>0 && (active==old || busy || fault))$fatal(1,"not displayed");
     if(mode==1)halt=1;
     if(mode>=8)begin
       // Start draining the prepared page. Interrupt each of the 12
       // borrowed lanes in turn, including the final ACK edge.
       pop(0);
       do @(negedge dst_clk);while(!spi.encoding || spi.position!=mode-8);
       if(!host_valid || host_data!==fifo.assembled)$fatal(1,"missing borrowed word");
       hard=1;
       repeat(2)cycle();
       if(spi.available || spi.encoding || host_valid || ack_in || commits!=before_commit)
         $fatal(1,"partial packet survived reset");
     end else if(mode==7)begin
       if(!fifo.check_pending || fifo.reader==fifo.writer)$fatal(1,"END not in queue");
       mem[{1'b1,fifo.check_at}]=mem[{1'b1,fifo.check_at}]^8'h01;
       while(!receiver_fault)begin
         wait(spi.available || receiver_fault);
         if(!receiver_fault)pop(0);
       end
       if(commits!=before_commit)$fatal(1,"corrupt queue COMMIT");
     end else if(mode>=2)begin
       if(mode==2)begin wait(spi.available);xfer14(209,2,0);end
       else begin
         prepare_host();
         xfer14(211,8,generation+(mode==3));
         if(mode==4)begin
           pop(0);
           if(last_tag!==16'he002 || aborts!=before_abort+1 ||
              commits!=before_commit || receiver_fault)$fatal(1,"ABORT blocked");
         end
         if(mode==5)pop(1);
         if(mode==6)begin
           wait(spi.available);
           if(commits!=before_commit+1)$fatal(1,"COMMIT not pending");
           halt=1;
         end
       end
     end
     repeat(6)cycle();
     if(mode!=4 && !cart_stop)$fatal(1,"missing transport stop");
     if(dut.check_map.usable!=0 || dut.locked || dut.receipt || writing || retired)
       $fatal(1,"stale history after mode %d",mode);
     if(active!=(mode==0?old:!old))$fatal(1,"wrong visible bank");
     $display("LATE1215 %0d %0d %0d %0d",mode,generation,active,ticks-ack_at);
     if(mode!=4)begin
       hard=1;halt=0;repeat(8)cycle();hard=0;blocks14=0;
     end
     reseed();reseed();
   end
   if(full!=2+2*CASES || shorts!=CASES || aborts!=1)$fatal(1,"coverage");
   $display("PASS1215 late %0d cold %0d",shorts,full);$finish;
 end
 initial begin #60000000;$fatal(1,"late timeout %d %d",mode,generation);end
endmodule

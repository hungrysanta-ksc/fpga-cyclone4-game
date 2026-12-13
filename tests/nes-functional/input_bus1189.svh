// The two sides share the SPI wire serially: this task drains the original
// input COMMIT before the test can issue the first output transaction.
 `include "spi200_bus.svh"
 wire rec_valid,rec_ready,accepted,ack_host,host_ready,ack_source,source_ack_ready,spi_fault;
 wire [15:0] input_ack_gen;wire [16:0] ack_msg;wire [95:0] in_record;
`ifdef QUEUE1190
 reg [95:0] queued_records[$];
 reg [95:0] reference_record;
 bit started_successor=0;
 always @(posedge rawclk)begin
   if(reset || stop)queued_records.delete();
   else if(tx_valid && tx_ready)queued_records.push_back(record);
 end
 always @(posedge clk)if(!reset && !stop && rec_valid && rec_ready)begin
   if(!queued_records.size())$fatal(1,"unsolicited queued record");
   reference_record=queued_records.pop_front();
   if(reference_record!==in_record)$fatal(1,"queued record mismatch %h != %h",reference_record,in_record);
 end
`ifdef RAM1191
 bit ring_damaged=0;
 wire qmem_req,qmem_we,qmem_done,qmem_fault;
 wire [12:0] qmem_addr;
 wire [7:0] qmem_wdata,qmem_rdata;
 nes_native_queue1191 records
`else
 nes_native_queue1190 records
`endif
`else
 nes_native_mailbox165 #(.WIDTH(96)) records
`endif
(.src_clk(rawclk),.dst_clk(clk),.reset(reset||stop),
`ifdef RAM1191
   .qmem_fault(qmem_fault),.qmem_req(qmem_req),.qmem_we(qmem_we),.qmem_addr(qmem_addr),
   .qmem_wdata(qmem_wdata),.qmem_rdata(qmem_rdata),.qmem_done(qmem_done),
`endif
   .src_data(record),.src_valid(tx_valid),.src_ready(tx_ready),.dst_valid(rec_valid),.dst_ready(rec_ready),.dst_data(in_record));
 nes_native_mailbox165 #(.WIDTH(17)) acks(.src_clk(clk),.dst_clk(rawclk),.reset(reset||stop),
   .src_data({accepted,input_ack_gen}),.src_valid(ack_host),.src_ready(host_ready),
   .dst_valid(ack_source),.dst_ready(source_ack_ready),.dst_data(ack_msg));
 nes_native_spi165 native_spi(
`ifdef RAM1191
 .storage_fault(qmem_fault),
`endif
 .clk(clk),.reset(reset||stop),.phase(1'b0),.source_release(exporter_release),
   .source_start(begin_frame),.SPI_SS(ss197),.SPI_SCK(sck197),.SPI_MOSI(mosi197),.selected(selected197),
   .miso(miso197),.record_valid(rec_valid),.record_ready(rec_ready),.record_data(in_record),
   .ack_valid(ack_host),.ack_ready(host_ready),.ack_accept(accepted),.ack_generation(input_ack_gen),.fault(spi_fault));
 integer input_bytes,block_count,seq=0;
 integer profile_fd, prior_d2, block_ready, d0_done, d1_done, d2_done;
 bit profile_map;
 task control1189(input byte op,input int arg16,input bit arg,input bit expect_fault=0);
   reg [7:0] req[0:7];reg [7:0] crc;
   req[0]=op;req[1]=0;req[2]=arg16>>8;req[3]=arg16;req[4]=arg;req[5]=~req[4];req[6]=0;req[7]='ha5;
   for(int j=0;j<6;j++)req[6]=crc8_197(req[6],req[j]);
   begin197();for(int j=0;j<8;j++)byte197(req[j],rx197[j]);end197();
   crc=0;for(int j=1;j<7;j++)crc=crc8_197(crc,rx197[j]);
   if(rx197[1]!==8'hd6 || rx197[7]!==crc || rx197[2][7]!==expect_fault)$fatal(1,"D0/D2/D3 CRC");
 endtask
 task drain_input;
   reg [7:0] buf_in[0:255];reg [7:0] rx,hi,lo;
   reg [15:0] crc;reg terminal;integer len,tail_id;
   input_bytes=0;block_count=0;prior_d2=raw_ticks;

`ifdef OVERLAP1192
   // Keep the MCU off the input bus through return. At the same time the
   // higher-priority old plan writes, and a modeled continuously requesting
   // scan competes at the real external SRAM arbiter.
   previous_gen=ownership.captured_generation;
   hold_retire=ownership.waiting_display;
   fork
     begin
       force cart.req=1'b1;
       wait(returned_raw>=origin_raw);
       release cart.req;
     end
     begin
       if(hold_retire)begin
         plan_gen=previous_gen;plan_valid=1;
         for(int k=1;k<=128;k++)begin
           plan_tag=k;plan_slot=k;
           do @(negedge clk);while(!plan_take);
           @(negedge clk);
         end
         plan_valid=0;
       end
     end
     begin
       repeat(35103)begin
         @(negedge rawclk);
         if(returned_raw>=origin_raw)break;
       end
       if(returned_raw<origin_raw||returned_raw-origin_raw>35102)$fatal(1,"source held beyond deadline");
     end
   join
   if(hold_retire && (!pending_export||!raw_lease||ownership.captured_generation!=previous_gen))
     $fatal(1,"old display lost when pending END checked in");
`endif
   for(int b=0;b<96;b++)begin
     for(int timeout=0;!native_spi.available &&
`ifdef RAM1191
                                     !qmem_fault &&
`endif
                                     timeout<40000;timeout++)@(negedge clk);
`ifdef RAM1191
     if(qmem_fault)begin
       if(!$test$plusargs("damage_ring") || !ring_damaged || !detached || ack_host || native_spi.prepared)
          $fatal(1,"unauthorized END or unexpected storage fault");
       repeat(4)tick();control1189('hd0,0,0,1);
       stop=1;repeat(10)tick();stop=0;repeat(3100)tick();
       if(qmem_fault || spi_fault || native_spi.available || ownership.waiting_display || cart.hist_valid!=0)
          $fatal(1,"storage fault survived STOP");
       seed(0);final_ack=1;tick();final_ack=0;tick();
       if(!cart.hist_valid[g%2])$fatal(1,"restart after ring damage");
       $display("PASS1191 damaged END rejected, D0 fault, STOP and full recovery");$finish;
     end
`endif
     if(!native_spi.available)$fatal(1,"input ready timeout g=%d exporter=%d error=%d spi=%b used=%d",frame_gen,exporter.state,export_error,spi_fault,native_spi.used);
`ifdef QUEUE1190
     if(g==3 && detached && !owned && !started_successor &&
         ($test$plusargs("next_capture") || $test$plusargs("cancel_queue")))begin
       @(negedge rawclk);next_gen=g+1;begin_frame=1;@(negedge rawclk);begin_frame=0;
       started_successor=1;
       if(!ownership.capturing || !ownership.waiting_display || ownership.retire_permitted)
         $fatal(1,"successor or display ownership");
       if($test$plusargs("cancel_queue"))begin
         control1189('hd3,g,1);repeat(10)tick();
         if(!spi_fault || ack_host || !detached || queued_records.size()==0)$fatal(1,"early D3 or empty cancel fixture");
         stop=1;repeat(10)tick();stop=0;repeat(3100)tick();
         if(rec_valid || native_spi.available || cart.hist_valid!=0 || detached || ownership.waiting_display)
           $fatal(1,"retained partial transaction after STOP");
         seed(1);final_ack=1;tick();final_ack=0;
         if(cart.hist_valid!=0)$fatal(1,"bad full recovery");
         stop=1;repeat(10)tick();stop=0;repeat(3100)tick();
         seed(0);final_ack=1;tick();final_ack=0;tick();
         if(!cart.hist_valid[g%2])$fatal(1,"full recovery missing");
         $display("PASS1190 early D3 rejected, partial queue STOP and checked cold recovery");$finish;
       end
     end
`endif
     block_ready=raw_ticks;profile_map=native_spi.cells!=0;
     control1189('hd0,0,0);d0_done=raw_ticks;
     len={rx197[5][0],rx197[6]};
     if(len<1 || len>255 || {rx197[3],rx197[4]}!==seq[15:0])$fatal(1,"input block identity");
     terminal=native_spi.terminal;crc=65535;begin197();byte197('hd1,rx);
     for(int j=0;j<len;j++)begin byte197(0,rx);buf_in[j]=rx;
       crc=crc^({8'd0,rx}<<8);for(int bitno=0;bitno<8;bitno++)crc=crc[15]?(crc<<1)^16'h1021:crc<<1;
     end
     byte197(0,hi);byte197(0,lo);end197();
     if(crc!=={hi,lo})$fatal(1,"D1 CRC");
     d1_done=raw_ticks;control1189('hd2,seq,0);d2_done=raw_ticks;
     if(profile_fd)$fdisplay(profile_fd,"%d %d %d %d %d %d %d %d %d %d",g+904,b,profile_map,len,prior_d2-origin_raw,block_ready-origin_raw,d0_done-origin_raw,d1_done-origin_raw,d2_done-origin_raw,terminal);
`ifdef TRACE1190
     if(profile_map)map_pop=d2_done;
     $fwrite(wire_fd,"%0d %0d ",g+904,b);
     for(int j=0;j<len;j++)$fwrite(wire_fd,"%02x",buf_in[j]);
     $fdisplay(wire_fd,"");
`endif
     prior_d2=d2_done;seq++;input_bytes+=len;block_count++;
     if(terminal)begin
       if(len<12 || buf_in[len-12]!=8'he0 || {buf_in[len-10],buf_in[len-9]}!==frame_gen)$fatal(1,"input terminal");
       tail_id=buf_in[len-11];
       if(tail_id==1)begin
`ifdef OVERLAP1192
         if(hold_retire)begin
           if(!pending_export||original_release)$fatal(1,"spurious release");
           hold_retire=0;retiring_gen=previous_gen;
           @(negedge rawclk);retire=1;@(negedge rawclk);retire=0;
           if(pending_export||ownership.captured_generation!=frame_gen||lease_fault)
             $fatal(1,"previous EA did not promote successor");
         end
`endif
         control1189('hd3,frame_gen,1);
       end
       else if(tail_id==3)return;
       else if(tail_id!=4)$fatal(1,"input g=%d terminal=%d error=%d lease=%b query=%d/%d native_err=%h tail=%h count=%d",frame_gen,tail_id,export_error,lease_fault,kind,qi,native_errors,buf_in[len-1],block_count);
     end
   end
   $fatal(1,"no COMMIT");
 endtask

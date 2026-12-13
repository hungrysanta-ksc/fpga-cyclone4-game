// The two sides share the SPI wire serially: this task drains the original
// input COMMIT before the test can issue the first output transaction.
 `include "spi200_bus.svh"
 wire rec_valid,rec_ready,accepted,ack_host,host_ready,ack_source,source_ack_ready,spi_fault;
 wire [15:0] input_ack_gen;wire [16:0] ack_msg;wire [95:0] in_record;
 nes_native_mailbox165 #(.WIDTH(96)) records(.src_clk(rawclk),.dst_clk(clk),.reset(reset||stop),
   .src_data(record),.src_valid(tx_valid),.src_ready(tx_ready),.dst_valid(rec_valid),.dst_ready(rec_ready),.dst_data(in_record));
 nes_native_mailbox165 #(.WIDTH(17)) acks(.src_clk(clk),.dst_clk(rawclk),.reset(reset||stop),
   .src_data({accepted,input_ack_gen}),.src_valid(ack_host),.src_ready(host_ready),
   .dst_valid(ack_source),.dst_ready(source_ack_ready),.dst_data(ack_msg));
 nes_native_spi165 native_spi(.clk(clk),.reset(reset||stop),.phase(1'b0),.source_release(exporter_release),
   .source_start(begin_frame),.SPI_SS(ss197),.SPI_SCK(sck197),.SPI_MOSI(mosi197),.selected(selected197),
   .miso(miso197),.record_valid(rec_valid),.record_ready(rec_ready),.record_data(in_record),
   .ack_valid(ack_host),.ack_ready(host_ready),.ack_accept(accepted),.ack_generation(input_ack_gen),.fault(spi_fault));
 integer input_bytes,block_count,seq=0;
 integer profile_fd, prior_d2, block_ready, d0_done, d1_done, d2_done;
 bit profile_map;
 task control1189(input byte op,input int arg16,input bit arg);
   reg [7:0] req[0:7];reg [7:0] crc;
   req[0]=op;req[1]=0;req[2]=arg16>>8;req[3]=arg16;req[4]=arg;req[5]=~req[4];req[6]=0;req[7]='ha5;
   for(int j=0;j<6;j++)req[6]=crc8_197(req[6],req[j]);
   begin197();for(int j=0;j<8;j++)byte197(req[j],rx197[j]);end197();
   crc=0;for(int j=1;j<7;j++)crc=crc8_197(crc,rx197[j]);
   if(rx197[1]!==8'hd6 || rx197[7]!==crc || rx197[2][7]!==0)$fatal(1,"D0/D2/D3 CRC");
 endtask
 task drain_input;
   reg [7:0] buf_in[0:255];reg [7:0] rx,hi,lo;
   reg [15:0] crc;reg terminal;integer len,tail_id;
   input_bytes=0;block_count=0;prior_d2=raw_ticks;
   for(int b=0;b<96;b++)begin
     for(int timeout=0;!native_spi.available && timeout<40000;timeout++)@(negedge clk);
     if(!native_spi.available)$fatal(1,"input ready timeout g=%d exporter=%d error=%d spi=%b used=%d",frame_gen,exporter.state,export_error,spi_fault,native_spi.used);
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
     prior_d2=d2_done;seq++;input_bytes+=len;block_count++;
     if(terminal)begin
       if(len<12 || buf_in[len-12]!=8'he0 || {buf_in[len-10],buf_in[len-9]}!==frame_gen)$fatal(1,"input terminal");
       tail_id=buf_in[len-11];
       if(tail_id==1)control1189('hd3,frame_gen,1);
       else if(tail_id==3)return;
       else if(tail_id!=4)$fatal(1,"input g=%d terminal=%d error=%d lease=%b query=%d/%d native_err=%h tail=%h count=%d",frame_gen,tail_id,export_error,lease_fault,kind,qi,native_errors,buf_in[len-1],block_count);
     end
   end
   $fatal(1,"no COMMIT");
 endtask

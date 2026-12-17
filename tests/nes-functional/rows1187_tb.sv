// SPDX-License-Identifier: MIT
`timescale 1ns/1ps
module rows1187_tb #(parameter NEG=0);
 reg clk=0; always #6 clk=!clk;
`ifdef ROW1189
 // Some STOP injections begin on the raw-clock edge. Cover both domains.
 localparam STOP_TICKS=10;
`else
 localparam STOP_TICKS=1;
`endif
 reg reset=1,stop=0,ss=1,sck=0,mosi=0;
 wire put,last,abort_packet,packet_ready,closed,fault;wire [7:0] din;
 reg snapshot_rejected=0;wire request_owned;wire [15:0] request_gen,gen,ordinal;
 nes_sink_spi165 spi(.clk(clk),.reset(reset),.enable(1'b1),.stop(stop),
   .SPI_SS(ss),.SPI_SCK(sck),.SPI_MOSI(mosi),.fault(fault),.map_progress(1'b0),
   .ack_write(1'b0),.ack_publish(1'b0),.sn_address(7'b0),.ack_index(4'b0),.ack_byte(8'b0),
   .put1186(put),.finish1186(last),.abort1186(abort_packet),.accepting1186(packet_ready),
   .data1186(din),.owner1186(gen),.ordinal1186(ordinal),.close1187(closed));
 wire plan_take;
 reg [4:0] group_addr;reg [5:0] column,groups;reg [13:0] plan_tag;reg [9:0] plan_slot;
 integer fd,ft,fj,v,g,n,b,p,c,start_t,j0,reads0,origin,err;
 function automatic integer getnum();integer u;begin if($fscanf(fd,"%d",u)!=1)$fatal(1,"fixture");return u;end endfunction
`ifdef ROW1189
 `include "export_rows1189.svh"
`elsif ROW1188
 reg group_we=0,snapshot_valid=0,plan_valid=0,full_write=0,full_reference=0,final_ack=0;
 reg [10:0] win=0;reg [15:0] raw_cell,snapshot_gen,plan_gen,ack_gen;
 wire cell_we;wire [10:0] cell_addr;
 reg rawclk=0;always #23.467 rawclk=!rawclk;
 reg [15:0] source_cells[0:1055];reg [1:0] native_phase=0;
 wire port_available=native_phase!=0;
 reg source_alive=0;wire [15:0] source_gen=snapshot_gen;wire fatal_binding=0;
 integer raw_reads=0,raw_stalls=0,raw_return,pr,raw_start,stall_start;
 always @(posedge rawclk)begin
   native_phase<=native_phase+1'b1;
   if(cell_we)begin
     if(!port_available || !source_alive)$fatal(1,"native read collision");
     raw_cell<=source_cells[cell_addr];raw_reads<=raw_reads+1;
   end else raw_cell<=16'hdead;
   if(cart.port.req_sync[1]!=cart.port.ack && !port_available && !cart.port.reading)raw_stalls<=raw_stalls+1;
 end
`else
 reg cell_we=0,group_we=0,snapshot_valid=0,plan_valid=0,full_write=0,full_reference=0,final_ack=0;
 reg [10:0] cell_addr,win=0;reg [15:0] raw_cell,snapshot_gen,plan_gen,ack_gen;
`endif
 reg [11:0] full_addr;reg [7:0] full_data;wire [18:0] ram_addr;tri [7:0] ram_data;
 wire oe_n,we_n,released,fallback;wire [7:0] dout;
`ifdef ROW1189
 nes_row_cart1187 cart(.raw_clk(rawclk),.close_packet(closed),.*);
`elsif ROW1188
 nes_row_cart1187 cart(.raw_clk(rawclk),.close_packet(closed),.*);
`else
 nes_row_cart1187 cart(.raw_clk(clk),.close_packet(closed),.*);
`endif
 reg [7:0] mem[0:65535];
 assign ram_data=!oe_n?mem[ram_addr[15:0]]:8'bz;
 always @(posedge clk)if(!we_n)mem[ram_addr[15:0]]<=ram_data;
`ifdef RAM1191
 // Observe the real external bus and require both copies to occupy disjoint
 // ranges throughout capture, not only when the independent checker starts.
 bit qmem_written[0:8191];
 always @(negedge clk)if($test$plusargs("damage_ring") && g==3 && !ring_damaged &&
     cart.mem_phase==3 && cart.mem_client==6 && !cart.writing && records.at_end)begin
     mem[ram_addr[15:0]]^=1;ring_damaged=1;
 end
 integer qmem_reads=0,qmem_writes=0;
 initial if($test$plusargs("stop_write"))begin
   wait(g==3 && cart.mem_client==6 && cart.writing && cart.mem_phase==2);
   @(negedge clk);stop=1;#1;
   if(!oe_n || !we_n || qmem_req || rec_valid)$fatal(1,"active SRAM pins after STOP");
   repeat(STOP_TICKS)tick();stop=0;repeat(3100)tick();
   if(spi_fault || qmem_fault || cart.hist_valid!=0 || ownership.waiting_display ||
      !oe_n || !we_n || qmem_req || queued_records.size())$fatal(1,"old ownership after STOP");
   seed(0);final_ack=1;tick();final_ack=0;tick();
   if(!cart.hist_valid[g%2])$fatal(1,"full recovery after interrupted write");
   $display("PASS1191 STOP during SRAM write disables pins and requires full recovery");$finish;
 end
 always @(posedge clk)begin
   if(stop || reset)begin
     // Reset the monitor on entry, with no O(depth) work on normal clocks.
     if(qmem_writes!=0)foreach(qmem_written[i])qmem_written[i]=0;
     qmem_reads=0;qmem_writes=0;
   end else if(cart.mem_client==6 && cart.mem_phase!=0)begin
     if(ram_addr[18:13]!==6'b111110 || ram_addr[11:0]<12'h880)
       $fatal(1,"input backing store overlaps checker %h",ram_addr);
     if(qmem_done)begin
       if(!qmem_req || ram_addr[12:0]!==qmem_addr || cart.writing!==qmem_we)
         $fatal(1,"completion for wrong SRAM request");
       if(qmem_we)begin
         if(mem[ram_addr[15:0]]!==qmem_wdata)$fatal(1,"write did not reach SRAM");
         qmem_writes++;
         qmem_written[ram_addr[12:0]]=1;
       end else begin
         if(!qmem_written[ram_addr[12:0]])$fatal(1,"read before write");
         if(qmem_rdata!==mem[ram_addr[15:0]])$fatal(1,"wrong SRAM response");
         qmem_reads++;
       end
     end
   end else if(cart.mem_phase!=0 && ram_addr[15:13]==3'b110 && ram_addr[11:0]>=12'h880)
     $fatal(1,"checker accessed private input bytes");
 end
`endif
 integer edges=0,reads=0,reltick=0;
 always @(posedge clk)begin edges<=edges+1;if(cart.scan_grant)reads<=reads+1;if(released)reltick<=edges;end
 integer knd[0:1023],slot[0:1023],tag[0:1023],due[0:1023];
 integer bytes[0:1023],plen[0:7],send_at[0:7],addr[0:127],val[0:127],cold[0:4095];
`ifdef ROW1188
 always @(posedge clk)if(cart.last_cell)begin
    raw_return=edges-origin;source_alive<=0;
    // Overwrite the source after the final reply, while history checks continue.
    for(int i=0;i<1056;i++)source_cells[i]<=16'hdead;
 end
`endif
 task tick; @(negedge clk); endtask
 task sendbyte(input integer a);
   for(int j=7;j>=0;j--)begin mosi=(a>>j)&1;repeat(16)tick();sck=1;repeat(16)tick();sck=0;end
 endtask
 task fullpass(input bit refpass,input bit corrupt);
   full_reference=refpass;
   for(int a=0;a<4096;a++)begin full_addr=a;full_data=cold[a]^(corrupt && a==2051);
     full_write=1;tick();full_write=0;repeat(30)tick();end
 endtask
 task readwin(input integer a,input integer expected_byte);
   win=a;repeat(3)tick();if(dout!==expected_byte[7:0])$fatal(1,"window g=%d a=%h got=%h need=%h",g,a,dout,expected_byte);
 endtask
 task seed(input bit corrupt);
   // A closed, empty E1 packet selects full recovery when no prior ACK exists.
   reg [15:0] crc;integer z;
   ss=0;repeat(5)tick();crc=65535;
   for(int j=0;j<17;j++)begin
     case(j)0:z=225;1:z=58;9:z=g&255;10:z=g>>8;16:z=1;default:z=0;endcase
     crc=crc^(z<<8);for(int k=0;k<8;k++)crc=crc[15]?(crc<<1)^16'h1021:crc<<1;
     sendbyte(z);
   end
   sendbyte(crc>>8);sendbyte(crc&255);ss=1;repeat(10)tick();
   if(!fallback)$fatal(1,"cold g=%d state=%d",g,cart.state);
   fullpass(1,0);fullpass(0,corrupt);$display("full g=%d count=%d error=%b pass=%b",g,cart.full_count,cart.full_error,cart.full_verify);readwin(1030,!corrupt);
 endtask
 initial begin
  fd=$fopen("frames","r");ft=$fopen("durations","w");fj=$fopen("journal","w");
  repeat(8)tick();reset=0;repeat(3100)tick();
`ifdef ROW1189
 `ifdef OVERLAP1192
  // A contiguous high-water subset includes all three maximum 3,735-byte
  // record streams in this 71-generation capture.
  fd=$fopen("targets","r");return_fd=$fopen("returns","w");profile_fd=$fopen("blocks","w");
  for(int t=0;t<14;t++)begin
    g=getnum();n=getnum();groups=n;frame_gen=g-1;capture_rows();
  end
  retiring_gen=frame_gen;retire_export();
  stop=1;repeat(10)tick();stop=0;repeat(3100)tick();
  g=g+1;ack_gen=g;fd=$fopen("frame964.metadata","rb");
  if(fd==0 || g+904!=964)$fatal(1,"missing next full frame");
  for(int a=0;a<4096;a++)begin cold[a]=$fgetc(fd);if(cold[a]<0)$fatal(1,"short recovery image");end
  $fclose(fd);
  seed(1);final_ack=1;tick();final_ack=0;tick();
  if(cart.hist_valid!=0)$fatal(1,"corrupt cold recovery accepted");
  stop=1;repeat(10)tick();stop=0;repeat(3100)tick();seed(0);
  final_ack=1;tick();final_ack=0;tick();
  if(!cart.hist_valid[g%2]||ownership.waiting_display||spi_fault)$fatal(1,"post-STOP cold recovery");
  $display("PASS1192 14 consecutive captures without MCU reads through return; 128 competing old bindings; checked END, old EA, new COMMIT, STOP/full");$finish;
 `endif
  if($test$plusargs("block_calendar"))profile_fd=$fopen("blocks","w");
  if($test$plusargs("input_profile"))begin
    fd=$fopen("targets","r");return_fd=$fopen("returns","w");profile_fd=$fopen("blocks","w");
    for(int target=0;target<12;target++)begin
      g=getnum();n=getnum();groups=n;frame_gen=g-1;
      capture_rows();
      retire_export();
    end
    $display("PASS1189 native input profile 12 captures");$finish;
  end
`endif
  for(int frame=1;frame<=71;frame++)begin
   g=getnum();n=getnum();b=getnum();p=getnum();c=getnum();
   snapshot_valid=0;groups=n;plan_gen=g;snapshot_gen=g;ack_gen=g;
`ifdef ROW1189
   capture_rows();
`ifdef RAM1191
   if(NEG==5 && g==3)begin
     // Corrupt only the checker side after complete, independently checked D1.
     // All 13-bit CHR tags are changed to an unbound tag.
     for(int a=0;a<n*33;a++)begin
       mem[16'hd000+a*2]=8'hff;
       mem[16'hd001+a*2]=8'h1f;
     end
   end
`endif
`elsif ROW1188
   if(frame==1)pr=$fopen("port-times","w");
   raw_return=-1;source_alive=1;raw_start=raw_reads;stall_start=raw_stalls;
   @(negedge rawclk);
   for(int j=0;j<n;j++)begin group_addr=j;column=getnum();group_we=1;
     for(int k=0;k<33;k++)source_cells[j*33+k]=getnum();
     @(negedge rawclk);group_we=0;
   end
`else
   for(int j=0;j<n;j++)begin group_addr=j;column=getnum();group_we=1;
    for(int k=0;k<33;k++)begin cell_addr=j*33+k;raw_cell=getnum();cell_we=1;tick();group_we=0;end end
   cell_we=0;
`endif
   for(int j=0;j<b;j++)begin knd[j]=getnum();slot[j]=getnum();tag[j]=getnum();due[j]=getnum();end
   j0=0;for(int j=0;j<p;j++)begin send_at[j]=getnum();plen[j]=getnum();for(int k=0;k<plen[j];k++)begin bytes[j0]=getnum();j0++;end end
   if(p==0)for(int j=0;j<4096;j++)cold[j]=getnum();
   else for(int j=0;j<c;j++)begin addr[j]=getnum();val[j]=getnum();end
   origin=edges;reltick=0;reads0=reads;
   fork
    begin
      for(int j=0;j<b;j++)begin
       while(edges-origin<due[j])tick();
       if(knd[j]==0)begin plan_slot=slot[j];plan_tag=tag[j];plan_valid=1;
          while(!plan_take)tick();tick();plan_valid=0;end
      end
      snapshot_valid=1;
    end
    begin
     if(!p)seed(0);
     else begin
      j0=0;
      if(NEG==1 && g==3)begin : alter
        reg [15:0] crc;
        // Change the value and repair its transport CRC. Only the independent
        // raw-row checker can reject this well-framed packet.
        bytes[19]=bytes[19]^1;crc=65535;
        for(int h=0;h<plen[0]-2;h++)begin crc=crc^(bytes[h]<<8);
          for(int bitno=0;bitno<8;bitno++)crc=crc[15]?(crc<<1)^16'h1021:crc<<1;end
        bytes[plen[0]-2]=crc>>8;bytes[plen[0]-1]=crc&255;
      end
      for(int j=0;j<p;j++)begin while(edges-origin<send_at[j])tick();ss=0;repeat(5)tick();
       for(int k=0;k<plen[j];k++)begin
        sendbyte(bytes[j0]);j0++;
        if($test$plusargs("partial_e1") && g==3 && j==0 && k==plen[j]-3)begin
          // The entire payload arrived, but neither CRC byte did. Tentative
          // records must not become a display lease or survive cancellation.
          ss=1;repeat(40)tick();
          if(!fault || released || cart.hist_valid!=0 || cart.count!=0)
            $fatal(1,"partial E1 retained authority");
          stop=1;repeat(STOP_TICKS)tick();stop=0;repeat(3100)tick();
          if(!fault || released || cart.hist_valid!=0)$fatal(1,"partial E1 STOP containment");
          // Transport CRC faults are sticky for the whole RUN lifetime. Match
          // the real common-session restart, rather than clearing one endpoint.
          reset=1;repeat(STOP_TICKS)tick();reset=0;repeat(3100)tick();
          if(fault || released || cart.hist_valid!=0)$fatal(1,"partial E1 restart");
          begin : recover_partial
            integer image;
            image=$fopen("frame907.metadata","rb");if(!image)$fatal(1,"missing full recovery");
            for(int a=0;a<4096;a++)begin cold[a]=$fgetc(image);if(cold[a]<0)$fatal(1,"short recovery");end
            $fclose(image);
          end
          seed(0);final_ack=1;tick();final_ack=0;tick();
          if(!cart.hist_valid[g%2])$fatal(1,"partial E1 full ACK");
          $display("PASS1198 partial E1 invalidates history and recovers with full independent update");$finish;
        end
       end
       ss=1;repeat(8)tick();end
      if(NEG==3 && g==3)begin
        snapshot_rejected=1;repeat(12)tick();
        if(!fallback || released)$fatal(1,"unsupported snapshot");
        $display("PASS1187 guard unsupported capture");$finish;end
`ifdef ROW1188
      if(NEG==4 && g==3)begin wait(cell_we);@(negedge rawclk);source_alive=0;
        repeat(200)tick();
        if(!fallback || released)$fatal(1,"expired source");
        $display("PASS1187 guard expired source");$finish;end
`endif
`ifdef ROW1189
      if(NEG==4 && g==3)begin
        // Signal a truncated native capture (31 groups claimed, 29 committed).
        force capture_groups=31;force capture_done=1;@(posedge rawclk);@(negedge rawclk);
        release capture_done;release capture_groups;repeat(40)tick();
        if(!fallback || released)$fatal(1,"damaged capture row accepted");
        $display("PASS1187 guard invalid capture write order");$finish;end
`endif
      if(NEG==2 && g==3)begin wait(cart.req);tick();stop=1;repeat(STOP_TICKS)tick();
        if(released||!oe_n||!we_n||cart.hist_valid!=0)$fatal(1,"STOP during read");
        stop=0;repeat(3100)tick();seed(0);$display("PASS1187 guard STOP during scan");$finish;end
      for(int j=0;!released && !fallback && j<500000;j++)tick();
`ifdef RAM1191
      if(NEG==5 && g==3)begin
        if(fault || !fallback || released)$fatal(1,"damaged checker copy accepted");
        $display("PASS1191 independent row corruption after D1");$finish;end
`endif
      if(NEG==1 && g==3)begin
        if(fault || !fallback || released)$fatal(1,"bad independent value");
        $display("PASS1187 guard valid CRC wrong value");$finish;end
      if(fault || fallback || !released)$fatal(1,"g=%d fault=%b state=%d word=%d bad=%b index=%d val=%h tag=%h addr=%h count=%d matched=%d",g,fault,cart.state,cart.ci,cart.bad,cart.idx,cart.val,cart.scanner.tag,cart.at,cart.count,cart.matched);
      tick();
`ifdef ROW1188
      if(raw_return<0 || raw_return>reltick-origin || raw_reads-raw_start!=n*33)$fatal(1,"raw read coverage");
      $fdisplay(pr,"%d %d %d %d",g+904,raw_return,raw_reads-raw_start,raw_stalls-stall_start);
`endif
      $fdisplay(ft,"%d %d %d %d",g+904,reltick-origin,reads-reads0,c);
      $fdisplay(fj,"%d %d %d %d",g+904,reltick-origin,reads-reads0,c);
      for(int j=0;j<c;j++)begin
       readwin(j*2,addr[j]);readwin(j*2+1,addr[j]>>8);
       readwin(256+j*2,addr[j]);readwin(257+j*2,addr[j]>>8);
       readwin(512+j*2,val[j]);readwin(768+j*2,val[j]);
       $fdisplay(fj,"%h %h",{addr[j][11:0],val[j][7:0]},{addr[j][11:0],dout});
      end
     end
    end
   join
   final_ack=1;tick();final_ack=0;repeat(2000)tick();
`ifdef ROW1189
   retire_export();
`ifdef QUEUE1190
   if($test$plusargs("next_capture") && g==3)begin
     if(!started_successor || !ownership.capturing || ownership.waiting_display || lease_fault ||
        detached || spi_fault || queued_records.size() || !cart.hist_valid[g%2])$fatal(1,"old COMMIT released successor");
     $display("PASS1190 successor capture survived old D3, COMMIT and final retire");$finish;
   end
`endif
`endif
   if(cart.state!=0 || !cart.hist_valid[g%2])$fatal(1,"commit g=%d",g);
  end
`ifdef RAM1191
  if(qmem_writes==0 || qmem_reads==0)$fatal(1,"no input SRAM traffic");
  $display("1191 external input SRAM byte writes=%d reads=%d",qmem_writes,qmem_reads);
`endif
  stop=1;repeat(STOP_TICKS)tick();stop=0;repeat(3100)tick();g++;snapshot_gen=g;ack_gen=g;
  if(cart.hist_valid!=0)$fatal(1,"STOP retained history");
  seed(1);final_ack=1;tick();final_ack=0;
  if(cart.hist_valid!=0 || !fallback)$fatal(1,"damaged full recovery admitted");
  stop=1;repeat(STOP_TICKS)tick();stop=0;repeat(3100)tick();seed(0);final_ack=1;tick();final_ack=0;tick();
  if(!cart.hist_valid[g%2])$fatal(1,"full restart");
  $display("PASS1187 71 generations and STOP full recovery");$finish;
 end
endmodule

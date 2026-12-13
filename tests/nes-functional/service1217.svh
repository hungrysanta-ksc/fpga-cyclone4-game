// SPDX-License-Identifier: MIT
// An already prepared scroll prefix from the last COMMIT. The consumer is
// a byte-checking bus agent, independent of the separate Mesen display run.
 integer side_fd,side_g=0,side_step=0;
 reg [7:0] expected17[0:59];
 wire selected17,miso17,packet17,fault17;
 wire [8:0] length17;
 wire [7:0] data17;
 bit [7:0] addr17,ack17;
 bit [3:0] index17;
 bit write17,publish17;
 nes_sink_spi165 out17(.clk(dst_clk),.reset(reset),.enable(1'b1),
    .SPI_SS(ss14),.SPI_SCK(sck14),.SPI_MOSI(mosi14),.selected(selected17),.miso(miso17),
    .sn_address(addr17),.sn_data(data17),.packet_ready(packet17),.packet_length(length17),
    .ack_write(write17),.ack_index(index17),.ack_byte(ack17),.ack_publish(publish17),
    .map_progress(1'b0),.stop(1'b0),.accepting1186(1'b0),.fault(fault17));
 always @(posedge dst_clk)if(!reset && (fault17 || (selected17 && s_spi)))$fatal(1,"sink/CS");
 task automatic side_io;
   integer j,b,start_at,n;
   reg [7:0] value;
   begin
     start_at=ticks;
     n=side_step ? 20 : 40;
     if(!side_step)for(j=0;j<60;j++)
       if($fscanf(side_fd,"%h",expected17[j])!=1)$fatal(1,"output trace");
     // Charged receiver epilogue, caller and linked sender setup.
     #( (side_step ? 264 : 565) * 7.67045 );
     ss14=0;#42.955;
     for(j=0;j<n;j++)begin
       value=side_step ? (j==0 ? 8'he0 : 0) : expected17[j];
       for(b=7;b>=0;b--)begin
         mosi14=value[b];#41.236;sck14=1;
         if(side_step && j>0 && (!selected17 || miso17!==expected17[40+j][b]))
           $fatal(1,"E0 mismatch %d %d %d",g14,j,b);
         #41.236;sck14=0;
       end
     end
     #42.955;ss14=1;#429.546;
     if(!side_step)begin
       if(!packet17 || length17!=37)$fatal(1,"E1 missing");
       for(j=0;j<37;j++)begin
         addr17=j;#50;
         if(data17!==expected17[j+1])$fatal(1,"payload %d",j);
       end
       for(j=0;j<12;j++)begin
         @(negedge dst_clk);write17=1;index17=j;ack17=expected17[47+j];
       end
       @(negedge dst_clk);write17=0;publish17=1;
       @(negedge dst_clk);publish17=0;
     end
     if(ticks-start_at>3351 || fault17 || receiver_fault)$fatal(1,"output overrun");
     $display("SERVICE1217 %0d %0d %0d %0d",g14,n,start_at,ticks);
   end
 endtask

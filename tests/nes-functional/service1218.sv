// SPDX-License-Identifier: MIT
// Replay every queue bus operation made by one continuous Mesen receiver.
// SNES stamps are the sampling edge. Hold address and data for the bus
// synchronizers after the write strobe, including back-to-back word bytes.
`timescale 1ns/1ps
module service1218 #(parameter integer LEAD=6)(
 input wire clk,dst_clk,reset,ss,sck,mosi,input integer ticks,
 output wire selected,miso,fault,output integer retired);
 wire ready,aw,ap,mp,tr;
 wire [8:0] len;
 wire [7:0] pa,pd,ab,dout;
 wire [3:0] ai;
 bit [23:0] address;
 bit [7:0] din;
 bit rd=1,wr=1;
 wire oe,dir;
 reg [31:0] sampled;
 always @(posedge dst_clk)sampled<={address,din};
 nes_sink_spi165 sink(.clk(dst_clk),.reset(reset),.enable(1'b1),
    .SPI_SS(ss),.SPI_SCK(sck),.SPI_MOSI(mosi),.selected(selected),.miso(miso),
    .sn_address(pa),.sn_data(pd),.packet_ready(ready),.packet_length(len),
    .ack_write(aw),.ack_index(ai),.ack_byte(ab),.ack_publish(ap),
    .map_progress(mp),.stop(1'b0),.accepting1186(1'b0),.fault(fault),.tr_retired(tr),
    .tr_gen(),.tr_op(),.put1186(),.abort1186(),.finish1186(),.close1187(),
    .owner1186(),.ordinal1186(),.index1186(),.data1186());
 nes_sink_bus165 bus(.clk(dst_clk),.reset(reset),.active(1'b1),.stop(1'b0),
    .fault(fault),.address(address),.read_n(rd),.write_n(wr),.romsel_n(1'b1),
    .data_in(din),.data_out(dout),.oe_n(oe),.dir(dir),.sampled_bus(sampled),
    .menu_status(8'd0),.value1186(8'hff),.retired1183(tr),.op1183(8'd0),.gen1183(16'd0),
    .packet_ready(ready),.packet_length(len),.packet_data(pd),.packet_address(pa),
    .ack_write(aw),.ack_index(ai),.ack_byte(ab),.ack_publish(ap),.map_progress(mp),
    .full_ref(),.verify_we(),.verify_addr(),.verify_data(),.tr_head(),.tr_section(),
    .tr_data(),.pad_commit(),.pad_buttons());
 integer fd,g,t,op,a,v;
 always @(posedge dst_clk)if(!reset && tr)begin
   $display("RETIRE1218 %0d %0d %0d",LEAD,907+retired,ticks);
   retired++;
 end
 initial begin
   retired=0;
   fd=$fopen($sformatf("cpu%0d.txt",LEAD),"r");
   while($fscanf(fd,"%d %d %d %d %d\n",g,t,op,a,v)==5)begin
     while(ticks<t-3)@(negedge clk);
     if(ticks!=t-3)$fatal(1,"late replay");
     address=a;din=v;rd=op!=1;wr=op!=2;
     repeat(3)@(negedge clk);
     if(oe!==0 || dir!==(op==1) || (op==1 && dout!==v[7:0]))
       $fatal(1,"bus %d %d %d %h %h %h %b %b",LEAD,g,t,a,v,dout,oe,dir);
     rd=1;wr=1;
   end
   if(g!=975 || a!='h601c)$fatal(1,"short trace");
 end
endmodule

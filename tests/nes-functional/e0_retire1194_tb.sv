// SPDX-License-Identifier: MIT
`timescale 1ns/1ps
module e0_retire1194_tb;
 reg clk=0,reset=1,ss=1,sck=0,mosi=0,enable=1,stop=0,progress=0,aw=0,ap=0;
 reg [3:0] ai;reg [7:0] ab,sn=0;
 always #5 clk=~clk;
 wire [1:0] sel,miso,ready,retired,fault;
 wire [7:0] data[2],op[2];wire [15:0] gen[2];wire [8:0] len[2];
 `define PORTS(k) .clk(clk),.reset(reset),.enable(enable),.SPI_SS(ss),.SPI_SCK(sck),.SPI_MOSI(mosi),.selected(sel[k]),.miso(miso[k]),.sn_address(sn),.sn_data(data[k]),.packet_ready(ready[k]),.packet_length(len[k]),.ack_write(aw),.ack_index(ai),.ack_byte(ab),.ack_publish(ap),.map_progress(progress),.stop(stop),.fault(fault[k]),.tr_retired(retired[k]),.tr_op(op[k]),.tr_gen(gen[k]),.accepting1186(1'b0)
 nes_sink_spi_before1194 old(`PORTS(0));
 nes_sink_spi165 dut(`PORTS(1));
 integer ticks=0,checks=0,committed=0;
 always @(negedge clk)begin
   if(!reset)begin
     if({sel[0],ready[0],len[0],fault[0],retired[0],op[0],gen[0]}!==
        {sel[1],ready[1],len[1],fault[1],retired[1],op[1],gen[1]})$fatal(1,"visible endpoint at %d",ticks);
     if(ready[0] && data[0]!==data[1])$fatal(1,"head data");
     if(sel[0] && miso[0]!==miso[1])$fatal(1,"serial reply at %d byte=%d",ticks,old.byte_count);
     ticks++;
   end
 end
 reg [7:0] rx[0:19];
 function automatic [15:0] c16(input [15:0] crc,input [7:0] b);
   reg [15:0] c;begin c=crc^{b,8'd0};repeat(8)c=(c<<1)^(c[15]?16'h1021:0);return c;end
 endfunction
 function automatic [7:0] c8(input [7:0] crc,input [7:0] b);
   reg [7:0] c;begin c=crc^b;repeat(8)c=(c<<1)^(c[7]?8'h07:0);return c;end
 endfunction
 function automatic [7:0] packet(input integer id,j);
   case(j)
    0:return id%3==0?3:2;
    1,12,13:return 0;
    default:return 17*id+41*j;
   endcase
 endfunction
 function automatic [7:0] receipt(input integer id,j);
   case(j)
    0:return packet(id,0)==3;
    1:return packet(id,0);
    10:return 8'h65;
    11:return 8'h9a;
    default:return packet(id,j);
   endcase
 endfunction
 task automatic spi(input [7:0] tx,output [7:0] outbyte);
   for(int b=7;b>=0;b--)begin mosi=tx[b];#60;sck=1;outbyte[b]=sel[1]?miso[1]:0;#60;sck=0;end
 endtask
 task automatic start_spi;begin #60;ss=0;#60;end endtask
 task automatic end_spi;begin #60;ss=1;#120;end endtask
 task automatic send(input integer id);
   reg [7:0] discard;reg [15:0] crc;
   begin start_spi();spi(8'he1,discard);crc=c16(16'hffff,8'he1);
     for(int j=0;j<16;j++)begin spi(packet(id,j),discard);crc=c16(crc,packet(id,j));end
     spi(crc[15:8],discard);spi(crc[7:0],discard);end_spi();
     if(!ready[1]||fault[1])$fatal(1,"queue admit %d",id);
   end
 endtask
 task automatic status(input integer frozen_id);
   reg [7:0] crc;
   begin
     start_spi();for(int j=0;j<20;j++)spi(j==0?8'he0:0,rx[j]);end_spi();
     crc=0;for(int j=1;j<19;j++)crc=c8(crc,rx[j]);
     if(rx[1]!==8'hf7||rx[19]!==crc)$fatal(1,"E0 wire CRC");
     if(frozen_id>=0)begin
       if(!rx[2][1])$fatal(1,"missing checked ACK");
       for(int j=0;j<12;j++)if(rx[7+j]!==receipt(frozen_id,j))$fatal(1,"frozen byte %d",j);
     end
     checks++;
   end
 endtask
 task automatic write_ack(input integer index,input [7:0] v);
   begin @(negedge clk);ai=index;ab=v;aw=1;@(negedge clk);aw=0;end
 endtask
 task automatic ack(input integer id,damage);
   begin
     for(int j=0;j<12;j++)write_ack(j,receipt(id,j)^(j==damage));
     @(negedge clk);ap=1;@(negedge clk);ap=0;
     repeat(24)@(negedge clk);
     if(damage<0)begin if(fault[1]||dut.retired!==16'(committed+1))$fatal(1,"retire %d",id);committed++;end
     else if(!fault[1]||dut.retired!==committed)$fatal(1,"bad byte admitted %d",damage);
   end
 endtask
 task automatic restart;
   begin @(negedge clk);reset=1;stop=0;committed=0;repeat(8)@(negedge clk);reset=0;repeat(8)@(negedge clk);end
 endtask
 initial begin
   restart();status(-1);
   // Wrap counters and ring slots; run several live ACK publications during one E0.
   old.accepted=16'hfffc;old.retired=16'hfffc;dut.accepted=16'hfffc;dut.retired=16'hfffc;
   committed=65532;send(1);ack(1,-1);send(2);send(3);send(4);
   fork
     status(1);
     begin
       // Same edge as command capture: E0 must preserve the old byte even
       // when the very next receipt starts replacing the live one.
       wait(!old.ss[1] && old.sck[1] && !old.prev_sck && old.bit_count==7 && old.byte_count==0);
       ai=2;ab=8'hd5;aw=1;@(posedge clk);@(negedge clk);aw=0;
       ack(2,-1);ack(3,-1);ack(4,-1);
     end
   join
   status(4);if({rx[3],rx[4],rx[5],rx[6]}!=0)$fatal(1,"wrap");
   // Mask partial writes, including a duplicate address, and re-arm after reset.
   send(5);write_ack(3,8'hf1);write_ack(3,8'hb2);status(-1);
   for(int j=0;j<12;j++)if(rx[7+j]!==0)$fatal(1,"partial ACK exposed");
   stop=1;status(-1);restart();
   for(int j=0;j<12;j++)begin send(j+6);ack(j+6,j);status(-1);restart();end
   send(21);for(int j=0;j<11;j++)write_ack(j,receipt(21,j));
   @(negedge clk);ap=1;@(negedge clk);ap=0;#30;if(!fault[1]||dut.retired!=0)$fatal(1,"partial accepted");
   restart();send(22);ack(22,-1);status(22);
   $display("PASS1194 E0 immutable snapshot, concurrent checked returns, duplicate/partial/corrupt ACK, STOP and wrap: %0d wire CRCs %0d clocks",checks,ticks);$finish;
 end
 initial begin #3000000;$fatal(1,"timeout");end
endmodule

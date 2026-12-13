// SPDX-License-Identifier: MIT
`timescale 1ns/1ps
module input_queue1190_tb;
 reg raw=0,host=0,reset=1,src_valid=0,allow=0;
 always #23.467 raw=!raw;always #6 host=!host;
 reg [95:0] src_data;wire [95:0] dst_data;
 wire src_ready,dst_valid;
 integer host_ticks=0,received=0,full_ticks=0;
 wire dst_ready=allow && host_ticks%13==0;
 nes_native_queue1190 #(.A(4)) dut(.src_clk(raw),.dst_clk(host),.reset(reset),
     .src_valid(src_valid),.src_ready(src_ready),.src_data(src_data),
     .dst_valid(dst_valid),.dst_ready(dst_ready),.dst_data(dst_data));
 reg [95:0] expected[$],item;
 always @(posedge raw)begin
   if(reset)expected.delete();
   else begin
     if(src_valid && src_ready)expected.push_back(src_data);
     if(dut.full)full_ticks++;
   end
 end
 always @(posedge host)begin
   host_ticks<=host_ticks+1;
   if(!reset && dst_valid && dst_ready)begin
     if(expected.size()==0)$fatal(1,"stale queue output");
     item=expected.pop_front();
     if(item!==dst_data)$fatal(1,"queue mismatch %h %h",item,dst_data);
     received++;
   end
 end
 task push(input [95:0] v);
   @(negedge raw);src_data=v;src_valid=1;
   @(posedge raw);while(!src_ready)@(posedge raw);
   @(negedge raw);src_valid=0;
 endtask
 task header(input [15:0] g);
   push({3'd7,g,13'd0,64'h223456789abcdef0});
 endtask
 task flush;
   @(negedge raw);reset=1;repeat(4)@(negedge raw);
   reset=0;repeat(4)@(negedge raw);
 endtask
 initial begin
   flush();allow=0;header(42);
   push({3'd5,16'd42,13'd9,64'hff1234ddffa577aa});
   // Abort during literal serialization with unread data in RAM.
   if(dut.remaining==0)$fatal(1,"missing partial literal");
   flush();allow=1;
   for(int g=65534;g<65538;g++)begin
     header(g);
     for(int i=0;i<64;i++)push({3'd0,g[15:0],i[12:0],i==63,47'd0,16'(i*377+g)});
     for(int i=0;i<16;i++)push({3'd5,g[15:0],i[12:0],32'(g*i),32'(~g+i)});
     push({3'd7,g[15:0],13'd1,64'd82});
     push({3'd7,g[15:0],13'd3,64'd0});
   end
   wait(received==332);repeat(32)@(negedge host);
   if(dst_valid || expected.size() || full_ticks==0)$fatal(1,"coverage");
   $display("PASS1190 full queue, partial literal STOP, wrap, backpressure and exact 332 records");$finish;
 end
 initial begin #2000000;$fatal(1,"timeout");end
endmodule

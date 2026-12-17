// SPDX-License-Identifier: MIT
`timescale 1ns/1ps
module queue1211_tb;
 bit clk,reset,stop1211,src_valid,host_ready;
 bit dst_clk;
 always #5 clk=~clk;
 always #1.278 dst_clk=~dst_clk;
 wire qmem_req,qmem_we,src_ready,host_valid,qmem_fault;
 wire [12:0] qmem_addr;
 wire [7:0] qmem_wdata;
 wire [95:0] host_data;
 reg [95:0] src_data;
 `include "sram1211_model.svh"
 assign hreq=!reset;
 assign hwe=0;
 assign haddr=4095;
 assign hdata=0;
 nes_native_queue1191 dut(.*,.src_clk(clk));
 integer i,received=0;
 function automatic [95:0] token(input integer n);
   token={3'd7,16'd1,n==0?13'd0:n==400?13'd1:13'd5,32'hf8a5482c,n[31:0]};
 endfunction
 always @(posedge dst_clk)if(host_valid && host_ready)begin
   if(host_data!==token(received))$fatal(1,"order %d",received);
   received++;
 end
 initial begin
   reset=1;repeat(4)@(negedge clk);reset=0;
   fork
     begin
       for(i=0;i<=400;i++)begin
         src_valid=1;src_data=token(i);
         do @(posedge clk);while(!src_ready);
         @(negedge clk);src_valid=0;
       end
     end
     begin
       wait(((&dut.writer[11:0]) ? {~dut.writer[12],12'h880} : dut.writer+13'd1)==dut.reader && !dut.qmem_req && dut.in_valid);
       repeat(300)@(negedge clk);
       if(src_ready || !host_valid || qmem_fault)$fatal(1,"full stall");
       host_ready=1;
     end
   join
   wait(received==401);
   repeat(100)@(negedge clk);
   if(qmem_fault || qwrites!=4812 || qreads!=qwrites || !clashes1211)$fatal(1,"count");
   $display("PASS1211 stall 401 records 4812 bytes");$finish;
 end
 initial begin #3000000;$fatal(1,"timeout");end
endmodule

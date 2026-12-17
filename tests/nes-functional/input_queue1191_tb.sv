// SPDX-License-Identifier: MIT
`timescale 1ns/1ps
module input_queue1191_tb;
 reg src_clk=0,dst_clk=0,reset=1,src_valid=0,allow=0,inject=0;
 always #23.467 src_clk=!src_clk;
 always #6 dst_clk=!dst_clk;
 integer ticks=0,received=0,endings=0;
 wire dst_ready=allow && ticks%7!=0;
 wire src_ready,dst_valid,qmem_req,qmem_we,qmem_fault;
 reg [95:0] src_data;
 wire [95:0] dst_data;
 wire [12:0] qmem_addr;
 wire [7:0] qmem_wdata;
 reg [7:0] mem[0:8191];
 wire qmem_done=!reset && qmem_req && ticks%5==4;
 wire [7:0] qmem_rdata=mem[qmem_addr];
 nes_native_queue1191 dut(.*);
 reg [95:0] refq[$],expected;
 always @(posedge src_clk)
   if(reset)refq.delete();
   else if(src_valid && src_ready)refq.push_back(src_data);
 always @(posedge dst_clk)begin
   ticks<=ticks+1;
   if(qmem_done)begin
     if(qmem_addr[11:0]<12'h880)$fatal(1,"checker row overwritten");
     if(qmem_we)mem[qmem_addr]<=qmem_wdata;
   end
   if(!reset && dst_valid && dst_ready)begin
     if(!refq.size())$fatal(1,"spurious output");
     expected=refq.pop_front();
     if(expected!==dst_data && !inject)$fatal(1,"word mismatch %h %h",expected,dst_data);
     received++;
     if(dst_data[95:93]==7 && dst_data[76:64]==1)endings++;
   end
 end
 task push(input [95:0] v);
   @(negedge src_clk);src_data=v;src_valid=1;
   @(posedge src_clk);while(!src_ready)@(posedge src_clk);
   @(negedge src_clk);src_valid=0;
 endtask
 task flush;
   @(negedge src_clk);reset=1;repeat(6)@(negedge src_clk);
   reset=0;repeat(4)@(negedge src_clk);
 endtask
 task header(input [15:0] g);
   push({3'd7,g,13'd0,64'h2234000000000000});
 endtask
 task finish_input(input [15:0] g);
   push({3'd7,g,13'd1,64'd0});
 endtask
 initial begin
   flush();header(65400);push({3'd5,16'd65400,13'd0,64'hdeadbeef12345678});
   wait(qmem_req && qmem_we && dut.position==5);flush();
   if(qmem_fault || dst_valid || refq.size())$fatal(1,"partial record survived STOP");
   fork
     begin
       header(65535);
       for(int i=0;i<1056;i++)push({3'd0,16'hffff,i[12:0],i==1055,47'd0,16'(i*377)});
       for(int i=0;i<128;i++)push({3'd2,16'hffff,i[12:0],32'(i*271),32'(~i)});
       finish_input(65535);
       wait(endings==1);header(0);
       for(int i=0;i<66;i++)push({3'd0,16'd0,i[12:0],i==65,47'd0,16'(~i)});
       finish_input(0);
     end
     begin
       wait(dut.next_writer==dut.reader && src_valid && !src_ready);
       repeat(30)@(negedge dst_clk);
       if(dut.next_writer!=dut.reader)$fatal(1,"full did not hold");
       allow=1;
     end
   join
   wait(endings==2);repeat(6)@(negedge dst_clk);
   if(refq.size()!=0 || received!=1254 || qmem_fault)$fatal(1,"wrap count %d",received);
   flush();allow=0;inject=1;header(22);
   push({3'd0,16'd22,13'd0,1'b1,47'd0,16'h3535});finish_input(22);
   wait(dut.check_pending);@(negedge dst_clk);
   // The header is already at the destination. Damage the stored map byte
   // while all subsequent records are still backpressured.
   mem[13'h88e]^=8'h01;allow=1;
   wait(qmem_fault);repeat(8)@(negedge dst_clk);
   if(qmem_req || dst_valid || endings!=2)$fatal(1,"corrupt END authorized");
   flush();inject=0;header(23);finish_input(23);wait(endings==3);
   $display("PASS1191 input ring full, wrap, partial STOP, corrupt map rejected before END, restart");$finish;
 end
 initial begin #20000000;$fatal(1,"timeout");end
endmodule

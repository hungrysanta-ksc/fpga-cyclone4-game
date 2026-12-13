// SPDX-License-Identifier: MIT
`timescale 1ns/1ps
module snapshot1192_tb;
 reg clk=0,raw_clk=0,reset=1,capture=0,eligible=0,binding=0,ending=0,unsupported=0,bind_take=1;
 reg [15:0] capture_gen=0,binding_gen=0,owner=0,ack_gen=0;
 reg [5:0] capture_groups=0;
 reg [9:0] slot=35;reg [13:0] tag=12256;
 reg owner_known=0,final_ack=0;
 wire valid,rejected,fatal,bind_valid;
 wire [39:0] bind_word;wire [15:0] generation;wire [5:0] groups;
 always #6 clk=!clk;
 initial begin if($test$plusargs("SHIFT"))#8;forever #23 raw_clk=!raw_clk;end
 nes_snapshot1192 dut(.*);
 task cold;
   reset=1;owner_known=0;capture=0;ending=0;binding=0;bind_take=1;final_ack=0;
   repeat(5)@(negedge raw_clk);reset=0;wait(dut.source_ready);
   if(valid||fatal||rejected)$fatal(1,"stale after reset");
 endtask
 task drain;repeat(16)@(negedge raw_clk); endtask
 task sample(input [15:0] g,input bit ok,input [5:0] n);
   @(negedge raw_clk);capture=1;capture_gen=g;eligible=ok;capture_groups=n;
   @(negedge raw_clk);capture=0;drain();
 endtask
 task endplan(input [15:0] g);
   wait(dut.source_ready);@(negedge raw_clk);ending=1;binding_gen=g;
   @(negedge raw_clk);ending=0;drain();
 endtask
 task retire(input [15:0] g);
   @(negedge clk);final_ack=1;ack_gen=g;@(negedge clk);final_ack=0;#1;
 endtask
 task check(input [15:0] g,input [5:0] n);
   #1;if(!valid||rejected||fatal||generation!==g||groups!==n)$fatal(1,"wrong snapshot %h %d",g,n);
 endtask
 initial begin
   cold();
   // Capture concurrent with a stalled normal binding; its data survives CDC.
   @(negedge raw_clk);bind_take=0;binding=1;binding_gen=16'hfffe;capture=1;
   capture_gen=16'hfffe;eligible=1;capture_groups=13;
   @(negedge raw_clk);binding=0;capture=0;capture_gen=8;eligible=0;capture_groups=1;
   wait(bind_valid);repeat(5)@(negedge clk);
   if(bind_word!=={16'hfffe,slot,tag}||valid||fatal)$fatal(1,"normal binding modified");
   bind_take=1;drain();if(valid||fatal)$fatal(1,"capture published without END");
   endplan(16'hfffe);check(16'hfffe,13);
   // Successor first/last in both orders. Its metadata must not replace old group count.
   endplan(16'hffff);check(16'hfffe,13);
   sample(16'hffff,1,19);check(16'hfffe,13);
   owner_known=1;owner=16'hffff;check(16'hffff,19);
   owner=16'hfffe;retire(16'hfffc);check(16'hfffe,13);
   retire(16'hfffe);owner_known=0;check(16'hffff,19);
   sample(0,1,7);endplan(0);check(16'hffff,19);
   retire(16'hffff);check(0,7);
   // Same-bank generation two ahead while zero's ACK is pending.
   sample(2,1,7);if(valid||!rejected||!fatal)$fatal(1,"lost g+2 overwrite");
   // The same-clock final ACK frees exactly its old slot for a new notice.
   cold();sample(12,1,4);endplan(12);sample(13,1,5);endplan(13);
   fork
     sample(14,1,6);
     begin
       wait(dut.notice_valid&&dut.word[40]&&dut.word[39:24]==14);
       @(negedge clk);ack_gen=12;final_ack=1;@(negedge clk);final_ack=0;
     end
   join
   check(13,5);endplan(14);retire(13);check(14,6);
   // Two new captures with a blocked mailbox must request full reconstruction.
   cold();@(negedge raw_clk);binding=1;binding_gen=20;bind_take=0;
   @(negedge raw_clk);binding=0;wait(bind_valid);
   sample(20,1,5);sample(21,1,6);
   if(!fatal||valid)$fatal(1,"notice overflow accepted");
   // A successor capture proves the missing older capture cannot still arrive.
   cold();endplan(21);owner_known=1;owner=21;sample(22,1,4);
   if(valid||!rejected||fatal)$fatal(1,"missing original capture");
   cold();sample(21,1,4);owner_known=1;owner=21;endplan(22);
   if(valid||!rejected||fatal)$fatal(1,"missing original END");
   cold();sample(9,0,5);endplan(9);
   if(valid||!rejected||fatal)$fatal(1,"ineligible capture");
   cold();sample(9,1,0);endplan(9);if(valid||!rejected)$fatal(1,"empty group count");
   cold();sample(9,1,33);endplan(9);if(valid||!rejected)$fatal(1,"oversize group count");
   cold();sample(9,1,4);endplan(9);owner_known=1;owner=7;
   #1;if(valid||!rejected)$fatal(1,"wrong owner generation");
   owner_known=0;retire(9);endplan(9);if(valid||!fatal)$fatal(1,"stale END after retirement");
   cold();endplan(21);sample(21,1,4);check(21,4);
   bind_take=0;@(negedge raw_clk);binding=1;binding_gen=21;
   @(negedge raw_clk);binding=0;wait(bind_valid);cold();
   sample(22,1,3);endplan(22);check(22,3);
   $display("PASS1192 snapshots CDC backpressure, END/capture orders, generation, eligibility, groups, g+2, wrap, STOP/cold");
   $finish;
 end
 initial begin #1000000;$fatal(1,"snapshot timeout");end
endmodule

// SPDX-License-Identifier: MIT
`timescale 1ns/1ps
module map_bus1183_tb;
 reg clk=0, reset=1, stop=0, active=1, retired=0;
 reg [15:0] gen=0;
 reg [7:0] op=0, data=0;
 reg [23:0] addr=0;
 reg rd=1,wr=1;
 wire oe,dir,ack;
 wire [7:0] out;
 reg [31:0] sample;
 always #6 clk=~clk;
 always @(posedge clk) sample<={addr,data};
 nes_sink_bus165 dut(.clk(clk),.reset(reset),.stop(stop),.fault(1'b0),.active(active),
   .retired1183(retired),.op1183(op),.gen1183(gen),.address(addr),.sampled_bus(sample),
   .menu_status(8'd0),.packet_ready(1'b0),.packet_length(9'd0),.packet_data(8'd0),
   .read_n(rd),.write_n(wr),.romsel_n(1'b1),.data_in(data),.data_out(out),.oe_n(oe),
   .dir(dir),.ack_publish(ack));
 always @(posedge clk) if(ack) $fatal(1,"unexpected packet ACK");
 task tick; @(negedge clk); endtask
 task retire(input integer g,input integer o);
  gen=g;op=o;retired=1;tick;retired=0;tick;
 endtask
 task write8(input integer a,input integer v);
  addr=a;data=v;repeat(4)tick;wr=0;#1;
  if(dir!==0 || oe!==0)$fatal(1,"write direction");
  repeat(6)tick;wr=1;repeat(5)tick;
 endtask
 task status(input integer v);
  addr='h606d;rd=0;#1;
  if(oe!==0 || dir!==1 || out!==v[7:0])$fatal(1,"status %d expected %d",out,v);
  repeat(4)tick;rd=1;repeat(5)tick;
 endtask
 task stream(input integer a,input integer n,input integer corrupt);
  for(integer i=0;i<n;i++)write8(a+i,(i*61+(i>>8))^(i==corrupt));
 endtask
 task prior;
  retire(905,3);retire(906,3);retire(907,1);
 endtask
 task startload;
  write8('h606c,0);write8('h606c,'h22);stream('h406800,1536,-1);
  write8('h606c,'h11);write8('h606c,'h12);
 endtask
 integer fd,kind,a,v,reads,frames;
 string tracefile;
 initial begin
  repeat(5)tick;reset=0;tick;
  if($value$plusargs("TRACE=%s",tracefile))begin
   fd=$fopen(tracefile,"r");if(!fd)$fatal(1,"trace missing");
   frames=0;reads=0;
   while($fscanf(fd,"%d %d %d",kind,a,v)==3)case(kind)
    0:write8(a,v);
    1:begin status(v);reads++;end
    2:begin retire(a,v);if(v==3)frames++;end
    3:begin stop=1;tick;stop=0;tick;end
    default:$fatal(1,"unknown bus event");
   endcase
   if(frames!=71 || reads<14)$fatal(1,"incomplete trace");
   $display("PASS BOARD TRACE finals=%0d status_reads=%0d",frames,reads);$finish;
  end
  write8('h606c,'h22);status(2);prior;
  startload;stream('h407000,1536,-1);status(3);
  write8('h606c,1);stream('h406000,1536,-1);status(1);
  retire(907,3);status(2);
  prior;startload;stream('h407000,1536,1535);status(2);
  startload;stream('h407000,1536,-1);write8('h606c,1);stream('h406000,1536,1535);status(2);
  startload;stream('h407000,1536,-1);write8('h606c,1);write8('h406001,0);status(2);
  startload;stream('h407000,611,-1);stop=1;tick;status(2);stop=0;tick;status(2);
  prior;startload;stream('h407000,1536,-1);status(3);
  $display("PASS board address, direction, history, two comparisons, last-byte corruption, order, STOP and rearm");$finish;
 end
endmodule

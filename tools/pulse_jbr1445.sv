// SPDX-License-Identifier: MIT
// MMC5 pulse channels in length-hold, direct-volume mode. No PCM or envelope
// unit. Capture oscillator positions alongside the mapper in reserved word 36.
module pulse_jbr1445(input wire clk,reset,step,half,wr,hi,lo,ctl,ena,bit_en,
 input wire [7:0] data,input wire load,input wire [31:0] state_in,
 output wire [31:0] state_out,output wire [3:0] level, output reg playing);
 reg [1:0] duty;
 reg [3:0] volume;
 reg [10:0] period,timer;
 reg [2:0] phase;
 assign state_out={playing,duty,volume,period,timer,phase};
 wire on=duty==0 ? phase==1 :
         duty==1 ? (phase==1 || phase==2) :
         duty==2 ? (phase>=1 && phase<=4) : (phase!=1 && phase!=2);
 assign level=playing && on ? volume : 4'd0;
 always @(posedge clk)begin
   if(reset) {playing,duty,volume,period,timer,phase}<=0;
   else if(load){playing,duty,volume,period,timer,phase}<=state_in;
   else if(step)begin
     if(half)begin
       if(!timer)begin timer<=period;phase<=phase+1'b1;end
       else timer<=timer-1'b1;
     end
     if(wr && ctl){duty,volume}<={data[7:6],data[3:0]};
     if(wr && lo)period[7:0]<=data;
     if(wr && hi)begin period[10:8]<=data[2:0];phase<=0;playing<=bit_en;end
     if(wr && ena && !bit_en)playing<=0;
   end
 end
endmodule

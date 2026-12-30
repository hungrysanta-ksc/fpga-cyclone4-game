// SPDX-License-Identifier: MIT
// Expansion unit. Connect data_read only when the CPU read is valid.
module mmc5_audio1442(input wire clk,ce,reset,wr,rd,
 input wire [15:0] addr,input wire [7:0] value,data_read,
 input wire [15:0] inverted, output wire [15:0] mixed,
 output wire irq,selected,output wire [7:0] q);
 function automatic [7:0] duration(input [4:0] k);
   case(k)
    0:duration=10;1:duration=254;2:duration=20;3:duration=2;
    4:duration=40;5:duration=4;6:duration=80;7:duration=6;
    8:duration=160;9:duration=8;10:duration=60;11:duration=10;
    12:duration=14;13:duration=12;14:duration=26;15:duration=14;
    16:duration=12;17:duration=16;18:duration=24;19:duration=18;
    20:duration=48;21:duration=20;22:duration=96;23:duration=22;
    24:duration=192;25:duration=24;26:duration=72;27:duration=26;
    28:duration=16;29:duration=28;30:duration=32;31:duration=30;
   endcase
 endfunction
 reg [12:0] divider;
 reg [7:0] pcm;
 reg read_mode,irq_en,pending,half;
 wire [1:0] playing;
 wire [3:0] level[0:1];
 assign selected=addr==16'h5015 || addr==16'h5010;
 assign irq=irq_en && pending;
 assign q=addr==16'h5010 ? {pending,6'd0,read_mode} : {6'd0,playing};
 wire pcm_read=rd && addr[15:14]==2 && read_mode;
 always @(posedge clk)begin
   if(reset)begin
     divider<=0;half<=0;pcm<=0;read_mode<=0;irq_en<=0;pending<=0;
   end else if(ce)begin
     half<=!half;
     divider<=divider==7456?0:divider+1'b1;
     if(wr && addr==16'h5010)begin read_mode<=value[0];irq_en<=value[7];end
     if(rd && addr==16'h5010)pending<=0;
     if(wr && addr==16'h5011 && !read_mode && value!=0)pcm<=value;
     if(pcm_read)begin
       if(data_read!=0)pcm<=data_read;
       else if(irq_en)pending<=1;
     end
   end
 end
 genvar i;
 generate for(i=0;i<2;i=i+1)begin: pulses
   reg [7:0] ctrl,length;
   reg [10:0] period,timer;
   reg [2:0] phase;
   reg [3:0] decay,env;
   reg restart,enabled;
   assign playing[i]=length!=0;
   wire on=ctrl[7:6]==0 ? phase==1 :
           ctrl[7:6]==1 ? (phase==1 || phase==2) :
           ctrl[7:6]==2 ? (phase>=1 && phase<=4) : (phase!=1 && phase!=2);
   assign level[i]=(playing[i] && on) ? (ctrl[4]?ctrl[3:0]:decay) : 0;
   always @(posedge clk)begin
     if(reset)begin
       ctrl<=0;length<=0;period<=0;timer<=0;phase<=0;
       restart<=0;enabled<=0;decay<=0;env<=0;
     end else if(ce)begin
       if(half)begin
         if(!timer)begin timer<=period;phase<=phase+1'b1;end
         else timer<=timer-1'b1;
       end
       if(divider==7456)begin
         if(!ctrl[5] && length!=0)length<=length-1'b1;
         if(restart)begin decay<=15;env<=ctrl[3:0];restart<=0;end
         else if(env!=0)env<=env-1'b1;
         else begin
           env<=ctrl[3:0];
           if(decay!=0 || ctrl[5])decay<=decay-1'b1;
         end
       end
       if(wr && addr==16'h5015)begin
         enabled<=value[i];
         if(!value[i])length<=0;
       end
       if(wr && addr[15:2]==14'h1400+i)case(addr[1:0])
         0:ctrl<=value;
         2:period[7:0]<=value;
         3:begin
           period[10:8]<=value[2:0];phase<=0;restart<=1;
           if(enabled)length<=duration(value[7:3]);
         end
         default:;
       endcase
     end
   end
 end endgenerate
 // Reversed expansion polarity. Reserve 1/2 scale for the APU.
 wire [4:0] sum=level[0]+level[1];
 assign mixed={1'b0,inverted[15:1]}+{2'b0,sum,9'd0}+{2'b0,pcm,6'd0};
endmodule

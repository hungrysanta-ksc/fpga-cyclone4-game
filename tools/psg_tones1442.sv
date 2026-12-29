// SPDX-License-Identifier: MIT
// Area probe for 5B cartridges using just three fixed-volume tone channels.
// One shared comparator, incrementer and DAC table. Noise/envelope not routed.
module psg_tones1442(input wire clk,reset,ce,wr,input wire [15:0] addr,
 input wire [7:0] value,input wire [15:0] inverted,output wire [15:0] mixed);
 reg [3:0] sel,tick;
 wire [1:0] voice=tick[3:2];
 reg [2:0] disable_tone;
 (* ramstyle="M9K" *) reg [7:0] lo[0:3];
 (* ramstyle="M9K" *) reg [3:0] hi[0:3],vol[0:3];
 (* ramstyle="M9K" *) reg [12:0] phase[0:3];
 reg [7:0] l;
 reg [3:0] h,v;
 reg [12:0] counter;
 reg [8:0] total,output_level;
 reg [2:0] armed;
 wire strobe=ce && wr && addr[15:13]==7;
 wire flip=counter[11:0]+13'd1>={h,l};
 wire polarity=counter[12]^flip;
 wire [3:0] index=armed[voice] && (polarity || disable_tone[voice]) ? v : 0;
 (* romstyle="M9K" *) reg [6:0] lut[0:15];
 reg [6:0] dac;
 initial begin
  lut[0]=0;lut[1]=1;lut[2]=1;lut[3]=2;lut[4]=3;lut[5]=4;lut[6]=6;lut[7]=8;
  lut[8]=11;lut[9]=16;lut[10]=23;lut[11]=32;lut[12]=45;lut[13]=64;lut[14]=90;lut[15]=127;
 end
 always @(posedge clk)begin
   l<=lo[voice];h<=hi[voice];v<=vol[voice];counter<=phase[voice];dac<=lut[index];
   if(strobe && sel<6 && !sel[0])lo[sel[2:1]]<=value;
   if(strobe && sel<6 && sel[0])hi[sel[2:1]]<=value[3:0];
   if(strobe && sel>=8 && sel<11)vol[sel[1:0]]<=value[3:0];
   if(reset || (ce && tick[1:0]==3))
     phase[voice]<=reset || !armed[voice] ? 13'd0 :
                      {polarity,flip ? 12'd0 : counter[11:0]+1'b1};
   if(reset)begin
     sel<=0;tick<=0;total<=0;output_level<=0;armed<=0;disable_tone<=7;
   end else if(ce)begin
     if(wr && addr[15:13]==6)sel<=value[3:0];
     if(strobe && sel==7)disable_tone<=value[2:0];
     if(strobe && sel>=8 && sel<11)armed[sel[1:0]]<=1;
     tick<=tick+1'b1;
     if(tick==12)begin output_level<=total;total<=0;end
     else if(tick[1:0]==3 && tick!=15)total<=total+dac;
   end
 end
 assign mixed={1'b0,inverted[15:1]}+{1'b0,~output_level,6'd0};
endmodule

// SPDX-License-Identifier: MIT
// Three fixed-level Sunsoft 5B square channels. M2/16 per tone toggle.
// Channel RAM indexed by paused save words 36,37,38. Allow one settled M9K read
// before serialising the first byte. No noise or envelope in this variant.
module gim1445_tones(input wire clk,reset,ce,wr,input wire [15:0] addr,
 input wire [7:0] value,input wire [15:0] inverted,output wire [15:0] mixed,
 input wire [9:0] ss_addr,input wire ss_we,input wire [63:0] ss_data,
 output wire [63:0] ss_q);
 reg [3:0] sel,tick;
 reg [2:0] disable_tone;
 reg [1:0] clear;
 wire saving=ss_addr[9:2]==9;
 wire restoring=saving && ss_we && ss_addr[1:0]!=3;
 wire [1:0] voice=saving ? ss_addr[1:0] : tick[3:2];
 (* ramstyle="M9K" *) reg [7:0] lo[0:3];
 (* ramstyle="M9K" *) reg [3:0] hi[0:3],vol[0:3];
 (* ramstyle="M9K" *) reg [12:0] phase[0:3];
 reg [7:0] l;
 reg [3:0] h,v;
 reg [12:0] counter;
 reg [8:0] total,output_level;
 wire strobe=ce && wr && addr[15:13]==7;
 wire [12:0] plus={1'b0,counter[11:0]}+13'd1;
 wire flip=plus>={h,l};
 wire polarity=counter[12]^flip;
 wire [3:0] index=(polarity || disable_tone[voice]) ? v : 0;
 (* romstyle="M9K" *) reg [6:0] lut[0:15];
 reg [6:0] dac;
 initial begin
  lut[0]=0;lut[1]=1;lut[2]=1;lut[3]=2;lut[4]=3;lut[5]=4;lut[6]=6;lut[7]=8;
  lut[8]=11;lut[9]=16;lut[10]=23;lut[11]=32;lut[12]=45;lut[13]=64;lut[14]=90;lut[15]=127;
 end
 assign ss_q={6'd0,disable_tone,sel,tick,output_level,total,counter,v,h,l};
 wire init=clear!=3;
 wire [1:0] wchan=init ? clear : restoring ? voice : sel[2:1];
 wire [1:0] wvol=init ? clear : restoring ? voice : sel[1:0];
 always @(posedge clk)begin
   l<=lo[voice];h<=hi[voice];v<=vol[voice];counter<=phase[voice];dac<=lut[index];
   if(init || restoring || (strobe && sel<6 && !sel[0]))
      lo[wchan]<=init ? 0 : restoring ? ss_data[7:0] : value;
   if(init || restoring || (strobe && sel<6 && sel[0]))
      hi[wchan]<=init ? 0 : restoring ? ss_data[11:8] : value[3:0];
   if(init || restoring || (strobe && sel>=8 && sel<11))
      vol[wvol]<=init ? 0 : restoring ? ss_data[15:12] : value[3:0];
   if(init || restoring || (ce && tick[1:0]==3 && tick!=15))
      phase[init ? clear : voice]<=init ? 0 : restoring ? ss_data[28:16] :
                            {polarity,flip ? 12'd0 : plus[11:0]};
   if(reset)begin
     clear<=0;sel<=0;tick<=0;total<=0;output_level<=0;disable_tone<=7;
   end else if(init)clear<=clear+1'b1;
   else if(restoring)begin
     {disable_tone,sel,tick,output_level,total}<=ss_data[57:29];
   end else if(ce)begin
     if(wr && addr[15:13]==6)sel<=value[3:0];
     if(strobe && sel==7)disable_tone<=value[2:0];
     tick<=tick+1'b1;
     if(tick==12)begin output_level<=total;total<=0;end
     else if(tick[1:0]==3 && tick!=15)total<=total+dac;
   end
 end
 assign mixed={1'b0,inverted[15:1]}+{1'b0,~output_level,6'd0};
endmodule

// SPDX-License-Identifier: MIT
// Clocked by the cartridge M2 enable. One period counter per voice;
// tone, noise and envelope run independently of the mixer mask.
module sunsoft5b1442(input wire clk,reset,ce,wr,input wire [15:0] addr,
 input wire [7:0] value,input wire [15:0] inverted,output wire [15:0] mixed);
 reg [3:0] index,divider;
 reg [11:0] period[0:2],timer[0:2];
 reg [4:0] volume[0:2];
 reg [2:0] tone;
 reg [5:0] mask;
 reg [4:0] noise_period,noise_timer;
 reg [16:0] lfsr;
 reg [15:0] env_period,env_timer;
 reg [3:0] shape;
 reg [4:0] level;
 reg up,halt;
 wire tone_clock=&divider;
 wire env_clock=&divider;
 wire select_write=wr && addr[15:13]==6;
 wire data_write=wr && addr[15:13]==7;
 always @(posedge clk)begin
   if(reset)begin
     divider<=0;index<=0;tone<=0;mask<=63;
     noise_period<=0;noise_timer<=0;lfsr<=17'd1;
     env_period<=0;env_timer<=0;shape<=0;level<=0;halt<=1;up<=0;
     for(int i=0;i<3;i++)begin period[i]<=0;timer[i]<=0;volume[i]<=0;end
   end else if(ce)begin
     divider<=divider+1'b1;
     if(select_write)index<=value[3:0];
     if(tone_clock)begin
       for(int i=0;i<3;i++)begin
         if(timer[i]+13'd1>=period[i])begin timer[i]<=0;tone[i]<=!tone[i];end
         else timer[i]<=timer[i]+1'b1;
       end
       if(noise_timer+6'd1>=noise_period)begin
         lfsr<={lfsr[0]^lfsr[3],lfsr[16:1]};noise_timer<=0;
       end else noise_timer<=noise_timer+1'b1;
     end
     if(env_clock && !halt)begin
       if(env_timer+17'd1>=env_period)begin
         env_timer<=0;
         if((up && &level)||(!up && !level))begin
           if(!shape[3])begin halt<=1;level<=0;end
           else if(shape[0])begin halt<=1;if(shape[1])level<=~level;end
           else if(shape[1])up<=!up;
           else level<=~level;
         end else level<=up ? level+1'b1 : level-1'b1;
       end else env_timer<=env_timer+1'b1;
     end
     if(data_write)case(index)
       0,2,4:period[index[2:1]][7:0]<=value;
       1,3,5:period[index[2:1]][11:8]<=value[3:0];
       6:noise_period<=value[4:0];
       7:mask<=value[5:0];
       8,9,10:volume[index[1:0]]<=value[4:0];
       11:env_period[7:0]<=value;
       12:env_period[15:8]<=value;
       13:begin
         shape<=value[3:0];up<=value[2];halt<=0;
         level<=value[2]?0:31;env_timer<=0;
       end
       default:;
     endcase
   end
 end
 // A 1.5 dB step. Static 4-bit settings address odd levels.
 function automatic [7:0] amplitude(input [4:0] n);
   case(n)
     0,1:amplitude=0;
     2,3:amplitude=2;
     4,5:amplitude=3;
     6,7:amplitude=4;
     8:amplitude=5;9:amplitude=6;10:amplitude=7;11:amplitude=8;
     12:amplitude=10;13:amplitude=11;14:amplitude=14;15:amplitude=16;
     16:amplitude=19;17:amplitude=23;18:amplitude=27;19:amplitude=32;
     20:amplitude=38;21:amplitude=45;22:amplitude=54;23:amplitude=64;
     24:amplitude=76;25:amplitude=90;26:amplitude=108;27:amplitude=128;
     28:amplitude=152;29:amplitude=181;30:amplitude=215;31:amplitude=255;
   endcase
 endfunction
 wire [7:0] voice[0:2];
 genvar i; generate for(i=0;i<3;i=i+1)begin: voices
   wire gate=(mask[i]||tone[i]) && (mask[i+3]||lfsr[0]);
   assign voice[i]=gate?amplitude(volume[i][4]?level:{volume[i][3:0],1'b1}):0;
 end endgenerate
 wire [9:0] sum=voice[0]+voice[1]+voice[2];
 assign mixed={1'b0,inverted[15:1]}+{1'b0,~sum,5'd0};
endmodule

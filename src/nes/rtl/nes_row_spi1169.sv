// SPDX-License-Identifier: MIT
// Diagnostic SPI endpoint. rise is a one-clock sample enable in the collector
// clock domain. The existing synchronous read ports supply all payload bytes.
// Commands: ordinal, generation high, generation low, dummy/status, LE data.
module nes_row_spi1169(
 input wire clk, reset, start, stop, fault, selected, rise, mosi,
 input wire [15:0] generation,
 input wire commit, changed, copied, obj_write,
 input wire [7:0] y, count, obj_slot,
 input wire [5:0] groups,
 input wire [14:0] map_q, raster_v,
 input wire [63:0] object_q,
 output wire [10:0] address,
 output wire miso, output reg invalid,
 output reg [5:0] retired
);
 reg [7:0] first_y[0:23];
 reg [5:0] ready, issued, front_after, tail_after;
 reg [7:0] front, tail;
 reg [1:0] obj;
 reg [7:0] pos;
 reg [2:0] n;
 reg [23:0] header;
 reg accepted, live;
 wire prefix=obj==0 && front!=0 && issued==front_after;
 wire suffix=obj==1 && tail>front && issued==tail_after;
 wire sprite=prefix || suffix;
 wire [7:0] base=suffix?front:0;
 wire [7:0] size=sprite?((suffix?tail-front:front)<<3):66;
 wire [7:0] offset=pos-4;
 wire [10:0] cell_index={issued,5'b0}+issued+offset[7:1];
 wire readable=live && !invalid && !stop && !fault && !reset && !start;
 wire available=sprite || (issued<24 && issued<ready);
 assign address=!selected || !readable || !available ? 0 :
                pos<4 ? (sprite?0:{3'd0,first_y[issued]}) :
                sprite ? base+offset[7:3] : cell_index;
 wire [15:0] word_q={1'b0,map_q};
 wire [7:0] reply=pos==3 ? {1'b1,sprite,sprite?6'd0:{raster_v[10],raster_v[4:0]}} :
                  sprite ? object_q[offset[2:0]*8+:8] : word_q[offset[0]*8+:8];
 assign miso=readable && selected && accepted && pos>=3 && reply[7-n];
 always @(posedge clk)begin
  if(reset || stop || start)begin
   live<=start && !reset && !stop;
   retired<=0;ready<=0;issued<=0;front<=0;tail<=0;obj<=0;
   invalid<=0;accepted<=0;pos<=0;n<=0;header<=0;
   front_after<=0;tail_after<=0;
  end else if(live)begin
   if(fault || (obj_write && (tail!=0 || obj_slot<front)))invalid<=1;
   if(commit && changed && groups<24)first_y[groups]<=y;
   if(copied && ready<24)ready<=ready+1'b1;
   // These cuts match the guarded 1168 kernel. Refuse an oversized packet.
   if(commit && y==137)begin
    front<=count;front_after<=groups+changed;
    if(count==0 || count>31)invalid<=1;
   end
   if(commit && y==169)begin
    tail<=count;tail_after<=groups+changed;
    if(count<=front || count-front>31)invalid<=1;
   end
   if(!selected)begin
    if(accepted && (pos!=size+4 || n!=0))invalid<=1;
    else if(accepted && readable)begin
     retired<=retired+1'b1;
     if(sprite)obj<=obj+1'b1;
     else issued<=issued+1'b1;
    end
    accepted<=0;pos<=0;n<=0;
   end else if(rise && readable)begin
    if(pos<3)header<={header[22:0],mosi};
    if(pos==2 && n==7)
     accepted<=available && {header[22:0],mosi}=={2'b0,retired,generation};
    if(accepted && pos>=size+4)invalid<=1;
    n<=n+1'b1;
    if(n==7)pos<=pos+1'b1;
   end
  end
 end
endmodule

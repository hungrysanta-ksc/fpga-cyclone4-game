// SPDX-License-Identifier: MIT
// Avoid indefinitely sampling one half of a two-frame sprite blink.
// Observe even the PPU frames missed while the collector is busy.  Count
// selected sprite slots at 16-line intervals, before any sprite merging.
// This 4-bit signature is only a scheduling hint. A collision cannot change
// live OAM, the accepted picture, the SPI payload or the generation number.
module nes_sprite_phase1425(
 input wire clk,reset,ppu_ce,fetch,started,
 input wire [8:0] scanline,dot,
 output wire admit
);
 reg [3:0] count,prior;
 reg different,opposite;
 reg [2:0] same;
 wire [3:0] delta=count-prior;
 wire opportunity=scanline==7 && dot==257;
 // Hold only the start strobe, never an in-progress PPU event. If the
 // parity of adjacent accepted frames naturally changes, do nothing.
 assign admit=ppu_ce && !(opportunity && !opposite && (&same) && different);
 always @(posedge clk)begin
  if(reset)begin
   count<=0;prior<=0;different<=0;opposite<=0;same<=0;
  end else if(ppu_ce)begin
   if(scanline==0 && dot==1)begin
    prior<=count;count<=0;
    // Distances 5..8 around the modulo-16 ring, in either direction.
    different<=delta>=5 && delta<=11;
   end else if(fetch && scanline<231 && scanline[3:0]==7)count<=count+1'b1;
   if(opportunity)begin
    opposite<=started || !opposite;
    // Busy at the parity boundary may last more than two fields.
    // Saturate until the opposite field actually starts or the
    // difference disappears. The next field is always eligible.
    if(!different || (opposite && started))same<=0;
    else if(started)same<=same+1'b1;
   end
  end
 end
endmodule

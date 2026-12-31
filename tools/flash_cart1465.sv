// SPDX-License-Identifier: MIT
// Observe every start opportunity, including frames the host cannot take.
// A confirmed alternating pair may defer a duplicate by one source frame.
// Never hold the PPU, touch a live lease, or manufacture a visible picture.
 reg off1465,edge1465,pair1465,last1465,whole1465;
 wire blank1465=!(|native_display_mask[4:3]);
 wire different1465=blank1465!=off1465;
 wire defer1465=whole1465 && pair1465 && different1465 && blank1465==last1465;
 always @(posedge clk)begin
  if(reset)begin
   off1465<=0;edge1465<=0;pair1465<=0;last1465<=0;whole1465<=0;
  end else if(tap_ce)begin
   if(scanline==7 && cycle==257)begin
    off1465<=blank1465;
    whole1465<=1;
    edge1465<=whole1465 && different1465;
    pair1465<=whole1465 && different1465 && edge1465;
    if(capture_begin611)last1465<=blank1465;
   end else if(scanline>=8 && scanline<232 && different1465)whole1465<=0;
  end
 end

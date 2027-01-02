// SPDX-License-Identifier: MIT
// Observe the original PPU even on frames skipped by the transport.
// Only rephase repeated frame-alternating grayscale. A stable mask
// immediately follows the PPU. No CPU register or palette RAM is changed.
 reg prev1464,edge1464,pair1464,last1464,flip1464;
 wire gray1464=native_display_mask[0];
 wire change1464=gray1464!=prev1464;
 wire alternate1464=change1464 && edge1464 && pair1464;
 wire chosen1464=alternate1464 ? !last1464 : gray1464;
 always @(posedge clk)begin
  if(reset)begin
   prev1464<=0;edge1464<=0;pair1464<=0;last1464<=0;flip1464<=0;
  end else if(tap_ce)begin
   if(scanline==7 && cycle==257)begin
    prev1464<=gray1464;
    edge1464<=change1464 && native_display_mask[3];
    pair1464<=edge1464 && change1464;
    if(capture_begin611)begin
     last1464<=chosen1464;
     flip1464<=chosen1464!=gray1464;
    end else flip1464<=0;
   end else if(change1464)begin
    flip1464<=0;
    if(scanline>=8 && scanline<232)edge1464<=0;
   end
  end
 end
 wire [7:0] mask1464={native_display_mask[7:1],gray1464^(flip1464 && !change1464)};

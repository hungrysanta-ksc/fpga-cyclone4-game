// SPDX-License-Identifier: MIT
// Included in the shared port test. Count preparation from the same
// acceptance edge. Do not count waiting for the slower D0 client.
 integer cycle13=0,new_at=-1,old_at=-1,raw_blocks=0,packed_blocks=0,best=0,worst=0;
 always @(negedge dst_clk)begin
   cycle13++;
   if(reset || !spi.available)new_at=-1;
   else if(new_at<0)new_at=cycle13;
   if(reset || !old.available)old_at=-1;
   else if(old_at<0)old_at=cycle13;
 end
 task check_block;
  integer j,d;
  begin
    @(posedge dst_clk);
    if(new_at<0 || old_at<0)$fatal(1,"missing ready");
    if(spi.public_size!==old.public_size || spi.public_crc!==old.public_crc ||
       spi.compact!==old.compact || $isunknown({spi.public_size,spi.public_crc}))
       $fatal(1,"block %d size %d/%d CRC %h/%h",blocks,spi.public_size,
              old.public_size,spi.public_crc,old.public_crc);
    for(j=0;j<spi.public_size;j++)
      if(spi.buffer[j]!==old.buffer[j] || $isunknown(spi.buffer[j]))
        $fatal(1,"block %d byte %d differs",blocks,j);
    if(spi.cells!=0)begin
      if(spi.compact)packed_blocks++;
      else raw_blocks++;
      d=new_at-old_at;
      if(d<best)best=d;
      if(d>worst)worst=d;
      $display("CELL1213 %d %d %d %d %d",spi.cell_base,spi.cells,spi.compact,spi.public_size,d);
    end
  end
 endtask
 task series(input integer count,input bit repeats);
   integer j;
   reg [15:0] tag;
   begin
     restart();
     push({3'd7,16'h51a6,13'd0,64'h2237000000000000});
     for(j=0;j<count;j++)begin
       tag=repeats ? 16'h2546 : (16'h2100 + j);
       push({3'd0,16'h51a6,j[12:0],j==count-1,47'd0,tag});
       if(j==count-1 || (j>=79 && (j-79)%84==0))drain();
     end
     if(spi.cell_base!==count[12:0] || popped!=pushed)$fatal(1,"base %d",count);
   end
 endtask
 task extra_frames;
   begin
     // Partial groups, exact limits, multi-block, base >255 and >1023.
     series(1,0);series(2,0);series(3,0);series(4,0);
     series(79,0);series(80,0);series(81,0);series(164,0);
     series(165,1);series(1056,1);series(1056,0);
     // Non-empty partial map is scrapped by ABORT.
     restart();header();
     push({3'd0,G,13'd0,1'b0,47'd0,16'h245a});
     push({3'd7,G,13'd2,64'd4});drain();
     if(spi.cell_base || spi.cells)$fatal(1,"aborted map advanced");
   end
 endtask

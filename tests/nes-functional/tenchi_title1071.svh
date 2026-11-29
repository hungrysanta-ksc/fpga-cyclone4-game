// Independent dot-by-dot PPU output for the scanlines captured as raw pixels.
reg settled1071=0;
reg [5:0] reference1071[0:57343];
integer raw_checked1071=0;
always @(posedge clk)begin
 settled1071<=ce;
 if(measuring1060 && settled1071 && line_no>=8 && line_no<232 && dot>=2 && dot<=257)
   reference1071[(line_no-8)*256+dot-2]=color;
 if(measuring1060 && captured && valid_capture && $countones(colors)>1)begin
   int slot;
   for(int y=0;y<224;y++)if(collector.raster.rows[y][49])begin
     slot=collector.raster.rows[y][52:50];
     for(int x=0;x<256;x++)
       if(collector.pixels.rows.pixels[slot*256+x]!==reference1071[y*256+x])
         $fatal(1,"split row pixel mismatch field=%d y=%d x=%d",field1060,y,x);
     raw_checked1071++;
   end
   $write("TITLE_PIXELS %0d ",field1060);
   for(int i=0;i<57344;i++)$write("%02h",reference1071[i]);
   $display("");
 end
end

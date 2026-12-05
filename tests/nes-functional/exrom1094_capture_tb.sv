// SPDX-License-Identifier: MIT
// Observed MMC5 physical patterns, deliberately recomposed geometry.
// Real fetch, compaction, export. Raster and palette are controlled fixtures.
module exrom1094_capture_tb;
 bit clk,reset=1,release_scene,ppu_ce,bg_low,bg_high,obj_low,obj_high,row_commit,start;
 always #5 clk=!clk;
 logic [8:0] scanline,dot;
 logic [21:0] addr;
 logic [7:0] y;
 logic [1:0] attr;
 wire [7:0] ferr,cerr,rc,oc,ec;
 wire [5:0] gc;
 wire [67:0] ev;
 wire [2:0] rank,k;
 wire [15:0] gen;
 wire [12:0] qi;
 wire [95:0] tx;
 wire [63:0] q;
 wire [3:0] error;
 wire init,event_valid,fo,fv,owned,valid,query,response,hit,txv,rel;
 nes_native_planes165 fetch(.clk,.reset,.release_scene,.ppu_ce,.rom_fault(1'b0),
   .scanline,.dot,.bg_low,.bg_high,.obj_low,.obj_high,.obj_valid(1'b1),.extra_sprites(1'b0),
   .bg_attribute(attr),.obj_attribute(8'd0),.obj_x(8'd42),.ppu_read(1'b1),.ppu_valid(1'b1),
   .logical_address({10'd0,addr[3:0]}),.physical_address(addr),.display_mask(8'h1e),
   .row_commit,.row_patched(1'b0),.committed_row(y),.query(1'b0),.query_tile(14'd0),
   .initialized(init),.owned(fo),.valid(fv),.errors(ferr),.generation(gen),
   .active(),.row_needs_patch(),.required_kind(),.response(),
   .next_rank(rank),.event_valid,.event_data(ev));
 nes_native_compact181 compact(.clk,.reset,.release_scene,.begin_scene(start),.end_scene(fo),
   .source_fault(1'b0),.next_rank(rank),.event_valid,.event_data(ev),.blank_no_fetch(1'b0),
   .row_commit,.row_patched(1'b0),.committed_row(y),.query(query&&k<4),.query_kind(k[1:0]),
   .query_address(qi[10:0]),.owned,.valid,.errors(cerr),.row_count(rc),.object_count(oc),
   .active(),.row_needs_patch(),
   .exception_count(ec),.group_count(gc),.response,.hit,.data(q));
 reg aux;
 reg [63:0] aux_data;
 integer ticks=0;
 always @(posedge clk)begin
   ticks<=ticks+1;
   aux<=query&&k>=4;
   aux_data<=k==4 ? (64'h1e<<36) : 0;
 end
 wire ready=ticks%5!=0;
 nes_native_export203 export_dut(.clk,.reset,.enable(1'b1),.start_permitted(1'b1),.discard_permitted(1'b1),
   .frame_owned(owned),.geometry_valid(valid&&fv),.frame_generation(gen),.fine_receipt(1'b0),
   .clean_pages(8'd0),.chr_unchanged(1'b0),.patch_count(3'd0),.row_count(rc),.object_count(oc),
   .exception_count(ec),.group_count(gc),.palette_count(6'd1),.release_frame(rel),
   .query,.query_kind(k),.query_index(qi),.response(response||aux),.hit(hit||aux),
   .data(aux?aux_data:q),.tx_valid(txv),.tx_ready(ready),.tx_data(tx),
   .ack_valid(1'b1),.ack_accept(1'b1),.ack_generation(gen),.error,
   .busy(),.observe_state177(),.ack_ready(),.query_generation());
 integer fd,outf,o,t,nb=0,no=0;
 integer bg[0:923],sprite[0:27];
 always @(posedge clk) if(txv&&ready)$fdisplay(outf,"%024h",tx);
 task fetch_pair(input integer x,input integer tile,input integer low);
   scanline=x<2?y+7:y+8;dot=x<0?261:x<2?325+8*x:8*(x-1)-2;
   attr=x&3;addr='h200000+(low<<4)+(y&7);
   ppu_ce=1;bg_low=x>=0;obj_low=x<0;@(negedge clk);
   bg_low=0;obj_low=0;bg_high=x>=0;obj_high=x<0;dot=dot+2;
   addr='h200008+(tile<<4)+(y&7);@(negedge clk);
   bg_high=0;obj_high=0;ppu_ce=0;repeat(2)@(negedge clk);
 endtask
 initial begin
   fd=$fopen("tiles.txt","r");outf=$fopen("capture.txt","w");if(!fd||!outf)$fatal;
   while($fscanf(fd,"%d %h",o,t)==2)begin
     if(o)sprite[no++]=t;else bg[nb++]=t;
   end
   if(!no||!nb||no>26||nb>919)$fatal;
   // Same low 14, all four high values. Last low plane is physical FFFF.
   bg[nb++]='h3fff;bg[nb++]='h7fff;bg[nb++]='hbfff;bg[nb++]='hffff;
   sprite[no++]='h3fff;sprite[no++]='hffff;
   repeat(3)@(negedge clk);reset=0;wait(init);@(negedge clk);
   scanline=7;dot=256;ppu_ce=1;@(negedge clk);
   dot=257;start=1;@(negedge clk);start=0;ppu_ce=0;
   for(integer line=0;line<224;line++)begin
     y=line;
     if(line/8<no)fetch_pair(-1,sprite[line/8],sprite[line/8]);
     for(integer x=0;x<33;x++)begin
       t=bg[((line/8)*33+x)%nb];
       if(x==32&&line<8)t='h3fff;
       fetch_pair(x,t,(line==0&&x==32)?'hffff:t);
     end
     row_commit=1;@(negedge clk);row_commit=0;repeat(35)@(negedge clk);
     if(ferr||cerr)$fatal(1,"row %d fetch=%h compact=%h groups=%d obj=%d",line,ferr,cerr,gc,oc);
   end
   scanline=232;dot=1;ppu_ce=1;@(negedge clk);ppu_ce=0;
   wait(owned);if(!fv||!valid||gc!=28||oc!=no||ec!=1)$fatal(1,"geometry %d %d %d",gc,oc,ec);
   wait(rel);@(negedge clk);if(error)$fatal;
   release_scene=1;@(negedge clk);if(owned||fo||event_valid)$fatal;
   $fclose(outf);$display("PASS capture BG=%0d OBJ=%0d",nb,no);$finish;
 end
 initial begin #1500000;$fatal(1,"timeout %h %h %h",ferr,cerr,error);end
endmodule

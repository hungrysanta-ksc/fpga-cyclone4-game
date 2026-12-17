// SPDX-License-Identifier: MIT
// Match both visible banks and all row descriptors against the wide comparator.
module palette1242_tb;
 bit clk,reset,release_packet,begin_packet,end_packet,ppu_ce,source_fault;
 bit scroll_access,non_backdrop,row_commit,row_patched,query,query_palette;
 bit [8:0] scanline,dot;
 bit [14:0] scroll_v,scroll_t;
 bit [2:0] fine_x,pattern_mode,row_slot;
 bit [7:0] display_mask,committed_row,query_row;
 bit [4:0] query_bank,query_color;
 bit [191:0] palette;
 wire [55:0] a,b;
 wire [7:0] e,f;
 wire x,y,ha,hb,va,vb;
 wire [5:0] n,m;
 nes_native_raster181 dut(.data(a),.errors(e),.valid(va),.hit(ha),.palette_count(n),
   .row_needs_patch(x),.fine1241(),.column1187(),.blank_no_fetch(),.owned(),
   .scroll_seen(),.row_count(),.response(),.*);
 reference1242 refpal(.data(b),.errors(f),.valid(vb),.hit(hb),.palette_count(m),
   .row_needs_patch(y),.fine1241(),.column1187(),.blank_no_fetch(),.owned(),
   .scroll_seen(),.row_count(),.response(),.*);
 task automatic step;
   #2;clk=1;#2;clk=0;#1;
   if({e,va,ha,n}!=={f,vb,hb,m} || ha && a!==b)$fatal(1,"diverged %d %h %h",scanline,a,b);
 endtask
 integer mode,i,k;
 initial begin
   for(mode=0;mode<39;mode++)begin
     reset=1;step();reset=0;begin_packet=1;step();begin_packet=0;
     for(i=0;i<224;i++)begin
       palette={6{32'hdeadbeef}};display_mask=8'h08;
       if(mode==1 && i>=55)palette[191]=0;
       if(mode==2 && i>=112)palette[6]=~palette[6];
       if(mode==3 && i>=32)display_mask=8'h09;
       if(mode==4 && i>=64)palette[156]=~palette[156];
       if(mode==4 && i>=112)palette[97]=~palette[97];
       if(mode==5 && i>=90 && i<96)palette=0;
       if(mode==6)begin
         display_mask=8'h09;
         if(i>0)palette[31]=~palette[31];
       end
       // Every single color position. Color zero requires raw patching.
       if(mode>=7 && i==223)palette[6*(mode-7)]=~palette[6*(mode-7)];
       scanline=i+8;dot=1;ppu_ce=1;step();dot=80;
       if(mode==5 && i==95)palette[5]=~palette[5];
       step();ppu_ce=0;repeat(mode>=7 ? 32 : 40)step();
       if(x!==y || dut.changed!==refpal.changed)$fatal(1,"verdict %d %d",mode,i);
       if(mode>=7 && i==223 && (!dut.changed || x!==(mode==7)))
         $fatal(1,"missed color %d",mode-7);
       row_patched=x || (mode==5 && i>=90 && i<96);
       committed_row=i;row_commit=1;step();row_commit=0;repeat(36)step();
     end
     end_packet=1;step();end_packet=0;
     if(va!==(mode!=4))$fatal(1,"unexpected frame %d",mode);
     query=1;
     for(k=0;k<288;k++)begin
       query_palette=k>=224;query_row=k;query_bank=(k-224)>>5;query_color=k;step();
     end
     query=0;step();
   end
   // An early commit must invalidate the new result even if the last
   // palette entry has not yet been compared. The reference is parallel.
   reset=1;step();reset=0;begin_packet=1;step();begin_packet=0;
   scanline=8;dot=1;ppu_ce=1;step();ppu_ce=0;
   committed_row=0;row_commit=1;step();row_commit=0;repeat(32)step();
   scanline=9;palette[191]=~palette[191];ppu_ce=1;step();ppu_ce=0;
   repeat(32)step();committed_row=1;row_commit=1;
   #2;clk=1;#2;clk=0;#1;
   if(!e[1] || f[1] || va)$fatal(1,"short scan accepted");
   $display("PASS1242 palette=39 rows=8736 early=1");$finish;
 end
endmodule

module replay1106;
 bit clk,reset=1,ppu_ce;
 logic [8:0] scanline,dot;
 logic [5:0] color;
 logic [2:0] emphasis;
 logic bg_low,bg_high,obj_low,obj_high,obj_valid,extra_sprites,ppu_read,ppu_valid,scroll_access;
 logic [1:0] bg_attribute;
 logic [7:0] obj_attribute,obj_x,display_mask;
 logic [13:0] logical_address;
 logic [21:0] physical_address;
 logic [14:0] scroll_v,scroll_t;
 logic [2:0] fine_x,pattern_mode;
 logic [191:0] palette;
 wire owned,geometry_valid,initialized;
 wire [24:0] errors;
 wire [7:0] row_count,object_count,patch_errors;
 wire [5:0] group_count,palette_count;
 wire [2:0] patch_count;
 wire [15:0] generation;
 bit query,stale;
 logic [2:0] kind;
 wire [7:0] exception_count;
 logic [13:0] query_index;
 wire response,hit;
 wire [63:0] data;
 nes_native_frame201 #(.TILE_QUERY(0)) dut(
 .clk(clk),.reset(reset),.release_frame(1'b0),.ppu_ce(ppu_ce),.rom_fault(1'b0),
 .scanline(scanline),.dot(dot),.color(color),.emphasis(emphasis),.bg_low(bg_low),.bg_high(bg_high),
 .obj_low(obj_low),.obj_high(obj_high),.obj_valid(obj_valid),.extra_sprites(extra_sprites),
 .bg_attribute(bg_attribute),.obj_attribute(obj_attribute),.obj_x(obj_x),.ppu_read(ppu_read),.ppu_valid(ppu_valid),
 .logical_address(logical_address),.physical_address(physical_address),.scroll_v(scroll_v),.scroll_t(scroll_t),
 .fine_x(fine_x),.pattern_mode(pattern_mode),.display_mask(display_mask),.palette(palette),.scroll_access(scroll_access),
 .query(query),.query_kind(kind),.query_index(query_index),.query_generation(generation^{15'd0,stale}),.hit(hit),.data(data),.response(response),
 .exception_count(exception_count),
 .owned(owned),.geometry_valid(geometry_valid),.initialized(initialized),.generation(generation),.errors(errors),
 .row_count(row_count),.object_count(object_count),.group_count(group_count),.palette_count(palette_count),
 .patch_errors(patch_errors),.patch_count(patch_count));
 task tick;#5;clk=1;#5;clk=0;endtask
 integer f,n,gap,count=0,blanks=0,raw=0,normal=0,clip=0;
 logic [351:0] v;
 logic [8:0] y,x;
 logic [5:0] rgb;
 initial begin
  tick();tick();reset=0;repeat(17000)tick();
  if(!initialized)$fatal(1,"uninitialized");
  f=$fopen("@PINS@","r");if(!f)$fatal;
  while(!$feof(f))begin
   n=$fscanf(f,"%d %h %h %h %h\n",gap,v,y,x,rgb);
   if(n!=5)$fatal(1,"short pins");
   if(gap<2 || gap>64)$fatal(1,"clock gap %d",gap);
   repeat(gap-2)tick();
   {scanline,dot,color,emphasis,bg_low,bg_high,obj_low,obj_high,obj_valid,extra_sprites,
    bg_attribute,obj_attribute,obj_x,ppu_read,ppu_valid,logical_address,physical_address,
    scroll_v,scroll_t,fine_x,pattern_mode,display_mask,palette,scroll_access}=v;
   if(@CLIP@ && display_mask[3])display_mask[2:1]=2'b01;
   ppu_ce=1;tick();ppu_ce=0;scanline=y;dot=x;color=rgb;tick();
   count++;
   if(dut.row_commit && (dut.row_patched || dut.raster_patch) && dut.committed_row<223 &&
      (dut.committed_row<3 || dut.committed_row>180))$display("PATCH y=%d mask=%h",dut.committed_row,display_mask);
  end
  repeat(500)tick();
  $display("CAPTURE pins=%0d owned=%b valid=%b errors=%h patcherr=%h rows=%0d groups=%0d objects=%0d palettes=%0d raw=%0d",
    count,owned,geometry_valid,errors,patch_errors,row_count,group_count,object_count,palette_count,patch_count);
  if(count<76000 || !owned)$fatal;
  query=1;kind=4;query_index=0;stale=1;tick();
  if(!response || hit || data!==0)$fatal(1,"wrong generation accepted");
  stale=0;query_index=224;tick();
  if(!response || hit || data!==0)$fatal(1,"out-of-range row accepted");
  if(geometry_valid)begin
   for(int k=0;k<8;k++)begin
    integer size;
    case(k)
     0:size=33*group_count;
     1,4:size=224;
     2:size=object_count;
     3:size=exception_count;
     5:size=32*palette_count;
     7:size=256*patch_count;
     default:size=0;
    endcase
    for(int i=0;i<size;i++)begin
    query=1;kind=k;query_index=i;tick();
    if(!response || !hit || $isunknown(data))$fatal(1,"query %d %d",k,i);
    $display("WORD %0d %0d %h",k,i,data);
    if(k!=4)continue;
    if(data[49])raw++;
    else if(!data[39])blanks++;
    else begin normal++;if(data[38:37]==1)clip++;end
    end
   end
   if(raw!=patch_count || !normal || (@CLIP@ && normal!=clip))$fatal(1,"coverage");
  end
  $display("PASS replay normal=%0d blank=%0d raw=%0d clip=%0d valid=%b",normal,blanks,raw,clip,geometry_valid);
  $finish;
 end
endmodule

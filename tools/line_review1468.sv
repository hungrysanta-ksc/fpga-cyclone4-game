// SPDX-License-Identifier: MIT
// Template. Each instance has its own original or trial raster and capture RTL.
module path_@NAME@(input bit clk,reset,ce,start,done,drop,fault,query,force_raw,
 input bit [8:0] scanline,dot,input bit [5:0] color,input bit [7:0] idx,mask,
 output wire [55:0] data,output wire hit,valid,output wire [7:0] errors,
 output wire raw_valid,output wire [7:0] raw_errors);
 wire non_backdrop,left_ink,ink1468,finish,commit,patched,needs;
 wire [7:0] row;
 wire [2:0] slot;
 nes_patch_capture181_@NAME@ pc(@CAP@
  .clk(clk),.reset(reset),.release_frame(drop),.begin_frame(start),.source_fault(fault),
  .ppu_ce(ce),.generation_in(16'd1),.scanline(scanline),.dot(dot),.color(color),.emphasis('0),
  .need_patch(finish && (force_raw || needs)),.query('0),.query_generation('0),.query_slot('0),.query_x('0),
  .row_finish(finish),.row_commit(commit),.row_patched(patched),.committed_row(row),.row_slot(slot),
  .valid(raw_valid),.errors(raw_errors));
 nes_native_raster181_@NAME@ raster(@RASTER@
  .clk(clk),.reset(reset),.release_packet(drop),.begin_packet(start),.source_fault(fault),
  .end_packet(done),.ppu_ce(ce),.scanline(scanline),.dot(dot),.scroll_v('0),.scroll_t('0),
  .fine_x('0),.pattern_mode(3'd2),.display_mask(mask),.palette({8{24'h12340f}}),.scroll_access('0),
  .row_commit(commit),.row_patched(patched),.committed_row(row),.row_slot(slot),
  .row_needs_patch(needs),.query(query),.query_palette('0),.query_row(idx),
  .query_bank('0),.query_color('0),.data(data),.hit(hit),.valid(valid),.errors(errors));
endmodule
// SPLIT
module review1468;
 bit clk,reset,ce,start,done,drop,fault,query,force_raw;
 bit [8:0] scanline,dot;
 bit [5:0] color;
 bit [7:0] idx,mask;
 localparam N=@N@;
 wire [55:0] data[0:N-1];
 wire hit[0:N-1],valid[0:N-1],raw_valid[0:N-1];
 wire [7:0] errors[0:N-1],raw_errors[0:N-1];
 @PATHS@
 task tick; #5;clk=1;#5;clk=0;endtask
 task sample(input integer x,input integer value);
   dot=x;color=value;ce=1;tick();ce=0;tick();
 endtask
 integer pos;
 initial begin
   reset=1;tick();reset=0;
   for(integer f=0;f<2;f++)begin
     mask=30;start=1;tick();start=0;
     for(integer y=0;y<224;y++)begin
       scanline=y+8;force_raw=y==220;pos=f*192+y;
       sample(1,15);
       for(integer x=0;x<256;x++)begin
         sample(x+2,(y<192 && pos==x)?17:15);
         if(x==255 || x==0)repeat(3)tick();
       end
       sample(258,15);repeat(36)tick();
     end
     scanline=232;sample(1,15);done=1;tick();done=0;
     for(integer j=0;j<N;j++)if({valid[j],raw_valid[j],errors[j],raw_errors[j]}!=={2'b11,16'd0})
       $fatal(1,"invalid %d %h %h",j,errors[j],raw_errors[j]);
     query=1;
     for(integer i=0;i<224;i++)begin
       idx=i;tick();
       for(integer j=0;j<N;j+=2)begin
         if(!hit[j] || !hit[j+1] || $isunknown({data[j],data[j+1]}) ||
            data[j][43] || (data[j]^data[j+1])!==((i>=192 || f*192+i>=256) && i!=220 ? 56'd1<<43 : 56'd0)
            || data[j+1][49]!=(i==220))$fatal(1,"mismatch %d %d %d %h %h",j,f,i,data[j],data[j+1]);
       end
     end
     fault=1;tick();fault=0;tick();
     for(integer j=0;j<N;j++)if(valid[j]||raw_valid[j]||hit[j])$fatal(1,"fault %d",j);
     query=0;drop=1;tick();drop=0;
   end
   $display("PASS %0d variants 256 single pixels 190 blank 2 raw plus fault/release",N/2);
   $finish;
 end
endmodule

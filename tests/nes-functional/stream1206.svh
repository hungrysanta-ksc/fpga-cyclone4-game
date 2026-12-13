// SPDX-License-Identifier: MIT
// Tap committed copies, never future contents of the collector RAM.
wire map_put,obj_put,issue,done1206,fault1206;
wire [10:0] word_at;
wire [15:0] value;
wire [31:0] oam;
wire [6:0] oam_index;
wire [7:0] slot,mask;
wire [12:0] tag;
nes_stream1206 stream(.clk(clk),.reset(reset),.stop(1'b0),.start(capture_begin),
 .seal(owned),.valid_geometry(geometry_valid && !exception_count && palette_count==1),
 .line(frame.row_commit),.patched(frame.row_patched),.changed(frame.compact.changed),
 .y(frame.committed_row),.group_no(group_count),.col({frame.raster.line_v[10],frame.raster.line_v[4:0]}),
 .copying(frame.compact.copy_busy),.x(frame.compact.copy_column),.cell_in(frame.compact.previous_value),
 .sprite(frame.compact.accept && frame.compact.obj),
 .spr_index(frame.compact.same_object?frame.compact.rank_slot[frame.compact.rank]:object_count[6:0]),
 .spr_data({frame.compact.rank,frame.compact.mask,frame.compact.key}),.count(object_count),
 .done(done1206),.fault(fault1206),.*);
integer journal,origin,ts,water,seal_at,last_copy;
integer stream_tick=0;
initial journal=$fopen("stream.txt","w");
always @(posedge clk)begin
 stream_tick++;
 ts=stream_tick-origin;
 if(capture_begin)begin
   origin=stream_tick;water=0;pending=1;seal_at=-1;
   $fdisplay(journal,"B %0d",f);
 end
 if(fault1206)$fatal(1,"stream rejected %d %d",f,ts);
 if(pending && !capture_begin)begin
   if(((stream.wr-stream.rd)&255)>water)water=(stream.wr-stream.rd)&255;
   if(frame.compact.copy_busy || (frame.compact.accept && frame.compact.obj))last_copy=ts;
   if(owned && seal_at<0)seal_at=ts;
   if(map_put)$fdisplay(journal,"M %0d %0d %0d %0d %0d",ts,word_at,value,tag,issue);
   if(obj_put)$fdisplay(journal,"O %0d %0d %0d %0d %0d %0d",ts,oam_index,oam,tag,issue,mask);
   if(done1206)begin
     $fdisplay(journal,"E %0d %0d %0d %0d",last_copy,seal_at,ts,water);
     pending=0;
   end
 end
end

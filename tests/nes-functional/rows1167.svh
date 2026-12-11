// SPDX-License-Identifier: MIT
// Observe the same copied cells as the collector. Only the immediately
// preceding acknowledged capture can provide the speculative suffix.
reg [14:0] prior_tail[0:164];
integer copied=0,matched=0,first_count=0,late_count=0;
reg prior_ack=0,invalid=0;
wire [10:0] copy_index=frame.compact.copy_base+frame.compact.copy_column;
wire [7:0] index_now=frame.compact.same_object ?
 {1'b0,frame.compact.rank_slot[frame.compact.rank]} : object_count;
always @(posedge clk)begin
 if(frame.compact.copy_busy && copy_index>=792)begin
  if(copy_index>=957)$fatal(1,"tail overflow");
  if(f==first)begin
   if(copy_index!=792+copied)$fatal(1,"prior order");
   prior_tail[copied]<=frame.compact.previous_value;
   copied++;
  end else begin
   if(copy_index!=792+matched || frame.compact.previous_value!==prior_tail[matched])invalid<=1;
   matched++;
  end
 end
 if(f==first && exporter_release && copied==165)prior_ack<=1;
 if(f==last && frame.row_commit)begin
  if(!prior_ack || exception_count!=0 || (!frame.row_patched && frame.raster.bank!=0) ||
     (frame.row_patched && frame.committed_row<=169))invalid<=1;
  if(frame.committed_row==137)first_count=object_count;
  if(frame.committed_row==169)late_count=object_count;
 end
 if(f==last && frame.compact.accept && frame.compact.obj &&
    ((frame.compact.row>137 && index_now<first_count) || frame.compact.row>169))invalid<=1;
 if(f==last && owned && geometry_valid && tap!=0)begin
  if(invalid || !prior_ack || matched!=165 || group_count!=29 ||
     late_count!=object_count || exception_count!=0 || palette_count!=1)
    $fatal(1,"speculative capture must be discarded");
  $display("ROWS1167 guard prior=%0d suffix=%0d objects=%0d/%0d",copied,matched,first_count,late_count);
 end
end

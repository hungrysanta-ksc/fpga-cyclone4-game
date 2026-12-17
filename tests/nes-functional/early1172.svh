// SPDX-License-Identifier: MIT
// The table is a proposal. Check every committed row before approval.
// Reference offsets come from the two M4 commands and the last good palette.
reg [19:0] expected_scroll[0:447];
reg [191:0] retained[0:0];
integer checked_rows=0;
reg [5:0] group_column;
reg mismatch=0;
wire [7:0] row=frame.committed_row;
wire [5:0] first_col={frame.raster.line_v[10],frame.raster.line_v[4:0]};
wire [5:0] cur_col=frame.compact.changed?first_col:group_column;
wire [9:0] xpos=frame.row_patched?0:{1'b0,cur_col,frame.raster.line_fine};
wire [9:0] ypos=(frame.row_patched?frame.row_slot:
 ((group_count+frame.compact.changed-1)*8+frame.compact.row_fine))-row-1;
initial begin
 $readmemh("scroll.hex",expected_scroll);
 $readmemh("palette.hex",retained);
 if($test$plusargs("CORRUPT"))expected_scroll[447][0]=~expected_scroll[447][0];
end
always @(posedge clk)begin
 if(frame.row_commit)begin
  if(!frame.row_patched && frame.compact.changed)group_column<=first_col;
  if(checked_rows!=(f-956)*224+row)$fatal(1,"row order");
  if({xpos,ypos}!==expected_scroll[checked_rows] ||
    (!frame.row_patched && (frame.raster.line_palette!==retained[0] || frame.raster.bank!=0)))
    mismatch<=1;
  checked_rows<=checked_rows+1;
 end
end

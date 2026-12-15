// SPDX-License-Identifier: MIT
// $42:a000 streams tiles, then OAM on the same incrementing DMA channel.
// tile_covered rises *during* the last tile strobe. Preserve ownership
// until that read ends. The next address is checked even across pauses.
wire stream_read=address[23:11]==13'h854 && !read_n && write_n;
reg seen_stream,serving_oam,bad_oam;
reg [10:0] next_address;
reg [7:0] consumed_oam;
wire [7:0] extent=now_objects>old_objects ? now_objects : old_objects;
wire [7:0] oam_size={extent[5:0],2'b0};
wire oam_owned=tile_covered && busy && !cold && !reset && !stop &&
               finished && plans<32 && now_objects==issued_objects &&
               extent<=32 && extent!=0;
wire oam_done=oam_owned && !bad_oam && consumed_oam==oam_size;
wire oam_status=address==24'h00606c;
wire oam_hit=stream_read && (seen_stream ? serving_oam : tile_covered);
wire [7:0] oam_index_read={3'b100,consumed_oam[6:2]};
wire [31:0] oam_word=consumed_oam[7:2]<now_objects ? aux : 32'h0000f000;
wire [7:0] oam_byte=oam_word[consumed_oam[1:0]*8+:8];
wire premature=read_n && !write_n && !cold && !oam_done &&
               (address[23:2]==22'h181c || address==24'h006062);
always @(posedge clk)begin
  if(reset || stop || take)begin
    consumed_oam<=0;bad_oam<=0;seen_stream<=0;serving_oam<=0;next_address<=0;
  end else begin
    seen_stream<=stream_read;
    if(stream_read && !seen_stream)begin
      serving_oam<=tile_covered;
      next_address<=address[10:0]+11'd1;
      if(tile_covered && (!oam_owned || address[10:0]!=next_address ||
                          consumed_oam>=oam_size))bad_oam<=1;
    end
    if(seen_stream && !stream_read && serving_oam)begin
      if(!read_n || !oam_owned)bad_oam<=1;
      else consumed_oam<=consumed_oam+1'b1;
    end
  end
end

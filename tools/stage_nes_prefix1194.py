# SPDX-License-Identifier: MIT
"""Stream immutable map groups through the existing input FIFO before capture closes."""
from pathlib import Path
from build_nes_verify1183 import replace


def stage_prefix(board: Path):
    # Borrow the single read port only when the normal lookahead address is
    # stable. A BG fetch arriving on the next edge still sees its saved scratch
    # word. Never borrow a row-commit, copy, or cell-write clock.
    replace(board/"nes_native_compact181.sv", [
        ("wire [15:0] previous_value=map_q;", """reg borrowed;
 reg [15:0] saved_word;
 wire [15:0] previous_value=borrowed?saved_word:map_q;"""),
        (" always @(posedge clk)begin\n  map_q<=maps[owned ?", """ wire borrow=query && !owned && active && query_kind==0 && !commit_row &&
       !copy_busy && !write_cell && !starting && !release_scene && !reset;
 always @(posedge clk)begin
  borrowed<=borrow;
  if(borrow && !borrowed)saved_word<=map_q;
  map_q<=maps[borrow ? query_address : owned ?"""),
        ("   if(query && owned)begin", """   if(query && !owned && query_kind==0)begin
     response<=1;
     // The newest group can still be copying its 33 words.
     hit<=borrow && errors==0 && group_count>1 &&
          query_address<(group_count-6'd1)*11'd33;
   end
   if(query && owned)begin""")])
    replace(board/"nes_native_frame201.sv", [
        (" wire accept_query=query", """ wire prefix_query=query && !owned && joining && query_kind==0 &&
          query_generation==generation && !rom_fault && !release_frame && !reset;
 reg prefix_response;
 always @(posedge clk)prefix_response<=prefix_query;
 wire accept_query=query"""),
        ("event_data(fetch_data),.query(accept_query && query_kind<4 && query_index<2048)",
         "event_data(fetch_data),.query(prefix_query || (accept_query && query_kind<4 && query_index<2048))"),
        ("assign hit=response && eligible && geometry_valid && owned && member_hit && patch_valid && !rom_fault && !release_frame && !reset;",
         "assign hit=response && member_hit && !rom_fault && !release_frame && !reset && (prefix_response || (eligible && geometry_valid && owned && patch_valid));"),
        ("if(query && owned)begin response<=1;", "if(prefix_query || (query && owned))begin response<=1;")])
    replace(board/"nes_native_export203.sv", [
        ("output reg detached,input wire cancel,", "output reg detached,input wire cancel,early_capture,"),
        ("DRAIN=11,META_END=12;", "DRAIN=11,META_END=12,COUNTS=13;\n reg deferred;"),
        ("wire live=((lease_ok&&enable)||detached)", """wire prefix_live=deferred && !frame_owned && frame_generation==generation;
 wire live=((lease_ok&&(enable||deferred))||prefix_live||detached)"""),
        ("0:limit=groups*33;", "0:limit=(deferred ? (frame_owned ? group_count : group_count>1 ? group_count-6'd1 : 6'd0) : groups)*33;"),
        ("state==HEADER || state==VALUE", "state==HEADER || state==COUNTS || state==VALUE"),
        ("HEADER:tx_data[63:0]={16'h2234", """HEADER,COUNTS:begin
    if(state==COUNTS)tx_data[76:64]=5;
    if(deferred && state==HEADER)tx_data[63:0]={16'h2237,48'd0};
    else if(state==COUNTS)tx_data[63:0]={16'h2234,group_count,palette_count,8'd224,object_count,exception_count,9'd0,patch_count};
    else tx_data[63:0]={16'h2234"""),
        ("9'd0,patches};\n   VALUE:", "9'd0,patches};\n   end\n   VALUE:"),
        ("tx_data[63]=query_index==limit;", "tx_data[63]=frame_owned && query_index==limit;"),
        ("release_frame<=!detached;end\n endtask", "release_frame<=!detached && frame_owned;end\n endtask"),
        ("if(reset)begin detached<=0;", "if(reset)begin deferred<=0;detached<=0;"),
        ("   else case(state)","""   else if(deferred && frame_owned && (!geometry_valid || row_count!=224 || group_count==0 || group_count>32 ||
              object_count>128 || exception_count>128 || palette_count==0 || palette_count>2)
              && state!=ABORT && state!=DRAIN)fail(2);
   else case(state)"""),
        ("IDLE:if(enable&&start_permitted&&frame_owned)begin", """IDLE:if(early_capture && !frame_owned && start_permitted && group_count>1)begin
      generation<=frame_generation;cycles<=0;records<=0;pack_count<=0;map_repeat<=0;error<=0;
      query_kind<=0;query_index<=0;deferred<=1;state<=HEADER;
    end else if(enable&&start_permitted&&frame_owned)begin
     deferred<=0;"""),
        ("ASK:if(query_index>=limit && pack_count!=0)", """COUNTS:if(tx_ready)begin
     groups<=group_count;objects<=object_count;exceptions<=exception_count;
     patches<=patch_count;palettes<=palette_count;query_kind<=1;query_index<=0;deferred<=0;state<=ASK;
    end
    ASK:if(deferred && query_index>=limit && !frame_owned)state<=ASK;
    else if(deferred && query_index>=limit && frame_owned && pack_count==0)state<=COUNTS;
    else if(query_index>=limit && pack_count!=0)"""),
        ("if(!hit || (query_kind==7", """if(deferred && !hit && !frame_owned)state<=ASK;
     else if(!hit || (query_kind==7"""),
        ("ABORT:if(tx_ready)state<=DRAIN;", "ABORT:if(tx_ready)begin deferred<=0;detached<=0;state<=DRAIN;end")])
    replace(board/"nes_live_joint.sv",[("native_export(.detached", "native_export(.early_capture(native_active && !direct_nes_fault204),.detached")])
    replace(board/"nes_native_spi165.sv", [
        ("record_data[76:64]!=0 && record_data[76:64]<13'h800",
         "record_data[76:64]!=0 && record_data[76:64]<=4")])

    # Counts are immutable throughout the owned scene. After releasing END the
    # only remaining records are COMMIT or ABORT, neither uses a capture count.
    # Keep generation and the independently checked record counter across END.
    replace(board/"nes_native_export203.sv", [
        (" reg [7:0] objects,exceptions;reg [5:0] groups,palettes;reg [63:0]", " reg [63:0]"),
        (" reg [2:0] patches;", ""),
        ("(deferred ? (frame_owned ? group_count : group_count>1 ? group_count-6'd1 : 6'd0) : groups)",
         "(deferred && !frame_owned ? (group_count>1 ? group_count-6'd1 : 6'd0) : group_count)"),
        ("2:limit=objects;3:limit=exceptions;5:limit=palettes*32;7:limit={2'd0,patches,8'd0};",
         "2:limit=object_count;3:limit=exception_count;5:limit=palette_count*32;7:limit={2'd0,patch_count,8'd0};"),
        ("    else if(state==COUNTS)tx_data[63:0]={16'h2234,group_count,palette_count,8'd224,object_count,exception_count,9'd0,patch_count};\n    else tx_data[63:0]={16'h2234,groups,palettes,8'd224,objects,exceptions,9'd0,patches};",
         "    else tx_data[63:0]={16'h2234,group_count,palette_count,8'd224,object_count,exception_count,9'd0,patch_count};"),
        ("tx_data[10:8]=patches;", "tx_data[10:8]=patch_count;"),
        ("objects<=0;exceptions<=0;groups<=0;palettes<=0;", ""),
        ("error<=0;patches<=0;", "error<=0;"),
        ("generation<=frame_generation;objects<=object_count;exceptions<=exception_count;groups<=group_count;palettes<=palette_count;\n      patches<=patch_count;",
         "generation<=frame_generation;"),
        ("groups<=group_count;objects<=object_count;exceptions<=exception_count;\n     patches<=patch_count;palettes<=palette_count;query_kind<=1;", "query_kind<=1;")])
    replace(board/"nes_native_compact181.sv", [
        ("query_address<(group_count-6'd1)*11'd33;", "query_address<copy_base;")])

    # An invalid successor can become owned before the preceding display
    # retires. Releasing it in that window would fault the older display lease.
    replace(board/"nes_native_export203.sv", [
        (" wire prefix_live=", """ wire invalid_owned=deferred && frame_owned && (!geometry_valid || row_count!=224 ||
    group_count==0 || group_count>32 || object_count>128 || exception_count>128 ||
    palette_count==0 || palette_count>2);
 wire reject_owned=invalid_owned && frame_generation==generation && !cancel;
 wire prefix_live="""),
        ("query_index<limit&&live;", "query_index<limit&&live&&!invalid_owned;"),
        ("tx_valid=live && (", "tx_valid=live && !invalid_owned && ("),
        ("state!=COMMIT)cycles<=cycles+1'b1;", "state!=COMMIT&&!reject_owned)cycles<=cycles+1'b1;"),
        ("   if(state!=IDLE&&state!=ABORT&&state!=DRAIN&&state!=COMMIT&&!live)fail(1);\n   else if(deferred && frame_owned && (!geometry_valid || row_count!=224 || group_count==0 || group_count>32 ||\n              object_count>128 || exception_count>128 || palette_count==0 || palette_count>2)\n              && state!=ABORT && state!=DRAIN)fail(2);",
         """   if(reject_owned && state!=ABORT && state!=DRAIN)begin
     if(discard_permitted)fail(2);
   end else if(state!=IDLE&&state!=ABORT&&state!=DRAIN&&state!=COMMIT&&!live)fail(1);""")])

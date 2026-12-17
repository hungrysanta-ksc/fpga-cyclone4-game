// Recreate canonical BG groups using the board collector. The exporter reaches
// COMMIT via the two real mailboxes, compressed D1 blocks and D2/D3 replies.
 reg rawclk=0;always #23.467 rawclk=!rawclk;
 reg begin_frame=0;wire group_we,cell_we;
 reg [15:0] next_gen=0,frame_gen=0;wire [15:0] raw_cell;
 wire [10:0] cell_addr;reg [10:0] win=0;
 reg snapshot_valid=0,plan_valid=0,full_write=0,full_reference=0,final_ack=0;
 reg [15:0] snapshot_gen,plan_gen,ack_gen;
 wire port_available=1,fatal_binding=0;
 reg retire=0,commit_row=0,end_scene=0,ev=0,patched=0;
 reg [7:0] row_id=0;reg [63:0] evdata=0;
 wire owned,geom_valid,native_reply,native_hit;
 wire [63:0] native_data;wire [5:0] native_groups;
 wire [7:0] native_errors;
 wire [5:0] capture_groups=native_groups;
 reg owned_q=0;
 wire capture_done=owned && !owned_q;
 always @(posedge rawclk)owned_q<=owned;
 wire exporter_release,original_release,allowed,lease_fault;
`ifdef OVERLAP1192
 wire pending_export,raw_lease;
 wire old_display=pending_export||(exporter_release&&!allowed);
 reg [15:0] previous_gen,retiring_gen;reg hold_retire=0;
`endif
 wire query,tx_valid;wire [3:0] export_error;
 wire [2:0] kind;wire [12:0] qi;wire [95:0] record;
 wire map_query=query && kind<=1;
 nes_native_compact181 compact(.clk(rawclk),.reset(reset||stop),.release_scene(original_release),
   .begin_scene(begin_frame),.end_scene(end_scene),.event_valid(ev),.event_data(evdata),
   .source_fault(1'b0),.blank_no_fetch(1'b0),.next_rank(3'd0),.row_commit(commit_row),
   .row_patched(patched),.committed_row(row_id),.query(map_query),.query_kind(kind[1:0]),
   .query_address(qi[10:0]),.data(native_data),.response(native_reply),.hit(native_hit),
   .owned(owned),.valid(geom_valid),.errors(native_errors),.group_count(native_groups),
   .group_we(group_we),.group_addr(group_addr),.cell_we(cell_we),.cell_addr(cell_addr),.raw_cell(raw_cell));
 reg response=0;reg [63:0] payload;reg [7:0] source[0:5740],pixels[0:2047];
 integer input_fd,rc,raw_ticks=0,origin_raw,returned_raw,records_in=0;
 integer source_reads=0,row_writes=0,return_fd;
 reg [7:0] objects,exceptions;reg [2:0] patches;
 wire tx_ready;
`ifdef TRACE1190
 integer timing_fd=0,wire_fd=0,meta_tick,raw_tick,end_input_tick,commit_tick,prepare_tick,map_pop;
 reg previous_query;
 reg [2:0] previous_kind;
 always @(posedge rawclk)begin
   previous_query<=query;
   if(query)previous_kind<=kind;
   if(previous_query && (previous_kind<=1?native_reply:response))begin
     if(previous_kind==7)raw_tick<=raw_ticks;
     else if(previous_kind!=0)meta_tick<=raw_ticks;
   end
   if(tx_valid && tx_ready && record[95:93]==7)begin
     if(record[76:64]==1)end_input_tick<=raw_ticks;
     if(record[76:64]==3)commit_tick<=raw_ticks;
   end
 end
`endif
`ifdef QUEUE1190
 wire detached;
`endif
 `include "input_bus1189.svh"
`ifdef TRACE1190
 always @(posedge rawclk)if(ack_source && source_ack_ready && ack_msg[16])prepare_tick<=raw_ticks;
`endif
 nes_native_export203 exporter(
`ifdef QUEUE1190
    .detached(detached),.cancel(lease_fault),
`endif
    .clk(rawclk),.reset(reset||stop),.enable(owned),
    `ifdef OVERLAP1192
    .start_permitted(allowed||(raw_lease&&!pending_export)),
`else
    .start_permitted(allowed),
`endif
    .discard_permitted(allowed),.frame_owned(owned),.geometry_valid(geom_valid),
    .frame_generation(frame_gen),.row_count(8'd224),.group_count(groups),.object_count(objects),
    .exception_count(exceptions),.palette_count(6'd1),.patch_count(patches),.release_frame(exporter_release),
    .query(query),.query_kind(kind),.query_index(qi),.response(kind<=1?native_reply:response),.hit(kind<=1?native_hit:response),.data(kind<=1?native_data:payload),
    .tx_valid(tx_valid),.tx_ready(tx_ready),.tx_data(record),.ack_valid(ack_source),.ack_ready(source_ack_ready),
    .ack_accept(ack_msg[16]
`ifdef OVERLAP1192
      && ((detached&&!old_display)||allowed)
`endif
    ),.ack_generation(ack_msg[15:0]),.error(export_error));
 nes_capture_lease201 ownership(.clk(rawclk),.reset(reset),.stop(stop),.capture_begin(begin_frame),
   .frame_owned(owned),.geometry_valid(geom_valid),.frame_generation(frame_gen),.export_release(exporter_release),
   .export_error(export_error),.source_ready(1'b1),.source_is_rom(1'b1),.source_writing(1'b0),.live_epoch(32'd1),
   .reader_drained(
`ifdef QUEUE1190
`ifdef OVERLAP1192
   (!detached||old_display)&&!hold_retire
`else
   !detached
`endif
`else
   1'b1
`endif
   ),.retire_commit(retire),
`ifdef OVERLAP1192
   .lease_valid(raw_lease),.pending_export(pending_export),.retire_generation(retiring_gen),
`else
   .retire_generation(frame_gen),
`endif
   .release_frame(original_release),.export_permitted(allowed),.fault(lease_fault));
 function automatic [63:0] fetched(input integer offset,input integer width);
    reg [63:0] v;v=0;
    for(int i=0;i<width;i++)v[i*8+:8]=source[offset+i];
    return v;
 endfunction
 always @(posedge rawclk)begin
   raw_ticks<=raw_ticks+1;response<=query;
   if(query)begin
     if(!owned)$fatal(1,"original source read after return");
     source_reads<=source_reads+1;
     case(kind)
       0:payload<=fetched(2*qi,2);1:payload<=fetched(2112+qi,1);
       2:payload<=fetched(2336+8*qi,8);3:payload<=fetched(3360+4*qi,4);
       4:payload<=fetched(3872+8*qi,8);5:payload<=fetched(5664+qi,1);
       7:payload<=pixels[qi];default:$fatal(1,"source kind");
     endcase
   end
   if(tx_valid && tx_ready)begin
     records_in<=records_in+1;
   end
   if(export_error!=0)$fatal(1,"native export g=%d e=%d query=%d/%d payload=%h owned=%b valid=%b allowed=%b",frame_gen,export_error,kind,qi,payload,owned,geom_valid,allowed);
   if(original_release && !stop && !reset)begin
     if(lease_fault || export_error || !exporter_release || !owned)$fatal(1,"invalid release");
     returned_raw<=raw_ticks;
   end
 end
 integer commits_seen,words_seen;
 reg [5:0] expected_columns[0:31];
 reg [15:0] words_in[0:1055];
 always @(posedge rawclk)begin
   if(group_we)begin
     if(column!==expected_columns[group_addr] || group_addr!=commits_seen)$fatal(1,"capture placement");
     commits_seen++;
   end
   if(cell_we)begin
     if(cell_addr!=words_seen || raw_cell!==words_in[cell_addr])$fatal(1,"capture cell %d %h %h",cell_addr,raw_cell,words_in[cell_addr]);
     words_seen++;
   end
 end
 task capture_rows;
   reg [63:0] raster;reg [15:0] cell_bits;integer descriptor;
   string filename;
   filename=$sformatf("frame%0d.geometry",g+904);
   input_fd=$fopen(filename,"rb");rc=$fread(source,input_fd);$fclose(input_fd);
   if(rc!=5741)$fatal(1,"geometry");
   patches=source[5740];objects=source[5732];exceptions=source[5734];
   input_fd=$fopen($sformatf("frame%0d.raw",g+904),"rb");
   rc=$fread(pixels,input_fd);$fclose(input_fd);if(rc!=patches*256)$fatal(1,"raw");
   if(g==1)return_fd=$fopen("returns","w");
   @(negedge rawclk);next_gen=g;begin_frame=1;@(negedge rawclk);begin_frame=0;
   records_in=0;source_reads=0;row_writes=0;returned_raw=-1;
   commits_seen=0;words_seen=0;
   for(int j=0;j<n;j++)begin
     expected_columns[j]=getnum();
     for(int k=0;k<33;k++)words_in[j*33+k]=getnum();
   end
   frame_gen=g;
   for(int y=0;y<224;y++)begin
     row_id=y;descriptor=source[2112+y];raster=fetched(3872+8*y,8);
     column={raster[10],raster[4:0]};patched=raster[49];
     if(!patched)for(int k=0;k<33;k++)begin
       cell_bits=words_in[(descriptor>>3)*33+k];
       evdata=0;evdata[63]=cell_bits[13];evdata[12:0]=cell_bits[12:0];
       evdata[42:41]=cell_bits[15:14];evdata[40:33]=k;evdata[32:25]=y;evdata[15:13]=descriptor[2:0];
       ev=1;@(negedge rawclk);
     end
     ev=0;commit_row=1;@(negedge rawclk);commit_row=0;
     // Use a tighter row spacing than a 341-dot NES scanline.
     repeat(170)@(negedge rawclk);
   end
   end_scene=1;@(negedge rawclk);end_scene=0;@(negedge rawclk);
   if(!owned || !geom_valid || native_groups!=n || words_seen!=33*n || commits_seen!=n)
      $fatal(1,"compact g=%d e=%h groups=%d words=%d",g,native_errors,native_groups,words_seen);
   origin_raw=raw_ticks;row_writes=words_seen;
`ifdef TRACE1190
   if(!timing_fd)begin timing_fd=$fopen("input-timing","w");wire_fd=$fopen("d1.hex","w");end
   meta_tick=-1;raw_tick=-1;end_input_tick=-1;commit_tick=-1;prepare_tick=-1;map_pop=-1;
`endif
`ifdef QUEUE1190
   fork
`ifdef RAM1191
     begin
       // Host is stalled at STOP. The directed test owns reset/recovery.
       if($test$plusargs("stop_write") && g==3)begin
         #100000000;$fatal(1,"mid-write STOP timeout");
       end else drain_input();
     end
`else
     drain_input();
`endif
     begin
       wait(returned_raw>=0);
       for(int i=0;i<1056;i++)compact.maps[i]=16'hdead;
       for(int i=0;i<5741;i++)source[i]=8'hde;
       for(int i=0;i<patches*256;i++)pixels[i]=8'had;
     end
   join
`else
   drain_input();
`endif
`ifdef TRACE1190
   if(meta_tick<origin_raw || (patches!=0 && raw_tick<origin_raw) || commit_tick<prepare_tick || prepare_tick<end_input_tick || map_pop<origin_raw)$fatal(1,"trace incomplete");
   $fdisplay(timing_fd,"%d %d %d %d %d %d %d %d",g+904,map_pop-origin_raw,meta_tick-origin_raw,raw_tick<0?-1:raw_tick-origin_raw,end_input_tick-origin_raw,prepare_tick-origin_raw,commit_tick-origin_raw,returned_raw-origin_raw);
   $fflush(timing_fd);
`endif
   for(int t=0;t<100000 && returned_raw<0;t++)@(negedge rawclk);
   if(returned_raw<0 || row_writes!=33*n || !ownership.waiting_display)$fatal(1,"missing export commit");
   $fdisplay(return_fd,"%d %d %d %d %d %d %d %d",g+904,returned_raw-origin_raw,source_reads,records_in,row_writes,input_bytes,block_count,raw_ticks-returned_raw);$fflush(return_fd);
   // Reuse the original storage before ANY output E1 or tile-END is issued.
   for(int i=0;i<1056;i++)compact.maps[i]=16'hdead;
   for(int i=0;i<5741;i++)source[i]=8'hde;
   for(int i=0;i<patches*256;i++)pixels[i]=8'had;
 endtask
 task retire_export;
   @(negedge rawclk);retire=1;@(negedge rawclk);retire=0;
   if(lease_fault || ownership.waiting_display)$fatal(1,"display ownership");
 endtask

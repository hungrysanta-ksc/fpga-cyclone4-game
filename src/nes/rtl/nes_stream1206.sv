// SPDX-License-Identifier: MIT
// Restricted path for immutable ordinary tiles. Emit speculative map words
// and slot descriptors during capture. Commit only after seal and checked DMA.
// On cancel, discard the journal and reseed BOTH banks from a complete page.
module nes_stream1206 #(parameter bit SHARED_OBJ=0, PACKED_SLOTS=0)(
 input wire clk,reset,stop,start,seal,valid_geometry,
 input wire line,patched,changed,input wire [7:0] y,
 input wire [5:0] group_no,col,
 input wire copying,input wire [5:0] x,input wire [14:0] cell_in,
 input wire sprite,input wire [6:0] spr_index,input wire [48:0] spr_data,
 input wire [7:0] count,
 input wire [48:0] shared_data,input wire shared_grant,
 output wire shared_req,output wire [6:0] shared_index,output wire sampled,
 output wire map_put,obj_put,issue,output wire [10:0] word_at,
 output wire [15:0] value,output wire [31:0] oam,
 output wire [6:0] oam_index,output wire [7:0] slot,
 output wire [12:0] tag,output wire [7:0] mask,
 output reg done,fault
);
 localparam IDLE=0,POP=1,SEARCH=2,EMIT=3,READ_OBJ=4,CHECK=5,ADVANCE=6,WIPE=7;
 reg [2:0] state;
 (* ramstyle="M9K" *) reg [25:0] fifo[0:127];
 reg [7:0] rd,wr;
 wire [7:0] queued=wr-rd;
 reg [5:0] column;
 reg [4:0] grp;
 wire [5:0] cx=column+x;
 reg [48:0] held_piece;
 reg [25:0] cell_q;
 reg [7:0] nobj,index,number;
 reg [2:0] rank;
 reg [7:0] bg_size,obj_size;
 wire [20:0] q;
 wire free_valid;
 wire [6:0] free_index;
 wire wipe_last;
 reg [7:0] ptr,found;
 reg object,closed;
 reg [223:0] patches;
 reg [10:0] received;
 // The compact collector's synchronous read is stable in CHECK.
 // Latch it only when needed past that cycle. No request while stopped.
 assign shared_index=index[6:0];
 assign shared_req=SHARED_OBJ && state==READ_OBJ && !reset && !stop && !fault;
 wire [48:0] piece=(SHARED_OBJ && state==CHECK)?shared_data:held_piece;
 reg last_sample;
 assign sampled=!SHARED_OBJ || last_sample;
 generate if(SHARED_OBJ)begin: shared
   always @(posedge clk)begin
     if(reset || stop || start)last_sample<=0;
     else if(seal && !closed && count==0)last_sample<=1;
     // Hold ownership through the response, including the last multicast.
     else if(state==CHECK && rank==7 && index+1'b1==nobj)last_sample<=1;
     if(state==CHECK)held_piece<=shared_data;
   end
 end else begin: local_ram
   (* ramstyle="M9K" *) reg [48:0] sprites[0:127];
   always @(posedge clk)begin
     if(sprite && state!=IDLE && !reset && !stop && !fault && !start)sprites[spr_index]<=spr_data;
     if(state==READ_OBJ)held_piece<=sprites[index[6:0]];
   end
 end endgenerate
 wire [7:0] limit=object?obj_size:bg_size;
 wire [20:0] key={mask,tag};
 assign tag=object?piece[12:0]:cell_q[12:0];
 assign mask=object?piece[45:38]:8'hff;
 assign slot=found;
 wire [7:0] attr=piece[37:30];
 wire [7:0] flags={attr[7:6],1'b1,!attr[5],1'b0,attr[1:0],1'b0};
 assign oam={flags,slot,piece[20:13],piece[29:22]};
 assign oam_index=number[6:0];
 wire emit_live=state==EMIT && !reset && !stop && !fault;
 assign obj_put=emit_live && object;
 assign map_put=emit_live && !object;
 assign word_at=cell_q[25:15];
 assign value={4'b0010,cell_q[14:13],2'b00,slot};
 function automatic [6:0] lowest(input [127:0] bits);
   integer j;
   begin lowest=0;for(j=127;j>=0;j=j-1)if(bits[j])lowest=j[6:0];end
 endfunction
 // Select one aligned 16-line span instead of eight separate 224:1
 // multiplexers. Padding rejects set bits outside the visible rows.
 function automatic bad_mask(input [48:0] p,input [223:0] patch_rows);
   reg [8:0] top;
   reg [239:0] padded;
   reg [15:0] span;
   reg [7:0] blocked,selected;
   integer j;
   begin
     top=p[21:13]+9'd8;
     padded={8'hff,patch_rows,8'hff};
     span=padded[{top[7:3],3'd0}+:16];
     blocked=span[top[2:0]+:8];
     for(j=0;j<8;j=j+1)selected[j]=p[37]?p[45-j]:p[38+j];
     bad_mask=top>231 || selected==0 || |(selected & blocked);
   end
 endfunction
 // POP and CHECK prime one synchronous read. SEARCH consumes it and
 // issues only the next in-bounds address, never a parallel third port.
 wire [8:0] lookup=state==POP ? 9'd1 : state==CHECK ? 9'd256 :
                   (ptr+1'b1<limit ? {object,ptr}+9'd1 : 9'd0);
 generate if(PACKED_SLOTS)begin: packed_lookup
   // Read slot 383 at start. Each subsequent beat clears just the used
   // flag of the previous read, without ever reading the write address.
   // BG slot 0 is reserved. Sizes invalidate stale keys on STOP.
   (* ramstyle="M9K" *) reg [21:0] entries[0:383];
   reg [21:0] entry;
   reg [8:0] cursor;
   reg [7:0] first_unused;
   reg fresh;
   wire wiping=state==WIPE;
   wire [8:0] next_addr=start ? 9'd383 : wiping ? cursor-9'd1 : lookup;
   assign wipe_last=cursor==1;
   assign q=entry[20:0];
   assign issue=emit_live && fresh;
   assign free_valid=first_unused[7];
   assign free_index=first_unused[6:0];
   always @(posedge clk)begin
     entry<=entries[next_addr];
     if(start)cursor<=383;
     else if(wiping)cursor<=cursor-9'd1;
     if(!start && !reset && !stop && !fault && (wiping || emit_live))
       entries[wiping ? cursor : {object,found}]<=wiping ? {1'b0,q} : {1'b1,key};
     if(state==CHECK)first_unused<=0;
     if(state==SEARCH)begin
       // A later hit always beats a possible replacement. Only use the
       // saved index on a miss after all 128 OBJ keys have been visited.
       if(object && ptr<limit && !entry[21] && !free_valid)
         first_unused<={1'b1,ptr[6:0]};
       fresh<=ptr==limit || !entry[21];
     end
   end
 end else begin: legacy_lookup
   reg [255:0] used_bg;
   reg [127:0] used_obj;
   (* ramstyle="M9K" *) reg [20:0] dictionary[0:383];
   reg [20:0] entry;
   assign q=entry;
   assign wipe_last=1'b1;
   assign free_valid=|(~used_obj);
   assign free_index=lowest(~used_obj);
   assign issue=emit_live && !(object?used_obj[found[6:0]]:used_bg[found]);
   always @(posedge clk)begin
     entry<=dictionary[lookup];
     if(emit_live)dictionary[{object,found}]<=key;
     if(start)begin used_bg<=0;used_obj<=0;end
     else if(obj_put)used_obj[found[6:0]]<=1;
     else if(map_put)used_bg[found]<=1;
   end
 end endgenerate
 always @(posedge clk)begin
   if(reset||stop)begin
     state<=IDLE;done<=0;fault<=0;bg_size<=1;obj_size<=0;closed<=0;
   end else if(fault)begin
     done<=0;state<=IDLE;
   end else if(start)begin
     if(state!=IDLE)fault<=1;
     done<=0;object<=0;closed<=0;rd<=0;wr<=0;received<=0;
     patches<=0;state<=PACKED_SLOTS?WIPE:POP;
     number<=0;rank<=0;index<=0;
   end else if(state!=IDLE)begin
     if(line)begin
       if(patched)patches[y]<=1;
       if(!patched&&changed)begin
         column<=col;grp<=group_no[4:0];
         if(group_no>=32)fault<=1;
       end
     end
     if(copying)begin
       if(closed || queued>=128 || x>32)fault<=1;
       fifo[wr[6:0]]<={cx[5],grp,cx[4:0],cell_in};
       wr<=wr+1'b1;received<=received+1'b1;
     end
     if(sprite)begin
       if(closed)fault<=1;
     end
     if(seal && !closed)begin
       closed<=1;nobj<=count;
       if(!valid_geometry || received!=group_no*33 || count>128)fault<=1;
     end
     case(state)
       WIPE:if(wipe_last)state<=POP;
       POP:if(rd!=wr)begin
         cell_q<=fifo[rd[6:0]];rd<=rd+1'b1;
         ptr<=1;state<=SEARCH;
       end else if(closed)begin
         if(nobj==0)begin state<=IDLE;done<=1;end
         else begin object<=1;state<=READ_OBJ;end
       end
       SEARCH:if(ptr==limit)begin
         if(!object && &bg_size)fault<=1;
         else if(object && obj_size==128)begin
           if(!free_valid)fault<=1;
           found<={1'b0,free_index};
         end else begin
           found<=ptr;
           if(object)obj_size<=obj_size+1'b1;
           else bg_size<=bg_size+1'b1;
         end
         state<=EMIT;
       end else if(q==key)begin found<=ptr;state<=EMIT;end
       else begin
         ptr<=ptr+1'b1;
       end
       EMIT:begin
         if(object)begin
           number<=number+1'b1;state<=ADVANCE;
         end else state<=POP;
       end
       READ_OBJ:if(!SHARED_OBJ || shared_grant)state<=CHECK;
       CHECK:if(piece[48:46]!=rank)state<=ADVANCE;
       else begin
         if(bad_mask(piece,patches))fault<=1;
         ptr<=0;state<=SEARCH;
       end
       ADVANCE:begin
         state<=READ_OBJ;index<=index+1'b1;
         if(index+1'b1==nobj)begin
           index<=0;rank<=rank+1'b1;
           if(rank==7)begin
             if(number!=nobj)fault<=1;
             state<=IDLE;done<=1;
           end
         end
       end
       default: fault<=1;
     endcase
   end
 end
endmodule

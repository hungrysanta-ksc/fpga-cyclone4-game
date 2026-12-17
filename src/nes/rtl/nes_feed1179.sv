// SPDX-License-Identifier: MIT
// Borrow the collector's synchronous read address before export. One
// outstanding row mailbox, with a separate lifetime for its 33 cells.
// Both clocks share reset. After a veto, reset and reseed both consumers.
module nes_feed1179(
 input wire src,clk,reset,stop,begin_capture,commit,owned,geometry_valid,
 input wire [15:0] source_gen,generation,
 input wire [7:0] row,objects,exceptions,
 input wire [5:0] groups,palettes,col,
 input wire [2:0] subx,suby,
 input wire changed,patched,copy_busy,object_write,invalid,
 input wire [14:0] map_q,input wire [48:0] object_q,
 output wire [10:0] index,
 input wire [5:0] cell_addr,input wire [4:0] record_addr,
 input wire row_ready,prepared,ready,side_ok,bg_ok,consumer_fault,
 output reg [48:0] q,
 output wire line,bg_line,seal,approved,fault,
 output reg [7:0] y,count,output reg [8:0] x,output reg [2:0] fine,
 output reg [5:0] group_count,output reg changed_out,patch,
 output reg [4:0] group_id,output reg [5:0] column
);
 localparam IDLE=0,OBJ=1,WAIT_COPY=2,MAP=3,POST=4;
 reg [2:0] state;
 reg [5:0] pos,wa;
 reg [10:0] base;
 reg obj_d,we,live,locked,bad,req,consumed,done;
 reg [15:0] tag;
 reg [7:0] sy,sc;
 reg [8:0] sx;
 reg [2:0] sf;
 reg [5:0] sg,last_col;
 reg sch,sp,send_bg;
 reg [1:0] consumed_src,busy_src,req_host,bad_host,done_host;
 reg has_bg,in_bg,owner,reject,bg_lease;
 (* ramstyle="M9K" *) reg [48:0] snapshot[0:63];
 assign index=state==OBJ?{5'd0,pos}:base+{5'd0,pos};
 wire fetch=state==OBJ||state==MAP;
 always @(posedge src)begin
  if(we&&!reset&&!stop&&!bad)snapshot[wa]<=obj_d?object_q:{34'd0,map_q};
 end
 always @(posedge clk)if(owner||in_bg)q<=snapshot[owner?{1'b0,record_addr}:6'd28+cell_addr];

 // The request toggle is issued after the last RAM write. All bundled
 // metadata are held until the host has latched them. A new group cannot
 // overwrite the previous cells while the dictionary is still reading.
 always @(posedge src)begin
  if(reset)begin
   state<=IDLE;live<=0;bad<=0;we<=0;req<=0;done<=0;locked<=0;
   consumed_src<=0;busy_src<=0;pos<=0;base<=0;last_col<=0;
  end else begin
   consumed_src<={consumed_src[0],consumed};
   busy_src<={busy_src[0],bg_lease};
   we<=fetch;obj_d<=state==OBJ;wa<=state==OBJ?pos:6'd28+pos;
   if(stop)bad<=1;
   if(begin_capture)begin
    if(live||state!=IDLE||req!=consumed_src[1])bad<=1;
    tag<=source_gen+16'd1;live<=1;locked<=0;
   end
   if(live)begin
    if(source_gen!=tag||invalid||(locked&&object_write))bad<=1;
    if(commit)begin
     if(state!=IDLE||req!=consumed_src[1]||objects>28||exceptions!=0||
        (patched&&row<=169)||(changed&&!patched&&(busy_src[1]||groups>=29)))bad<=1;
     else begin
      sy<=row;sc<=objects;sg<=groups;sf<=suby;sch<=changed;sp<=patched;
      if(changed)last_col<=col;
      sx<={changed?col:last_col,subx};send_bg<=changed&&!patched;
      pos<=0;base<={groups[4:0],5'd0}+{5'd0,groups};
      if(row==169)begin
       if(!objects)bad<=1;
       locked<=1;state<=OBJ;
      end else state<=changed&&!patched?WAIT_COPY:POST;
     end
    end
    if(owned)begin
     if(!geometry_valid||!locked||groups!=29||palettes!=1||exceptions!=0||
        state!=IDLE||req!=consumed_src[1])bad<=1;
     else done<=!done;
     live<=0;
    end
   end
   case(state)
    OBJ:if(pos+1'b1==sc[5:0])begin pos<=0;state<=send_bg?WAIT_COPY:POST;end
        else pos<=pos+1'b1;
    WAIT_COPY:if(!copy_busy)state<=MAP;
    MAP:if(pos==32)begin state<=POST;pos<=0;end else pos<=pos+1'b1;
    POST:begin req<=!req;state<=IDLE;end
    default:;
   endcase
  end
 end
 reg pending,seen;
 assign fault=stop||bad_host[1]||consumer_fault||reject;
 assign line=pending&&!fault;
 assign bg_line=has_bg&&!owner&&!fault&&row_ready;
 assign seal=done_host[1]!=seen&&!fault&&ready&&prepared&&!pending&&!has_bg&&!in_bg;
 assign approved=!fault&&side_ok&&bg_ok;
 always @(posedge clk)begin
  if(reset)begin
   req_host<=0;bad_host<=0;done_host<=0;seen<=0;consumed<=0;
   pending<=0;owner<=0;has_bg<=0;in_bg<=0;reject<=0;bg_lease<=0;
  end else begin
   req_host<={req_host[0],req};bad_host<={bad_host[0],bad};done_host<={done_host[0],done};
   if(stop||consumer_fault)reject<=1;
   if(req_host[1]!=consumed)begin
    if(tag!=generation||pending||(send_bg&&(has_bg||in_bg)))reject<=1;
    consumed<=req_host[1];pending<=1;
    y<=sy;count<=sc;fine<=sf;x<=sx;group_count<=sg;patch<=sp;changed_out<=sch;
    if(sy==169)owner<=1;
    if(send_bg)begin bg_lease<=1;has_bg<=1;column<=sx[8:3];group_id<=sg[4:0];end
   end else pending<=0;
   if(owner&&ready)owner<=0;
   if(bg_line)begin in_bg<=1;has_bg<=0;end
   else if(in_bg&&(row_ready||prepared))begin in_bg<=0;bg_lease<=0;end
   if(done_host[1]!=seen)begin
    if(tag!=generation||!seal)reject<=1;
    seen<=done_host[1];
   end
  end
 end
endmodule

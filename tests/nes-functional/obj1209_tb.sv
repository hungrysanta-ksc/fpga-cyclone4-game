// SPDX-License-Identifier: MIT
`timescale 1ns/1ps
module obj1209_tb;
 bit clk,reset,stop,start,owned,release_request,querying;
 bit [6:0] query_index;
 wire [6:0] shared_index,read_index;
 wire shared_req,shared_grant,release_frame,fault,sampled,done,obj_put;
 wire [12:0] tag;
 wire [6:0] oam_index;
 reg [48:0] data;
 reg [7:0] count=128;
 integer n,cycles,collisions,reads;
 always #5 clk=~clk;
 always @(posedge clk)data<={read_index[2:0],8'hff,25'd0,6'd0,read_index};
 nes_obj1209 arbiter(.capture_begin(start),.valid(1'b1),.source_free(sampled),.*);
 `ifdef SLOTS1210
 nes_stream1206 #(.SHARED_OBJ(1),.PACKED_SLOTS(1))
 `else
 nes_stream1206 #(.SHARED_OBJ(1))
 `endif
 slots(.clk(clk),.reset(reset),.stop(stop),.start(start),
   .seal(owned),.valid_geometry(1'b1),.line(1'b0),.patched(1'b0),.changed(1'b0),
   .y(8'd0),.group_no(6'd0),.col(6'd0),.copying(1'b0),.x(6'd0),.cell_in(15'd0),
   .sprite(1'b0),.spr_index(7'd0),.spr_data(49'd0),.count(count),
   .shared_data(data),.shared_grant(shared_grant),.shared_req(shared_req),
   .shared_index(shared_index),.sampled(sampled),.fault(fault),.done(done),
   .obj_put(obj_put),.tag(tag),.oam_index(oam_index),.map_put(),.issue(),
   .word_at(),.value(),.oam(),.slot(),.mask());
 task automatic step;@(negedge clk);endtask
 task automatic seed;
   begin
     stop=1;owned=0;querying=0;step();stop=0;start=1;step();start=0;
     owned=1;release_request=1;step();release_request=0;
   end
 endtask
 initial begin
   reset=1;step();reset=0;
   seed();wait(shared_req);stop=1;#1;
   if(shared_grant || !release_frame)$fatal(1,"STOP while deferred");
   @(posedge clk);step();if(arbiter.pending || sampled || done || obj_put)$fatal(1,"stale pending");
   seed();cycles=0;n=0;collisions=0;reads=0;
   while(!done)begin
     if(fault || cycles++>30000)$fatal(1,"stuck");
     if(shared_req)begin
       querying=1;query_index=shared_index+7'd1;#1;
       if(shared_grant || read_index!=query_index || release_frame)$fatal(1,"export priority");
       step();collisions++;
       if(!shared_req || data[6:0]!=query_index || shared_index+7'd1!=query_index)$fatal(1,"lost retry");
       query_index=shared_index;#1;
       if(!shared_grant || read_index!=shared_index)$fatal(1,"shared retry");
       reads++;
     end else querying=0;
     if(obj_put)begin
       if(oam_index!=n || tag!=(n/16+(n%16)*8))$fatal(1,"reordered OBJ %d",n);
       n++;
     end
     if(release_frame)begin
       if(reads!=1024 || !sampled)$fatal(1,"early release");
       owned=0;
     end
     step();
   end
   if(owned || n!=128 || collisions!=1024 || arbiter.pending)$fatal(1,"missing completion");
   count=0;seed();#1;
   if(!release_frame || !sampled)$fatal(1,"empty");
   $display("PASS1209 arbitration %d",collisions);$finish;
 end
 initial begin #500000;$fatal(1,"timeout");end
endmodule

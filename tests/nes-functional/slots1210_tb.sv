// SPDX-License-Identifier: MIT
`timescale 1ns/1ps
module slots1210_tb;
 bit clk,reset,stop,start,seal,sprite,read_n=1;
 bit [6:0] spr_index;
 bit [48:0] spr_data;
 bit [7:0] count;
 bit [23:0] address;
 wire [7:0] dout;
 wire selected,source_free,fault,retired;
 reg [31:0] want[0:255];
 integer checked=0,compared=0;
 always #5 clk=~clk;
 task automatic step;@(negedge clk);endtask

 // Read every byte through the actual side window, including both last
 // words. No map writes are necessary to exercise the full 128 OBJ slots.
 nes_port1207 #(.PACKED_SLOTS(1)) port(
   .clk(clk),.reset(reset),.stop(stop),.start(start),.seal(seal),
   .valid_geometry(1'b1),.generation(16'd1),.groups(6'd0),
   .line(1'b0),.patched(1'b0),.changed(1'b0),.y(8'd0),.col(6'd0),
   .copying(1'b0),.x(6'd0),.cell_in(15'd0),.sprite(sprite),.spr_index(spr_index),
   .spr_data(spr_data),.shared_data(49'd0),.shared_grant(1'b0),
   .shared_req(),.shared_index(),.count(count),.unsupported(1'b0),
   .address(address),.read_n(read_n),.write_n(1'b1),.din(8'd0),
   .dout(dout),.selected(selected),.source_free(source_free),.fault(fault),.retired(retired));

 // Two persistent dictionaries, one using the 1209 bitmap. The first
 // sprite arrives during the wipe, but the searches start after it.
 wire [1:0] done,bad,obj,request;
 wire [7:0] slot[0:1];
 wire [12:0] tag[0:1];
 bit fresh,flush,close_job;
 for(genvar k=0;k<2;k++) begin: compare
   nes_stream1206 #(.PACKED_SLOTS(k==1)) look(
     .clk(clk),.reset(reset),.stop(flush),.start(fresh),.seal(close_job),
     .valid_geometry(1'b1),.line(1'b0),.patched(1'b0),.changed(1'b0),.y(8'd0),
     .group_no(6'd0),.col(6'd0),.copying(1'b0),.x(6'd0),.cell_in(15'd0),
     .sprite(sprite),.spr_index(spr_index),.spr_data(spr_data),.count(count),
     .shared_data(49'd0),.shared_grant(1'b0),.shared_req(),.shared_index(),
     .sampled(),.map_put(),.obj_put(obj[k]),.issue(request[k]),.word_at(),.value(),
     .oam(),.oam_index(),.slot(slot[k]),.tag(tag[k]),.mask(),.done(done[k]),.fault(bad[k]));
 end
 function automatic [12:0] key(input integer stage,i);
   case(stage)
     0:key=i+1;
     1:key=i<64 ? 128-i : 1000+i;
     2:key=i<64 ? 1064+i : 1064+(i%64);
     3:key=i<127 ? 1064 : 3000;
     default:key=4000+i;
   endcase
 endfunction
 task automatic feed(input integer stage);
   begin
     count=128;
     for(integer i=0;i<128;i++)begin
       sprite=1;spr_index=i;
       spr_data={i==127?3'd7:3'd0,8'hff,8'd0,i[7:0],9'd0,key(stage,i)};
       step();
     end
     sprite=0;
   end
 endtask
 task automatic compare_page(input integer stage);
   integer n;
   begin
     fresh=1;step();fresh=0;
     feed(stage);repeat(260)step();close_job=1;step();close_job=0;n=0;
     while(done!=3)begin
       if(bad!==0 || done[0]!==done[1] || obj[0]!==obj[1] || request[0]!==request[1])
         $fatal(1,"ordering %d %d",stage,n);
       if(obj[0])begin
         if(tag[0]!==key(stage,n) || tag[0]!==tag[1] || slot[0]!==slot[1] ||
             request[1]!==((stage!=2 || n<64) && (stage!=3 || n==0 || n==127)))
            $fatal(1,"choice %d %d",stage,n);
         if(stage==1 && slot[1]!=(n<64 ? 127-n : n-64))$fatal(1,"lowest");
         if(stage==3 && slot[1]!=(n==127 ? 1 : 0))$fatal(1,"repeated key");
         n++;compared++;
       end
       step();
     end
     if(n!=128 || bad)$fatal(1,"count");
   end
 endtask
 task automatic launch;
   begin
     wait(!port.busy);step();start=1;step();start=0;feed(0);seal=1;step();seal=0;
   end
 endtask
 initial begin
   reset=1;step();reset=0;
   compare_page(0);compare_page(1);compare_page(2);compare_page(3);
   fresh=1;step();fresh=0;repeat(190)step();flush=1;step();flush=0;
   compare_page(4);
   launch();
   wait(port.blocked);step();
   if(port.finished)$fatal(1,"early completion");
   stop=1;#1;
   if(port.combined.side.write_enable)$fatal(1,"STOP write");
   step();stop=0;
   if(port.blocked || port.finished || port.plans!=0)$fatal(1,"stale pending");
   launch();
   address=24'h410800;read_n=0;
   while(!port.finished)begin
     if(fault || dout!==0)$fatal(1,"invalid side visibility");
     step();
   end
   if(port.blocked || port.plans!=128 || fault)$fatal(1,"partial");
   for(integer i=0;i<128;i++)begin
     want[i]={3'b001,i[7:0],key(0,i),8'hff};
     want[128+i]={8'h30,i[7:0],8'd0,i[7:0]};
   end
   for(integer i=0;i<1024;i++)begin
     address=24'h410800+i;step();
     if(!selected || dout!==want[i/4][(i%4)*8+:8])$fatal(1,"side byte %d %h",i,dout);
     checked++;
   end
   $display("PASS1210 choices=%0d bytes=%0d",compared,checked);$finish;
 end
 initial begin repeat(150000)step();$fatal(1,"timeout");end
endmodule

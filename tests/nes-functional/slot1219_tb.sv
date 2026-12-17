// SPDX-License-Identifier: MIT
`timescale 1ns/1ps
module slot1219_tb;
 reg clk=0,host=0,reset=1,stop=0;
 always #5 clk=!clk;
 initial begin if($test$plusargs("SHIFT"))#1;forever #2 host=!host;end
 task automatic tick; @(negedge clk); endtask
 reg start=0,line=0,copying=0,seal=0,patched=0;
 reg [5:0] x=0;
 reg [7:0] y=0;
 reg [15:0] gen=16'h1256;
 reg [48:0] piece;
 reg [23:0] address=0;
 reg rd=1;
 wire ref_req,ref_wait,ref_live,cart_fault;
 wire [6:0] ref_idx;
 wire [31:0] ref_word;
 wire [15:0] ref_gen;
 wire [7:0] dout;
 nes_port1207 #(.SHARED_OBJ(1),.PACKED_SLOTS(1)) cart(
   .hreq(),.hwe(),.haddr(),.hdata(),.warm_map(),.shared_req(),.shared_index(),
   .source_free(),.selected(),.retired(),.reset(reset),.stop(stop),.start(start),.clk(clk),.seal(seal),.valid_geometry(1'b1),
   .hdone(1'b0),.hrdata(8'd0),.generation(gen),.groups(line?6'd0:6'd1),
   .line(line),.patched(patched),.changed(y==0),.y(y),.col(6'd0),
   .copying(copying),.x(x),.cell_in(15'h16ad),
   .sprite(1'b0),.spr_index(7'd0),.spr_data(49'd0),.shared_data(piece),.shared_grant(1'b1),
   .count(8'd1),.unsupported(1'b0),.address(address),.read_n(rd),.write_n(1'b1),.din(8'd0),
   .dout(dout),.fault(cart_fault),.ref_req(ref_req),.ref_idx(ref_idx),.ref_word(ref_word),
   .ref_wait(ref_wait),.ref_live(ref_live),.ref_gen(ref_gen));

 // Playback uses the same RAM and words as the live display. The directed
 // tests above/below it use the actual collector-facing port, including WE.
 reg checked=0,capture=0,owned=0,commit=0;
 reg [31:0] epoch=42;
 wire [15:0] leased_gen;
 wire [31:0] leased_epoch;
 wire early_read,legacy,export_ok,retire_ok,lost;
 nes_capture_lease201 owner(.waiting_display(),.pending_export(),.release_frame(),.clk(clk),.reset(reset),.stop(stop),.capture_begin(capture),
   .frame_owned(owned),.geometry_valid(owned),.frame_generation(capture?gen-16'd1:gen),
   .export_release(commit),.export_error(4'd0),.source_ready(1'b1),.source_is_rom(1'b1),
   .source_writing(1'b0),.live_epoch(epoch),.reader_drained(1'b1),.retire_commit(1'b0),
   .retire_generation(gen),.early_read(early_read),.lease_valid(legacy),.retire_permitted(retire_ok),
   .export_permitted(export_ok),.captured_generation(leased_gen),.captured_epoch(leased_epoch),.fault(lost));
 wire ordinary=!checked || legacy;
 wire [15:0] selected_gen=checked ? leased_gen : gen;
 reg replay=0,put=0;
 reg [6:0] loc;
 reg [31:0] desc;
 wire [31:0] ram;
 nes_side1210 side(.collision(),.blocked(),.clk(clk),.reset(reset||stop),.issue(put),.obj_put(1'b0),
   .plan_index(loc),.descriptor(desc),.oam_index(7'd0),.oam(32'd0),
   .read_index({1'b0,ref_idx}),.data(ram));
 reg valid=0,submit=0;
 reg [7:0] din;
 reg [9:0] length;
 reg [4:0] plans;
 reg [15:0] check;
 wire fault,ready,pv,tr,td,ev,shortform;
 wire [1:0] kind;
 wire [15:0] generation;
 wire [9:0] slot;
 wire [13:0] tag;
 wire [7:0] mask,alt;
 wire [47:0] rows;
 wire [111:0] extras;
 wire [4:0] idx;
 nes_plan_batch206 decoder(.hint(),.hint_tag(),.hint_mask(),.witness_host(),.witness_reject(),
   .plan_closed(),.retire_done(),.retire_commit(),.host_idle(),.end_generation(),.host_clk(host),.nes_clk(clk),.reset(reset),.stop(stop),
   .active(1'b1),.source_fault(1'b0),.retire_permitted(1'b1),.retire(1'b0),
   .write_valid(valid),.write_data(din),.write_ready(ready),.seal(submit),
   .seal_length(length),.seal_plans(plans),.seal_crc(check),.early_read(checked && early_read),.lease_valid(ordinary),
   .lease_generation(selected_gen),.fault(fault),.hint_ready(1'b1),.end_ready(1'b0),.end_valid(ev),
   .ref_req(ref_req),.ref_idx(ref_idx),.ref_word(replay?ram:ref_word),.ref_wait(ref_wait),
   .ref_live(replay?1'b1:ref_live),.ref_gen(replay?gen:ref_gen),
   .next_alt_row(idx[3:1]),.plan_valid(pv),.plan_ready(tr),.tile_done(td),
   .plan_short(shortform),.plan_generation(generation),.plan_kind(kind),.plan_slot(slot),
   .plan_tag(tag),.plan_mask(mask),.plan_rows(rows),.plan_alt_mask(alt),.plan_alt_tags(extras));
 wire req,tv,tf;
 wire [17:0] addr;
 wire [7:0] pix;
 wire [9:0] out_slot;
 wire [1:0] out_kind;
 wire [5:0] out_length;
 wire [15:0] out_generation;
 reg rsp=0;
 reg [17:0] reply;
 reg [7:0] chr[0:131071];
 always @(posedge clk)begin rsp<=req;reply<=addr;end
 nes_tile205 #(.EXTERNAL_PLAN(1)) tile(.clk(clk),.reset(reset),.stop(stop||fault),
   .lease_valid(ordinary || early_read),.lease_generation(selected_gen),.plan_valid(pv),.plan_ready(tr),
   .plan_short(shortform),.plan_generation(generation),.plan_kind(kind),.plan_slot(slot),
   .plan_tag(tag),.plan_mask(mask),.plan_rows(rows),.plan_alt_mask(alt),.plan_alt_tags(extras),
   .mem_idle(1'b1),.mem_ready(1'b1),.mem_request(req),.mem_address(addr),.mem_response(rsp),
   .mem_error(1'b0),.response_address(reply),.response_generation(gen),.from_rom(1'b1),
   .response_data(chr[reply[16:0]]),.second_plane(chr[reply[16:0]|17'd8]),
   .mem_cancel(),.mem_generation(),.out_slot(out_slot),.out_kind(out_kind),
   .out_length(out_length),.out_generation(out_generation),.busy(),.out_valid(tv),.out_ready(1'b1),.out_data(pix),.out_index(idx),.fault(tf),.done(td));
 reg [7:0] bytes[0:511];
 task automatic send(input integer n,amount);
   begin
     if(!replay)$display("SEND %d %d %t",n,amount,$time);
     length=n;plans=amount;check=16'hffff;
     for(int k=0;k<n;k++)begin
       @(negedge host);if(!ready)$fatal(1,"credit");
       valid=1;din=bytes[k];check=check^{din,8'd0};
       repeat(8)check=check[15]?(check<<1)^16'h1021:check<<1;
     end
     @(negedge host);valid=0;submit=1;
     @(negedge host);submit=0;
   end
 endtask
 task automatic refill(input integer row,position,input bit flipped,input [7:0] m);
   begin
     if(row<2 || row>221)$display("REFILL %d %d %t",row,position,$time);
     stop=1;repeat(2)tick();stop=0;rd=1;address=0;
     wait(!cart.busy);tick();start=1;tick();start=0;
     piece=0;piece[12:0]=13'h1933;piece[21:13]=position;
     piece[37]=flipped;piece[45:38]=m;
     for(int k=0;k<224;k++)begin
       line=1;y=k;patched=k==row;tick();line=0;
       if(k==0)begin
         copying=1;for(int c=0;c<33;c++)begin x=c;tick();end
         copying=0;
       end
     end
     seal=1;tick();seal=0;wait(cart.finished||cart_fault);tick();
   end
 endtask
 task automatic header(input integer at,j);
   begin bytes[at]=8'h84;bytes[at+1]=gen[7:0];bytes[at+2]=gen[15:8];bytes[at+3]=j;end
 endtask
 integer total=0,pixels=0;
 reg [7:0] golden[0:31];
 task automatic consume(input [31:0] expected,input bit compare_bytes);
   integer count;
   begin
     while(!pv && !fault)tick();
     if(fault || generation!==gen || {kind,slot[7:0],tag[12:0],mask}!==expected ||
        |slot[9:8] || tag[13] || !shortform || alt!==0 || rows!==48'hff6b646d2240)
       $fatal(1,"plan %d %h %h %h %h",gen,expected,slot,tag,mask);
     count=0;
     while(!td)begin
       if(tf||fault)$fatal(1,"reader");
       if(tv)begin
         if(out_generation!==gen || out_slot!==slot || out_kind!==kind || out_length!==(kind==1?32:16) ||
            count!=idx || (compare_bytes && pix!==golden[count]))$fatal(1,"CHR %d %d %d",gen,slot,count);
         count++;
       end
       tick();
     end
     if(count!=(expected[29]?32:16))$fatal(1,"length");
     if(compare_bytes)begin pixels+=count;total++;end
   end
 endtask
 integer fd,n,g,k,s,t,m,len,v;
 initial begin
   $readmemh("chr.hex",chr);
   repeat(6)tick();reset=0;
   // Fully patched lane, second span, flip, negative top, bottom sentinel.
   for(int r=1;r<=223;r++)begin
     refill(r,r-3,0,8'h08);
     if(!cart_fault)$fatal(1,"patch accepted %d",r);
   end
   refill(9,8,1,8'h40);if(!cart_fault)$fatal(1,"flip");
   refill(-1,-1,0,8'h01);if(!cart_fault)$fatal(1,"top");
   refill(-1,223,0,8'h02);if(!cart_fault)$fatal(1,"bottom");
   refill(-1,223,0,8'h01);if(cart_fault)$fatal(1,"last");
   refill(9,8,0,8'hfd);
   if(cart_fault || cart.plans!=2)$fatal(1,"cart");
   // Mix reference/legacy/reference. Occupy the RAM read port on the first.
   header(0,0);bytes[4]=8'h80;bytes[5]=gen;bytes[6]=gen>>8;
   bytes[7]=7;bytes[8]=0;bytes[9]=66;bytes[10]=0;header(11,1);
   address=24'h410a00;rd=0;send(15,3);wait(ref_req);
   repeat(6)begin tick();if(!ref_wait || pv || dout!==0)$fatal(1,"priority");end
   rd=1;
   consume({3'd0,8'd1,13'h16ad,8'hff},0);
   consume({3'd0,8'd7,13'd66,8'hff},0);
   consume({3'd1,8'd0,13'h1933,8'hfd},0);
   for(int j=0;j<5;j++)begin
     refill(-1,0,0,8'hff);
     header(0,j==0?2:j==1?128:0);
     if(j==2)bytes[1]++;
     if(j==3)begin rd=0;address=24'h410800;end
     send(j==4?3:4,1);
     if(j==3)begin
       wait(ref_req);tick();stop=1;#1;
       if(pv||ref_req||ref_live)$fatal(1,"STOP");rd=1;
     end else begin wait(fault || pv);if(pv)$fatal(1,"invalid reference");end
   end
   checked=1;
   for(int j=0;j<4;j++)begin
     owned=0;refill(-1,0,0,8'hff);
     capture=1;tick();capture=0;owned=1;repeat(2)tick();
     if(!early_read || !export_ok || retire_ok || legacy || leased_epoch!=epoch)$fatal(1,"early");
     header(0,0);
     if(j==0)begin
       bytes[4]=8'h83;bytes[5]=gen;bytes[6]=gen>>8;
       send(7,2);consume({3'd0,8'd1,13'h16ad,8'hff},0);wait(ev || fault);
       if(fault || retire_ok || legacy)$fatal(1,"terminal");
     end else if(j==1)begin
       bytes[0]=8'h80;bytes[3]=3;bytes[4]=0;bytes[5]=54;bytes[6]=0;
       send(7,1);wait(fault || pv);if(pv)$fatal(1,"legacy before COMMIT");
     end else if(j==2)begin
       send(4,1);wait(ref_req);epoch++;#1;
       if(early_read || tr || pv)$fatal(1,"epoch");
       repeat(4)tick();if(!lost || !fault)$fatal(1,"stale lease");
     end else begin
       commit=1;tick();commit=0;owned=0;tick();
       if(early_read || !legacy || !retire_ok || export_ok)$fatal(1,"handoff");
     end
   end
   // All 71 replays use the pre-COMMIT read grant. No ordinary lease.
   replay=1;fd=$fopen("requests.txt","r");
   while($fscanf(fd,"%d %d",g,n)==2)begin
     owned=0;stop=1;tick();gen=g-904;stop=0;capture=1;tick();capture=0;
     owned=1;repeat(10)tick();
     if(!early_read || legacy || retire_ok || selected_gen!==gen)$fatal(1,"replay owner");
     for(int j=0;j<n;j++)begin
       if($fscanf(fd,"%d %d %d %d %d",k,s,t,m,len)!=5)$fatal(1,"short record");
       for(int z=0;z<len;z++)begin
         if($fscanf(fd,"%d",v)!=1)$fatal(1,"pixel");
         golden[z]=v;
       end
       desc={2'b00,k[0],s[7:0],t[12:0],m[7:0]};loc=j;put=1;tick();put=0;
       header(0,j);send(4,1);consume(desc,1);
     end
   end
   $display("PASS1219 precommit refs %0d pixels %0d",total,pixels);$finish;
 end
 initial begin #8000000;
   if(total==0)$fatal(1,"stalled s=%d busy=%b fault=%b done=%b gen=%d bad=%b idx=%d checked=%d lease=%d ref=%d",cart.slots.state,cart.busy,fault,cart.finished,gen,decoder.bad,ref_idx,checked,early_read,ref_live);
   #32000000;$fatal(1,"timeout %d %d %d %d",total,cart_fault,decoder.state,cart.slots.state);end
endmodule

// Real E9 byte decoder, source, priority arbiter and tile formatter.
// Host writes synthetic plans for real captured tags. PSRAM is a response model.
module exrom1093_tb;
 bit h,c,rst=1,stop,w,seal,wrong;
 always #3 h=!h;
 initial begin if($test$plusargs("phase2"))#2; forever #7 c=!c;end
 logic [7:0] data,rom[0:1048575],buf8[0:17],rd;
 logic [15:0] crc;
 logic [9:0] len;
 wire ready,pv,pr,done,pfault,tfault,req,valid,shortform,hint;
 wire [15:0] tag,gen,ht;
 wire [9:0] slot;
 wire [1:0] kind;
 wire [47:0] rows;
 wire [7:0] mask,am,q;
 wire [7:0] hm;
 wire hint_ready;
 wire [15:0] out_gen;
 wire [1:0] out_kind;
 wire [9:0] out_slot;
 wire [5:0] out_len;
 wire [127:0] alt;
 wire [21:0] addr;
 wire [4:0] idx;
 wire [3:0] ahead=idx[3:0]+valid;
 logic [21:0] ack_addr;
 bit ack;
 nes_plan_batch206 plan(.host_clk(h),.nes_clk(c),.active(1'b1),.reset(rst),.stop(stop),
   .source_fault(1'b0),.retire(1'b0),.retire_permitted(1'b0),.end_ready(1'b0),
   .write_valid(w),.write_data(data),.write_ready(ready),.seal(seal),.seal_length(len),
   .seal_crc(crc),.seal_plans(5'd1),.lease_valid(1'b1),.lease_generation(16'h201),
   .plan_valid(pv),.plan_ready(pr),.tile_done(done),.plan_short(shortform),
   .plan_tag(tag),.plan_generation(gen),.plan_kind(kind),.plan_rows(rows),.plan_slot(slot),
   .plan_mask(mask),.plan_alt_mask(am),.plan_alt_tags(alt),.next_alt_row(ahead[3:1]),
   .end_generation(),.end_valid(),.host_idle(),.retire_commit(),.retire_done(),
   .witness_reject(),.witness_host(),.plan_closed(),.hint_mask(hm),
   .hint_ready(hint_ready),.hint(hint),.hint_tag(ht),.fault(pfault));
 nes_source_tile192 #(.EXTERNAL_PLAN(1)) source(.clk(c),.reset(rst),.stop(stop),
   .frame_owned(1'b1),.geometry_valid(1'b1),.source_ready(1'b1),.source_is_rom(1'b1),
   .source_writing(1'b0),.captured_epoch(32'd9),.live_epoch(32'd9),.frame_generation(16'h201),
   .chr_idle(1'b1),.chr_reply(1'b0),.chr_error(1'b0),.chr_ready(1'b0),
   .chr_req(),.chr_cancel(),.chr_addr(),.chr_gen(),.chr_q(8'd0),.chr_reply_addr(20'd0),.chr_reply_gen(16'd0),
   .hint(hint),.hint_tag(ht),.hint_mask(hm),.hint_ready(hint_ready),.evt905(),
   .cap_start(1'b0),.cap_seal(1'b0),.cap_sample(1'b0),.cap_generation(16'd0),.cap_data(8'd0),
   .cap_address(20'd0),.cap_release(1'b0),.cap_release_generation(16'd0),.cap_ready(),.cap_sample_ready(),
   .page963(1'b0),.page_base963(11'd0),.core_address(22'd0),.core_ready(),.core_response(),
   .core_error(),.core_response_address(),.core_data(),.bg_word(8'd0),.busy(),.drained(),
   .out_generation(out_gen),.out_kind(out_kind),.out_slot(out_slot),.out_length(out_len),
   .plan_valid(pv),.plan_ready(pr),.plan_short(shortform),.plan_tag(tag),.plan_generation(gen),
   .plan_kind(kind),.plan_rows(rows),.plan_slot(slot),.plan_mask(mask),.plan_alt_mask(am),
   .plan_alt_tags(alt),.qualified_slot(1'b1),.core_safe(1'b1),.core_request(1'b0),
   .mem_ready(!ack),.mem_response(ack),.mem_error(1'b0),.mem_response_address(ack_addr),
   .mem_data(rd),.mem_request(req),.mem_address(addr),.out_valid(valid),.out_ready(1'b1),
   .out_index(idx),.out_data(q),.done(done),.fault(tfault));
 integer count,seen,tiles,grants,fd,obj,hints;
 logic [15:0] want;
 bit mixed;
 function automatic [21:0] physical(input integer i);
   return 22'h200000+(((mixed && i==0)?16'hc000:want)<<4)+((i&1)*8)+(i>>1);
 endfunction
 always @(posedge c) begin
   ack<=req;
   if(req)begin
     if(addr!==physical(grants) || grants>=16)$fatal(1,"request %h expected %h",addr,physical(grants));
     grants++;
     ack_addr<=wrong?addr^22'h40000:addr;
     rd<=rom[addr[19:0]];
   end
   if(hint)begin if(ht!==want)$fatal(1,"hint alias");hints++;end
   if(valid)begin
     if(out_gen!==16'h201 || out_slot!==1 || out_kind!==obj[1:0] || out_len!==(obj?32:16))$fatal(1,"identity");
     if(wrong || stop || idx!==seen[4:0] || q!==(seen<16?rom[physical(seen)&'hfffff]:8'd0))$fatal(1,"tile byte %d",seen);
     seen++;
   end
 end
 task send(input bit corrupt);
   logic [47:0] ident;
   ident=48'hff6b646d2240;
   repeat(4)@(negedge h);
   grants=0;seen=0;crc=16'hffff;
   len=mixed?18:obj?8:7;
   buf8[0]=obj?8'h81:8'h80;buf8[1]=1;buf8[2]=2;buf8[3]=1;buf8[4]=0;
   buf8[5]=want[7:0];buf8[6]=want[15:8];buf8[7]=255;
   if(mixed)begin
     buf8[0]=0;buf8[1]=1;buf8[2]=1;buf8[3]=2;buf8[4]=1;buf8[5]=0;
     buf8[6]=want[7:0];buf8[7]=want[15:8];buf8[8]=255;
     for(int j=0;j<6;j++)buf8[9+j]=ident[j*8+:8];
     buf8[15]=1;buf8[16]=0;buf8[17]=8'hc0;
   end
   for(int i=0;i<len;i++)begin
     while(!ready)@(negedge h);
     w=1;data=buf8[i];crc^={data,8'd0};
     repeat(8)crc=crc[15]?(crc<<1)^16'h1021:crc<<1;
     @(negedge h);
   end
   w=0;seal=1;crc^=corrupt;@(negedge h);seal=0;
 endtask
 task check_tile;
   send(0);wait(done||pfault||tfault);@(negedge c);
   if(pfault||tfault||grants!=16||seen!=(obj?32:16))$fatal(1,"completion %h %d %d",want,grants,seen);
   tiles++;
   @(negedge c);
 endtask
 task restart;
   stop=1;repeat(8)@(negedge c);stop=0;repeat(10)@(negedge c);
 endtask
 initial begin
   tiles=0;hints=0;
   $readmemh("chr.hex",rom);
   repeat(8)@(negedge c);rst=0;repeat(10)@(negedge c);
   fd=$fopen("tiles.txt","r");if(!fd)$fatal;
   while($fscanf(fd,"%d %h",obj,want)==2)check_tile();
   if(!tiles)$fatal;
   $display("OBSERVED tiles=%0d hints=%0d",tiles,hints);
   obj=0;want=16'hffff;check_tile();
   want=16'h4000;mixed=1;check_tile();mixed=0;
   wrong=1;send(0);wait(tfault);if(seen!=0)$fatal;
   // Physical address mismatch is sticky until the common reader reset.
   @(negedge c);if(!source.arbiter.fault)$fatal;
   rst=1;repeat(6)@(negedge c);rst=0;restart();wrong=0;
   send(1);wait(pfault);if(grants!=0)$fatal;restart();
   send(0);wait(ack);@(negedge c);restart();if(seen!=0||done)$fatal;
   check_tile();
   $display("PASS large ExROM plan, mixed pair, alias, CRC and STOP");$finish;
 end
 initial begin #7000000;$fatal(1,"timeout tag=%h n=%d packet=%d tile=%d fault=%b%b",want,tiles,plan.state,source.tile.state,tfault,pfault);end
endmodule

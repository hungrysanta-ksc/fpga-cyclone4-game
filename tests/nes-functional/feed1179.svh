// SPDX-License-Identifier: MIT
// Inside geometry230_tb. The exporter stays idle. Source generation 1
// corresponds to displayed sequence 956 after the warm seed.
parameter integer PHASE=0,FAIL=0;
bit host,stop,seed,seed_map,seed_key,go,receipt;
reg [31:0] seed_serial;
reg [22:0] seed_word;
reg [15:0] seed_data;
reg [167:0] template_scroll;
reg [10:0] address;
reg [15:0] seq=956;
wire [15:0] target=955+generation;
wire [10:0] idx;
wire [48:0] q;
wire [5:0] cell_addr,column,groups_h;
wire [4:0] record_addr,group_id;
wire [7:0] y,count,addr,value;
wire [8:0] x;
wire [2:0] fine;
wire line,bg_line,seal,approved,fault,changed_h,patch;
wire row_ready,prepared,ready,side_ok,bg_ok,side_fault,bg_fault;
wire issue,obj_issue,write_byte;
wire [9:0] slot;
wire [6:0] obj_slot;
wire [20:0] key;
wire [12:0] tag;
wire [15:0] map_data;
wire inject=FAIL==1&&seq==957&&frame.row_commit&&frame.committed_row==222;
wire obj_wr=frame.compact.accept&&frame.compact.obj;
assign query_index={2'd0,idx};
nes_feed1179 feed(
 .src(clk),.clk(host),.reset(reset),.stop(stop),.begin_capture(capture_begin),
 .commit(frame.row_commit),.owned(owned),.geometry_valid(geometry_valid&&!(FAIL==3&&seq==957)),
 .source_gen(target^{15'd0,FAIL==4&&seq==957&&frame.row_commit}),.generation(seq),.row(frame.committed_row),.objects(object_count),
 .exceptions(exception_count),.groups(group_count),.palettes(palette_count),
 .col({frame.raster.line_v[10],frame.raster.line_v[4:0]}),
 .subx(frame.raster.line_fine),.suby(frame.compact.row_fine),
 .changed(frame.compact.changed),.patched(frame.row_patched),
 .copy_busy(frame.compact.copy_busy),.object_write(obj_wr||inject),
 .invalid(rom_fault||(!frame.row_patched&&frame.row_commit&&frame.raster.bank!=0)),
 .map_q(frame.compact.map_q),.object_q(frame.compact.object_q[48:0]),
 .index(idx),.consumer_fault(side_fault||bg_fault),.group_count(groups_h),
 .changed_out(changed_h),.*);
nes_bg1178 bg(.clk(host),.generation(seq),.previous(seq-16'd1),.ack_gen(seq),
 .seed_active(1'b0),.start(go),.ack(receipt),.row_valid(bg_line),.cell_data(q[15:0]),
 .approved(bg_ok),.fault(bg_fault),.*);
nes_side1177 obj(.clk(host),.generation(seq),.ack_generation(seq),.begin_frame(go),
 .seed_active(1'b0),.ack(receipt),.row_valid(line),.record_data(q),
 .issue(obj_issue),.approved(side_ok),.fault(side_fault),.group_count(groups_h),
 .changed(changed_h),.invalid(1'b0),.late_change(1'b0),.slot(obj_slot),.*);

initial begin
 #(PHASE*0.001);
 forever #5.952381 host=!host;
end
integer now_src=0,at_bg,at_obj,at_line,at_group,at_seal,base,port_count=0,reads=0;
integer at_approval,first_row,rf,ret,ack_at;
always @(posedge clk)begin
 now_src<=now_src+1;
 if(frame.row_commit&&frame.committed_row==0)first_row=now_src;
 if(frame.row_commit&&frame.committed_row==169)at_line=now_src;
 if(feed.fetch)begin
  if(query||frame.compact.copy_busy&&feed.state==3)$fatal(1,"collector conflict");
  reads++;
 end
 if(feed.we)begin
  if((feed.in_bg&&feed.wa>=28)||(feed.owner&&feed.wa<28))$fatal(1,"snapshot collision");
  port_count++;
 end
 if(owned&&feed.live)at_seal=now_src;
end
always @(posedge host)begin
 if(bg_line&&group_id==22)at_group=now_src;
 if(ready&&at_obj<0)at_obj=now_src;
 if(prepared&&at_bg<0)at_bg=now_src;
 if(approved&&at_approval<0)at_approval=now_src;
 if(approved&&fault)$fatal(1,"leaked seal");
 if(issue)$display("BG %0d %0d %0d",seq,slot,tag);
 if(obj_issue)$display("PLAN %0d %0d %0d %0d",seq,obj_slot,key[12:0],key[20:13]);
 if(write_byte)$display("BYTE %0d %0d %h",seq,addr,value);
end
task automatic step;
 @(negedge host);
endtask
task automatic preload;
 integer h,n;
 h=$fopen("seed.txt","r");
 if($fscanf(h,"%d%d",n,seed_serial)!=2)$fatal(1,"seed");
 repeat(6)@(negedge clk);reset=0;step();
 seed=1;
 repeat(n)begin
  if($fscanf(h,"%x",seed_word)!=1)$fatal(1,"obj");
  step();
 end
 seed=0;$fclose(h);
 h=$fopen("bg-seed.txt","r");
 if($fscanf(h,"%d",n)!=1)$fatal(1,"count");
 seed_key=1;
 repeat(n)begin
  if($fscanf(h,"%x",seed_data)!=1)$fatal(1,"key");
  step();
 end
 seed_key=0;seed_map=1;
 repeat(2048)begin
  if($fscanf(h,"%x",seed_data)!=1)$fatal(1,"page");
  step();
 end
 seed_map=0;$fclose(h);
 h=$fopen("scroll.txt","r");
 for(int j=0;j<21;j++)if($fscanf(h,"%h",template_scroll[j*8+:8])!=1)$fatal(1,"scroll");
 $fclose(h);rf=$fopen("return.txt","r");
endtask
reg [167:0] next_scroll;
always @(posedge host)if(write_byte&&addr>=116)next_scroll[(addr-116)*8+:8]<=value;
initial if(FAIL==2)begin
 wait(seq==957&&feed.owner);repeat(100)step();stop=1;step();stop=0;
end
initial begin
 preload();
 for(f=956;f<=957;f++)begin
  seq=f;at_obj=-1;at_bg=-1;at_approval=-1;at_group=-1;port_count=0;reads=0;
  if($fscanf(rf,"%d%d",ret,ack_at)!=2)$fatal(1,"times");
  wait(initialized);step();go=1;step();go=0;
  if(f==956)begin @(negedge clk);base=now_src;end
  while(now_src<base+(f-956)*357368)@(negedge clk);
  if(now_src!=base+(f-956)*357368)$fatal(1,"late arm");
  name=$sformatf("frame%0d.hex",f);$readmemh(name,stimulus);
  name=$sformatf("frame%0d.palette",f);$readmemh(name,palfile);palette=palfile[0];
  for(t=7*341+257;t<=232*341+1;t++)begin
   @(negedge clk);scanline=t/341;dot=t%341;drive=stimulus[t];ppu_ce=1;
   @(negedge clk);ppu_ce=0;repeat(2)@(negedge clk);
  end
  repeat(16)@(negedge clk);
  if(f==957&&FAIL!=0)begin
   if(!fault||at_approval!=-1||approved)$fatal(1,"veto");
   $display("PASS REJECT %0d",FAIL);$finish;
  end
  if(!owned||!geometry_valid||fault||!approved||at_approval<at_seal||
     port_count!=983||reads!=983||at_group<at_obj||at_obj<at_line||at_bg<at_obj)
   $fatal(1,"generation %d own %b geom %b fault %b/%b/%b/%b seal %d approval %d n %d y %d group %d",seq,owned,geometry_valid,feed.bad,feed.reject,side_fault,bg_fault,at_seal,at_approval,reads,y,group_id);
  $display("FEED %0d %0d %0d %0d %0d %0d %0d %0d %0d",seq,first_row-at_seal,at_line-at_seal,at_obj-at_seal,at_group-at_seal,at_bg-at_seal,at_approval-at_seal,port_count,at_seal-base);
  fd=$fopen($sformatf("page%0d.hex",seq),"w");
  step();
  for(int j=0;j<2048;j++)begin
   address=j;step();
   if($isunknown(map_data))$fatal(1,"unknown page word %d at %d",seq,j);
   $fdisplay(fd,"%04x",map_data);
  end
  $fclose(fd);
  while(now_src<at_seal+ret)@(negedge clk);
  if(now_src!=at_seal+ret||!approved)$fatal(1,"release");
  manual_release=1;@(negedge clk);manual_release=0;
  while(now_src<at_seal+ack_at)@(negedge clk);
  if(now_src!=at_seal+ack_at||!approved)$fatal(1,"retire");
  step();receipt=1;step();receipt=0;step();
  if(fault||approved)$fatal(1,"ack");
  template_scroll=next_scroll;
 end
 $display("PASS FEED1179");$finish;
end

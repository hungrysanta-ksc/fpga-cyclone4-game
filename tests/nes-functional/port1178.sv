// SPDX-License-Identifier: MIT
// One synchronous snapshot read per host clock. Model the collector filling
// snapshots before row_valid. Recheck the existing separate producer traces.
module port1178;
 bit clk,reset,stop,seed_key,seed_map,seed_active,start,seal,ack,row_valid;
 logic [15:0] generation,previous,ack_gen,seed_data;
 logic [10:0] address;
 logic [4:0] group_id;
 logic [5:0] column;
 wire [5:0] cell_addr;
 wire row_ready,prepared,approved,issue,fault;
 wire [9:0] slot;
 wire [12:0] tag;
 wire [15:0] map_data;
 logic [48:0] ram[0:63],q,wd;
 bit we,owner,seed,line,late_change;
 logic [5:0] wa;
 logic [22:0] seed_word;
 logic [31:0] seed_serial;
 logic [167:0] template_scroll;
 logic [7:0] y,count;
 logic [8:0] x;
 logic [2:0] fine;
 logic [5:0] group_count;
 logic changed,patch,invalid;
 wire [4:0] record_addr;
 wire [5:0] ra=owner?{1'b0,record_addr}:6'd28+cell_addr;
 wire [15:0] cell_data=q[15:0];
 wire write_byte,ready,side_ok,side_fault,obj_issue;
 wire [7:0] addr,value;
 wire [6:0] obj_slot;
 wire [20:0] key;
 nes_bg1178 bg(.*);
 nes_side1177 obj(.begin_frame(start),.row_valid(line),.ack_generation(ack_gen),
  .issue(obj_issue),.approved(side_ok),.fault(side_fault),.record_data(q),.slot(obj_slot),.*);
 always #5 clk=!clk;
 integer cycles=0;
 always @(posedge clk)begin
  cycles++;
  if(cycles>3000000)$fatal(1,"timeout");
  if(we)ram[wa]<=wd;
  q<=ram[ra];
  if(issue)$display("BG %0d %0d %0d",generation,slot,tag);
  if(obj_issue)$display("PLAN %0d %0d %0d %0d",generation,obj_slot,key[12:0],key[20:13]);
  if(write_byte)$display("BYTE %0d %0d %h",generation,addr,value);
 end
 task automatic step;
  @(negedge clk);
 endtask
 task automatic init;
  integer f,n;
  generation=956;previous=955;
  f=$fopen("seed.txt","r");
  if($fscanf(f,"%d%d",n,seed_serial)!=2)$fatal(1,"obj count");
  reset=1;step();reset=0;
  seed=1;
  repeat(n)begin
   if($fscanf(f,"%x",seed_word)!=1)$fatal(1,"obj");
   step();
  end
  seed=0;$fclose(f);
  f=$fopen("bg-seed.txt","r");
  if($fscanf(f,"%d",n)!=1)$fatal(1,"key count");
  seed_key=1;
  repeat(n)begin
   if($fscanf(f,"%x",seed_data)!=1)$fatal(1,"key");
   step();
  end
  seed_key=0;seed_map=1;
  repeat(2048)begin
   if($fscanf(f,"%x",seed_data)!=1)$fatal(1,"page");
   step();
  end
  seed_map=0;$fclose(f);
 endtask
 task automatic frame(input integer g);
  integer f,r,o,at_y,t,col,fx,gap,due,waited,at_bg;
  logic [48:0] v;
  previous=g-1;generation=g;ack_gen=g;
  f=$fopen($sformatf("capture%0d.txt",g),"r");
  r=$fopen($sformatf("shared%0d.txt",g),"r");
  for(int j=0;j<21;j++)if($fscanf(f,"%h",template_scroll[j*8+:8])!=1)$fatal(1,"template");
  start=1;step();start=0;
  due=cycles+100;
  for(integer k=0;k<224;k++)begin
   if($fscanf(f,"%d%d%d%d%d%d%d%d%d%d",t,y,patch,invalid,group_count,changed,fine,col,fx,count)!=10||k!=y)$fatal(1,"header");
   x=col*8+fx;
   if($fscanf(r,"%d%d",at_y,gap)!=2)$fatal(1,"axis");
   for(integer j=0;j<count;j++)begin
    if($fscanf(f,"%x",v)!=1)$fatal(1,"record");
    if(k==169)begin we=1;wa=j;wd=v;step();we=0;end
    if(k>169&&ram[j]!==v)late_change=1;
   end
   if(at_y)begin
    while(!row_ready&&cycles<due)step();
    if(!row_ready||$fscanf(r,"%d%d",group_id,column)!=2)$fatal(1,"overwrite");
    for(integer j=0;j<33;j++)begin
     if($fscanf(r,"%x",v)!=1)$fatal(1,"cell");
     we=1;wa=28+j;wd=v;step();we=0;
    end
   end
   while(cycles<due)step();
   if(cycles!=due||fault||side_fault)$fatal(1,"late %d",k);
   owner=(k==169);line=1;row_valid=at_y&&!owner;
   if(at_y)at_bg=cycles;
   step();line=0;row_valid=0;
   if(owner)begin
    if(!at_y)$fatal(1,"missing overlap");
    while(!ready&&!side_fault)step();
    waited=cycles-due;
    owner=0;row_valid=1;step();row_valid=0;
    $display("SHARED %0d %0d %0d",g,k,waited);
   end
   due+=gap;
   if(at_y&&group_id==28)begin
    while(!prepared&&!fault)step();
    $display("TAIL %0d %0d",g,cycles-at_bg);
   end
  end
  $fclose(f);$fclose(r);
  while(cycles<due)step();
  if(!prepared||!ready||approved||side_ok||cycles!=due)$fatal(1,"missed seal");
  seal=1;step();seal=0;
  if(!approved||!side_ok)$fatal(1,"rejected");
  o=$fopen($sformatf("shared%0d.hex",g),"w");
  for(integer j=0;j<2048;j++)begin
   address=j;step();$fdisplay(o,"%04x",map_data);
  end
  $fclose(o);
  ack=1;step();ack=0;
  if(approved||side_ok||fault||side_fault)$fatal(1,"retire");
 endtask
 initial begin
  init();frame(956);frame(957);
  $display("PASS PORT1178");
  $finish;
 end
endmodule

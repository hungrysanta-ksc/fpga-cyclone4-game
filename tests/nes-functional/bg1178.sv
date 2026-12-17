// SPDX-License-Identifier: MIT
module bg1178;
 bit clk,reset,stop,seed_key,seed_map,seed_active,start,seal,ack,row_valid;
 logic [15:0] generation,previous,ack_gen,seed_data,cell_data;
 logic [10:0] address;
 logic [4:0] group_id;
 logic [5:0] column;
 wire [5:0] cell_addr;
 wire row_ready,prepared,approved,issue,fault;
 wire [9:0] slot;
 wire [12:0] tag;
 wire [15:0] map_data;
 logic [15:0] cells[0:32];
 nes_bg1178 dut(.*);
 always #5 clk=!clk;
 always @(posedge clk)cell_data<=cells[cell_addr];
 integer ticks=0;
 always @(posedge clk)begin
  ticks++;
  if(ticks>1000000)$fatal(1,"timeout");
  if(issue)$display("BG %0d %0d %0d",generation,slot,tag);
 end
 task automatic step;
  @(negedge clk);
 endtask
 task automatic init;
  integer f,n;
  previous=955;generation=956;reset=1;step();reset=0;
  f=$fopen("bg-seed.txt","r");
  if($fscanf(f,"%d",n)!=1)$fatal(1,"seed");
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
  start=1;step();start=0;
  if(!row_ready)$fatal(1,"init");
 endtask
 task automatic rejected;
  step();
  if(!fault||approved||row_ready||issue||prepared)$fatal(1,"fault escaped");
 endtask
 task automatic frame(input integer mode);
  integer f,o,gap,t;
  f=$fopen($sformatf("rows%0d.txt",generation),"r");
  for(integer k=0;k<29;k++)begin
   if($fscanf(f,"%d%d%d",group_id,column,gap)!=3)$fatal(1,"row");
   foreach(cells[j])if($fscanf(f,"%x",cells[j])!=1)$fatal(1,"cell");
   if(!row_ready)$fatal(1,"busy");
   t=ticks;row_valid=1;step();row_valid=0;
   while(!fault&&!prepared&&!row_ready)step();
   if(fault||prepared!=(k==28)||ticks-t>gap)$fatal(1,"row %d %d/%d",k,ticks-t,gap);
   if(mode==0)$display("ROW %0d %0d %0d %0d",generation,k,ticks-t,gap);
  end
  $fclose(f);
  if(approved)$fatal(1,"early");
  if(mode==1)begin stop=1;step();stop=0;rejected();return;end
  // Independent observation of the frozen page. Idle time is compressed.
  o=$fopen($sformatf("page%0d.hex",generation),"w");
  for(integer j=0;j<2048;j++)begin
   address=j;step();$fdisplay(o,"%04x",map_data);
  end
  $fclose(o);
  seal=1;step();seal=0;
  if(!approved)$fatal(1,"seal");
  ack_gen=generation-mode;ack=1;step();ack=0;
  if(mode!=0)begin rejected();return;end
  if(approved||prepared||fault)$fatal(1,"ack");
 endtask
 initial begin
  init();seal=1;step();seal=0;rejected();
  init();group_id=1;row_valid=1;step();row_valid=0;rejected();
  init();generation=957;rejected();
  init();group_id=0;cells[0]='h8000;row_valid=1;step();row_valid=0;repeat(3)step();rejected();
  init();ack=1;step();ack=0;rejected();
  init();frame(1);
  init();frame(2);
  $display("BEGIN PAIR");
  init();frame(0);
  previous=956;generation=957;start=1;step();start=0;frame(0);
  $display("PASS BG1178 guards=7");
  $finish;
 end
endmodule

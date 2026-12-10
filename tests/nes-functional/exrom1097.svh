// Exercise the routed decoder and two real reader clocks at a late bank change.
// A bank change here is deliberately aligned to the last cart CE, not a replay
// of a recorded hardware failure.
wire [21:0] ppumem_addr=chr;
reg [4:0] div_cpu=1;
reg [2:0] div_ppu=1;
reg ppumem_read=0;
wire reset_noSS=!enable_reader,corepause_active=0,cpu_ce=div_cpu==12,cart_ce=div_cpu==10,ppu_ce=div_ppu==4;
wire cart_ppu_ready=valid_chr,cart_cpu_ready=1,prg_allow=0,mr_int=0;
wire [24:0] prg_linaddr=0;
wire [8:0] cycle=6;
@GUARD@
assign sprite_preview699=sprite;
task test_change(input int addr,value,target);
 integer holds; reg [21:0] prev;
 begin
  repeat(20)edge22();
  if(valid_chr!==1)$fatal(1,"prior tag %h",chr);
  prev=chr;
  competing=(addr=='h5124 || value==162);
  cpu=addr;data=value;wr=1;tick_cpu=1;div_cpu=10;div_ppu=2;
  if(competing)begin #1;if(!wreq || waddr!=0)$fatal(1,"missing CPU request");end
  edge22();wr=0;tick_cpu=0;div_cpu=11;div_ppu=3;#1;
  if(chr!==target || chr==prev || valid_chr!==0)$fatal(1,"remap %h %h",prev,chr);
  holds=0;
  while(sprite_wait && holds<16)begin edge22();holds++;end
  edge22();div_cpu=12;div_ppu=4;sample=1;edge22();sample=0;
  if($test$plusargs("old"))begin
   if(wfault!==1 || wcode!==2 || holds!=0)$fatal(1,"old did not fault");
  end else if(wfault!==0 || !valid_chr || actual_chr!==8'h5a || !holds || holds>15)
    $fatal(1,"incorrect sample %h %d %d",chr,holds,wcode);
  $display("CHANGE reg=%h prior=%h target=%h hold=%0d fault=%d",addr,prev,chr,holds,wcode);
  enable_reader=0;competing=0;div_cpu=1;div_ppu=1;repeat(10)edge22();
  if(wfault || sprite_wait || wreq || valid_chr)$fatal(1,"stop");
 end
endtask
initial begin
 tick();reset=0;
 write_reg('h5101,3);write_reg('h5104,2);write_reg('h5122,0);
 ppu='h80a;ppumem_read=1;enable_reader=1;
 test_change('h5122,175,'h22bc0a);
 write_reg('h5127,235);ppu='h1c0a;enable_reader=1;
 test_change('h5127,29,'h20740a);
 write_reg('h5104,1);repeat(3)read_ppu('h2012);read_ppu('h23c0);read_ppu('h2012);
 write_reg('h5c12,'h2a);read_ppu('h2012);ppu='h100a;enable_reader=1;
 test_change('h5130,1,'h26a00a);
 enable_reader=1;
 test_change('h5104,2,'h20000a);
 write_reg('h5130,0);write_reg('h5124,232);ppu='h1005;enable_reader=1;
 test_change('h5124,0,'h200005);
 ppu='h80a;enable_reader=1;
 test_change('h5122,162,'h22880a);
 enable_reader=1;repeat(20)edge22();
 ppu='h804;edge22();div_cpu=11;div_ppu=3;#1;
 if(!$test$plusargs("old") && !sprite_wait)$fatal(1,"missing hold before STOP");
 enable_reader=0;repeat(10)edge22();
 if(wfault || sprite_wait || valid_chr || wreq)$fatal(1,"STOP during pending read");
 div_ppu=1;div_cpu=1;enable_reader=1;repeat(20)edge22();
 if(!valid_chr || wfault)$fatal(1,"cold restart");
 $display("PASS ExROM changed pattern reads and STOP");
 $finish;
end

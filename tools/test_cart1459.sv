// SPDX-License-Identifier: MIT
module test1459;
 reg clk=0,reset=1,old=0;
 always #5 clk=~clk;
 reg [2:0] div_ppu;
 reg [4:0] div_cpu;
 wire cpu_ce=div_cpu==12,cart_ce=div_cpu==10,reset_noSS=reset,corepause_active=0;
 reg ppumem_read=0,rom_ready=0,rom_response=0;
 reg [21:0] ppumem_addr,rom_response_address;
 wire [21:0] rom_address;
 wire [63:0] fault_context;
 wire [7:0] ppu_data;
 wire cart_ppu_ready,fault,rom_request;
 wire [3:0] error_code;
 @GATE@
 wire sample=div_ppu==4 && ppumem_read;
 nes_rom_early svc(.clk(clk),.reset(reset),.ppu_prefetch_valid(1'b0),.ppu_prefetch_address('0),
  .cpu_address_valid(1'b0),.ppu_address_valid(1'b0),.cpumem_addr('0),.cpumem_read(1'b0),.cpu_sample(1'b0),
  .ppumem_addr(ppumem_addr),.ppumem_read(ppumem_read),.ppu_sample(sample),
  .ppu_data(ppu_data),.ppu_valid(cart_ppu_ready),.rom_ready(rom_ready),.rom_request(rom_request),
  .rom_address(rom_address),.rom_response(rom_response),.rom_error(1'b0),.rom_response_address(rom_response_address),
  .rom_data(8'h51),.fault_context(fault_context),.fault(fault),.error_code(error_code));
 task step;begin @(posedge clk);@(negedge clk);end endtask
 task exercise(input integer latency,input bit legacy,input bit wrong);
 integer t;
 begin
  reset=1;ppumem_read=0;rom_response=0;rom_ready=0;step();
  reset=0;ppumem_addr=22'h205c0a;ppumem_read=1;div_ppu=3;div_cpu=7;rom_ready=1;#1;
  if(!rom_request || rom_address!==ppumem_addr || !sprite_wait)$fatal(1,"grant");
  for(t=0;t<18;t=t+1)begin
   rom_ready=t==0;
   rom_response=t==latency;
   rom_response_address=ppumem_addr^wrong;
   #1;
   if(sample)begin
    if(legacy && fault_context!==64'he20040b814205c0a)$fatal(1,"context %h",fault_context);
    if(!legacy && latency<=16 && (!cart_ppu_ready || ppu_data!==8'h51))$fatal(1,"data");
    step();
    if(error_code!==((legacy || latency>16)?2:0))$fatal(1,"deadline %d",error_code);
    return;
   end
   old=legacy || !sprite_wait;
   step();
   if(wrong && t==latency)begin if(error_code!==4)$fatal(1,"tag");return;end
   if(old)begin div_ppu=4;div_cpu=8;end
  end
  $fatal(1,"stuck");
 end endtask

 reg ce=0,wr=0,preview=0,ss=0,restore=0;
 reg [9:0] idx;
 reg [2:0] lane;
 reg [63:0] din,saved[32:33];
 wire [7:0] dout;
 reg [15:0] cpu;
 reg [13:0] ppu;
 reg [7:0] data;
 wire [19:0] prg;
 wire [18:0] chr,pred;
 wire nt,irq;
 nes_cart1056 #(.MAPPER(22)) cart(.clk(clk),.reset(reset),.vrc2(1'b0),.ce(ce),.write_cpu(wr),
 .preview_write(preview),.cpu(cpu),.data(data),.ppu(ppu),.lookahead(ppu),
 .prg(prg),.chr(chr),.predicted_chr(pred),.nt_page(nt),.irq(irq),.checkpoint(ss),
 .state_write(restore),.state_word(din),.state_byte(dout),.state_reg(idx),.state_lane(lane));
 task write_v(input [15:0] a,input [7:0] v);begin
  cpu=a;data=v;wr=1;ce=1;step();wr=0;ce=0;
 end endtask
 task check_bank(input [15:0] a,input [5:0] bank);begin
  cpu=a;#1;if(prg!=={1'b0,bank,a[12:0]})$fatal(1,"PRG %h %h",a,prg);
 end endtask
 integer i,j,k,fd,kind,addr,val,checks,writes;
 initial begin
  exercise(4,1,0);
  for(i=1;i<=16;i++)exercise(i,0,0);
  exercise(20,0,0);exercise(3,0,1);
  reset=1;step();if(fault)$fatal(1,"reset");
  reset=0;rom_response=0;div_ppu=3;ppumem_addr=22'h220000;#1;if(sprite_wait)$fatal(1,"RAM");
  ppumem_addr=22'h3a0000;#1;if(sprite_wait)$fatal(1,"NT");
  ppumem_read=0;
  check_bank(16'hffff,63);check_bank(16'hc001,62);
  write_v('h8000,29);write_v('ha000,19);check_bank('h8000,29);check_bank('hafff,19);
  write_v('h9080,2);check_bank('h8002,62);check_bank('hc003,29);
  ppu='h800;write_v('h9000,1);if(!nt)$fatal(1,"mirror");
  write_v('h9000,0);if(nt)$fatal(1,"mirror");
  for(i=0;i<8;i++)begin
    ppu=i*1024+123;
    k='hb000+4096*(i/2)+128*(i%2);
    for(j=0;j<512;j++)begin
     write_v(k,j);
     cpu=k+64;data=j>>4;preview=1;#1;
     if(pred!==j*1024+123)$fatal(1,"prediction");
     preview=0;write_v(k+64,j>>4);
     if(chr!==j*1024+123)$fatal(1,"chr %d %d %h",i,j,chr);
    end
    write_v(k,i);write_v(k+64,2*i+(i%2)*16);
  end
  ss=1;
  for(i=32;i<=33;i++)for(j=0;j<8;j++)begin
    idx=i;lane=j;#1;saved[i][8*j+:8]=dout;
  end
  reset=1;step();reset=0;restore=1;
  for(i=32;i<=33;i++)begin idx=i;din=saved[i];step();end
  restore=0;ss=0;
  for(i=0;i<8;i++)begin
    ppu=i*1024+7;#1;if(chr!==(33*i+(i%2)*256)*1024+7)$fatal(1,"restore");
  end
  check_bank('hc000,29);
  write_v('hf000,15);write_v('hf040,15);write_v('hf080,6);ce=1;step();
  if(!irq)$fatal(1,"irq");write_v('hf0c0,0);if(irq)$fatal(1,"ack");
  reset=1;step();reset=0;checks=0;writes=0;
  fd=$fopen("pins.txt","r");
  if(!fd)$fatal(1,"no trace");
  while($fscanf(fd,"%h %h %h",kind,addr,val)==3)begin
   case(kind)
   0:begin write_v(addr,val);writes++;end
   1:begin cpu=addr;#1;if(prg!==val)$fatal(1,"PRG %d %h got %h exp %h",checks,addr,prg,val);checks++;end
   2:begin ppu=addr;#1;if(chr!==val)$fatal(1,"CHR %d %h got %h exp %h",checks,addr,chr,val);checks++;end
   default:$fatal(1,"unexpected event");
   endcase
  end
  $fclose(fd);
  if(checks!=2400*12 || writes==0)$fatal(1,"trace length");
  $display("Mesen VRC4c %d writes %d addresses",writes,checks);
  $display("PASS 1459 exact fault, late ROM, bounds, tag, reset, VRC4c 4096 CHR, PRG, restore, IRQ");
  $finish;
 end
endmodule

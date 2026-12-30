# SPDX-License-Identifier: MIT
"""Exercise the actual dirty writer including interruption and restore."""
from loader_cart1102 import run
from prepare_fps1440 import OUT, ARM

TB="""module checks;
 bit clk,reset,fill,live,wr,held,service,restore,slot;
 bit [17:0] boot,addr,offset;
 wire stable,invalid,blank,we_n;
 wire [18:0] bus;
 wire [7:0] d;
 bit [7:0] payload;
 bit [7:0] ram[0:65535];
 bit [7:0] shadow[0:65535];
 nes_pattern256 mirror(.clk(clk),.reset(reset),.clear_mem(fill),.boot(boot),
   .live(live),.rd(1'b0),.wr(wr),.slot(slot),.addr(addr),
   .value(payload),.service(service),.restore(restore),.offset(offset),.payload(payload),
   .ram_addr(bus),.we_n(we_n),.ram_q(ram[bus[15:0]]),.write_data(d),
   .held(held),.stable(stable),.blank_bg(blank),.read_addr(18'd0),.request(1'b0));
 always @(posedge clk) if(!we_n)begin
   if(bus[18])shadow[bus[15:0]]<=d;
   else ram[bus[15:0]]<=d;
 end
 task tick;#5;clk=1;#5;clk=0;endtask
 task refresh;
  held=0;
  for(int i=0;i<700000;i++)begin
    if(stable)break;
    slot=(i%7)!=1;tick();
  end
  if(!stable)$fatal(1,"refresh timeout");
  held=1;
 endtask
 task check_tile(input int tag,input bit expected);
   addr=tag*16;tick();
   if(blank!==expected)$fatal(1,"tag %d expected %b",tag,expected);
   for(int i=0;i<16;i++)if(shadow[16*tag+i]!==ram[16*tag+i])$fatal(1,"stale");
 endtask
 task write_byte(input bit via_slot,input int at,input byte b);
  offset=at;addr=at;payload=b;service=via_slot;restore=via_slot;live=!via_slot;wr=live;
  #1;if(!invalid || stable)$fatal(1,"not dirty");
  tick();service=0;restore=0;live=0;wr=0;repeat(4)tick();
  if(stable)$fatal(1,"early snapshot");
 endtask
 task clear_ram;
  reset=1;tick();reset=0;fill=1;boot=0;
  repeat(262144)begin tick();boot++;end
  fill=0;refresh();
 endtask
 bit clear,valid,allow;
 bit [63:0] ev;
 wire [63:0] folded;
 nes_blank_bg1440 share(.clk(clk),.clear(clear),.valid(valid),.blank(allow),
                        .fetch(ev),.compact_event(folded));
 initial begin
  clear_ram();
  for(int i=0;i<4096;i++)check_tile(i,1);
  for(int lane=0;lane<16;lane++)begin
   write_byte(lane[0],65520+lane,1<<(lane%8));
   addr=65520;tick();if(!blank)$fatal(1,"held copy changed");
   refresh();check_tile(4095,0);check_tile(4094,1);
   write_byte(!lane[0],65520+lane,0);
   refresh();check_tile(4095,1);
  end
  write_byte(0,0,1);held=0;slot=1;
  while(!(mirror.copying && mirror.cursor==12 && mirror.phase==0))tick();
  write_byte(1,0,0);write_byte(1,63,128);refresh();
  check_tile(0,1);check_tile(3,0);
  clear_ram();check_tile(3,1);
  clear=1;tick();clear=0;valid=1;allow=1;
  ev=64'h8000000000000031;tick();
  ev=64'h000002130080e002;#1;
  if(folded!==64'h800002130080e031)$fatal(1,"wrong BG");
  for(int i=0;i<3;i++)begin
    ev=64'd2 | (64'd1<<(i==0?49:i==1?56:61));#1;
    if(folded!==ev)$fatal(1,"sprite or split");
  end
  ev=2;allow=0;#1;if(folded!==ev)$fatal(1,"not blank");
  clear=1;tick();clear=0;allow=1;#1;if(folded!==ev)$fatal(1,"stale tag");
  $display("PASS dirty restore lanes and BG exclusions");$finish;
 end
 initial begin #20000000;$fatal(1,"timeout");end
endmodule
"""


WIDTHS="""module widths;
 bit clk,wr;
 bit [17:0] cursor;
 bit [7:0] val;
 wire a,b;
 nes_blank_index1440 #(.AW(13)) small_index(.clk(clk),.copy_byte(wr),
   .offset(cursor[12:0]),.lookup(cursor[12:4]),.value(val),.blank(a));
 nes_blank_index1440 #(.AW(18)) large_index(.clk(clk),.copy_byte(wr),
   .offset(cursor),.lookup(cursor[17:4]),.value(val),.blank(b));
 task tick;#5;clk=1;#5;clk=0;endtask
 initial begin
   wr=1;
   for(int n=0;n<262144;n++)begin
     cursor=n;
     val=(n[3:0]==4'hf && (n[17]^n[16]^n[12]^n[4]))?8'h01:8'h00;
     tick();
   end
   wr=0;
   for(int n=0;n<16384;n++)begin
     cursor=n*16;
     tick();
     if(b!==~(cursor[17]^cursor[16]^cursor[12]^cursor[4]))$fatal(1,"high alias");
     if(a!==~(cursor[12]^cursor[4]))$fatal(1,"low alias");
   end
   $display("PASS 8 and 256 KiB address coverage");$finish;
 end
endmodule
"""

if __name__=='__main__':
    run('blank',ARM/'cool','checks',TB,'nes_checkpoint_memory',OUT=OUT)
    run('widths',ARM/'cool','widths',WIDTHS,'nes_checkpoint_memory',OUT=OUT)

module bandai1135_tb;
 bit clk,reset=1,paused,wr,load,we,ce;
 bit [15:0] addr;
 bit [7:0] data;
 bit [13:0] ppu;
 bit [9:0] wordaddr;
 bit [12:0] lane;
 bit [63:0] wordin,saved[0:1];
 wire [63:0] result;
 wire [24:0] phys;
 wire [21:0] pattern,hint;
 wire irq,ok,a10,drive,commit,ready,accepted,valid;
 wire [7:0] dq,byteout,busout,q;
 bit [24:0] at;
 bit sr,sw;
 bit [7:0] sd;
 int writes;
 bit [7:0] boot[0:9727];
 int samples;
 cart_top dut(.cpu_ce(ce),.clk(clk),.reset(reset),.ce(ce),.paused(paused),.prg_ain(addr),.prg_din(data),
  .prg_write(wr),.prg_allow(ok),.prg_aout(phys),.chr_ain_orig(ppu),.chr_aout(pattern),
  .prg_bus_write(drive),.prg_dout(busout),.prg_from_ram(8'he7),.mapper_data_in(dq),
  .mapper_prg_write(commit),.mapper_data_out(byteout),
  .game158_preview_write(wr),.game148_hint_logic(ppu),.game148_hint_physical(hint),
  .irq(irq),.vram_a10(a10),.SaveStateBus_load(load),.SaveStateBus_Adr(wordaddr),
  .SaveStateBus_wren(we),.SaveStateBus_rst(1'b0),.SaveStateBus_Din(wordin),
  .Savestate_MAPRAMAddr(lane),.SaveStateBus_Dout(result));
 nes_checkpoint_memory #(.CHR_RAM(0)) mem(.clk(clk),.reset(reset),.paused(paused),
  .cpumem_addr(phys),.cpumem_write(commit || (ok && wr)),.cpumem_dout(commit ? byteout : data),
  .cpumem_din(dq),.ppumem_addr(22'd0),.ppumem_write(1'b0),.ppumem_dout(8'd0),
  .external_cpu_data(8'hff),.external_ppu_data(8'hff),.init_done(ready),
  .state_address(at),.state_read(sr),.state_write(sw),.state_wdata(sd),
  .state_accepted(accepted),.state_rvalid(valid),.state_rdata(q));
 always @(posedge clk)if(commit)begin
  if(phys<'h3c0000 || phys>'h3c007f || paused || load || reset)$fatal(1,"invalid EEPROM write");
  writes++;
 end
 task tick; #5;clk=1;#5;clk=0;endtask
 task step;ce=1;tick();ce=0;endtask
 task automatic put(input int a,v);
  addr=a;data=v;wr=1;repeat(4)tick();step();wr=0;
 endtask
 task cold;
  reset=1;tick();reset=0;repeat(8192)tick();if(!ready)$fatal(1,"scrub");
 endtask
 task snapshot;
  paused=1;
  for(int i=0;i<2;i++)for(int j=0;j<8;j++)begin
   wordaddr=32+i;lane=j;#1;saved[i][j*8+:8]=result[7:0];
  end
  paused=0;
 endtask
 task restore;
  paused=1;load=1;we=1;
  for(int i=0;i<2;i++)begin wordaddr=32+i;wordin=saved[i];tick();end
  load=0;we=0;paused=0;
 endtask
 task automatic port(input int v);put('h800d,v);endtask
 task startbit;port(0);port(64);port(96);port(32);port(0);endtask
 task stopbit;port(0);port(32);port(96);port(64);port(0);endtask
 task automatic send(input int v);
  port(v&1 ? 64:0);port(v&1 ? 96:32);port(v&1 ? 64:0);
 endtask
 task automatic checkbit(input int expected);
  addr='h6000;#2;
  if(!drive || ok || busout!==(8'he7|(expected<<4)))$fatal(1,"serial out %h expected %d",busout,expected);
 endtask
 task ack;port(64);port(96);checkbit(0);port(64);endtask
 task automatic address(input int n,r);
  startbit();for(int k=0;k<7;k++)send(n>>k);send(r);ack();
 endtask
 task automatic readbyte(input int n,interrupt);
  for(int k=0;k<8;k++)begin
   port(64);port(96);
   if(interrupt && k==3)begin snapshot();stopbit();restore();end
   checkbit((n>>k)&1);port(64);
  end
 endtask
 function automatic [7:0] value(input int n);value=n*11;endfunction
 initial begin
  cold();
  for(int n=0;n<16;n++)begin
   put('hfff8,n);addr='h8123;#1;if(!ok || phys!==n*16384+'h123)$fatal(1,"PRG");
   addr='hc456;#1;if(phys!=='h3c456)$fatal(1,"fixed PRG");
  end
  for(int n=0;n<256;n++)for(int k=0;k<8;k++)begin
   ppu=k*1024+43;wr=1;addr='h8000+k;data=n;#2;
   if(hint!=='h20002b+(n&127)*1024)$fatal(1,"preview");
   step();wr=0;#2;if(pattern!==hint || pattern!=='h20002b+(n&127)*1024)$fatal(1,"CHR");
  end
  for(int m=0;m<4;m++)begin
   put('h8009,m);
   for(int k=0;k<4;k++)begin
    ppu='h2000+k*1024;#1;
    if(a10!==(m<2?k[m]:m[0]))$fatal(1,"mirror");
   end
  end
  put('h800b,2);put('h800c,0);put('h800a,1);step();snapshot();
  step();if(irq)$fatal(1,"early");step();if(!irq)$fatal(1,"IRQ");
  restore();step();if(irq)$fatal(1,"early restore");step();if(!irq)$fatal(1,"IRQ restore");
  put('h800a,0);if(irq)$fatal(1,"clear");
  for(int n=0;n<128;n++)begin
   address(n,0);
   for(int k=0;k<8;k++)begin
    send(value(n)>>k);
    if(k==2)begin snapshot();stopbit();restore();end
   end
   ack();stopbit();
  end
  if(writes!=128)$fatal(1,"write count %0d",writes);
  paused=1;sr=1;
  for(int n=0;n<128;n++)begin
   at='h3c0000+n;tick();
   if(!accepted || !valid || q!==value(n))$fatal(1,"battery read %d %h",n,q);
  end
  sr=0;paused=0;cold();paused=1;sw=1;
  for(int n=0;n<128;n++)begin
   at='h3c0000+n;sd=value(n);tick();if(!accepted)$fatal(1,"battery write");
  end
  for(int n=128;n<8192;n++)begin
   at='h3c0000+n;sd='hcc;tick();if(!accepted)$fatal(1,"restore padding");
  end
  sw=0;sr=1;
  for(int n=128;n<8192;n++)begin
   at='h3c0000+n;tick();if(!valid || q!==0)$fatal(1,"save padding");
  end
  sr=0;paused=0;
  $readmemh("pins.txt",boot);
  for(int n=0;n<9728;n++)begin
   port(boot[n]);
   if(boot[n]==224)begin
    if(samples%9==0)checkbit(0);
    else checkbit((value(samples/9)>>(samples%9-1))&1);
    samples++;
   end
  end
  if(samples!=1152)$fatal(1,"boot scan");
  $display("PASS ROM boot 9728 port writes, 128 ACK, 1024 data bits, non-alias padding");
  for(int n=0;n<128;n++)begin
   address(n,1);readbyte(value(n),1);send(1);stopbit();
  end
  address(127,1);readbyte(value(127),0);send(0);readbyte(value(0),0);send(1);stopbit();
  address(3,0);repeat(4)send(0);stopbit();
  address(3,1);readbyte(value(3),0);send(1);stopbit();
  if(writes!=128)$fatal(1,"partial EEPROM write");
  $display("PASS Bandai 16 PRG, 2048 CHR, IRQ, mirroring, 128 EEPROM bytes cold, mid-write/read restore, sequential wrap, aborted write");
  $finish;
 end
endmodule

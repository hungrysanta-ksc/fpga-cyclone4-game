module voyage_pins1073;
 reg clk=0, reset=1, wr=0, tick_cpu=0, fetch=0, sprite=0;
 reg [13:0] lookahead=0; reg independent_hint=0;
 reg [15:0] cpu=0; reg [13:0] ppu=0; reg [7:0] data=0;
 wire [24:0] prg; wire [21:0] chr,hint; wire allow,nt,page,attr;
 wire [7:0] ppu_data,result,ex_scan;
 reg serial=0,paused=0,state_write=0, ram_scan=0, ram_write=0;
 reg [9:0] state_reg=0; reg [12:0] state_addr=0;
 reg [63:0] state_word=0; wire [63:0] state_result;
 reg [63:0] saved_regs[0:3];
 cart_top dut(.restore_bank(serial),.paused(paused),.clk(clk),.reset(reset),.ce(tick_cpu),.prg_read(!wr),.prg_write(wr),.prg_din(data),
   .prg_ain(cpu),.chr_ain_orig(ppu),.game148_hint_logic(independent_hint ? lookahead : ppu),.chr_read(1'b1),.ppu_fetch(fetch),
   .sprite_window(sprite),.tall_sprites(1'b0),.prg_aout(prg),.chr_aout(chr),.prg_allow(allow),
   .game148_hint_physical(hint),.vram_ce(nt),.vram_a10(page),.has_chr_dout(attr),.chr_dout(ppu_data),
   .prg_dout(result),.SaveStateBus_Adr(state_reg),.SaveStateBus_load(state_write),.SaveStateBus_wren(state_write),
   .SaveStateBus_Din(state_word),.SaveStateBus_Dout(state_result),.Savestate_MAPRAMactive(ram_scan),
   .Savestate_MAPRAMAddr(state_addr),.Savestate_MAPRAMRdEn(!ram_write),
   .Savestate_MAPRAMWrEn(ram_write),.Savestate_MAPRAMWriteData(data),.Savestate_MAPRAMReadData(ex_scan));
 task tick; #2;clk=1;#2;clk=0;#1;endtask
 task write_reg(input int a,v); cpu=a; data=v; wr=1; tick_cpu=1; tick(); wr=0;tick_cpu=0;endtask
 task read_ppu(input int a); ppu=a;fetch=1;tick();fetch=0;tick();endtask
 integer fd,k,a,v,count=0,writes=0;
 string trace;
 initial begin
   tick();reset=0;
   if(!$value$plusargs("trace=%s",trace))$fatal;
   fd=$fopen(trace,"r");if(!fd)$fatal;
   while($fscanf(fd,"%d %h %h\n",k,a,v)==3) begin
     cpu=a;ppu=a;#1;
     case(k)
       0:begin write_reg(a,v);writes++;end
       1:if(!allow || prg!==25'(v))$fatal(1,"ROM %h %h %h",a,v,prg);
       2:if(nt || chr!==22'('h200000+v) || chr!==hint)$fatal(1,"CHR %h %h %h",a,v,chr);
       3:if(!nt || {page,ppu[9:0]}!==11'(v))$fatal(1,"NT %h %h",a,v);
       4,5:if(!allow || prg!==25'((k==4?'h3c0000:'h3c2000)+v))$fatal(1,"RAM %d %h %h",k,a,prg);
       default:$fatal;
     endcase
     if(k!=0)count++;
   end
   if(count!=6120 || writes==0)$fatal;
   write_reg('h5104,1);write_reg('h5c12,'hff);
   cpu='h5204;#1;if(result!==0)$fatal;
   repeat(3)read_ppu('h2012);
   read_ppu('h23c0);read_ppu('h2012);
   if(result!==8'h40)$fatal(1,"frame start");
   ppu='h23c0;#1;if(!attr || ppu_data!==0)$fatal(1,"offscreen write");
   write_reg('h5c12,'hea);read_ppu('h2012);
   ppu='h23c0;#1;if(!attr || ppu_data!==8'hff)$fatal;
   ppu='h1a06;#1;if(chr!==22'h22aa06 || chr!==hint)$fatal(1,"extended %h",chr);
   sprite=1;write_reg('h5126,'h12);#1;if(chr!==22'h204a06)$fatal(1,"sprite %h",chr);
   independent_hint=1;lookahead='h0006;#1;
   if(hint!==22'h3fffff || chr!==22'h204a06)$fatal(1,"conflicting hint changed live ROM");
   ppu='h2001;lookahead='h1a0e;#1;if(hint!==22'h204a0e)$fatal(1,"idle mapper lookup");
   independent_hint=0;
   sprite=0;tick_cpu=1;cpu='h5204;repeat(3)tick();if(result!==0)$fatal(1,"idle");
   write_reg('h5205,201);write_reg('h5206,245);cpu='h5205;#1;
   if(result!==8'(201*245))$fatal;cpu='h5206;#1;if(result!==8'((201*245)>>8))$fatal;
   tick_cpu=0;paused=1;
   for(int i=0;i<4;i++)begin
     state_reg=32+i;
     for(int j=0;j<8;j++)begin state_addr=j;#1;saved_regs[i][8*j+:8]=state_result[7:0];end
   end
   reset=1;tick();reset=0;
   ram_scan=1;state_addr='h12;ram_write=1;data='hea;tick();ram_write=0;tick();
   if(ex_scan!==8'hea)$fatal(1,"checkpoint ExRAM");
   ram_scan=0;state_write=1;
   for(int i=0;i<4;i++)begin
     state_reg=32+i;state_word=saved_regs[i];serial=i<3;
     if(serial)for(int j=0;j<8;j++)begin data=saved_regs[i][8*j+:8];state_addr=j;tick();end
     else tick();
   end
   serial=0;
   state_write=0;
   for(int i=0;i<4;i++)begin
     state_reg=32+i;
     for(int j=0;j<8;j++)begin state_addr=j;#1;
       if(state_result[7:0]!==saved_regs[i][8*j+:8])$fatal(1,"checkpoint reg %d/%d",i,j);
     end
   end
   cpu='h5206;#1;if(result!==8'((201*245)>>8))$fatal;
   $display("PASS Voyage %0d writes, %0d address checks; ExRAM CPU/PPU, sprite isolation, status and multiply",writes,count);
   $finish;
 end
endmodule

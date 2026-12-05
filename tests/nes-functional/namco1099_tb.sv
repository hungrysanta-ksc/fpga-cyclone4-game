module namco1099_tb;
 bit clk,reset,ce,wr,rd,paused,restore,write_ram,half_size;
 logic [15:0] cpu;
 logic [13:0] ppu;
 logic [7:0] value;
 logic [9:0] word_id;
 logic [12:0] lane;
 wire [24:0] prg;
 wire [21:0] chr;
 wire [21:0] preview;
 wire [7:0] result,q;
 wire [15:0] audio;
 wire irq,allow;
 wire [63:0] saved;
 cart_top dut(.clk(clk),.reset(reset),.ce(ce),.paused(paused),.half_size(half_size),
 .prg_read(rd),.prg_write(wr),.prg_ain(cpu),.prg_din(value),.prg_dout(result),
 .prg_aout(prg),.prg_allow(allow),.irq(irq),.chr_ain_orig(ppu),.chr_aout(chr),
 .game148_hint_logic(ppu),.game148_hint_physical(preview),.restore_bank(restore),.audio_in(16'h8000),.audio(audio),
 .SaveStateBus_Adr(word_id),.SaveStateBus_Dout(saved),.Savestate_MAPRAMAddr(lane),
 .Savestate_MAPRAMWriteData(value),.Savestate_MAPRAMWrEn(write_ram),.Savestate_MAPRAMReadData(q));
 task tick;#1;clk=1;#1;clk=0;endtask
 task advance;tick();ce=1;tick();ce=0;endtask
 task put(input int a,v);cpu=a;value=v;wr=1;advance();wr=0;endtask
 task get(input int a,v);cpu=a;rd=1;tick();if(result!==v[7:0])$fatal(1,"read %h expected %h got %h",a,v,result);
   ce=1;tick();ce=0;rd=0;#1;if(result!==v[7:0])$fatal(1,"post-CE");endtask
 task cold;reset=1;tick();reset=0;endtask
 logic [7:0] snapshot[0:159];
 task slot;
   paused=1;
   for(int i=0;i<32;i++)begin word_id=32+i/8;lane=i%8;#1;snapshot[i]=saved[7:0];end
   for(int i=28;i<32;i++)if(snapshot[i]!==0)$fatal(1,"reserved byte %d",i);
   for(int i=0;i<128;i++)begin lane=i;tick();snapshot[32+i]=q;end
   cold();
   restore=1;
   for(int i=0;i<32;i++)begin word_id=32+i/8;lane=i%8;value=snapshot[i];tick();end
   restore=0;write_ram=1;
   for(int i=0;i<128;i++)begin lane=i;value=snapshot[32+i];tick();end
   write_ram=0;
   for(int i=0;i<32;i++)begin word_id=32+i/8;lane=i%8;#1;if(saved[7:0]!==snapshot[i])$fatal(1,"register %d",i);end
   for(int i=0;i<128;i++)begin lane=i;tick();if(q!==snapshot[32+i])$fatal(1,"wave RAM");end
   paused=0;
 endtask
 integer f,t,a,v,n=0,c=0,b=0,writes=0;
 initial begin
   half_size=$test$plusargs("half");cold();
   // ROM-backed name tables, CIRAM on the pattern bus, then force ROM.
   put('hc000,'h85);ppu='h2041;#1;
   if(chr!==(half_size?'h201441:'h221441))$fatal(1,"NT ROM");
   put('h8000,'he1);ppu=3;#1;
   if(chr!=='h3a0403)$fatal(1,"pattern CIRAM");
   put('he800,'h40);#1;
   if(chr!==(half_size?'h218403:'h238403) || preview!==chr)$fatal(1,"pattern ROM");
   slot();#1;if(preview!==chr)$fatal(1,"restore preview");
   cold();
   // CPU cycles here are directed. The Mesen trace is ordered, not timestamped.
   put('h5000,'hfd);put('h5800,'hff);advance();if(irq)$fatal;
   advance();if(!irq)$fatal;get('h5800,'hff);get('h5000,'hff);if(!irq)$fatal;
   put('h5800,0);if(irq)$fatal;
   put('he000,'h40);put('hf800,'h80);
   for(int i=0;i<128;i++)put('h4800,i^'h55);
   for(int i=0;i<128;i++)get('h4800,i^'h55);
   for(int i=0;i<16;i++)begin
    put('hf800,'h40+i);
    for(int j=0;j<4;j++)begin cpu='h6000+j*2048;wr=1;#1;if(allow!==!i[j])$fatal(1,"WRAM");wr=0;end
   end
   put('hf800,'h80);for(int i=0;i<128;i++)put('h4800,0);
   put('hf800,0);put('h4800,'hf0);
   put('hf800,'h7c);put('h4800,1);
   put('hf800,'h7f);put('h4800,15);
   put('he000,0);repeat(15)advance();
   if(dut.wave[125]!==1 || $signed(dut.dac)!==105)$fatal(1,"wave clock and sample %d %d",dut.wave[125],dut.dac);
   put('he000,'h40);put('hf800,'hfc);put('h4800,'hfd);put('h4800,3);
   put('he000,0);repeat(15)advance();
   if(dut.wave[125]!==0 || $signed(dut.dac)!==-120)$fatal(1,"short wave wrap");
   slot();cold();
   f=$fopen("trace.txt","r");if(!f)$fatal;
   while($fscanf(f,"%h %h %h",t,a,v)==3)case(t)
    0:begin put(a,v);writes++;end
    1:begin cpu=a;#1;if(prg!==v)$fatal(1,"PRG %h expected %h got %h",a,v,prg);n++;end
    2,3:begin ppu=a;#1;if(chr!==((t==2?'h200000:'h3a0000)+v) || (t==2 && preview!==chr))$fatal(1,"PPU %h expected %h got %h",a,v,chr);c++;end
    4:begin if(a!='h5800 || v!=255)$fatal;b++;end
    default:$fatal;
   endcase
   if(n<2800 || c<8500 || !writes || b!=(half_size?0:17349))$fatal;
   slot();
   $display("PASS N163 writes=%0d prg=%0d ppu=%0d recorded_irq_reads=%0d",writes,n,c,b);
   $finish;
 end
endmodule

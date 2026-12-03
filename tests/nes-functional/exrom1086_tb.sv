// Compare the active CHR data bus (including extended attributes), not just the two
// possible bank sets at frame end. Replay CPU status reads at the recorded PPU boundary.
module exrom1086_tb;
 bit clk,reset,wr,rd,fetch,tall,sprite,paused,restore,load,exwrite;
 logic [15:0] cpu;
 logic [13:0] ppu;
 logic [7:0] data;
 wire [7:0] result,attribute;
 wire irq,override_attr;
 wire [21:0] physical,hint;
 logic [63:0] slot[33:35];
 wire [63:0] saved;
 logic [9:0] word_id;
 logic [12:0] lane;
 cart_top dut(.clk(clk),.reset(reset),.ce(wr||rd),.paused(paused),
   .restore_bank(restore),.prg_read(rd),.prg_write(wr),.prg_ain(cpu),.prg_din(data),
   .prg_dout(result),.irq(irq),.chr_read(fetch),.ppu_fetch(fetch),.tall_sprites(tall),
   .sprite_window(sprite),.chr_ain_orig(ppu),.chr_aout(physical),.has_chr_dout(override_attr),
   .chr_dout(attribute),.game148_hint_logic(ppu),.game148_hint_physical(hint),
   .SaveStateBus_Din(slot[word_id]),.SaveStateBus_Dout(saved),.SaveStateBus_Adr(word_id),
   .SaveStateBus_wren(load),.SaveStateBus_load(load),.Savestate_MAPRAMactive(exwrite),
   .Savestate_MAPRAMWrEn(exwrite),.Savestate_MAPRAMAddr(lane),.Savestate_MAPRAMWriteData(data));
 task tick; #1;clk=1;#1;clk=0; endtask
 task write_reg(input int addr,val);
   cpu=addr;data=val;wr=1;tick();wr=0;
 endtask
 task read_status(input int expected);
   cpu='h5204;rd=1;#1;
   if(result!==expected[7:0])$fatal(1,"status expected=%h actual=%h",expected,result);
   tick();rd=0;
   if(irq)$fatal(1,"irq not cleared");
 endtask
 task sample(input int addr);
   ppu=addr;fetch=1;tick();fetch=0;tick();
 endtask
 task scanline;
   repeat(3) sample('h2100);
   sample('h23c0);sample(8);sample('h2000);
 endtask
 task roundtrip;
   paused=1;
   for(int w=33;w<=35;w++)for(int i=0;i<8;i++)begin
     word_id=w;lane=i;#1;slot[w][i*8+:8]=saved[7:0];
   end
   reset=1;tick();reset=0;
   for(int w=33;w<=35;w++)begin
     word_id=w;restore=1;
     for(int i=0;i<8;i++)begin lane=i;data=slot[w][i*8+:8];tick();end
     restore=0;load=1;tick();load=0;
   end
   paused=0;
 endtask
 reg [7:0] rom[0:1048575];
`ifdef JUMP1098
 `include "jump1098.svh"
`endif
 int fd,k,a,v,n=0,frm=0,checks=0,asserted=0,high=0,attr=0,patterns=0,errors=0,edges=0;
 bit ram_only,enabled;
 string path;
`ifdef OBSERVE1093
 integer pins;
 initial pins=$fopen("pins.txt","w");
`endif
 initial begin
   word_id=33;lane=0;ppu=0;cpu=0;data=0;reset=1;tick();reset=0;
   write_reg('h5203,1);scanline();read_status('h40);scanline();
   if(irq)$fatal(1,"masked IRQ");
   write_reg('h5204,'h80);if(!irq)$fatal(1,"missing pending");
   roundtrip();
   if(!irq || dut.extension.line_count!=1 || dut.extension.irq_target!=1)$fatal(1,"slot");
   sample(8);write_reg('h5204,0);read_status('hc0);sample(16);read_status('h40);
   sample(8);write_reg('h5203,2);write_reg('h5204,'h80);scanline();if(!irq)$fatal;
   cpu='hfffa;rd=1;tick();rd=0;read_status(0);
   scanline();cpu=0;rd=1;repeat(3)tick();rd=0;read_status(0);
   reset=1;tick();reset=0;
   if(!$value$plusargs("trace=%s",path))$fatal;
   fd=$fopen(path,"r");if(!fd)$fatal;
   ram_only=$test$plusargs("ram");
`ifdef JUMP1098
   repeat(131072)tick();
   if(!cleared)$fatal(1,"clear");
`else
   if(!ram_only)$readmemh("chr.hex",rom);
`endif
   while($fscanf(fd,"%h %h %h",k,a,v)==3)begin
     case(k)
`ifdef JUMP1098
       6:begin
         ppu=a;#1;
         wraddr=physical;
         if(wraddr[21:15]!==7'h40)$fatal(1,"write aperture");
         pattern_write(0,wraddr[14:0],v);
         touched[wraddr[14:0]]=1;
       end
       7:if(wraddr[14:0]!==a || rom[a]!==v)$fatal(1,"bank %h expected %h",wraddr,a);
       8:if(touched[a] && rom[a]!==v)$fatal(1,"snapshot %h",a);
         else if(!touched[a])rom[a]=v;
`endif
       0:begin
           if(a=='h5204)enabled=v[7];
           if(a=='h2000)tall=v[5];else write_reg(a,v);
           if(a=='h5204 && !enabled && irq)$fatal(1,"pin not masked");
         end
       1:begin
         sprite=(n%170>=128 && n%170<160);
         ppu=a;fetch=1;#1;
         if(a<'h2000 && !ram_only)begin
`ifdef OBSERVE1093
           $fdisplay(pins,"%0d %0d %0d %05h %02h",frm,n,sprite,physical[19:0],v[7:0]);
`endif
           patterns++;
           if(physical[19:18]!=0)high++;
`ifdef JUMP1098
           if(physical[21:15]!==7'h40 || oe_n || ram_q!==v[7:0])begin
`else
           if(physical[21:20]!==2 || physical!==hint || rom[physical[19:0]]!==v[7:0])begin
`endif
             if(errors<4)$display("pattern f=%d n=%d logical=%h phys=%h expected=%h actual=%h sprite=%b",frm,n,ppu,physical,v,rom[physical[19:0]],sprite);
             errors++;
           end
         end
         if(override_attr)begin
           attr++;
           if(attribute!==v[7:0])begin
             if(errors<4)$display("attr f=%d n=%d expected=%h actual=%h",frm,n,v,attribute);
             errors++;
           end
         end
         tick();fetch=0;tick();n++;
         if(irq && !edges)edges=n;
       end
       2:if(a=='h5204)begin
           checks++;
           if(v[7])begin
             if(irq!==enabled || !edges || (edges-2)%170!=0 ||
                (edges-2)/170!=dut.extension.irq_target+1)$fatal(1,"IRQ edge n=%d target=%d",edges,dut.extension.irq_target);
             asserted++;
           end
           read_status(v);edges=0;
         end else begin cpu=a;rd=1;tick();rd=0;end
       3:begin
`ifdef BATTLE1097
           // CPU nametable reads before rendering still reach the mapper.
           // Only reset the rendering index at a recorded vblank boundary.
           if(a>=242 && a<=261 && !patterns && n && !edges)begin
             $display("CPU nametable prefix=%0d",n);
             n=0;
           end
`endif
         end
       4:begin lane=a;data=v;exwrite=1;tick();exwrite=0;end
       5:begin
           if(frm && n!=241*170)$fatal(1,"incomplete PPU frame");
           frm++;n=0;
         end
       default:$fatal;
     endcase
   end
   $display("RESULT reads=%0d asserted=%0d patterns=%0d upper=%0d attributes=%0d errors=%0d",checks,asserted,patterns,high,attr,errors);
`ifdef JUMP1098
   // Later captures read $5204 in vblank with no IRQ pending. read_status
   // has already compared every value to the reference trace.
   if(frm!=9 || checks!=8 || asserted!=($test$plusargs("late")?0:8) || errors || patterns!=161952)$fatal;
   test_pattern();
`else
   if(frm!=9 || !asserted || errors || (!ram_only && !patterns))$fatal;
`endif
   $display("PASS MMC5 IRQ and pins");$finish;
 end
endmodule

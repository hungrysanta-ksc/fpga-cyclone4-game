// SPDX-License-Identifier: MIT
// Exercise both halves of each 8-bit CHR page, VRC6b port wiring and the
// lookahead path before and after a checkpoint with all 8 pages distinct.
module v26_cart1413;
 bit clk,reset,ce,wr,preview,restore,checkpoint;
 bit [15:0] cpu;
 bit [7:0] data;
 bit [13:0] ppu,lookahead;
 bit [9:0] regno;
 bit [2:0] lane;
 bit [63:0] word_in;
 wire [7:0] q;
 wire [19:0] prg;
 wire [17:0] chr,pred;
 wire nt,internal_nt,ram,irq;
 wire [5:0] music;
 logic [63:0] image[32:36];
 logic [5:0] wave[512];
 vrc6a1078 dut(.checkpoint(checkpoint),.clk(clk),.reset(reset),.ce(ce),.write_cpu(wr),
   .preview_write(preview),.state_write(restore),.cpu(cpu),.data(data),.ppu(ppu),
   .lookahead(lookahead),.state_reg(regno),.state_lane(lane),.state_word(word_in),
   .state_byte(q),.prg(prg),.chr(chr),.predicted_chr(pred),.nt_page(nt),
   .nt_internal(internal_nt),.ram_enable(ram),.irq(irq),.expansion(music));
 task automatic tick;
   #1;clk=1;#1;clk=0;
 endtask
 task automatic write_reg(input int a,v);
   cpu=a;data=v;wr=1;ce=1;tick();wr=0;
 endtask
 function automatic [15:0] port(input int i);
   return (i<4 ? 16'hd000 : 16'he000) | {i[0],i[1]};
 endfunction
 initial begin
   reset=1;tick();reset=0;
   if(ram!==0)$fatal(1,"cold PRG RAM");
   write_reg('hb003,'ha0);
   if(ram!==1)$fatal(1,"PRG RAM gate");
   for(int j=0;j<256;j++)for(int i=0;i<8;i++)begin
     lookahead=(i<<10)|'h3ff;ppu=lookahead;
     preview=1;cpu=port(i);data=j+i;#1;
     if(pred!=={data,10'h3ff})$fatal(1,"bypass %d %d",i,j);
     // Hold the address so the bank switch itself must update both views.
     preview=0;write_reg(port(i),j+i);#1;
     if(chr!=={data,10'h3ff} || pred!==chr)
       $fatal(1,"CHR %d %d actual=%h predicted=%h bank=%h",i,j,chr,pred,dut.pages[i]);
   end
   for(int i=0;i<8;i++)write_reg(port(i),'hf8+i);
   write_reg('h8000,13);write_reg('hc000,12);
   cpu='h8000;#1;if(prg!==(13<<14))$fatal(1,"PRG16");
   cpu='hc000;#1;if(prg!==(12<<13))$fatal(1,"PRG8");
   cpu='hffff;#1;if(prg!=='h3ffff)$fatal(1,"fixed bank");
   write_reg('hf000,'hfe);write_reg('hf002,7);tick();if(irq)$fatal(1,"early IRQ");
   tick();if(!irq)$fatal(1,"late IRQ");
   write_reg('hf001,0);if(irq)$fatal(1,"IRQ ack");
   write_reg('hf002,0);
   write_reg('h9000,'h4f);write_reg('h9002,1);write_reg('h9001,'h80);
   write_reg('ha000,'h37);write_reg('ha002,5);write_reg('ha001,'h80);
   write_reg('hb000,29);write_reg('hb002,3);write_reg('hb001,'h80);
   repeat(67)tick();ce=0;lookahead=0;ppu=0;#1;checkpoint=1;
   // A paused PPU holds the same address. Only the save lane changes.
   regno=33;
   for(int i=0;i<16;i++)begin
     lane=(i<8 ? i : 15-i);#1;
     if(q!==(8'hf8+lane) || pred[17:10]!==q || chr[17:10]!==8'hf8)
       $fatal(1,"paused CHR lane=%0d byte=%h pred=%h live=%h",lane,q,pred,chr);
   end
   for(int i=32;i<=36;i++)for(int j=0;j<8;j++)begin
     regno=i;lane=j;#1;image[i][8*j+:8]=q;
   end
   if(image[33]!==64'hfffefdfcfbfaf9f8)$fatal(1,"page read %h",image[33]);
   if(image[34][44]!==1 || image[35][44]!==1 || image[36][44]!==1)$fatal(1,"audio ports");
   checkpoint=0;ce=1;
   for(int i=0;i<512;i++)begin tick();wave[i]=music;end
   reset=1;tick();reset=0;ce=0;restore=1;checkpoint=1;
   for(int i=32;i<=36;i++)begin regno=i;word_in=image[i];tick();end
   restore=0;checkpoint=0;ce=1;
   for(int i=0;i<8;i++)begin
     ppu=i<<10;lookahead=ppu;#1;
     if(chr[17:10]!==8'hf8+i || pred!==chr || !ram)$fatal(1,"restore %d",i);
   end
   for(int i=0;i<512;i++)begin tick();if(music!==wave[i])$fatal(1,"wave %d",i);end
   $display("PASS VRC6b 2048 pages, preview, PRG, RAM gate, IRQ, checkpoint, 512 restored samples");
   $finish;
 end
endmodule

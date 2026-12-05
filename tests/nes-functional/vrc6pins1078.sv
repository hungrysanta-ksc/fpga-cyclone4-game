module vrc6pins1078;
 bit clk,reset,ce,wr,preview,restore;
 bit [15:0] cpu;bit [7:0] data;bit [13:0] ppu,lookahead;
 bit [9:0] regno;bit [2:0] lane;bit [63:0] word_in;
 wire [7:0] q;wire [19:0] prg;wire [17:0] chr,pred;wire nt,internal_nt,ram,irq;
 wire [5:0] music;
 vrc6a1078 dut(clk,reset,ce,wr,preview,restore,cpu,data,ppu,lookahead,regno,lane,word_in,
               q,prg,chr,pred,nt,internal_nt,ram,irq,music);
 task tick; #1;clk=1;#1;clk=0;endtask
 task write_reg(input int a,v);
   cpu=a;data=v;wr=1;ce=1;tick();wr=0;
 endtask
 int fd,kind,a,val,r,nwrites,npins;
 bit [63:0] image[32:36];bit [5:0] wave[512];
 initial begin
   fd=$fopen("pins.txt","r");if(!fd)$fatal;
   reset=1;tick();reset=0;
   while(!$feof(fd))begin
     r=$fscanf(fd,"%d %h %h",kind,a,val);if(r==-1)break;
     if(r!=3)$fatal;
     cpu=a;ppu=a;lookahead=a;#1;
     case(kind)
       0:begin write_reg(a,val);nwrites++;end
       1:if(prg!==val)$fatal(1,"prg %h %h %h",a,prg,val);
       2:if(chr!==val || pred!==val)$fatal(1,"chr %h %h %h",a,chr,val);
       3:if(!internal_nt || {nt,ppu[9:0]}!==val)$fatal(1,"nt %h %h %h",a,nt,val);
       default:$fatal;
     endcase
     if(kind!=0)npins++;
   end
   $fclose(fd);
   write_reg('hf000,'hfe);write_reg('hf001,7);tick();if(irq)$fatal;tick();if(!irq)$fatal;
   write_reg('hf002,0);if(irq)$fatal;
   write_reg('hf000,'hff);write_reg('hf001,2);
   repeat(113)begin tick();if(irq)$fatal(1,"early scanline IRQ");end
   tick();if(!irq)$fatal(1,"missing scanline IRQ");
   write_reg('hf002,0);repeat(230)begin tick();if(irq)$fatal(1,"ack did not stop IRQ");end
   reset=1;tick();reset=0;
   write_reg('h9000,'h0f);write_reg('h9001,0);write_reg('h9002,'h80);
   if(music!=15)$fatal;repeat(15)begin tick();if(music!=0)$fatal(1,"pulse duty");end
   tick();if(music!=15)$fatal;
   write_reg('h9002,0);
   write_reg('hb000,32);write_reg('hb001,0);write_reg('hb002,'h80);
   for(int i=1;i<=28;i++)begin tick();if(music!==6'(((i%14)/2)*4))$fatal(1,"saw step %0d",i);end
   write_reg('h9000,'h4f);write_reg('h9001,1);write_reg('h9002,'h80);
   write_reg('ha000,'h37);write_reg('ha001,5);write_reg('ha002,'h80);
   write_reg('hb000,29);write_reg('hb001,3);write_reg('hb002,'h80);
   repeat(67)tick();ce=0;
   for(int i=32;i<=36;i++)for(int j=0;j<8;j++)begin
     regno=i;lane=j;#1;image[i][8*j+:8]=q;
   end
   ce=1;for(int i=0;i<512;i++)begin tick();wave[i]=music;end
   reset=1;tick();reset=0;ce=0;restore=1;
   for(int i=32;i<=36;i++)begin regno=i;word_in=image[i];tick();end
   restore=0;ce=1;for(int i=0;i<512;i++)begin tick();if(music!==wave[i])$fatal(1,"wave %d",i);end
   $display("PASS VRC6a %0d writes %0d translated addresses, IRQ, 512 restored audio samples",nwrites,npins);$finish;
 end
endmodule

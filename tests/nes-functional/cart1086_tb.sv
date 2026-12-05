module cart1086_tb #(parameter integer M=10);
 bit clk,reset,wr,fetch,load;
 logic [15:0] cpu;
 logic [13:0] ppu,pred;
 logic [7:0] data;
 logic [2:0] lane;
 logic [63:0] slot;
 wire [7:0] saved;
 wire [19:0] prg;
 wire [17:0] chr,hint;
 wire nt,irq;
 nes_cart1086 #(.MAPPER(M)) dut(.clk(clk),.reset(reset),.ce(wr),.write_cpu(wr),.preview_write(wr),
  .cpu(cpu),.data(data),.ppu(ppu),.lookahead(pred),.ppu_read(fetch),.prg(prg),.chr(chr),
  .predicted_chr(hint),.nt_page(nt),.irq(irq),.state_write(load),.state_word(slot),
  .state_reg(10'd32),.state_lane(lane),.state_byte(saved));
 task tick;#1;clk=1;#1;clk=0;endtask
 task set_reg(input int address,value);
   cpu=address;data=value;wr=1;tick();wr=0;
 endtask
 task check_latch(input int address,old_page,new_page);
   pred=address&'h1000;ppu=address;fetch=1;#1;
   if(chr[16:12]!==old_page[4:0] || hint[16:12]!==new_page[4:0])$fatal(1,"latch prefetch");
   tick();fetch=0;ppu=pred;#1;
   if(chr[16:12]!==new_page[4:0])$fatal(1,"latch switch");
 endtask
 integer k,a,v,t,fd,prg_n=0,chr_n=0,writes=0,miss=0;
 logic [30:0] before_reset;
 initial begin
   cpu=0;ppu=0;pred=0;lane=0;reset=1;tick();reset=0;
   fd=$fopen("trace.txt","r");if(!fd)$fatal;
   while($fscanf(fd,"%h %h %h %h",k,a,v,t)==4)begin
     case(k)
       0:begin set_reg(a,v);writes++;end
       1:begin cpu=a;#1;if(prg!==v)$fatal(1,"prg %h %h %h",a,prg,v);prg_n++;end
       2:begin ppu=a;pred=a;fetch=1;#1;
         if(chr!==v)begin
           if(miss<4)$display("CHR f=%d at=%h expected=%h actual=%h",t,ppu,v,chr);
           miss++;
         end
         chr_n++;tick();fetch=0;
       end
     endcase
   end
   if(M==10)begin
     set_reg('hb000,2);set_reg('hc000,5);set_reg('hd000,7);set_reg('he000,9);
     ppu='h0fe8;fetch=1;tick();ppu='h1fe8;tick();fetch=0;
     check_latch('h0fd8,5,2);check_latch('h1fdf,9,7);
     check_latch('h0fef,2,5);check_latch('h1fe8,7,9);
     check_latch('h0fd0,5,5);check_latch('h1fd8,9,7);
     ppu='h2800;set_reg('hf000,1);if(!nt)$fatal;
     set_reg('hf000,0);if(nt)$fatal;
   end else begin
     set_reg('hc000,7);cpu='h8000;#1;if(prg!='h3c000)$fatal;
     cpu='hc000;#1;if(prg!=0)$fatal;
     for(int i=0;i<4;i++)begin
       set_reg('he000+i,63-i);ppu=i<<11;#1;if(chr!=((63-i)<<11))$fatal;
     end
   end
   before_reset=dut.state[30:0];
   for(int i=0;i<8;i++)begin lane=i;#1;slot[i*8+:8]=saved;end
   reset=1;tick();reset=0;load=1;tick();load=0;
   if(dut.state[30:0]!==before_reset || irq)$fatal(1,"mapper state");
   $display("RESULT mapper=%0d writes=%0d prg=%0d chr=%0d mismatch=%0d",M,writes,prg_n,chr_n,miss);
   if(miss || prg_n<2000 || chr_n==0)$fatal;
   $display("PASS cartridge address and slot");$finish;
 end
endmodule

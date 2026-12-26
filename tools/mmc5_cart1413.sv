// SPDX-License-Identifier: MIT
module mmc5_cart1413;
 bit clk,reset,wr,rd,render,restore;
 bit [8:0] line,dot;
 bit [15:0] cpu;
 bit [7:0] data;
 bit [2:0] lane;
 bit [63:0] saved;
 wire [7:0] status,state_byte;
 wire [1:0] page;
 wire [19:0] prg;
 wire sel,writable,irq;
 nes_exrom1056 dut(.clk(clk),.reset(reset),.ce(1'b1),.cpu(cpu),.data(data),
   .rd(rd),.wr(wr),.render(render),.line(line),.dot(dot),.irq(irq),.ppu(14'd0),
   .state_ram(1'b0),.state_wr(1'b0),.state_addr(10'd0),.state_data(8'd0),
   .state_write(restore),.state_word(saved),.state_lane(lane),.state_byte(state_byte),
   .work_page(page),.ram_selected(sel),.ram_writable(writable),.prg(prg),.mapper_data(status));
 task automatic tick; #2;clk=1;#2;clk=0;#1;endtask
 task automatic put(input bit[15:0] a,input bit[7:0] v);
   cpu=a;data=v;wr=1;tick();wr=0;
 endtask
 initial begin
   reset=1;tick();reset=0;cpu='h6000;#1;
   if(sel!==1 || writable!==0 || page!==0)$fatal(1,"reset");
   put('h5102,2);put('h5103,1);
   for(int i=0;i<4;i++)begin
     put('h5113,i);put('h5114,3-i);
     cpu='h7fff;#1;if(sel!==1 || writable!==1 || page!==i)$fatal(1,"lower");
     cpu='h8000;#1;if(sel!==1 || page!==(3-i))$fatal(1,"upper");
   end
   put('h5115,'hff);cpu='hbfff;#1;if(sel!==0 || prg!=='hfffff)$fatal(1,"ROM");
   put('h5203,150);put('h5204,128);
   line=150;dot=3;tick();if(irq!==0)$fatal(1,"inactive");
   render=1;line=149;tick();if(irq!==0)$fatal(1,"early");
   line=150;tick();dot=4;#1;if(irq!==1 || status!=='hc0)$fatal(1,"split");
   for(int i=0;i<8;i++)begin lane=i;#1;saved[8*i+:8]=state_byte;end
   rd=1;tick();rd=0;if(irq!==0)$fatal(1,"ack");
   reset=1;tick();reset=0;restore=1;tick();restore=0;
   if(irq!==1 || status!=='hc0)$fatal(1,"restore pending");
   rd=1;tick();rd=0;cpu='h6000;#1;
   if(irq!==0 || page!==3 || writable!==1)$fatal(1,"restore page");
   $display("PASS four work pages, ROM end, disabled rendering, IRQ, restore and ACK");$finish;
 end
endmodule

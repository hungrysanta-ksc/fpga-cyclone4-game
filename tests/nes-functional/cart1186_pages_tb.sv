// SPDX-License-Identifier: MIT
`timescale 1ns/1ps
module cart1186_pages_tb;
 reg clk=0,reset=1,stop=0,put=0,finish=0,abort_frame=0,final_ack=0,verify_write=0;
 always #5 clk=~clk;
 reg [15:0] generation=0,ordinal=0,ack_generation=0;
 reg [6:0] byte_index=0;
 reg [7:0] din=0,verify_byte=0;
 reg [11:0] verify_address=0;
 reg [10:0] read_addr=0;
 wire [7:0] dout;wire released,accepting;
 nes_cart_delta1186 dut(.*);
 reg [7:0] pages[0:71*4096-1];
 integer fd,count,n;
 task send_page(input integer gen);
   generation=gen;
   for(int k=0;k<32;k++)begin
     ordinal=k;#1;if(!accepting)$fatal(1,"not ready %d %d",gen,k);
     for(int i=0;i<128;i++)begin
       put=1;byte_index=i;din=pages[(gen-905)*4096+k*128+i];@(negedge clk);
     end
     put=0;finish=1;@(negedge clk);finish=0;
   end
 endtask
 task verify(input integer gen, mode);
   for(int i=0;i<(mode==2 ? 4095:4096);i++)begin
     verify_write=1;verify_address=i;
     verify_byte=pages[(gen-905)*4096+i]^(i==2049 && mode==1);
     @(negedge clk);
   end
   verify_write=0;repeat(2)@(negedge clk);
 endtask
 task ack(input integer gen);
   ack_generation=gen;final_ack=1;@(negedge clk);final_ack=0;repeat(200)@(negedge clk);
 endtask
 task rd(input integer a,v);
   read_addr=a;repeat(2)@(negedge clk);
   if(dout!==v[7:0])$fatal(1,"gen %d addr %d expected %d got %d",generation,a,v,dout);
 endtask
 initial begin
   $readmemh("pages.hex",pages);fd=$fopen("actual.txt","w");repeat(3)@(negedge clk);reset=0;
   for(int g=905;g<=975;g++)begin
     send_page(g);wait(released);repeat(3)@(negedge clk);
     rd(1024,g<907?2:1);
     if(g<907)begin verify(g,0);rd(1030,1);end
     else begin
       count=0;for(int i=0;i<4096;i++)if(pages[(g-905)*4096+i]!=pages[(g-907)*4096+i])count++;
       rd(1025,count);rd(1026,g);rd(1027,g>>8);rd(1028,g-2);rd(1029,(g-2)>>8);
       $fdisplay(fd,"%0d 8196 8192 %0d",g,count);n=0;
       for(int i=0;i<4096;i++)if(pages[(g-905)*4096+i]!=pages[(g-907)*4096+i])begin
         for(int j=0;j<2;j++)begin
           rd(n*2+256*j,i);rd(n*2+256*j+1,i>>8);rd(512+n*2+256*j,pages[(g-905)*4096+i]);
         end
         $fdisplay(fd,"%05x %05x",{i[11:0],dout},{i[11:0],dout});n++;
       end
     end
     ack(g);if(dut.state!=0)$fatal;
   end
   $fclose(fd);
   for(int mode=1;mode<=2;mode++)begin
     stop=1;@(negedge clk);stop=0;
     send_page(905);wait(released);repeat(3)@(negedge clk);verify(905,mode);rd(1030,0);ack(905);
     if(dut.scanner.valid!==0)$fatal(1,"invalid full ACK published history");
   end
   $display("PASS1186 all 71 pages, 69 journals, corrupt and incomplete full recovery rejected");$finish;
 end
 initial begin #50000000;$fatal(1,"timeout");end
endmodule

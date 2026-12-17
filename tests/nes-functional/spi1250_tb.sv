// SPDX-License-Identifier: MIT
// Clock the production serial receiver over host records from epoch1250.
`timescale 1ps/1ps
module spi1250_tb;
 bit clk=0,reset=1,cs=1,ck=0,mosi=0,valid=0;
 always #5952 clk=~clk;
 reg [95:0] data;
 wire ready,miso,fault,ack,accept;
 wire [15:0] generation;
 nes_native_spi165 spi(.clk(clk),.reset(reset),.SPI_SS(cs),.SPI_SCK(ck),.SPI_MOSI(mosi),
   .storage_fault(1'b0),.source_start(1'b0),.source_release(1'b0),.phase(1'b0),
   .record_data(data),.record_valid(valid),.record_ready(ready),.miso(miso),
   .ack_valid(ack),.ack_accept(accept),.ack_generation(generation),.ack_ready(1'b1),.fault(fault));
 integer a,b,fd,wr,rxfile,num,len,k,epoch,frames=0;
 reg [7:0] tx[0:258],rx[0:258];
 task automatic step;@(negedge clk);if(fault)$fatal(1,"SPI fault %d",frames);endtask
 task automatic transfer;
   if($fscanf(wr,"%d",len)!=1)$fatal(1,"missing transaction");
   for(a=0;a<len;a++)if($fscanf(wr,"%h",tx[a])!=1)$fatal(1,"missing byte");
   cs=0;repeat(10)step();
   for(a=0;a<len;a++)for(b=7;b>=0;b--)begin
     mosi=tx[a][b];repeat(5)step();
     rx[a][b]=miso;ck=1;repeat(5)step();ck=0;
   end
   repeat(8)step();cs=1;repeat(10)step();
   $fwrite(rxfile,"%02x ",tx[0]);
   for(a=1;a<len;a++)$fwrite(rxfile,"%02x",rx[a]);
   $fwrite(rxfile,"\n");
 endtask
 integer commits=0;
 always @(posedge clk)if(!reset && ack)begin
   if(!accept || generation!=(commits%2)+1)$fatal(1,"generation");
   commits++;
 end
 initial begin
   fd=$fopen("input.txt","r");wr=$fopen("wire.txt","r");rxfile=$fopen("rx.txt","w");
   for(epoch=0;epoch<4;epoch++)begin
     if(!epoch[0])begin reset=1;repeat(8)step();reset=0;repeat(10)step();end
     if($fscanf(fd,"%d",num)!=1)$fatal(1,"missing header");
     for(k=0;k<num;k++)begin
       if($fscanf(fd,"%h",data)!=1)$fatal(1,"missing record");
       valid=1;
       do step();while(!ready);
       step();valid=0;
       if(spi.sealed)begin
         frames++;transfer();transfer();transfer();
         if(spi.prepared)transfer();
       end
     end
     if(commits!=epoch+1 || spi.used || spi.sealed)$fatal(1,"unfinished");
   end
   $fclose(rxfile);
   $display("SPI1250 PASS %d blocks, %d commits",frames,commits);$finish;
 end
 initial begin repeat(3000000)@(posedge clk);$fatal(1,"timeout");end
endmodule

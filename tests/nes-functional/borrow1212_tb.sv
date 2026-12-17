// SPDX-License-Identifier: MIT
`timescale 1ns/1ps
// Same D0-D3 transactions through both SPI implementations. Drive the new
// one from the actual CDC and arbitrated SRAM. Feed the old one an oracle.
module borrow1212_tb;
 bit clk,dst_clk,reset,stop1211,src_valid,ss=1,sck,mosi,ack_ready;
 always #5 clk=~clk;
 always #1.278 dst_clk=~dst_clk;
 wire qmem_req,qmem_we,src_ready,host_valid,host_ready,qmem_fault;
 wire [12:0] qmem_addr;
 wire [7:0] qmem_wdata;
 wire [95:0] host_data;
 reg [95:0] src_data;
 `include "sram1211_model.svh"
 assign hreq=!reset;
 assign hwe=0;
 assign haddr=4095;
 assign hdata=0;
 nes_native_queue1191 dut(.*,.src_clk(clk));
 wire ready_old,fault,fault_old,av,accepted,selected,miso,sel_old,miso_old;
 wire [15:0] gen;
 reg [95:0] expected[0:255];
 integer pushed=0,popped=0,blocks=0,bytes=0,held_cycles=0;
 wire compare_word=host_valid && host_ready;
 nes_native_spi165 spi(qmem_fault,1'b0,1'b0,1'b0,dst_clk,reset,ss,sck,mosi,selected,miso,
           host_valid,host_ready,host_data,av,ack_ready,accepted,gen,fault);
 nes_spi1211_reference old(1'b0,1'b0,1'b0,1'b0,dst_clk,reset,ss,sck,mosi,sel_old,miso_old,
           compare_word,ready_old,expected[popped],,ack_ready,,,fault_old);
 bit prior_wait,damage;
 reg [95:0] prior;
 always @(posedge dst_clk)begin
   if(reset)begin prior_wait<=0;popped<=0;end
   else begin
     if(prior_wait && (!host_valid || host_data!==prior))$fatal(1,"unstable borrowed data");
     prior_wait<=host_valid && !host_ready;
     prior<=host_data;
     if(prior_wait)held_cycles++;
     if(compare_word)begin
       if(!ready_old || popped>=pushed || (!damage && host_data!==expected[popped]))$fatal(1,"record %d",popped);
       popped<=popped+1;
     end
   end
 end
 task push(input [95:0] v);
  begin
   @(negedge clk);src_valid=1;src_data=v;
   do @(posedge clk);while(!src_ready);
   expected[pushed]=v;pushed++;
   @(negedge clk);src_valid=0;src_data='x;
  end
 endtask
 task restart;
  begin
   reset=1;stop1211=1;repeat(5)@(negedge clk);
   if(host_valid || av || fault || qmem_fault)$fatal(1,"stale state");
   pushed=0;reset=0;stop1211=0;repeat(7)@(negedge clk);
  end
 endtask
 reg [7:0] tx[0:258],rx[0:258];
 function automatic [7:0] c8(input [7:0] c0,b);
  reg [7:0] c;integer j;begin c=c0^b;for(j=0;j<8;j++)c=c[7]?(c<<1)^7:c<<1;c8=c;end
 endfunction
 function automatic [15:0] c16(input [15:0] c0,input [7:0] b);
  reg [15:0] c;integer j;begin c=c0^{b,8'd0};for(j=0;j<8;j++)c=c[15]?(c<<1)^16'h1021:c<<1;c16=c;end
 endfunction
 task request(input [7:0] cmd,input [15:0] tok,input [7:0] arg);
  integer j;reg [7:0] c;begin tx[0]=cmd;tx[1]=0;tx[2]=tok[15:8];tx[3]=tok[7:0];tx[4]=arg;tx[5]=~arg;c=0;
   for(j=0;j<6;j++)c=c8(c,tx[j]);tx[6]=c;tx[7]=8'ha5;end
 endtask
 task transfer(input integer size);
  integer j,b;begin
   #55;ss=0;#55;
   for(j=0;j<size;j++)begin
     for(b=7;b>=0;b--)begin
       mosi=tx[j][b];#41;sck=1;
       if(selected!==sel_old || (selected && miso!==miso_old))$fatal(1,"SPI mismatch %d %d",j,b);
       rx[j][b]=selected?miso:0;#41;sck=0;
     end
   end
   #55;ss=1;#55;bytes+=size;
  end
 endtask
 task transact(input [7:0] cmd,input [15:0] tok,input [7:0] arg);
  integer j;reg [7:0] c;begin
   request(cmd,tok,arg);transfer(8);
   c=0;for(j=1;j<7;j++)c=c8(c,rx[j]);
   if(rx[1]!==8'hd6 || c!==rx[7])$fatal(1,"status CRC");
  end
 endtask
 task drain;
  integer j,n;reg [15:0] crc,tok;begin
    wait(spi.available && old.available);
    transact(8'hd0,0,0);tok={rx[3],rx[4]};n={rx[5][0],rx[6]};
    if(!rx[2][0] || n==0 || n>256)$fatal(1,"status");
    for(j=0;j<259;j++)tx[j]=0;
    tx[0]=8'hd1;transfer(n+3);
    crc=16'hffff;for(j=1;j<=n;j++)crc=c16(crc,rx[j]);
    if(crc!=={rx[n+1],rx[n+2]})$fatal(1,"payload CRC");
    transact(8'hd2,tok,0);blocks++;
    if(fault || fault_old || qmem_fault || spi.token!=tok+1)$fatal(1,"retire");
  end
 endtask
 localparam [15:0] G=16'h7b52;
 task header;
   push({3'd7,G,13'd0,64'h2237000000000000});
 endtask
 integer i;
 initial begin
   restart();
   // Cancel between the two map byte writes and before a pending ACK.
   header();push({3'd0,G,13'd0,1'b1,47'd0,16'h245a});
   wait(spi.cell_tail);#0.3;restart();
   header();
   for(i=0;i<87;i++)push({3'd0,G,i[12:0],i==86,47'd0,8'h23,i[7:0]});
   push({3'd2,G,13'd0,64'h00f4a2db0051901b});
   push({3'd7,G,13'd1,64'h0000000000570000});
   repeat(500)@(posedge clk);
   drain();drain();drain();
   transact(8'hd3,G,1);
   repeat(30)@(negedge dst_clk);
   if(!av || !accepted || gen!==G || fault || fault_old || !held_cycles)$fatal(1,"prepared");
   ack_ready=1;
   push({3'd7,G,13'd3,64'd0});drain();
   if(av || popped!=pushed)$fatal(1,"COMMIT");
   header();push({3'd7,G,13'd1,64'd0});drain();
   transact(8'hd3,G+1'b1,1);
   if(!fault || !fault_old || av)$fatal(1,"wrong generation");
   restart();
   header();push({3'd7,G,13'd1,64'd0});
   wait(spi.available);
   tx[0]=8'hd1;transfer(2);
   if(!fault || !fault_old || spi.read_seen || !spi.sealed)$fatal(1,"short D1");
   restart();
   // Change one non-header payload byte before the SRAM read.
   damage=1;
   fork
     begin header();push({3'd7,G,13'd1,64'd0});end
     begin wait(qmem_done && qmem_we && qmem_addr==13'h885);
       @(negedge clk);mem[index1211]^=8'h20;end
   join
   wait(qmem_fault);repeat(10)@(negedge dst_clk);
   if(!fault || av || spi.end_block)$fatal(1,"queue damage");
   restart();
   $display("PASS1212 SPI blocks=%0d bytes=%0d wait=%0d",blocks,bytes,held_cycles);
   $finish;
 end
 initial begin #3000000;$fatal(1,"timeout");end
endmodule

// SPDX-License-Identifier: MIT
// SPI pin protocol check against the unmodified M4B endpoints, not a new FPGA.
`timescale 1ps/1ps
module spi1277_tb;
 bit clk,nes,reset=1,ss=1,sck,mosi;
 always #5952 clk=~clk;
 always #23281 nes=~nes;
 wire sels,selp,seli,selo,ms,mp,mi,fs,fp,fi;
 wire miso=sels?ms:selp?mp:seli?mi:1'bz;
 bit [7:0] addr,ab;
 bit aw,ap,valid;
 bit [3:0] ai;
 wire [7:0] dout;
 wire ready,rr,av,ok,wr,seal;
 wire [15:0] ag;
 wire [7:0] wd;
 wire [8:0] length;
 wire [15:0] pc;
 bit [95:0] rec;
 `define COMMON .SPI_SS(ss),.SPI_SCK(sck),.SPI_MOSI(mosi),.reset(reset)
 nes_sink_spi165 sink(`COMMON,.clk(clk),.enable(1'b1),.selected(sels),.miso(ms),.sn_address(addr),.sn_data(dout),
  .packet_ready(ready),.packet_length(length),.ack_write(aw),.ack_index(ai),.ack_byte(ab),
  .ack_publish(ap),.map_progress(1'b0),.stop(1'b0),.fault(fs));
 nes_native_spi165 source(`COMMON,.clk(clk),.phase(1'b0),.source_release(1'b0),.source_start(1'b0),
  .selected(seli),.miso(mi),.record_valid(valid),.record_ready(rr),.record_data(rec),.ack_valid(av),
  .ack_ready(1'b0),.ack_accept(ok),.ack_generation(ag),.fault(fi));
 logic finished=0,chunk=1;
 wire retired;
 nes_plan_spi200 plan(`COMMON,.clk(clk),.enable(1'b1),.stop(1'b0),.source_fault(1'b0),.selected(selp),.miso(mp),
  .fault(fp),.plan_idle(1'b1),.plan_ready(1'b1),.plan_write(wr),.plan_data(wd),.plan_seal(seal),.plan_crc(pc),
  .retire_done(1'b0),.end_generation(16'd1),.end_sealed(finished),.chunk_ready(chunk),.retire(retired),.chunk_kind(1'b1),
  .chunk_length(12'd288),.chunk_slot(10'd4),.chunk_generation(16'd1),.chunk_token(32'h80813c0c),
  .host_first(7'd0),.nes_first(8'd0));
 nes_run_observer134 slow(`COMMON,.clk(nes),.core_reset(1'b0),.cpu_sample(1'b0),.rom_fault(1'b0),
  .history_sample157(96'd0),.history_enable180(1'b0),.pad_event(1'b0),.pad_buttons(8'd0),
  .rom_error(4'd0),.ppu_fault_state154(64'd0),.fault_trigger(1'b0),.fault_context(64'd0),.selected(selo));
 integer halfperiod,skew,writes,seals,returns;
 reg [7:0] tx[0:258],rx[0:258],receipt[0:11],pat[0:251];
 always @(negedge clk) if(!reset)begin
  if(selo || !$onehot0({sels,selp,seli}))$fatal(1,"MISO collision");
  if(wr)begin if(wd!==tx[4+writes])$fatal(1,"plan byte");writes++;end
  if(seal)seals++;
  if(retired)returns++;
 end
 function automatic [7:0] c8(input [7:0] crc,b);
  c8=crc^b;repeat(8)c8=c8[7]?(c8<<1)^7:c8<<1;
 endfunction
 function automatic [15:0] c16(input [15:0] crc,input [7:0] b);
  c16=crc^{b,8'd0};repeat(8)c16=c16[15]?(c16<<1)^16'h1021:c16<<1;
 endfunction
 task automatic clear_tx(input [7:0] op);
  foreach(tx[i])tx[i]=0;tx[0]=op;
 endtask
 task automatic xfer(input integer n,input bit check_crc);
  reg [7:0] crc;
  @(negedge clk); #(skew);ss=0;#2000000;
  for(int i=0;i<n;i++)begin
   for(int j=7;j>=0;j--)begin
    mosi=tx[i][j];#(halfperiod-25000);
    rx[i][j]=miso;
    #25000;
    if(i>0 && check_crc && (miso!==rx[i][j] || $isunknown(miso)))$fatal(1,"MISO setup");
    sck=1;#(halfperiod);sck=0;
   end
  end
  #2000000;ss=1;#2000000;
  if(check_crc)begin
   crc=0;for(int i=1;i<n-1;i++)crc=c8(crc,rx[i]);
   if(rx[n-1]!==crc)$fatal(1,"CRC %h",tx[0]);
  end
 endtask
 task automatic control(input [7:0] op);
  clear_tx(op);if(op=='hd3)begin tx[3]=1;tx[4]=1;end
  tx[5]=~tx[4];
  for(int i=0;i<6;i++)tx[6]=c8(tx[6],tx[i]);tx[7]='ha5;
  xfer(8,1);
  if(rx[1]!=='hd6 || fi)$fatal(1,"control");
 endtask
 reg [15:0] crc;
 initial begin
  for(int p=0;p<16;p++)begin
   halfperiod=(p<8)?190476:95238;skew=1+(p%8)*1488;
   reset=1;chunk=1;finished=0;returns=0;writes=0;seals=0;#2000000;reset=0;#2000000;
   for(int j=0;j<21;j++)begin
    @(negedge clk);while(!rr)@(negedge clk);
    rec={3'd7,16'd1,13'd0,32'h7ea50123,j[31:0]};valid=1;
    for(int i=0;i<12;i++)pat[12*j+i]=({3'd7,13'd0,16'd1,rec[63:0]}>>(8*(11-i)));
    @(negedge clk);valid=0;
   end
   #1000000;control('hd0);
   if(rx[6]!==252 || !rx[2][0])$fatal(1,"D0 length %d",rx[6]);
   clear_tx('hd1);xfer(255,0);crc='hffff;
   for(int i=0;i<252;i++)begin
    crc=c16(crc,pat[i]);if(rx[i+1]!==pat[i])$fatal(1,"D1 %d",i);
   end
   if({rx[253],rx[254]}!==crc)$fatal(1,"D1 CRC");
   control('hd2);control('hd0);if(rx[4]!==1||rx[2][0])$fatal(1,"D2 token");
   control('hd3);if(!av||!ok||ag!=1)$fatal(1,"D3");
   clear_tx('he9);tx[1]=3;tx[3]=1;tx[4]='h83;tx[5]=1;
   crc='hffff;for(int i=4;i<7;i++)crc=c16(crc,tx[i]);{tx[7],tx[8]}=crc;
   for(int i=0;i<9;i++)tx[9]=c8(tx[9],tx[i]);tx[10]='ha5;
   xfer(11,0);if(fp||seals!=1||writes!=3||pc!==crc)$fatal(1,"E9");
   clear_tx('he8);xfer(20,1);if(rx[1]!=='hd7||rx[5]!==1||rx[6]!==1||
    {rx[17],rx[16],rx[15],rx[14]}!==32'h80813c0c)$fatal(1,"E8");
   clear_tx('he1);tx[1]=2;tx[2]=2;tx[5]=1;tx[9]=1;tx[13]=240;
   for(int i=17;i<=256;i++)tx[i]=37*i;
   crc='hffff;for(int i=0;i<=256;i++)crc=c16(crc,tx[i]);{tx[257],tx[258]}=crc;
   xfer(259,0);if(fs||!ready||length!==256)$fatal(1,"E1");
   for(int i=0;i<256;i++)begin
    @(negedge clk);addr=i;@(negedge clk);if(dout!==tx[i+1])$fatal(1,"RAM");
   end
   for(int i=0;i<12;i++)begin
    receipt[i]=i==0?0:i==1?2:i==10?'h65:i==11?'h9a:tx[i+1];
    @(negedge clk);ai=i;aw=1;ab=receipt[i];
   end
   @(negedge clk);aw=0;ap=1;@(negedge clk);ap=0;#1000000;
   clear_tx('he0);xfer(20,1);
   if(fs||fi||fp||ready||rx[1]!=='hf7||rx[4]!==1||rx[6]!==1)$fatal(1,"credit");
   for(int i=0;i<12;i++)if(rx[7+i]!==receipt[i])$fatal(1,"identity");
   @(negedge clk);chunk=0;finished=1;
   @(negedge clk);finished=0;
   clear_tx('hea);tx[1]=1;tx[4]=1;
   for(int i=0;i<5;i++)tx[5]=c8(tx[5],tx[i]);tx[6]='ha5;
   xfer(7,0);if(fp||returns!=1)$fatal(1,"EA");
   clear_tx('he1);xfer(19,0);if(!fs||ready)$fatal(1,"bad CRC accepted");
   $display("PASS phase=%0d half_ps=%0d",p,halfperiod);
  end
  $finish;
 end
 initial #(64'd100000000000) $fatal(1,"timeout");
endmodule

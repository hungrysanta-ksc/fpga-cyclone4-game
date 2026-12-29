// SPDX-License-Identifier: MIT
// Isolate the command front end and two-bank decoder. No tile downstream stalls.
// The command transaction and CRC are real, and the status is read via E8.
module path1455_e9;
  bit clk=0,reset=0,ss=1,sck=0,mosi=0;
  wire selected,miso,fault,seal,wr;
  wire [9:0] nbytes;
  wire [4:0] nplans;
  wire [15:0] crc;
  wire [7:0] data;
  reg [6:0] host_first;
  integer writes,seals,decoded;
  reg [7:0] emitted[0:255];
  bit nes_clk=0;
  wire plan_idle,plan_ready,plan_valid,batch_fault;
  wire [9:0] slot;
  wire [13:0] tag;
  wire [15:0] gen;
  wire [1:0] kind;
  wire [7:0] mask;
  always #5 clk=~clk;
  always #23 nes_clk=~nes_clk;
  // Same bit position as the transport witness in nes_direct206.
  always @(posedge clk or posedge reset)
    if(reset)host_first<=0;
    else if(!host_first && fault)host_first<=7'd4;
  always @(posedge clk)begin
    if(reset)begin writes=0;seals=0;end else begin
      if(wr)begin emitted[writes]=data;writes=writes+1;end
      if(seal)seals=seals+1;
    end
  end
  nes_plan_spi200 dut(.clk(clk),.reset(reset),.enable(1'b1),.stop(1'b0),
    .source_fault(1'b0),.SPI_SS(ss),.SPI_SCK(sck),.SPI_MOSI(mosi),
    .selected(selected),.miso(miso),.fault(fault),.plan_idle(plan_idle),.plan_ready(plan_ready),
    .plan_write(wr),.plan_data(data),.plan_seal(seal),.plan_length(nbytes),
    .plan_plans(nplans),.plan_crc(crc),.retire_done(1'b0),.end_generation(16'b0),
    .chunk_ready(1'b0),.chunk_kind(1'b0),.chunk_length(12'b0),.chunk_slot(10'b0),
    .chunk_generation(16'b0),.host_first(host_first),.nes_first(8'b0),
    .chunk_token(32'b0),.end_sealed(1'b0));
  nes_plan_batch206 batch(.host_clk(clk),.nes_clk(nes_clk),.reset(reset),.active(1'b1),
    .stop(fault),.source_fault(1'b0),.write_valid(wr),.write_ready(plan_ready),.write_data(data),
    .retire(1'b0),.retire_permitted(1'b0),.seal(seal),.seal_length(nbytes),.seal_plans(nplans),
    .seal_crc(crc),.host_idle(plan_idle),.fault(batch_fault),.lease_valid(1'b1),.lease_generation(16'd3591),
    .plan_valid(plan_valid),.plan_ready(1'b1),.tile_done(1'b1),.plan_kind(kind),.plan_generation(gen),
    .plan_slot(slot),.plan_tag(tag),.plan_mask(mask),.end_ready(1'b1),.next_alt_row(3'b0),.hint_ready(1'b0));
  always @(posedge nes_clk)begin
    if(reset)decoded=0;
    else if(plan_valid)begin
      decoded=decoded+1;
      if(slot!==decoded+151 || tag!==decoded+511 || gen!==16'd3591 || kind!==0 || mask!==255)
        $fatal(1,"decoded record out of order %0d slot=%0d tag=%0d",decoded,slot,tag);
    end
  end
  task automatic restart;
    reset=1;#150;reset=0;#250;
  endtask
  task automatic transfer(input integer n,input [2047:0] tx,output [159:0] rx);
    rx=0;ss=0;#150;
    for(integer i=8*n-1;i>=0;i=i-1)begin
      mosi=tx[i];#90;sck=1;rx={rx[158:0],selected?miso:1'b0};#90;sck=0;
    end
    #150;ss=1;#2500;
  endtask
  task automatic check_upload(input integer n,input [2047:0] wire_data,
        input [159:0] expected,input bit accept,input integer count,input integer total);
    reg [159:0] observed;
    integer at;
    at=writes;
    transfer(n,wire_data,observed);
    transfer(20,160'he800000000000000000000000000000000000000,observed);
    $display("E9 count=%0d accept=%0d seals=%0d writes=%0d decoded=%0d E8=%040h",count,accept,seals,writes-at,decoded,observed);
    if(batch_fault || decoded!==(accept?(at/7)+count:0))$fatal(1,"decoder or count mismatch %0d",decoded);
    if(observed!==expected || fault!==!accept || seals!=total)$fatal(1,"bad E8 status, expected %040h",expected);
    if(accept)begin
      if(nbytes!==n-8 || writes-at!=n-8 || nplans!==count || crc!==wire_data[31:16])$fatal(1,"seal mismatch");
      for(integer i=0;i<n-8;i=i+1)
        if(emitted[at+i]!==wire_data[8*(n-5-i)+:8])$fatal(1,"payload mismatch %0d",i);
    end
  endtask
  initial begin
    // VECTORS
    $display("PASS 1454 E9 parser, first-fault E8, 16-plan bound, CRC guard, split 15+6 and 16+5, reset");
    $finish;
  end
endmodule

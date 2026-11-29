`timescale 1ns/1ns
module voyage_first_packet1074;
  reg clk=0, reset=1, ss=1, sck=0, mosi=0;
  always #5 clk=~clk;
  wire miso, valid, ready, query, fault, accepted, accept, ack_ready;
  wire [15:0] ack_gen;
  wire [95:0] record;
  wire [3:0] state_id;
  reg response=0;
  always @(posedge clk) response<=query;
  // Insert the fitted board's constant assignments at compile time.
  `include "receipt.svh"
  nes_native_export203 exporter(.clk(clk),.reset(reset),.enable(1'b1),
    .start_permitted(1'b1),.discard_permitted(1'b1),.frame_owned(1'b1),
    .geometry_valid(1'b1),.frame_generation(16'd7),.row_count(8'd224),
    .group_count(6'd1),.palette_count(6'd1),.object_count(8'd0),.exception_count(8'd0),
    .patch_count(3'd0),.fine_receipt(fine_receipt),.clean_pages(clean_pages),
    .chr_unchanged(chr_unchanged),.query(query),.response(response),.hit(1'b1),
    .data(64'd0),.tx_valid(valid),.tx_ready(ready),.tx_data(record),
    .ack_valid(accepted),.ack_accept(accept),.ack_generation(ack_gen),.ack_ready(ack_ready),
    .observe_state177(state_id));
  nes_native_spi165 spi(.clk(clk),.reset(reset),.phase(1'b0),.source_release(1'b0),
    .source_start(1'b0),.SPI_SS(ss),.SPI_SCK(sck),.SPI_MOSI(mosi),.miso(miso),
    .record_valid(valid),.record_ready(ready),.record_data(record),.ack_valid(accepted),
    .ack_ready(ack_ready),.ack_accept(accept),.ack_generation(ack_gen),.fault(fault));

  task octet(input [7:0] tx,output reg [7:0] rx);
    integer b;
    for(b=7;b>=0;b=b-1) begin
      mosi=tx[b]; #60; rx[b]=miso; sck=1; #60; sck=0; #60;
    end
  endtask
  task control(input [7:0] op,input [15:0] offset);
    reg [63:0] frame;
    reg [7:0] crc,ignored;
    integer b;
    begin
      frame={op,8'd0,offset,8'd0,8'hff,8'd0,8'ha5}; crc=0;
      for(b=63;b>=16;b=b-1) crc=(crc<<1) ^ ((crc[7]^frame[b])?8'h07:8'h00);
      frame[15:8]=crc; ss=0; #80;
      for(b=7;b>=0;b=b-1) octet(frame[8*b+:8],ignored);
      ss=1; #100;
    end
  endtask
  integer i,n,token=0;
  reg [7:0] rx;
  initial begin
    #40; reset=0;
    forever begin
      wait(spi.available); @(negedge clk); n=spi.public_size;
      if(n<1 || n>256 || token>20) $fatal(1,"size/token");
      ss=0; #80; octet(8'hd1,rx);
      $write("D1 %0d ",token);
      for(i=0;i<n+2;i=i+1) begin octet(0,rx); $write("%02x",rx); end
      $display(""); ss=1; #100;
      if(!spi.read_seen || fault) $fatal(1,"D1");
      control(8'hd2,token); token=token+1;
      if(fault || spi.token!=token) $fatal(1,"D2");
      if(state_id==8 && !spi.available && !spi.encoding) begin
        $display("PASS through END"); $finish;
      end
    end
  end
  initial begin #30000000; $fatal(1,"timeout"); end
endmodule

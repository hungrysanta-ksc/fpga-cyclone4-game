// The two CHR byte tags come from the retained first-fault record.
// Exercise replacement of an accepted old request, including timeout and reset.
`timescale 1ns/1ps
module metal_boundary1069_tb;
  reg clk=0, reset=1, read_chr=0, sample=0, eligible=0, response=0;
  always #5 clk=~clk;
  localparam [21:0] OLD=22'h209fff, NEW=22'h2197f7;
  reg [21:0] address=OLD, returned=0;
  reg [7:0] byte_in=0;
  wire [21:0] request_address;
  wire request,valid,hold,fault;
  wire [7:0] byte_out;
  wire [3:0] code;
  nes_rom_early reader(.clk(clk),.reset(reset),.ppu_prefetch_valid(1'b0),
    .ppu_prefetch_address(22'd0),.cpu_address_valid(1'b0),.ppu_address_valid(1'b0),
    .cpumem_addr(25'h100000),.cpumem_read(1'b0),.cpu_sample(1'b0),
    .ppumem_addr(address),.ppumem_read(read_chr),.ppu_sample(sample),.ppu_valid(valid),
    .ppu_data(byte_out),.rom_ready(1'b1),.rom_request(request),.rom_address(request_address),
    .rom_response(response),.rom_error(1'b0),.rom_response_address(returned),
    .rom_data(byte_in),.fault(fault),.error_code(code));
  nes_sprite_wait1069 gate(.clk(clk),.reset(reset),.eligible(eligible),
    .response_valid(valid),.hold(hold));
  task automatic tick; @(negedge clk); endtask
  task automatic setup_old;
    reset=1;sample=0;response=0;eligible=0;address=OLD;read_chr=0;tick;
    reset=0;read_chr=1;#1;if(!request || request_address!==OLD)$fatal(1,"old request");
    tick;address=NEW;eligible=1;#1;if(valid || !hold)$fatal(1,"stale hit");
  endtask
  initial begin
    setup_old;sample=1;tick;if(!fault || code!=2)$fatal(1,"1068 boundary");
    for(int latency=1;latency<=6;latency++)begin
      setup_old;repeat(latency)tick;
      returned=OLD;byte_in=8'h5a;response=1;#1;
      if(valid || !hold || !request || request_address!==NEW)$fatal(1,"replacement");
      tick;response=0;repeat(3)tick;
      returned=NEW;byte_in=8'ha5;response=1;#1;
      if(!valid || hold || byte_out!==8'ha5)$fatal(1,"new response");
      tick;response=0;sample=1;eligible=0;tick;if(fault)$fatal(1,"new sample");
    end
    setup_old;repeat(15)tick;#1;if(hold)$fatal(1,"bound");sample=1;tick;
    if(!fault || code!=2)$fatal(1,"missing response");
    setup_old;reset=1;eligible=0;read_chr=0;tick;
    if(fault || valid || hold || reader.busy)$fatal(1,"STOP");
    $display("PASS stale CHR replacement six latencies, original deadline fault, bounded failure, STOP");$finish;
  end
endmodule

// SPDX-License-Identifier: MIT
`timescale 1ns/1ps
module input_snapshot1190_tb;
 reg host=0,raw=0;always #6 host=!host;always #23.467 raw=!raw;
 reg reset=1,done=0,ending=0;
 reg [15:0] gen=963;
 nes_sink_bridge165 dut(.clk(host),.raw_clk(raw),.raw_reset(reset),.active(1'b1),.stop(1'b0),
   .SPI_SS(1'b1),.SPI_SCK(1'b0),.SPI_MOSI(1'b0),.read_n(1'b1),.write_n(1'b1),.romsel_n(1'b1),
   .address(24'd0),.data_in(8'd0),.sampled_bus(32'd0),.menu_status(8'd0),
   .port_available(1'b1),.cell_we(1'b0),.cell_addr(11'd0),.raw_cell(16'd0),.group_we(1'b0),
   .group_addr(5'd0),.column1187(6'd0),.binding1187(1'b0),.ending1187(ending),.binding_gen(16'd963),
   .binding_tag(14'd0),.binding_slot(10'd0),.unsupported1187(1'b0),.cap_begin1187(1'b0),
   .cap_done1187(done),.cap_gen1187(gen),.cap_groups1187(6'd0),.cap_ok1187(1'b1));
 task step;@(negedge raw);endtask
 initial begin
   repeat(8)step();reset=0;repeat(30)step();
   // Set a previously verified pair of histories. Supply both capture notices
   // and tile END over the live bridge, with the original output still pending.
   @(negedge host);dut.delta.hist_valid=3;dut.delta.hist_gen[1]=961;
   dut.delta.hist_gen[0]=962;dut.delta.owner=963;
   step();done=1;step();done=0;ending=1;step();ending=0;
   repeat(10)step();
   if(dut.delta.snapshot_valid!==1 || dut.delta.snapshot_rejected!==0)$fatal(1,"old END not live");
   gen=964;done=1;step();done=0;repeat(6)step();
   if(dut.delta.snapshot_valid!==0 || dut.delta.snapshot_rejected!==1)$fatal(1,"superseded slot not rejected");
   @(negedge host);dut.delta.sealed=1;repeat(4)@(negedge host);
   if(dut.delta.fallback!==1 || dut.delta.released!==0)$fatal(1,"old output not diverted to full refresh");
   $display("PASS1190 superseded capture metadata triggers full recovery");$finish;
 end
endmodule

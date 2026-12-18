// SPDX-License-Identifier: MIT
// Replay generation 22 of the skipped-frame regression at the E9 payload port.
module end1301_tb;
  bit host_clk, nes_clk, reset=1, stop, wr, seal;
  always #6 host_clk=~host_clk;
  always #23 nes_clk=~nes_clk;
  logic [7:0] data, payload[0:103];
  logic [15:0] crc;
  wire ready, fault, closed, valid, ending, bad, host_bad;
  wire [1:0] kind;
  integer tiles, ends, rejects;
  nes_plan_batch206 dut(
    .host_clk, .nes_clk, .reset, .stop, .active(1'b1), .source_fault(1'b0),
    .write_valid(wr),.write_ready(ready),.write_data(data),
    .retire(1'b0),.retire_permitted(1'b0),.seal,.seal_length(10'd104),.seal_plans(5'd15),
    .seal_crc(crc),.lease_valid(1'b1),.lease_generation(16'd22),
    .hint_ready(1'b1),.plan_ready(1'b1),.tile_done(1'b1),.next_alt_row(3'd0),.end_ready(1'b1),
    .plan_valid(valid),.plan_kind(kind),.end_valid(ending),.plan_closed(closed),.fault,
    .witness_host(host_bad),.witness_reject(bad));
  always @(posedge nes_clk) begin
    if(valid) tiles++;
    if(ending) ends++;
    if(bad) rejects++;
  end
  task automatic send(input string name,input logic [15:0] check);
    $readmemh(name,payload);
    crc=check;
    tiles=0; ends=0; rejects=0;
    repeat(10) @(negedge nes_clk);
    for(int i=0;i<104;i++)begin
      @(negedge host_clk);
      if(!ready)$fatal(1,"unexpected backpressure");
      wr=1; data=payload[i];
    end
    @(negedge host_clk);wr=0;seal=1;
    @(negedge host_clk);seal=0;
    repeat(600) @(negedge nes_clk);
    $display("E9 %s tiles=%0d ends=%0d rejects=%0d fault=%b closed=%b",name,tiles,ends,rejects,fault,closed);
  endtask
  initial begin
    repeat(6) @(negedge nes_clk);reset=0;
    send("old.hex",16'h717c);
    if({host_bad,fault,closed}!==3'b010 || tiles!=13 || ends!=0 || rejects!=1)$fatal(1,"expected nonfinal END rejection");
    stop=1; repeat(6) @(negedge nes_clk);stop=0;
    send("fixed.hex",16'hbd6e);
    if({host_bad,fault,closed}!==3'b001 || tiles!=14 || ends!=1 || rejects!=0)$fatal(1,"bad corrected plan");
    $display("PASS E9 nonfinal END, STOP, valid END");$finish;
  end
endmodule

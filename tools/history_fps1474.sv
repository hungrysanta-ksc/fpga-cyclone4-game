// SPDX-License-Identifier: MIT
// Capture transitions at the real observer SPI pins. No internal RAM peeks.
`timescale 1ns/1ps
module history1474;
  bit clk, reset, core_reset=1, release_frame, owned, valid, fault_trigger;
  bit SPI_SS=1, SPI_SCK, SPI_MOSI;
  bit [15:0] generation;
  bit [24:0] final_errors;
  bit [7:0] patch, mask, rows, objects, exceptions;
  bit [5:0] groups, palettes;
  wire sample_enable, selected, miso;
  wire [95:0] sample;
  always #23 clk=~clk;

  nes_reject_witness180 witness(
    .clk(clk), .reset(reset||core_reset), .release_frame(release_frame),
    .collecting(1'b0), .owned(owned), .valid(valid), .generation(generation),
    .patch1474(patch), .live_errors(25'h12), .final_errors(final_errors),
    .scanline(9'd8), .dot(9'd12), .mask(mask), .rows(rows), .objects(objects),
    .exceptions(exceptions), .groups(groups), .palettes(palettes),
    .sample_enable(sample_enable), .sample(sample));
  nes_run_observer134 observer(
    .clk(clk), .reset(reset), .core_reset(core_reset), .cpu_sample(1'b0),
    .rom_fault(1'b0), .history_sample157(sample), .history_enable180(sample_enable),
    .pad_event(1'b0), .pad_buttons(8'd0), .rom_error(4'd0),
    .ppu_fault_state154(64'd0), .fault_trigger(fault_trigger), .fault_context(64'd0),
    .SPI_SS(SPI_SS), .SPI_SCK(SPI_SCK), .SPI_MOSI(SPI_MOSI),
    .selected(selected), .miso(miso));

  task automatic page(input logic [7:0] op, input logic [55:0] expected);
    logic [63:0] tx, rx;
    tx={op,56'd0};
    @(negedge clk);
    SPI_SS=0;
    repeat(32) @(negedge clk);
    for(int j=63;j>=0;j--)begin
      SPI_MOSI=tx[j];
      repeat(48) @(negedge clk);
      if(j<56 && selected!==1'b1)$fatal(1,"unselected %h bit %0d",op,j);
      rx[j]=miso;
      SPI_SCK=1;
      repeat(48) @(negedge clk);
      SPI_SCK=0;
    end
    repeat(32) @(negedge clk);
    SPI_SS=1;
    repeat(4) @(negedge clk);
    if(selected!==1'b0 || rx[55:0]!==expected)
      $fatal(1,"cmd=%h got=%h expected=%h selected=%b",op,rx[55:0],expected,selected);
    $display("SPI1474 %02h %014h",op,rx[55:0]);
  endtask

  // Even i starts a rejection. Odd i marks the next valid geometry.
  // Consecutive frames in the same state must never replace its first sample.
  task automatic frame(input int i, input bit duplicate, input bit freeze);
    @(negedge clk);
    valid=i[0];
    generation=16'h12f8+i*2+duplicate;
    final_errors=valid ? 0 : 25'h1020400+i;
    patch=valid ? 0 : 8'h80+i;
    mask=8'h9e;
    rows=224;
    objects=121+i;
    groups=20+i;
    exceptions=i;
    palettes=i+24;
    owned=1;
    fault_trigger=freeze;
    @(negedge clk);
    fault_trigger=0;
    repeat(3) @(negedge clk);
    release_frame=1;
    @(negedge clk);
    owned=0;
    release_frame=0;
  endtask

  task automatic entry(input int i, input int slot);
    logic [95:0] expected;
    logic [15:0] g;
    g=16'h12f8+i*2;
    expected[95:94]=i[0]?2:1;
    expected[93:86]=g[7:0];
    expected[85:61]=i[0]?0:25'h1020400+i;
    expected[60:59]=2'b10;
    expected[58:51]=g[15:8];
    expected[50:43]=i[0]?0:8'h80+i;
    expected[42:35]=8'h9e;
    expected[34:27]=224;
    expected[26:21]=20+i;
    expected[20:13]=121+i;
    expected[12:5]=i;
    expected[4:0]=i>=7?31:24+i;
    page(8'ha0+slot*2,{8'he5,expected[95:48]});
    page(8'ha1+slot*2,{8'he5,expected[47:0]});
  endtask

  initial begin
    reset=1;
    repeat(4) @(negedge clk);
    reset=0;
    core_reset=0;
    page(8'h77,56'he5000000016003);
    for(int i=0;i<18;i++)begin
      frame(i,0,0);
      frame(i,1,0);
    end
    core_reset=1;
    page(8'h77,56'he5011002016003);
    for(int i=2;i<18;i++) entry(i,i%16);
    page(8'h77,56'he5011002016003);

    core_reset=0;
    frame(19,0,0); // a valid first frame must not imply recovery
    page(8'h77,56'he5000000016003);
    page(8'ha0,0); // RAM contents from the previous run are private
    frame(20,0,1); // the fault edge itself belongs in the stopped history
    frame(21,0,0);
    core_reset=1;
    page(8'h77,56'he5030101016003);
    entry(20,0);
    page(8'ha2,0);
    core_reset=0;
    page(8'h77,56'he5000000016003);
    $display("PASS history1474 transitions=18 retained=16 stop=1 rerun=2 freeze=1");
    $finish;
  end
endmodule

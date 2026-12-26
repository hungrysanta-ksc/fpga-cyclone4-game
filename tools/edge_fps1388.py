# SPDX-License-Identifier: MIT
"""Check the matched delayed write strobe and release to fetch admission."""
from prepare_fps1388 import RTL,TREE
from test_fps1372 import spi

def test(root):
    src=root/TREE
    def bus(folder,name):
        s=(folder/TREE/'nes_sink_bus165.sv').read_text()
        return s.replace('module nes_sink_bus165','module '+name).replace('initial $readmemh("sink-program.hex",program_rom);','')
    tb=bus(RTL,'prior_bus')+bus(root,'new_bus')+"""
module edge1388;
 bit clk,reset,active,stop,fault,read_n,write_n,romsel_n,packet_ready;
 bit [31:0] sampled_bus;bit [7:0] menu_status,packet_data,data_in;bit [23:0] address;bit [8:0] packet_length;
 wire [1:0] m;
 bit ppu_ce,release_scene;
 bit [8:0] scanline,dot;
 wire [1:0] ok,collecting;
 for(genvar i=0;i<2;i++)begin
    nes_native_planes165 #(.SCRUB_TILES(i==0)) plane(.clk,.reset,.release_scene,.ppu_ce,.scanline,.dot,
       .rom_fault(1'b0),.initialized(ok[i]),.active(collecting[i]),.bg_low(1'b0),.bg_high(1'b0),
       .obj_low(1'b0),.obj_high(1'b0),.extra_sprites(1'b0),.display_mask(8'h1e));
 end
 prior_bus a(.clk,.reset,.active,.stop,.fault,.read_n,.write_n,.sampled_bus,.map_progress(m[0]));
 new_bus b(.clk,.reset,.active,.stop,.fault,.read_n,.write_n,.sampled_bus,.map_progress(m[1]));
 always #1 clk=!clk;
 int hits;
 task automatic tick;
    @(negedge clk);
    if(m[0]!==m[1])$fatal(1,"progress mismatch");
    hits+=m[0];
 endtask
 initial begin
    reset=1;tick();reset=0;
    for(int i=0;i<50000;i++)begin
      sampled_bus=($urandom%2)?32'h00601da5:$urandom;
      {active,stop,fault,read_n,write_n}=$urandom;
      reset=($urandom%64)==0;tick();
    end
    if(hits<100)$fatal(1,"no strobes");
    reset=1;tick();reset=0;
    for(int i=0;i<4;i++)begin
      release_scene=1;tick();release_scene=0;ppu_ce=0;
      if(ok!==0)$fatal(1,"early release");
      repeat(1)tick();
      if(ok!==2)$fatal(1,"fast gate");
      repeat(16382)tick();
      if(ok!==2)$fatal(1,"scrub short");
      scanline=7;dot=257;ppu_ce=1;tick();
      if(collecting!==2 || ok!==3)$fatal(1,"edge");
      ppu_ce=0;
    end
    $display("PASS edge1388 progress=%d scrub=16384/1",hits);$finish;
 end
endmodule
"""
    spi.run('edge',src,'edge1388',tb,'nes_native_planes165',OUT=root)
